"""
AI碳管家 - 智能解析与建议服务

职责：
1. 把一句话/一段票据文本解析成结构化碳记录候选（LLM 优先，规则降级）
2. 生成主动洞察（基于真实数据 + 可选 LLM 增强）
3. 给用户提供下一步行动建议

设计原则：
- 无 LLM Key 时完全可用：规则引擎保证核心解析与洞察能力
- 所有 AI 输出都经过校验和归一化，绝不把非法值写入数据库
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from app import config
from app.services import carbon_calc
from app.services.llm_service import llm_service
from app.models.schemas import CarbonScope, EmissionSource

logger = logging.getLogger(__name__)


# 关键词 -> 排放源 / 范围 / 默认单位（规则引擎核心词典）
SOURCE_KEYWORDS: Dict[str, Dict[str, Any]] = {
    "electricity": {"words": ["电", "电力", "用电", "电费", "外购电", "市电"], "scope": "scope2", "unit": "kWh"},
    "natural_gas": {"words": ["天然气", "燃气", "管道气"], "scope": "scope1", "unit": "m3"},
    "coal": {"words": ["煤", "煤炭", "原煤"], "scope": "scope1", "unit": "kg"},
    "gasoline": {"words": ["汽油", "加油", "92号", "95号"], "scope": "scope1", "unit": "L"},
    "diesel": {"words": ["柴油"], "scope": "scope1", "unit": "L"},
    "renewable": {"words": ["绿电", "光伏", "可再生能源", "太阳能"], "scope": "scope2", "unit": "kWh"},
    "business_flight_short": {"words": ["短途飞机", "国内航班", "飞机"], "scope": "scope3", "unit": "km"},
    "business_flight_medium": {"words": ["中途航班", "航班"], "scope": "scope3", "unit": "km"},
    "business_flight_long": {"words": ["长途航班", "国际航班"], "scope": "scope3", "unit": "km"},
    "business_train": {"words": ["火车", "高铁", "动车", "列车"], "scope": "scope3", "unit": "km"},
    "business_car": {"words": ["公务车", "打车", "出差用车"], "scope": "scope3", "unit": "km"},
    "waste_landfill": {"words": ["填埋", "生活垃圾填埋"], "scope": "scope3", "unit": "kg"},
    "waste_incineration": {"words": ["焚烧", "垃圾焚烧"], "scope": "scope3", "unit": "kg"},
    "waste_composting": {"words": ["堆肥", "厨余"], "scope": "scope3", "unit": "kg"},
    "purchased_office": {"words": ["办公用品", "采购办公"], "scope": "scope3", "unit": "CNY"},
    "purchased_equipment": {"words": ["设备采购", "采购设备"], "scope": "scope3", "unit": "CNY"},
}

UNIT_ALIASES = {
    "度": "kWh", "千瓦时": "kWh", "kwh": "kWh",
    "立方米": "m3", "方": "m3", "m³": "m3",
    "升": "L", "l": "L", "公升": "L",
    "公斤": "kg", "千克": "kg", "吨": "t", "t": "t",
    "公里": "km", "千米": "km", "km": "km",
    "元": "CNY", "元金额": "CNY",
}

VALID_SOURCES = {s.value for s in EmissionSource}
VALID_SCOPES = {s.value for s in CarbonScope}

EXTRACT_PROMPT = """你是「AI碳枢算」的智能录入助手。把用户描述转成一条碳排记录候选，只返回JSON，不要多余文字。

字段：
- emission_source：从这些值选一个：natural_gas, coal, electricity, gasoline, diesel, renewable, business_flight_short, business_flight_medium, business_flight_long, business_train, business_car, waste_landfill, waste_incineration, waste_composting, purchased_office, purchased_equipment
- scope：scope1/scope2/scope3
- quantity：数值
- unit：单位(kWh, m3, L, kg, t, km, CNY, GJ)
- record_date：YYYY-MM-DD，没提到就用今天 {today}
- region：地区，没提到填"默认"
- notes：简短备注
- confidence：0-1置信度

