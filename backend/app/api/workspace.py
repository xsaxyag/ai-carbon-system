"""
个性化工作空间 API

用户可自主定义：任务、目标、快捷操作、布局与偏好、数据视图。
所有数据按 user_key 隔离；未登录用户使用 'guest'。
"""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.database import get_db_connection
from app.api.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()


def _user_key(user: Optional[dict]) -> str:
    return str(user["id"]) if user else "guest"


# ---------- 模型 ----------
class ProfileUpdate(BaseModel):
    theme: Optional[str] = None
    layout: Optional[List[str]] = None
    widgets: Optional[List[str]] = None
    settings: Optional[Dict[str, Any]] = None


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    task_type: str = "todo"
    status: str = "todo"
    priority: str = "normal"
    due_date: Optional[str] = None
    notes: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    sort_order: int = 0


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    task_type: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[str] = None
    notes: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    sort_order: Optional[int] = None


class GoalCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    metric: str = "custom"
    target_value: float = 0
    current_value: float = 0
    unit: str = ""
    deadline: Optional[str] = None
    notes: Optional[str] = None


class GoalUpdate(BaseModel):
    title: Optional[str] = None
    metric: Optional[str] = None
    target_value: Optional[float] = None
    current_value: Optional[float] = None
    unit: Optional[str] = None
    deadline: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class ShortcutCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=50)
    icon: str = "Star"
    route: str = "/dashboard"
    color: str = "#3b82f6"
    sort_order: int = 0


# ---------- 聚合总览 ----------
@router.get("/overview")
def overview(user: Optional[dict] = Depends(get_current_user)):
    """工作台一站式数据：任务、目标、快捷、洞察、活动、碳数据摘要"""
    uk = _user_key(user)
    with get_db_connection() as conn:
        tasks = [dict(r) for r in conn.execute(
            "SELECT * FROM workspace_tasks WHERE user_key=? ORDER BY sort_order, id", (uk,)
        ).fetchall()]
        goals = [dict(r) for r in conn.execute(
            "SELECT * FROM workspace_goals WHERE user_key=? AND status='active' ORDER BY id DESC", (uk,)
        ).fetchall()]
        shortcuts = [dict(r) for r in conn.execute(
            "SELECT * FROM workspace_shortcuts WHERE user_key=? ORDER BY sort_order, id", (uk,)
        ).fetchall()]
        activities = [dict(r) for r in conn.execute(
            "SELECT action, target, detail, created_at FROM activity_log WHERE user_key=? ORDER BY id DESC LIMIT 10", (uk,)
        ).fetchall()]
        insights = [dict(r) for r in conn.execute(
            "SELECT id, category, severity, title, action FROM ai_insights WHERE user_key=? AND is_done=0 ORDER BY id DESC LIMIT 5", (uk,)
        ).fetchall()]
        profile = conn.execute("SELECT * FROM workspace_profiles WHERE user_key=?", (uk,)).fetchone()

        # 碳数据摘要（取第一个企业）
        summary = None
        company = conn.execute("SELECT id, name FROM companies ORDER BY id LIMIT 1").fetchone()
        if company:
            rows = conn.execute(
                "SELECT scope, co2_emission, emission_source FROM carbon_records WHERE company_id=?",
                (company["id"],),
            ).fetchall()
            by_scope = {"scope1": 0.0, "scope2": 0.0, "scope3": 0.0}
            by_source: Dict[str, float] = {}
            total = 0.0
            for r in rows:
                v = float(r["co2_emission"] or 0)
                total += v
                sc = r["scope"] if r["scope"] in by_scope else "scope3"
                by_scope[sc] += v
                by_source[r["emission_source"]] = by_source.get(r["emission_source"], 0) + v
            top = sorted(by_source.items(), key=lambda kv: -kv[1])[:1]
            summary = {
                "company": dict(company), "total": round(total, 2),
                "by_scope": {k: round(v, 2) for k, v in by_scope.items()},
                "record_count": len(rows),
                "top_source": top[0][0] if top else None,
            }

    done_count = sum(1 for t in tasks if t["status"] == "done")
    return {
        "success": True,
        "stats": {
            "task_total": len(tasks), "task_done": done_count,
            "goal_count": len(goals), "insight_count": len(insights),
        },
        "profile": dict(profile) if profile else None,
        "tasks": tasks, "goals": goals, "shortcuts": shortcuts,
        "activities": activities, "insights": insights, "carbon_summary": summary,
    }


