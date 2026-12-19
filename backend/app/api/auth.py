"""
AI碳枢算 - 认证 API
注册、登录、获取当前用户、修改密码

保持原有路由与响应结构不变，修复令牌解析、令牌吊销与信息泄露问题。
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.api.limits import limiter
from app.config import BACKUP_ADMIN_ONLY, REQUIRE_AUTH
from app.services import auth_service

router = APIRouter()
security = HTTPBearer(auto_error=False)


# ========== 请求模型 ==========
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_]+$", description="用户名（字母数字下划线）")
    password: str = Field(..., min_length=6, max_length=100, description="密码（至少6位）")
    company_name: str = Field(..., min_length=1, max_length=100, description="企业名称")
    industry: Optional[str] = Field(None, max_length=50, description="所属行业")


class LoginRequest(BaseModel):
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., description="旧密码")
    new_password: str = Field(..., min_length=6, max_length=100, description="新密码（至少6位）")


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


# ========== 内部辅助 ==========
def public_user(user: dict) -> dict:
    """统一构造对外用户对象，避免把 hashed_password 带入业务对象。"""
    return {
        "id": user["id"],
        "username": user["username"],
        "company_name": user["company_name"],
        "industry": user.get("industry"),
        "role": user.get("role", "user"),
    }


def _resolve_user(credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[dict]:
    """把 Bearer 令牌解析为数据库用户；任何异常都视为未认证。"""
    if credentials is None:
        return None
    payload = auth_service.decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status_code=401, detail="令牌无效或已过期")

    raw_id = payload.get("sub")
    try:
        user_id = int(raw_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="令牌格式错误") from exc

    user = auth_service.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    if not user.get("is_active", 1):
        raise HTTPException(status_code=401, detail="用户已被禁用")

    # 修改密码后旧令牌的 token_version 会落后于数据库，立即失效
    if int(user.get("token_version") or 0) != int(payload.get("ver") or 0):
        raise HTTPException(status_code=401, detail="令牌已失效，请重新登录")
    return user


# ========== 认证依赖 ==========
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Optional[dict]:
    """从 JWT 令牌获取当前用户（可选认证，仅用于 /status）。"""
    return _resolve_user(credentials)


async def require_auth(current_user: dict = Depends(get_current_user)) -> dict:
    """强制认证依赖。"""
    if current_user is None:
        raise HTTPException(status_code=401, detail="未登录")
    return current_user


async def require_business_auth(current_user: dict = Depends(get_current_user)) -> Optional[dict]:
    """业务接口鉴权：默认兼容离线演示，配置 REQUIRE_AUTH=true 后强制登录。"""
    if REQUIRE_AUTH and current_user is None:
        raise HTTPException(status_code=401, detail="未登录")
    return current_user


async def require_admin(current_user: dict = Depends(require_auth)) -> dict:
    """管理员依赖：用于备份恢复等高危操作。"""
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return current_user


async def require_backup_access(current_user: dict = Depends(require_auth)) -> dict:
    """备份接口鉴权：默认任何登录用户可用；配置 BACKUP_ADMIN_ONLY=true 后仅管理员可用。"""
    if BACKUP_ADMIN_ONLY and current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return current_user


# ========== API 端点 ==========
@router.post("/register", summary="用户注册")
async def register(req: RegisterRequest):
    try:
        user = auth_service.create_user(
            username=req.username,
            password=req.password,
            company_name=req.company_name,
            industry=req.industry,
        )
    except ValueError:
        # 不回显“用户名是否已存在”，避免用户名枚举
        raise HTTPException(status_code=400, detail="注册失败，请检查输入")

    token = _issue_token(user)
    return {
        "success": True,
        "message": "注册成功",
        "data": {"access_token": token, "token_type": "bearer", "user": public_user(user)},
    }


@router.post("/login", summary="用户登录")
@limiter.limit("10/minute")
async def login(req: LoginRequest, request: Request):
    user = auth_service.authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = _issue_token(user)
    return {
        "success": True,
        "message": "登录成功",
        "data": {"access_token": token, "token_type": "bearer", "user": public_user(user)},
    }


def _issue_token(user: dict) -> str:
    """签发令牌，携带 token_version 以便改密后立即使旧令牌失效。"""
    return auth_service.create_access_token(
        data={"sub": str(user["id"]), "ver": int(user.get("token_version") or 0)}
    )


@router.get("/me", summary="获取当前用户信息")
async def get_me(current_user: dict = Depends(require_auth)):
    data = public_user(current_user)
    data.update({
        "is_active": bool(current_user.get("is_active", 1)),
        "created_at": current_user.get("created_at"),
    })
    return {"success": True, "data": data}


@router.put("/change-password", summary="修改密码")
async def change_password(req: ChangePasswordRequest, current_user: dict = Depends(require_auth)):
    if not auth_service.verify_password(req.old_password, current_user["hashed_password"]):
        raise HTTPException(status_code=400, detail="旧密码错误")

    if not auth_service.update_user_password(current_user["id"], req.new_password):
        raise HTTPException(status_code=500, detail="密码更新失败")

    return {"success": True, "message": "密码修改成功，请重新登录"}


@router.get("/status", summary="认证状态检查")
async def auth_status(credentials: HTTPAuthorizationCredentials = Depends(security)):
    user = _resolve_user(credentials) if credentials else None
    if user is None:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": public_user(user)}
