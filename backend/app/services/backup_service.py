"""
AI碳枢算 - 数据备份与恢复服务

相对旧版的重点修复：
- 数据库路径统一到 config.DATABASE_PATH；
- 备份文件名严格校验，杜绝路径穿越导致的任意文件覆盖/删除；
- 恢复改为“备份到临时文件 + 原子替换”，避免运行中直接 copy 损坏数据库；
- 导入/导出使用表名与列名白名单，禁止经 JSON 注入 SQL 或覆写用户账号；
- 所有数据库连接使用 with 管理，异常时自动回滚并关闭。
"""
from __future__ import annotations

import logging
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.config import DATABASE_PATH as DB_PATH

logger = logging.getLogger(__name__)

BACKUP_DIR = DB_PATH.parent / "backups"
# 兼容历史备份名（无随机后缀）与新命名（带随机后缀）
BACKUP_NAME_PATTERN = re.compile(r"^carbon_backup_\d{8}_\d{6}(?:_[0-9a-f]{6})?\.db$")
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# 允许导入的业务表；users / sqlite_sequence 等涉及账号与内部状态，禁止导入覆盖。
IMPORTABLE_TABLES = {
    "companies", "carbon_records", "ocr_records", "carbon_measures",
    "industry_benchmarks", "emission_factors", "alert_thresholds",
    "alert_history", "product_footprints", "footprint_stages", "carbon_quota",
}
SENSITIVE_COLUMNS = {"hashed_password"}


def _ensure_backup_dir() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _safe_backup_path(filename: str, suffix: str = ".db") -> Path:
    """校验用户提供的备份文件名，并返回限定在 BACKUP_DIR 内的绝对路径。"""
    if not isinstance(filename, str) or not BACKUP_NAME_PATTERN.fullmatch(filename):
        raise ValueError("备份文件名格式不正确")
    candidate = (BACKUP_DIR / filename).resolve()
    if candidate.parent != BACKUP_DIR.resolve():
        raise ValueError("备份文件路径不合法")
    if suffix and candidate.suffix.lower() != suffix:
        raise ValueError("备份文件类型不合法")
    return candidate


def _meta_path_for(backup_filename: str) -> Path:
    _safe_backup_path(backup_filename)  # 复用校验
    return BACKUP_DIR / Path(backup_filename).with_suffix(".json").name


def _validate_identifier(name: str) -> str:
    if not isinstance(name, str) or not IDENTIFIER_PATTERN.fullmatch(name):
        raise ValueError(f"非法的表名或列名: {name!r}")
    return name


def _table_columns(cursor: sqlite3.Cursor, table: str) -> list[str]:
    return [row[1] for row in cursor.execute(f"PRAGMA table_info({_validate_identifier(table)})")]


def create_backup(note: Optional[str] = None) -> dict:
    """创建数据库备份（SQLite 在线备份 API，保证数据一致性）。"""
    _ensure_backup_dir()
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%Y%m%d_%H%M%S")
    # 毫秒 + 随机后缀，避免同秒内两次备份互相覆盖
    backup_filename = f"carbon_backup_{timestamp}_{uuid.uuid4().hex[:6]}.db"
    backup_path = BACKUP_DIR / backup_filename

    with sqlite3.connect(str(DB_PATH)) as source_conn, sqlite3.connect(str(backup_path)) as dest_conn:
        source_conn.backup(dest_conn)

    meta = {
        "filename": backup_filename,
        "timestamp": now.isoformat(),
        "size_bytes": backup_path.stat().st_size,
        "note": note,
    }
    meta_path = BACKUP_DIR / Path(backup_filename).with_suffix(".json").name
    with meta_path.open("w", encoding="utf-8") as f:
        import json
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def restore_backup(backup_filename: str) -> dict:
    """从备份恢复数据库：先自动备份当前库，再原子替换。"""
    backup_path = _safe_backup_path(backup_filename)
    if not backup_path.exists():
        raise FileNotFoundError("备份文件不存在")

    pre_restore_backup = create_backup(note="恢复前自动备份")

    # 用 SQLite 备份 API 写入临时文件，避免 copy2 覆盖正在使用的库文件
    tmp_path = DB_PATH.with_name(DB_PATH.name + ".restore_tmp")
    if tmp_path.exists():
        tmp_path.unlink()
    try:
        with sqlite3.connect(str(backup_path)) as source_conn, sqlite3.connect(str(tmp_path)) as dest_conn:
            source_conn.backup(dest_conn)
        # 校验是否为合法 SQLite 文件，避免把损坏备份替换成生产库
        with sqlite3.connect(str(tmp_path)) as check_conn:
            check_conn.execute("PRAGMA integrity_check").fetchone()
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp_path.replace(DB_PATH)
        # WAL 模式下替换主库后清理遗留的 -wal/-shm，防止新旧日志混用
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(DB_PATH) + suffix)
            if sidecar.exists():
                sidecar.unlink(missing_ok=True)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return {
        "restored_from": backup_filename,
        "pre_restore_backup": pre_restore_backup["filename"],
        "message": "数据库已恢复",
    }