规则：燃气/汽油/柴油/煤→scope1；电力/绿电→scope2；差旅/采购/废弃物→scope3。
只返回JSON对象。"""


class SmartButlerService:
    """智能录入解析 + 主动建议（单例）"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    # ---------- 智能解析 ----------
    def _looks_like_record(self, c: Dict[str, Any]) -> bool:
        return bool(c.get("emission_source") and c.get("quantity"))

    def _parse_json_loose(self, raw: str) -> Optional[Dict[str, Any]]:
        if not raw:
            return None
        s = raw.strip()
        s = re.sub(r"^```(?:json)?", "", s).strip()
        s = re.sub(r"```$", "", s).strip()
        start, end = s.find("{"), s.rfind("}")
        if start >= 0 and end > start:
            s = s[start:end + 1]
        try:
            obj = json.loads(s)
            return obj if isinstance(obj, dict) else None
        except (json.JSONDecodeError, ValueError):
            return None

    def _normalize(self, c: Dict[str, Any], text: str) -> Dict[str, Any]:
        source = str(c.get("emission_source", "")).strip().lower()
        if source not in VALID_SOURCES:
            source = self._guess_source(text)
        scope = str(c.get("scope", "")).strip().lower()
        if scope not in VALID_SCOPES:
            scope = SOURCE_KEYWORDS.get(source, {}).get("scope", "scope1")
        unit = self._normalize_unit(c.get("unit"), source)
        try:
            quantity = float(c.get("quantity"))
        except (TypeError, ValueError):
            quantity = None
        try:
            confidence = float(c.get("confidence", 0.85))
        except (TypeError, ValueError):
            confidence = 0.85
        return {
            "emission_source": source,
            "scope": scope,
            "quantity": quantity,
            "unit": unit,
            "record_date": self._normalize_date(c.get("record_date")),
            "region": str(c.get("region") or "默认")[:50],
            "notes": str(c.get("notes") or "")[:500],
            "confidence": max(0.0, min(1.0, confidence)),
        }

    def _rule_parse(self, text: str) -> Dict[str, Any]:
        """离线规则解析：从文本中抽取数量、单位、排放源、日期"""
        source = self._guess_source(text)
        meta = SOURCE_KEYWORDS.get(source, {"scope": "scope1", "unit": "kg"})
        scope = meta["scope"]

        quantity = None
        # 匹配 "3200度" "3.5 吨" "用了120度电" 等
        num_patterns = [
            r"(\d+(?:\.\d+)?)\s*(kWh|m3|m³|L|kg|t|GJ|km|CNY|度|千瓦时|立方米|方|升|公斤|千克|吨|公里|千米|元)",
            r"(\d+(?:\.\d+)?)\s*(?:用了|消耗|用电|用气|约|共)?",
        ]
        for pattern in num_patterns:
            m = re.search(pattern, text, flags=re.IGNORECASE)
            if m:
                try:
                    quantity = float(m.group(1))
                    break
                except (TypeError, ValueError):
                    pass

        unit = "kWh"
        um = re.search(
            r"(kWh|千瓦时|度|m3|m³|立方米|方|L|升|公升|kg|公斤|千克|t|吨|GJ|km|公里|千米|元)",
            text, flags=re.IGNORECASE,
        )
        if um:
            unit = self._normalize_unit(um.group(1), source)
        else:
            unit = meta["unit"]

        record_date = self._extract_date(text)

        confidence = 0.75 if source != "unknown" and quantity is not None else 0.35
        return {
            "emission_source": source,
            "scope": scope,
            "quantity": quantity,
            "unit": unit,
            "record_date": record_date,
            "region": "默认",
            "notes": f"智能识别自: {text[:80]}",
            "confidence": confidence,
        }

    def _guess_source(self, text: str) -> str:
        t = text.lower()
        # 优先长词，避免"飞机"命中短途后再被其它词覆盖
        ordered = sorted(SOURCE_KEYWORDS.items(), key=lambda kv: -max(len(w) for w in kv[1]["words"]))
        for source, meta in ordered:
            for word in meta["words"]:
                if word.lower() in t:
                    return source
        return "unknown"

    def _normalize_unit(self, unit: Any, source: str) -> str:
        if not unit:
            return SOURCE_KEYWORDS.get(source, {}).get("unit", "kWh")
        u = str(unit).strip()
        if u in UNIT_ALIASES:
            return UNIT_ALIASES[u]
        key = u.lower()
        if key in UNIT_ALIASES:
            return UNIT_ALIASES[key]
        return u

    def _normalize_date(self, value: Any) -> str:
        if isinstance(value, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return value
        d = self._extract_date(str(value or ""))
        return d

    def _extract_date(self, text: str) -> str:
        today = date.today()
        m = re.search(r"(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})", text)
        if m:
            try:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
            except ValueError:
                pass
        if "昨天" in text:
            from datetime import timedelta
            return (today - timedelta(days=1)).isoformat()
        if "上月" in text or "上个月" in text:
            y, mo = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
            return date(y, mo, 1).isoformat()
        if "今天" in text or "今日" in text:
            return today.isoformat()
        return today.isoformat()

    def _validate_candidate(self, c: Dict[str, Any], company_id: Optional[int]) -> Dict[str, Any]:
        errors: List[str] = []
        warnings: List[str] = []
        if company_id is None:
            errors.append("缺少企业")
        if c.get("emission_source") not in VALID_SOURCES:
            errors.append("无法识别排放源")
        q = c.get("quantity")
        if q is None or not isinstance(q, (int, float)) or q <= 0:
            errors.append("用量无效")
        if not c.get("unit"):
            errors.append("缺少单位")
        # 因子可用性校验（对已识别的排放源）
        if c.get("emission_source") in VALID_SOURCES and q and isinstance(q, (int, float)):
            try:
                carbon_calc.calculate_co2_emission(
                    scope=c.get("scope", "scope1"),
                    emission_source=c["emission_source"],
                    quantity=q,
                    unit=c.get("unit", "kg"),
                )
            except (ValueError, Exception) as exc:
                warnings.append(f"排放因子校验提示: {exc}")
        return {
            "passed": not errors,
            "errors": errors,
            "warnings": warnings,
            "ready": not errors,
        }

    def get_status(self) -> Dict[str, Any]:
        status = llm_service.get_status()
        return {
            "available": status.get("available", False),
            "model": status.get("model"),
            "api_key_configured": status.get("api_key_configured", False),
            "capabilities": ["natural_language_parse", "autofill", "insights", "rule_fallback"],
        }

    async def parse_text(self, text: str, company_id: Optional[int], region: str = "默认") -> Dict[str, Any]:
        """把自然语言解析为结构化候选。LLM 优先，规则降级。"""
        today = date.today().isoformat()
        engine = "rule"
        parsed: Dict[str, Any]
        if llm_service.available and text.strip():
            try:
                raw = await llm_service.chat(
                    messages=[{"role": "user", "content": EXTRACT_PROMPT.format(today=today) + "\n\n用户输入：" + text}],
                    temperature=0.1,
                    max_tokens=512,
                )
                obj = self._parse_json_loose(raw)
                if obj and self._looks_like_record(obj):
                    parsed = self._normalize(obj, text)
                    engine = "llm"
                else:
                    parsed = self._rule_parse(text)
            except Exception as exc:
                logger.warning("LLM 解析异常，使用规则: %s", exc)
                parsed = self._rule_parse(text)
        else:
            parsed = self._rule_parse(text)

        if region and region != "默认":
            parsed["region"] = region

        validation = self._validate_candidate(parsed, company_id)
        return {
            "parsed": parsed,
            "engine": engine,
            "validation": validation,
            "confidence": parsed.get("confidence", 0),
            "ready_to_save": validation.get("passed", False),
        }

    def generate_insights(self, company_id: Optional[int], records: List[Dict[str, Any]], company: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """基于真实数据生成洞察（规则引擎，离线可用）"""
        insights: List[Dict[str, Any]] = []
        if not records:
            return [{
                "category": "getting_started", "severity": "info",
                "title": "开始你的碳管理之旅",
                "detail": "还没有碳排放数据。试试用一句话告诉 AI 碳管家，例如「本月用电 3200 度」。",
                "action": "open_butler", "action_data": {},
            }]

        total = sum(float(r.get("co2_emission", 0) or 0) for r in records)
        sources: Dict[str, float] = {}
        scopes: Dict[str, float] = {}
        for r in records:
            s = r.get("emission_source", "unknown")
            sources[s] = sources.get(s, 0) + float(r.get("co2_emission", 0) or 0)
            sc = r.get("scope", "unknown")
            scopes[sc] = scopes.get(sc, 0) + float(r.get("co2_emission", 0) or 0)

        top_source, top_val = max(sources.items(), key=lambda kv: kv[1]) if sources else ("", 0)
        if total > 0 and top_val / total > 0.5:
            label = SOURCE_KEYWORDS.get(top_source, {}).get("unit", top_source)
            hints = {
                "electricity": "考虑错峰用电、能效改造或采购绿电",
                "natural_gas": "检查锅炉/燃气设备效率，回收余热",
                "coal": "逐步以清洁能源替代燃煤",
                "gasoline": "推广新能源公务车与拼车出行",
                "diesel": "优化物流路线与车队更新",
            }
            insights.append({
                "category": "structure", "severity": "warning",
                "title": f"{top_source} 是主要排放源",
                "detail": f"{top_source} 占总排放 {top_val/total*100:.1f}%（{top_val:.1f} kgCO₂）。{hints.get(top_source, '建议重点关注该排放源。')}",
                "action": "view_analysis", "action_data": {"source": top_source},
            })

        if scopes.get("scope2", 0) > 0 and total > 0:
            pct = scopes["scope2"] / total * 100
            insights.append({
                "category": "energy", "severity": "info",
                "title": "外购电力占比偏高",
                "detail": f"范围2（外购电力）占总排放 {pct:.1f}%。可评估屋顶光伏或绿电采购方案。",
                "action": "open_optimization", "action_data": {},
            })

        # 月度趋势
        monthly: Dict[str, float] = {}
        for r in records:
            d = str(r.get("record_date", ""))[:7]
            if d:
                monthly[d] = monthly.get(d, 0) + float(r.get("co2_emission", 0) or 0)
        if len(monthly) >= 2:
            months = sorted(monthly.items())
            prev, cur = months[-2][1], months[-1][1]
            if prev > 0:
                change = (cur - prev) / prev * 100
                if change > 10:
                    insights.append({
                        "category": "trend", "severity": "warning",
                        "title": "本月排放明显上升",
                        "detail": f"较上月增加 {change:.1f}%。建议核查产量变化与异常能耗。",
                        "action": "view_report", "action_data": {},
                    })
                elif change < -10:
                    insights.append({
                        "category": "trend", "severity": "success",
                        "title": "减排初见成效",
                        "detail": f"较上月下降 {abs(change):.1f}%。保持良好的节能措施。",
                        "action": "view_report", "action_data": {},
                    })

        if total > 0:
            insights.append({
                "category": "goal", "severity": "info",
                "title": "设定一个减碳目标",
                "detail": f"当前累计排放 {total:.0f} kgCO₂。设定目标后可在工作台追踪进度。",
                "action": "create_goal", "action_data": {"suggested_target": round(total * 0.9, 1)},
            })

        return insights[:6]

    async def suggest_actions(self, message: str, context: Optional[Dict[str, Any]] = None) -> List[str]:
        """给对话式交互推荐下一步动作"""
        m = message.lower()
        base = ["用一句话录入", "拍照识别票据", "查看排放结构", "生成报告"]
        if any(k in m for k in ["减排", "降碳", "优化", "节能"]):
            return ["查看降碳方案", "设定减碳目标", "分析主要排放源", "估算节省成本"]
        if any(k in m for k in ["报告", "导出", "iso", "核查"]):
            return ["生成月度报告", "导出Excel", "查看合规校验", "下载PDF"]
        return base


smart_butler_service = SmartButlerService()