# ---------- Profile ----------
@router.get("/profile")
def get_profile(user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM workspace_profiles WHERE user_key=?", (uk,)).fetchone()
    return {"success": True, "profile": dict(row) if row else None}


@router.put("/profile")
def update_profile(req: ProfileUpdate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    fields, values = [], []
    if req.theme is not None:
        fields.append("theme=?"); values.append(req.theme)
    if req.layout is not None:
        fields.append("layout=?"); values.append(json.dumps(req.layout, ensure_ascii=False))
    if req.widgets is not None:
        fields.append("widgets=?"); values.append(json.dumps(req.widgets, ensure_ascii=False))
    if req.settings is not None:
        fields.append("settings=?"); values.append(json.dumps(req.settings, ensure_ascii=False))
    with get_db_connection() as conn:
        exists = conn.execute("SELECT 1 FROM workspace_profiles WHERE user_key=?", (uk,)).fetchone()
        if not exists:
            conn.execute("INSERT INTO workspace_profiles (user_key) VALUES (?)", (uk,))
        if fields:
            fields.append("updated_at=CURRENT_TIMESTAMP")
            values.append(uk)
            conn.execute(f"UPDATE workspace_profiles SET {','.join(fields)} WHERE user_key=?", values)
        row = conn.execute("SELECT * FROM workspace_profiles WHERE user_key=?", (uk,)).fetchone()
    return {"success": True, "profile": dict(row)}


# ---------- Tasks ----------
@router.get("/tasks")
def list_tasks(status: Optional[str] = None, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM workspace_tasks WHERE user_key=? AND status=? ORDER BY sort_order, id", (uk, status)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM workspace_tasks WHERE user_key=? ORDER BY sort_order, id", (uk,)
            ).fetchall()
    return {"success": True, "items": [_task_dict(r) for r in rows]}


def _task_dict(r):
    d = dict(r)
    d["payload"] = json.loads(d.get("payload") or "{}")
    return d


@router.post("/tasks")
def create_task(req: TaskCreate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    payload = json.dumps(req.payload or {}, ensure_ascii=False)
    with get_db_connection() as conn:
        cur = conn.execute(
            """INSERT INTO workspace_tasks
               (user_key, title, task_type, status, priority, due_date, notes, payload, sort_order)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (uk, req.title, req.task_type, req.status, req.priority, req.due_date,
             req.notes, payload, req.sort_order),
        )
        task_id = cur.lastrowid
        conn.execute(
            "INSERT INTO activity_log (user_key, action, target, detail) VALUES (?,?,?,?)",
            (uk, "create_task", f"task:{task_id}", req.title),
        )
        row = conn.execute("SELECT * FROM workspace_tasks WHERE id=?", (task_id,)).fetchone()
    return {"success": True, "task": _task_dict(row)}


@router.put("/tasks/{task_id}")
def update_task(task_id: int, req: TaskUpdate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    fields, values = [], []
    mapping = {
        "title": req.title, "task_type": req.task_type, "status": req.status,
        "priority": req.priority, "due_date": req.due_date, "notes": req.notes,
        "sort_order": req.sort_order,
    }
    for k, v in mapping.items():
        if v is not None:
            fields.append(f"{k}=?"); values.append(v)
    if req.payload is not None:
        fields.append("payload=?"); values.append(json.dumps(req.payload, ensure_ascii=False))
    if not fields:
        raise HTTPException(status_code=400, detail="无更新内容")
    fields.append("updated_at=CURRENT_TIMESTAMP")
    if req.status == "done":
        fields.append("completed_at=CURRENT_TIMESTAMP")
    with get_db_connection() as conn:
        cur = conn.execute(
            f"UPDATE workspace_tasks SET {','.join(fields)} WHERE id=? AND user_key=?",
            values + [task_id, uk],
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="任务不存在")
        row = conn.execute("SELECT * FROM workspace_tasks WHERE id=?", (task_id,)).fetchone()
    return {"success": True, "task": _task_dict(row)}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute("DELETE FROM workspace_tasks WHERE id=? AND user_key=?", (task_id, uk))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="任务不存在")
    return {"success": True}


# ---------- Goals ----------
@router.get("/goals")
def list_goals(user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM workspace_goals WHERE user_key=? ORDER BY id DESC", (uk,)
        ).fetchall()
    return {"success": True, "items": [dict(r) for r in rows]}


@router.post("/goals")
def create_goal(req: GoalCreate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute(
            """INSERT INTO workspace_goals
               (user_key, title, metric, target_value, current_value, unit, deadline, notes)
               VALUES (?,?,?,?,?,?,?,?)""",
            (uk, req.title, req.metric, req.target_value, req.current_value,
             req.unit, req.deadline, req.notes),
        )
        goal_id = cur.lastrowid
        conn.execute(
            "INSERT INTO activity_log (user_key, action, target, detail) VALUES (?,?,?,?)",
            (uk, "create_goal", f"goal:{goal_id}", req.title),
        )
        row = conn.execute("SELECT * FROM workspace_goals WHERE id=?", (goal_id,)).fetchone()
    return {"success": True, "goal": dict(row)}


@router.put("/goals/{goal_id}")
def update_goal(goal_id: int, req: GoalUpdate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    fields, values = [], []
    mapping = {
        "title": req.title, "metric": req.metric, "target_value": req.target_value,
        "current_value": req.current_value, "unit": req.unit, "deadline": req.deadline,
        "status": req.status, "notes": req.notes,
    }
    for k, v in mapping.items():
        if v is not None:
            fields.append(f"{k}=?"); values.append(v)
    if not fields:
        raise HTTPException(status_code=400, detail="无更新内容")
    fields.append("updated_at=CURRENT_TIMESTAMP")
    with get_db_connection() as conn:
        cur = conn.execute(
            f"UPDATE workspace_goals SET {','.join(fields)} WHERE id=? AND user_key=?",
            values + [goal_id, uk],
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="目标不存在")
        row = conn.execute("SELECT * FROM workspace_goals WHERE id=?", (goal_id,)).fetchone()
    return {"success": True, "goal": dict(row)}


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: int, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute("DELETE FROM workspace_goals WHERE id=? AND user_key=?", (goal_id, uk))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="目标不存在")
    return {"success": True}


# ---------- Shortcuts ----------
@router.get("/shortcuts")
def list_shortcuts(user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM workspace_shortcuts WHERE user_key=? ORDER BY sort_order, id", (uk,)
        ).fetchall()
    return {"success": True, "items": [dict(r) for r in rows]}


@router.post("/shortcuts")
def create_shortcut(req: ShortcutCreate, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute(
            """INSERT INTO workspace_shortcuts (user_key, label, icon, route, color, sort_order)
               VALUES (?,?,?,?,?,?)""",
            (uk, req.label, req.icon, req.route, req.color, req.sort_order),
        )
        row = conn.execute("SELECT * FROM workspace_shortcuts WHERE id=?", (cur.lastrowid,)).fetchone()
    return {"success": True, "shortcut": dict(row)}


@router.delete("/shortcuts/{shortcut_id}")
def delete_shortcut(shortcut_id: int, user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        cur = conn.execute(
            "DELETE FROM workspace_shortcuts WHERE id=? AND user_key=?", (shortcut_id, uk)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="快捷方式不存在")
    return {"success": True}


# ---------- Activity ----------
@router.get("/activity")
def list_activity(limit: int = Query(30, le=100), user: Optional[dict] = Depends(get_current_user)):
    uk = _user_key(user)
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT action, target, detail, created_at FROM activity_log WHERE user_key=? ORDER BY id DESC LIMIT ?",
            (uk, limit),
        ).fetchall()
    return {"success": True, "items": [dict(r) for r in rows]}
