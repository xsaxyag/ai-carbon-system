"""
AI碳管家 API

低录入交互：
- 一句话/票据文本 -> 结构化候选（parse）
- 候选确认后一键入库（confirm），自动调用现有核算与校验逻辑
- 待确认队列（drafts）
- 主动洞察（insights）

所有接口兼容未登录（user_key=guest），按用户隔离数据。
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.database import get_db_connection
from app.api.auth import get_current_user
from app.services.smart_butler_service import smart_butler_service
from app.services import carbon_calc
from app.models.schemas import CarbonScope, EmissionSource

logger = logging.getLogger(__name__)
router = APIRouter()


def _user_key(user: Optional[dict]) -> str:
    return str(user["id"]) if user else "guest"


# ---------- 请求模型 ----------
class ParseRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000, description="自然语言或票据文本")
    company_id: Optional[int] = None
    region: str = "默认"


class ConfirmRequest(BaseModel):
    draft_id: Optional[int] = None
    company_id: Optional[int] = None
    # 允许用户在确认前微调解析结果
    emission_source: Optional[str] = None
    scope: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    record_date: Optional[str] = None
    region: Optional[str] = None
    notes: Optional[str] = None


# ---------- 接口 ----------
@router.get("/status")
def butler_status():
    """AI 碳管家能力状态"""
    return {"success": True, **smart_butler_service.get_status()}


@router.post("/parse")
async def parse_text(req: ParseRequest, user: Optional[dict] = Depends(get_current_user)):
    """解析自然语言为结构化碳记录候选（不入库）"""
    result = await smart_butler_service.parse_text(req.text, req.company_id, req.region)
    return {"success": True, "raw_text": req.text, **result}


@router.post("/confirm")
def confirm_draft(req: ConfirmRequest, user: Optional[dict] = Depends(get_current_user)):
    """确认候选并写入 carbon_records"""
    uk = _user_key(user)
    final: Dict[str, Any] = {}
    draft_id = req.draft_id

    if draft_id is not None:
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT * FROM smart_drafts WHERE id = ? AND user_key = ?", (draft_id, uk)
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="候选记录不存在")
            if row["status"] == "confirmed":
                raise HTTPException(status_code=409, detail="该候选已确认")
            final = json.loads(row["parsed_data"])

    # 用户覆盖
    overrides = {
        "emission_source": req.emission_source,
        "scope": req.scope,
        "quantity": req.quantity,
        "unit": req.unit,
        "record_date": req.record_date,
        "region": req.region,
        "notes": req.notes,
    }
    for k, v in overrides.items():
        if v is not None:
            final[k] = v

    company_id = req.company_id or final.get("company_id")
    if not company_id:
        raise HTTPException(status_code=400, detail="缺少企业")
    source = final.get("emission_source")
    quantity = final.get("quantity")
    if source not in {s.value for s in EmissionSource}:
        raise HTTPException(status_code=422, detail="排放源无效")
    if not isinstance(quantity, (int, float)) or quantity <= 0:
        raise HTTPException(status_code=422, detail="用量无效")
    unit = final.get("unit") or "kg"
    scope = final.get("scope") or "scope1"
    record_date = final.get("record_date")
    region = final.get("region") or "默认"
    notes = final.get("notes") or ""

    try:
        result = carbon_calc.calculate_co2_emission(
            scope=scope, emission_source=source, quantity=quantity, unit=unit
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"核算失败: {exc}")

    with get_db_connection() as conn:
        # 企业存在性
        if not conn.execute("SELECT 1 FROM companies WHERE id = ?", (company_id,)).fetchone():
            raise HTTPException(status_code=404, detail="企业不存在")
        cur = conn.execute(
            """INSERT INTO carbon_records
               (company_id, record_date, scope, emission_source, quantity, unit,
                co2_emission, emission_factor, region, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (company_id, record_date, scope, source, quantity, unit,
             result["co2_emission"], result["emission_factor"], region, notes),
        )
        record_id = cur.lastrowid
        if draft_id is not None:
            conn.execute(
                "UPDATE smart_drafts SET status='confirmed', carbon_record_id=?, reviewed_at=CURRENT_TIMESTAMP WHERE id=?",
                (record_id, draft_id),
            )
        conn.execute(
            "INSERT INTO activity_log (user_key, action, target, detail) VALUES (?,?,?,?)",
            (uk, "confirm_draft", f"record:{record_id}", f"AI确认入库 {source} {quantity}{unit}"),
        )

    return {
        "success": True,
        "message": "已确认并入库",
        "record_id": record_id,
        "co2_emission": result["co2_emission"],
        "emission_factor": result["emission_factor"],
    }


@router.post("/save-candidate")
async def save_candidate(req: ParseRequest, user: Optional[dict] = Depends(get_current_user)):
    """解析文本并保存为待确认候选（供低录入审核队列）"""
    uk = _user_key(user)
    result = await smart_butler_service.parse_text(req.text, req.company_id, req.region)
    parsed = result["parsed"]
    parsed["company_id"] = req.company_id
    with get_db_connection() as conn:
        cur = conn.execute(
            """INSERT INTO smart_drafts
               (user_key, company_id, source, raw_text, parsed_data, confidence, validation, status)
               VALUES (?,?,?,?,?,?,?,'pending')""",
            (uk, req.company_id, "text", req.text,
             json.dumps(parsed, ensure_ascii=False), result["confidence"],
             json.dumps(result["validation"], ensure_ascii=False)),
        )
        draft_id = cur.lastrowid
        conn.execute(
            "INSERT INTO activity_log (user_key, action, target, detail) VALUES (?,?,?,?)",
            (uk, "create_draft", f"draft:{draft_id}", "AI解析生成待确认记录"),
        )
    return {"success": True, "draft_id": draft_id, **result}


