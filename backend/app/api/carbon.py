"""
AI碳枢算 - 碳数据管理 API (SQLite)

保持全部原有路由与响应字段；改进点：
- 统一在入口初始化数据库，避免 import 时产生 I/O 副作用；
- 路由改为同步函数，让 FastAPI 自动使用线程池执行阻塞式 SQLite；
- 所有连接使用 with 管理；
- region/notes 不再被静默丢弃；汇总改为 SQL GROUP BY；
- 未知单位返回 400 而不是算出错误结果；因子接口始终保持数组响应类型。
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import require_business_auth
from app.database import get_db_connection
from app.models.schemas import (
    CarbonCalculateRequest, CarbonCalculateResponse, CarbonRecordCreate,
    CarbonScope, CarbonSummary, EmissionSource,
)
from app.services import carbon_calc

logger = logging.getLogger(__name__)

router = APIRouter(dependencies=[Depends(require_business_auth)])


def _company_or_404(conn, company_id: int) -> dict:
    row = conn.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="企业不存在")
    return dict(row)


# ========== 企业管理 ==========

@router.post("/company/")
def create_company(company: dict):
    """创建企业 - 兼容前端字段映射 size -> region, employees -> employee_count。"""
    name = company.get("name")
    if not name:
        raise HTTPException(status_code=422, detail="企业名称不能为空")
    industry = company.get("industry", "未知")
    region = company.get("region") or company.get("size", "默认")
    employee_count = company.get("employee_count") or company.get("employees")

    with get_db_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO companies (name, industry, region, employee_count) VALUES (?, ?, ?, ?)",
            (name, industry, region, employee_count),
        )
        company_id = cursor.lastrowid

    company_data = {
        "id": company_id,
        "name": name,
        "industry": industry,
        "region": region,
        "employee_count": employee_count,
        "status": "active",
    }
    # 同时保留嵌套 data 与顶层字段，兼容旧前端和历史测试脚本
    return {
        "success": True,
        "message": "企业创建成功",
        **company_data,
        "data": company_data,
    }


@router.get("/company/", response_model=List[dict])
def list_companies(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[str] = None,
):
    """获取企业列表"""
    query = "SELECT * FROM companies"
    params: list = []
    if status:
        query += " WHERE status = ?"
        params.append(status)
    query += " LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    with get_db_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


@router.get("/company/{company_id}/", response_model=dict)
def get_company(company_id: int):
    """获取企业详情"""
    with get_db_connection() as conn:
        return _company_or_404(conn, company_id)


@router.put("/company/{company_id}/", response_model=dict)
def update_company(company_id: int, company: dict):
    """更新企业（字段白名单，避免任意列名拼接）"""
    fields, values = [], []
    for key in ("name", "industry", "region", "employee_count", "status"):
        if key in company and company[key] is not None:
            fields.append(f"{key} = ?")
            values.append(company[key])
    if not fields:
        raise HTTPException(status_code=400, detail="无更新字段")

    values.append(company_id)
    with get_db_connection() as conn:
        cursor = conn.execute(
            f"UPDATE companies SET {', '.join(fields)} WHERE id = ?", values
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="企业不存在")
        return _company_or_404(conn, company_id)


@router.delete("/company/{company_id}/")
def delete_company(company_id: int):
    """删除企业"""
    with get_db_connection() as conn:
        cursor = conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="企业不存在")
    return {"status": "deleted", "id": company_id}


# ========== 碳数据管理 ==========

@router.post("/records/")
def create_carbon_record(record: CarbonRecordCreate, skip_validation: bool = False):
    """创建碳排放记录（自动校验 + 计算）"""
    from app.services.validation_service import ValidationService

    validation = ValidationService.full_validate(
        company_id=record.company_id,
        scope=record.scope.value if isinstance(record.scope, CarbonScope) else record.scope,
        emission_source=(
            record.emission_source.value
            if isinstance(record.emission_source, EmissionSource)
            else record.emission_source
        ),
        quantity=record.quantity,
        unit=record.unit,
        record_date=record.record_date,
    )
    if skip_validation:
        logger.warning("调用方跳过了数据校验: company_id=%s", record.company_id)
    elif not validation["passed"]:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "数据校验未通过",
                "errors": validation["errors"],
                "warnings": validation["warnings"],
            },
        )

    actual_quantity, actual_unit = record.quantity, record.unit
    for conv in validation.get("auto_converts", []):
        actual_quantity *= conv["convert_factor"]
        actual_unit = conv["convert_to"]

    try:
        result = carbon_calc.calculate_co2_emission(
            scope=record.scope,
            emission_source=record.emission_source,
            quantity=actual_quantity,
            unit=actual_unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO carbon_records
            (company_id, record_date, scope, emission_source, quantity, unit,
             co2_emission, emission_factor, region, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.company_id,
                record.record_date,
                record.scope.value if isinstance(record.scope, CarbonScope) else record.scope,
                record.emission_source.value if isinstance(record.emission_source, EmissionSource) else record.emission_source,
                record.quantity,
                record.unit,
                result["co2_emission"],
                result["emission_factor"],
                record.region or "默认",
                record.notes,
            ),
        )
        record_id = cursor.lastrowid

    payload = record.model_dump(mode="json")
    payload.update({
        "co2_emission": result["co2_emission"],
        "emission_factor": result["emission_factor"],
        "actual_quantity": round(actual_quantity, 4),
        "actual_unit": actual_unit,
        "status": "created",
        "validation": {
            "passed": validation["passed"],
            "warnings_count": len(validation["warnings"]),
            "warnings": validation["warnings"],
            "infos": validation["infos"],
        },
    })
    return {
        "success": True,
        "message": "碳排放记录已保存",
        "id": record_id,
        **payload,
        "data": {"id": record_id, **payload},
    }


@router.get("/records/", response_model=List[dict])
def list_carbon_records(
    company_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    """获取碳排放记录"""
    query = "SELECT * FROM carbon_records"
    params: list = []
    if company_id:
        query += " WHERE company_id = ?"
        params.append(company_id)
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, skip])

    with get_db_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


@router.get("/records/{record_id}/", response_model=dict)
def get_carbon_record(record_id: int):
    """获取记录详情"""
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM carbon_records WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return dict(row)


@router.delete("/records/{record_id}/")
def delete_carbon_record(record_id: int):
    """删除记录"""
    with get_db_connection() as conn:
        cursor = conn.execute("DELETE FROM carbon_records WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="记录不存在")
    return {"status": "deleted", "id": record_id}


# ========== 碳排放计算 ==========

@router.post("/calculate/", response_model=CarbonCalculateResponse)
def calculate_carbon(request: CarbonCalculateRequest):
    """计算碳排放量"""
    try:
        result = carbon_calc.calculate_co2_emission(
            scope=request.scope,
            emission_source=request.emission_source,
            quantity=request.quantity,
            unit=request.unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CarbonCalculateResponse(**result)


@router.get("/summary/{company_id}/", response_model=CarbonSummary)
def get_carbon_summary(company_id: int):
    """获取企业碳排放汇总（数据库端聚合，不再把全量记录拉回 Python）"""
    with get_db_connection() as conn:
        _company_or_404(conn, company_id)
        rows = conn.execute(
            """
            SELECT scope, COALESCE(SUM(co2_emission), 0) AS total, COUNT(*) AS cnt
            FROM carbon_records WHERE company_id = ? GROUP BY scope
            """,
            (company_id,),
        ).fetchall()

    totals = {row["scope"]: (row["total"], row["cnt"]) for row in rows}
    scope1, c1 = totals.get("scope1", (0, 0))
    scope2, c2 = totals.get("scope2", (0, 0))
    scope3, c3 = totals.get("scope3", (0, 0))
    return CarbonSummary(
        company_id=company_id,
        total_scope1=round(scope1, 4),
        total_scope2=round(scope2, 4),
        total_scope3=round(scope3, 4),
        total_emission=round(scope1 + scope2 + scope3, 4),
        record_count=c1 + c2 + c3,
    )


@router.get("/factors/")
def get_emission_factors(source: Optional[str] = None, region: Optional[str] = None):
    """获取碳排放因子；异常时回退到内置因子，但响应类型始终为数组。"""
    rows: list[dict] = []
    try:
        query = "SELECT * FROM emission_factors WHERE is_active = 1"
        params: list = []
        if source:
            query += " AND emission_source = ?"
            params.append(source)
        if region:
            query += " AND region = ?"
            params.append(region)
        query += " ORDER BY emission_source, unit, year DESC"
        with get_db_connection() as conn:
            rows = [dict(row) for row in conn.execute(query, params).fetchall()]
    except Exception as exc:
        logger.warning("读取排放因子失败，改用内置因子: %s", exc)

    if rows:
        return rows

    fallback = []
    for source_key, units in carbon_calc.EMISSION_FACTORS.items():
        if source and source_key.value != source:
            continue
        for unit, factor in units.items():
            fallback.append({
                "emission_source": source_key.value,
                "unit": unit,
                "factor": factor,
                "region": region or "全国",
                "year": 2022,
                "source": "内置因子（数据库不可用）",
            })
    return fallback
