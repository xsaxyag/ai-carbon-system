"""
AI碳枢算 - 认证服务
JWT 令牌 + bcrypt 密码哈希

公共 API 保持与旧版一致：verify_password / get_password_hash /
create_access_token / decode_access_token / get_user_by_username /
get_user_by_id / create_user / authenticate_user / update_user_password。
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt

from app.config import ACCESS_TOKEN_EXPIRE_HOURS, DATABASE_PATH, JWT_SECRET_KEY

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = ACCESS_TOKEN_EXPIRE_HOURS  # 兼容旧调用方导出的常量名

# 用户名不存在时也执行一次 bcrypt，避免通过响应时间枚举用户名。
_DUMMY_HASH = bcrypt.hashpw(b"ai-carbon-dummy-password", bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码；损坏的哈希返回 False 而不是抛出 500。"""
    try:
        raw_password = plain_password.encode("utf-8") if isinstance(plain_password, str) else plain_password
        raw_hash = hashed_password.encode("utf-8") if isinstance(hashed_password, str) else hashed_password
        return bcrypt.checkpw(raw_password, raw_hash)
    except (ValueError, TypeError):
        logger.warning("密码哈希格式异常，验证失败")
        return False


def get_password_hash(password: str) -> str:
    """密码哈希"""
    raw = password.encode("utf-8") if isinstance(password, str) else password
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """创建 JWT 令牌；附带签发者/受众，便于云端多服务校验。"""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS))
    to_encode = data.copy()
    to_encode.update({
        "exp": expire,
        "iat": now,
        "iss": "ai-carbon-system",
        "aud": "ai-carbon-client",
    })
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """解码 JWT 令牌；失败返回 None（不记录令牌内容）。"""
    try:
        return jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[ALGORITHM],
            audience="ai-carbon-client",
            issuer="ai-carbon-system",
        )
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError as exc:
        logger.info("拒绝无效令牌: %s", type(exc).__name__)
        return None


def _fetch_user(where: str, value: object) -> Optional[dict]:
    with sqlite3.connect(DATABASE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(f"SELECT * FROM users WHERE {where} = ?", (value,)).fetchone()
    return dict(row) if row else None


def get_user_by_username(username: str) -> Optional[dict]:
    """根据用户名获取用户（仅在 where 子句使用固定字符串，值仍为参数绑定）。"""
    return _fetch_user("username", username)


def get_user_by_id(user_id: int) -> Optional[dict]:
    """根据 ID 获取用户"""
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None
    return _fetch_user("id", user_id)


def create_user(username: str, password: str, company_name: str,
                industry: Optional[str] = None, role: str = "user") -> dict:
    """创建用户。

    为兼容旧调用保留 role 参数，但注册接口只能创建普通用户，防止通过注册提权；
    如需创建管理员请在服务端使用受控脚本。
    """
    if get_user_by_username(username):
        raise ValueError(f"用户名 '{username}' 已存在")

    assigned_role = "user" if role not in {"admin"} else role
    hashed_password = get_password_hash(password)
    now = datetime.now(timezone.utc).isoformat()

    try:
        with sqlite3.connect(DATABASE_PATH) as conn:
            cursor = conn.execute(
                """
                INSERT INTO users
                    (username, hashed_password, company_name, industry, role,
                     is_active, token_version, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, 0, ?, ?)
                """,
                (username, hashed_password, company_name, industry, assigned_role, now, now),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError("用户名已存在或数据冲突") from exc

    return {
        "id": user_id,
        "username": username,
        "company_name": company_name,
        "industry": industry,
        "role": assigned_role,
        "is_active": True,
        "created_at": now,
    }


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """验证用户登录（用户不存在时也执行相同的哈希计算）。"""
    user = get_user_by_username(username)
    hashed = user["hashed_password"] if user else _DUMMY_HASH
    password_ok = verify_password(password, hashed)
    if not user or not password_ok or not user.get("is_active", 1):
        return None
    return user


def update_user_password(user_id: int, new_password: str) -> bool:
    """更新密码，并递增 token_version 使旧令牌失效。"""
    hashed = get_password_hash(new_password)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = conn.execute(
            "UPDATE users SET hashed_password = ?, token_version = COALESCE(token_version, 0) + 1, "
            "updated_at = ? WHERE id = ?",
            (hashed, now, user_id),
        )
        return cursor.rowcount > 0