@router.get("/drafts")
def list_drafts(
    status: str = "pending",
    user: Optional[dict] = Depends(get_current_user),
):
    """待确认候选列表"""
    uk = _user_key(user)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM smart_drafts WHERE user_key=? AND status=? ORDER BY id DESC LIMIT 100",
            (uk, status),
        ).fetchall()
    return {
        "success": True,
        "items": [
            {
                "id": r["id"], "company_id": r["company_id"], "source": r["source"],
                "raw_text": r["raw_text"], "parsed": json.loads(r["parsed_data"]),
                "confidence": r["confidence"], "status": r["status"],
                "created_at": r["created_at"],
            }
            for r in rows
        ],
    }


@router.delete("/drafts/{draft_id}")
def reject_draft(draft_id: int, user: Optional[dict] = Depends(get_current_user)):
    """忽略/删除一个候选"""
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute(
            "UPDATE smart_drafts SET status='rejected', reviewed_at=CURRENT_TIMESTAMP WHERE id=? AND user_key=?",
            (draft_id, uk),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="候选不存在")
    return {"success": True, "message": "已忽略"}


@router.get("/insights")
def get_insights(
    company_id: Optional[int] = Query(None),
    refresh: bool = Query(False, description="是否重新生成"),
    user: Optional[dict] = Depends(get_current_user),
):
    """主动洞察列表（基于真实数据）"""
    uk = _user_key(user)
    with get_db_connection() as conn:
        if company_id is None:
            row = conn.execute("SELECT id FROM companies ORDER BY id LIMIT 1").fetchone()
            company_id = row["id"] if row else None

        if refresh:
            old = conn.execute(
                "SELECT id FROM ai_insights WHERE user_key=? AND is_done=0", (uk,)
            ).fetchall()
            for r in old:
                conn.execute("UPDATE ai_insights SET is_done=1 WHERE id=?", (r["id"],))

            records: List[Dict[str, Any]] = []
            if company_id:
                records = [dict(r) for r in conn.execute(
                    "SELECT emission_source, scope, co2_emission, record_date FROM carbon_records WHERE company_id=?",
                    (company_id,),
                ).fetchall()]
            company = dict(conn.execute("SELECT * FROM companies WHERE id=?", (company_id,)).fetchone()) if company_id else None
            insights = smart_butler_service.generate_insights(company_id, records, company)
            for ins in insights:
                conn.execute(
                    """INSERT INTO ai_insights
                       (user_key, company_id, category, severity, title, detail, action, action_data)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (uk, company_id, ins["category"], ins["severity"], ins["title"],
                     ins.get("detail", ""), ins.get("action", ""),
                     json.dumps(ins.get("action_data", {}), ensure_ascii=False)),
                )

        rows = conn.execute(
            """SELECT * FROM ai_insights WHERE user_key=? AND is_done=0
               ORDER BY CASE severity WHEN 'warning' THEN 0 WHEN 'info' THEN 1 ELSE 2 END, id DESC LIMIT 20""",
            (uk,),
        ).fetchall()
    return {
        "success": True,
        "items": [
            {
                "id": r["id"], "category": r["category"], "severity": r["severity"],
                "title": r["title"], "detail": r["detail"], "action": r["action"],
                "action_data": json.loads(r["action_data"] or "{}"),
                "is_read": bool(r["is_read"]), "created_at": r["created_at"],
            }
            for r in rows
        ],
    }


@router.post("/insights/{insight_id}/done")
def dismiss_insight(insight_id: int, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        conn.execute(
            "UPDATE ai_insights SET is_done=1, is_read=1 WHERE id=? AND user_key=?", (insight_id, uk)
        )
    return {"success": True}


@router.get("/suggest-fields")
def suggest_fields(
    company_id: Optional[int] = None,
    emission_source: str = "electricity",
    user: Optional[dict] = Depends(get_current_user),
):
    """基于历史记录智能推荐常用录入值（自动填充）"""
    with get_db_connection() as conn:
        rows = conn.execute(
            """SELECT quantity, unit, region, scope FROM carbon_records
               WHERE emission_source=? AND (? IS NULL OR company_id=?)
               ORDER BY id DESC LIMIT 20""",
            (emission_source, company_id, company_id),
        ).fetchall()
    if not rows:
        return {"success": True, "suggestion": None, "message": "暂无历史记录可参考"}
    quantities = [r["quantity"] for r in rows if r["quantity"]]
    avg = sum(quantities) / len(quantities) if quantities else 0
    latest = rows[0]
    return {
        "success": True,
        "suggestion": {
            "quantity": round(avg, 2) if avg else None,
            "unit": latest["unit"],
            "region": latest["region"],
            "scope": latest["scope"],
            "based_on": len(rows),
        },
        "message": f"基于最近 {len(rows)} 条同类记录",
    }


class ChatActionRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    company_id: Optional[int] = None


@router.post("/chat-action")
async def chat_action(req: ChatActionRequest, user: Optional[dict] = Depends(get_current_user)):
    """对话式意图：识别是否要录入/生成报告等，给出快捷动作"""
    suggestions = await smart_butler_service.suggest_actions(req.message)
    text = req.message
    action = "qa"
    if any(k in text for k in ["录入", "用了", "消耗", "买了", "度电", "升油"]):
        result = await smart_butler_service.parse_text(text, req.company_id)
        if result["ready_to_save"]:
            return {
                "success": True, "action": "parsed_record", "suggestions": suggestions,
                "parsed": result["parsed"], "confidence": result["confidence"],
                "message": "我识别到一条碳排放记录，确认后即可入库。",
            }
    if any(k in text for k in ["报告", "导出"]):
        action = "report"
    return {"success": True, "action": action, "suggestions": suggestions}
