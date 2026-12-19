"""
AI碳枢算 - 全局配置

设计目标：
1. 所有路径、密钥、开关只有一个来源，避免各模块各自拼接导致数据“看起来丢了”；
2. 环境变量优先于 .env 文件，便于云部署与本地离线运行共用同一套代码；
3. 敏感信息不再硬编码：JWT 密钥可由环境变量提供，缺省时在本机生成并持久化；
4. 数值型配置容错，配置错误只告警而不让整个服务在导入期崩溃。
"""
from __future__ import annotations

import logging
import os
import secrets
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# backend/ 目录
BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> dict[str, str]:
    """加载简单的 key=value 格式 .env 文件；环境变量始终优先。"""
    data: dict[str, str] = {}
    if not path.exists():
        return data
    try:
        with path.open("r", encoding="utf-8-sig") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                data[key.strip()] = value.strip().strip('"').strip("'")
    except (OSError, UnicodeError) as exc:
        # 不再静默吞掉：运维需要知道配置文件没有被正确加载
        logger.warning("读取 .env 失败，将仅使用环境变量和默认值: %s", exc)
    return data


_env = _load_env_file(BASE_DIR / ".env")


def setting(name: str, default: Any = None) -> Any:
    """读取配置：环境变量 > .env > 默认值。"""
    return os.getenv(name, _env.get(name, default))


def _as_int(name: str, default: int) -> int:
    try:
        return int(setting(name, default))
    except (TypeError, ValueError):
        logger.warning("配置项 %s 不是合法整数，已回退为 %s", name, default)
        return default


def _as_float(name: str, default: float) -> float:
    try:
        return float(setting(name, default))
    except (TypeError, ValueError):
        logger.warning("配置项 %s 不是合法数字，已回退为 %s", name, default)
        return default


def _as_bool(name: str, default: bool = False) -> bool:
    value = setting(name, None)
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


# ========== LLM 配置 ==========
LLM_API_KEY = str(setting("LLM_API_KEY", "") or "")
LLM_BASE_URL = str(setting("LLM_BASE_URL", "https://api.deepseek.com/v1"))
LLM_MODEL = str(setting("LLM_MODEL", "deepseek-chat"))
LLM_MAX_TOKENS = _as_int("LLM_MAX_TOKENS", 2048)
LLM_TEMPERATURE = _as_float("LLM_TEMPERATURE", 0.7)
LLM_TIMEOUT_SECONDS = _as_float("LLM_TIMEOUT_SECONDS", 30.0)
LLM_MAX_RETRIES = max(0, _as_int("LLM_MAX_RETRIES", 2))

if not LLM_API_KEY:
    logger.warning("LLM_API_KEY 未配置，AI 顾问功能将使用本地降级回答")


# ========== 认证与安全 ==========
def _load_or_create_jwt_secret() -> str:
    """JWT 签名密钥：环境变量 > 本机持久化随机密钥。

    不再使用源码中的固定字符串。离线版首次启动会自动生成本机密钥并保存到
    backend/.jwt_secret（已加入 .gitignore）；云部署请显式设置 JWT_SECRET_KEY。
    """
    configured = setting("JWT_SECRET_KEY", None)
    if configured:
        return str(configured)

    secret_file = BASE_DIR / ".jwt_secret"
    try:
        if secret_file.exists():
            existing = secret_file.read_text(encoding="utf-8").strip()
            if len(existing) >= 32:
                return existing
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        try:
            secret_file.chmod(0o600)
        except OSError:
            pass  # Windows 上忽略
        logger.warning("已生成本机 JWT 密钥并保存到 %s；请勿提交该文件", secret_file)
        return generated
    except OSError as exc:
        # 无法持久化时仍然生成一个进程内密钥，保证服务可用
        logger.warning("无法持久化 JWT 密钥，将仅在本进程内使用随机密钥: %s", exc)
        return secrets.token_urlsafe(48)


JWT_SECRET_KEY = _load_or_create_jwt_secret()
ACCESS_TOKEN_EXPIRE_HOURS = _as_int("ACCESS_TOKEN_EXPIRE_HOURS", 12)

# 业务接口是否强制登录：默认关闭以兼容离线演示，云端部署建议设为 true。
REQUIRE_AUTH = _as_bool("REQUIRE_AUTH", False)
# 备份的恢复/导入/删除等高危操作是否仅管理员可用：云端部署建议设为 true。
BACKUP_ADMIN_ONLY = _as_bool("BACKUP_ADMIN_ONLY", False)
# 允许的 CORS 来源，逗号分隔；“*” 表示不限制（不能与 allow_credentials 同时使用）。
CORS_ORIGINS = [
    origin.strip()
    for origin in str(setting("CORS_ORIGINS", "*")).split(",")
    if origin.strip()
]
# 是否由后端直接托管构建好的前端（离线版需要，纯 API 部署可设为 false）
SERVE_FRONTEND = _as_bool("SERVE_FRONTEND", True)
STATIC_PREFIX = "/ai-carbon-system"


# ========== 路径 ==========
# 与历史数据保持一致：数据库文件位于 backend/carbon.db，可通过环境变量覆盖。
DATABASE_PATH = Path(str(setting("DATABASE_PATH", BASE_DIR / "carbon.db"))).expanduser()
# 上传目录使用绝对路径，避免随服务启动目录漂移。
UPLOAD_DIR = Path(str(setting("UPLOAD_DIR", BASE_DIR / "uploads"))).expanduser()
WEB_DIR = Path(str(setting("WEB_DIR", BASE_DIR.parent / "web"))).expanduser()
