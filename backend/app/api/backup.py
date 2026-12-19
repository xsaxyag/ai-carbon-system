"""
AI碳枢算 - 数据备份 API

保持原有路由与响应结构；加固点：
- 高危操作可按配置限制为管理员；
- 不向客户端回显内部异常原文（含服务端路径）；
- 路由改为同步函数，FastAPI 自动放入线程池，阻塞式 SQLite 不再卡事件循环。
"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.api.auth import require_backup_access
from app.services import backup_service

logger = logging.getLogger(__name__)
router = APIRouter()


class RestoreRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=120, description="备份文件名")


class ImportRequest(BaseModel):
    data: dict = Field(..., description="JSON 导出数据")


class CleanupRequest(BaseModel):
    keep_count: int = Field(10, ge=1, le=100, description="保留备份数量")


@router.post("/create", summary="创建备份")
def create_backup(note: Optional[str] = None, current_user: dict = Depends(require_backup_access)):
    try:
        return {"success": True, "data": backup_service.create_backup(note=note)}
    except Exception:
        logger.exception("创建备份失败")
        raise HTTPException(status_code=500, detail="创建备份失败，请查看服务端日志")


@router.post("/restore", summary="恢复备份")
def restore_backup(req: RestoreRequest, current_user: dict = Depends(require_backup_access)):
    try:
        return {"success": True, "data": backup_service.restore_backup(req.filename)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("恢复备份失败")
        raise HTTPException(status_code=500, detail="恢复失败，请查看服务端日志")


@router.get("/list", summary="备份列表")
def list_backups(current_user: dict = Depends(require_backup_access)):
    backups = backup_service.list_backups()
    return {"success": True, "data": backups, "count": len(backups)}


@router.delete("/{filename}", summary="删除备份")
def delete_backup(filename: str, current_user: dict = Depends(require_backup_access)):
    try:
        deleted = backup_service.delete_backup(filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not deleted:
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return {"success": True, "message": "备份已删除"}


@router.get("/stats", summary="数据库统计")
def db_stats(current_user: dict = Depends(require_backup_access)):
    return {"success": True, "data": backup_service.get_db_stats()}


@router.get("/export", summary="导出全部数据")
def export_data(current_user: dict = Depends(require_backup_access)):
    # 密码哈希等敏感字段已由服务层脱敏
    return JSONResponse(content=backup_service.export_all_json())


@router.post("/import", summary="导入数据")
def import_data(req: ImportRequest, current_user: dict = Depends(require_backup_access)):
    try:
        return {"success": True, "data": backup_service.import_all_json(req.data)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("导入数据失败")
        raise HTTPException(status_code=500, detail="导入失败，请查看服务端日志")


@router.post("/cleanup", summary="清理旧备份")
def cleanup_backups(req: CleanupRequest, current_user: dict = Depends(require_backup_access)):
    return {"success": True, "data": backup_service.cleanup_old_backups(req.keep_count)}