def list_backups() -> list:
    """列出所有备份及其元数据。"""
    import json
    _ensure_backup_dir()
    backups = []
    for meta_file in sorted(BACKUP_DIR.glob("carbon_backup_*.json"), reverse=True):
        try:
            with meta_file.open("r", encoding="utf-8") as f:
                meta = json.load(f)
            filename = meta.get("filename", "")
            db_path = _safe_backup_path(filename)
            if not db_path.exists():
                logger.warning("备份元数据 %s 指向的文件不存在", meta_file.name)
            meta["exists"] = db_path.exists()
            meta["size_mb"] = round(db_path.stat().st_size / 1024 / 1024, 2) if db_path.exists() else 0
            backups.append(meta)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logger.warning("跳过损坏的备份元数据 %s: %s", meta_file.name, exc)
    return backups


def delete_backup(backup_filename: str) -> bool:
    """删除指定备份及其元数据。"""
    db_path = _safe_backup_path(backup_filename)
    meta_path = _meta_path_for(backup_filename)

    deleted = False
    if db_path.exists():
        db_path.unlink()
        deleted = True
    if meta_path.exists():
        meta_path.unlink()
        deleted = True
    return deleted


def export_all_json() -> dict:
    """导出全部业务表为 JSON；密码哈希等敏感列被脱敏。"""
    result = {
        "export_time": datetime.now(timezone.utc).isoformat(),
        "tables": {},
    }
    with sqlite3.connect(str(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        table_names = [
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        for table in table_names:
            _validate_identifier(table)
            rows = conn.execute(f"SELECT * FROM {table}").fetchall()
            records = [dict(row) for row in rows]
            for record in records:
                for column in SENSITIVE_COLUMNS:
                    if column in record:
                        record[column] = "[REDACTED]"
            result["tables"][table] = {"count": len(records), "data": records}
    return result


def import_all_json(data: dict) -> dict:
    """从 JSON 导入业务数据（清空后导入，整体事务）。

    只允许白名单表，列名必须存在于目标表中；users 等账号数据不会被覆盖。
    """
    imported: dict[str, int] = {}
    with sqlite3.connect(str(DB_PATH)) as conn:
        for table_name, table_data in (data or {}).get("tables", {}).items():
            if table_name not in IMPORTABLE_TABLES:
                logger.warning("跳过不允许导入的表: %s", table_name)
                continue
            _validate_identifier(table_name)
            rows = table_data.get("data", [])
            if not rows:
                continue

            known_columns = set(_table_columns(conn, table_name))
            columns: list[str] = []
            for key in rows[0].keys():
                if key in known_columns and _validate_identifier(key):
                    columns.append(key)
            if not columns:
                raise ValueError(f"表 {table_name} 没有可导入的合法列")

            placeholders = ", ".join("?" for _ in columns)
            col_str = ", ".join(columns)
            conn.execute(f"DELETE FROM {table_name}")
            conn.executemany(
                f"INSERT INTO {table_name} ({col_str}) VALUES ({placeholders})",
                [[row.get(col) for col in columns] for row in rows],
            )
            imported[table_name] = len(rows)

    return {
        "imported": imported,
        "total_tables": len(imported),
        "total_rows": sum(imported.values()),
    }


def get_db_stats() -> dict:
    """获取数据库统计信息。"""
    stats = {
        "db_size_mb": round(DB_PATH.stat().st_size / 1024 / 1024, 2) if DB_PATH.exists() else 0,
        "tables": {},
    }
    with sqlite3.connect(str(DB_PATH)) as conn:
        table_names = [
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
        ]
        for table in table_names:
            _validate_identifier(table)
            stats["tables"][table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return stats


def cleanup_old_backups(keep_count: int = 10) -> dict:
    """清理旧备份，保留最近 N 个。"""
    backups = list_backups()
    if len(backups) <= keep_count:
        return {"deleted": 0, "kept": len(backups)}

    deleted = 0
    for backup in backups[keep_count:]:
        try:
            if delete_backup(backup["filename"]):
                deleted += 1
        except ValueError as exc:
            logger.warning("跳过非法备份文件名: %s", exc)
    return {"deleted": deleted, "kept": keep_count}
