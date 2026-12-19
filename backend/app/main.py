"""
AI碳枢算 - 统一后端入口

线上 API 版与本地离线版共用这一份应用定义，避免两套路由注册逐渐漂移。
离线版入口 main_local.py 只负责打印启动信息和选择端口。
"""
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app import config
from app.api import (
    ai_advisor, ai_carbon_advisor, alert, auth, backup, carbon, carbon_3d,
    carbon_asset, digital_twin, energy_synergy, footprint, footprint_3d,
    measures, ocr, optimization, price_alert, report, site_map, smart_butler,
    supply_chain, validation, wizard, workspace,
)
from app.api.limits import limiter
from app.database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# 只在入口初始化一次；模块导入不再产生删除/重建数据库的风险
init_db()

VERSION = "4.0.0"

app = FastAPI(
    title="AI碳枢算 API",
    description="中小微企业碳中和智能管理系统 - 统一 API 入口",
    version=VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

# 限流
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# 单一 CORS 中间件。allow_origins=["*"] 时不能同时送 Allow-Credentials，
# 旧版两套中间件叠加会产生浏览器拒绝的非法响应头。
allow_credentials = config.CORS_ORIGINS != ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 上传目录使用绝对路径，避免随工作目录漂移
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(config.UPLOAD_DIR)), name="uploads")

# 路由注册表：一处维护，便于审计哪些模块对外暴露
ROUTES = [
    (carbon.router, "/api/v1/carbon", "碳数据管理"),
    (ocr.router, "/api/v1/ocr", "OCR识别"),
    (report.router, "/api/v1/report", "报告管理"),
    (ai_advisor.router, "/api/v1/ai-advisor", "AI顾问"),
    (optimization.router, "/api/v1/optimization", "降碳优化"),
    (measures.router, "/api/v1/measures", "措施库管理"),
    (alert.router, "/api/v1/alert", "碳排放预警"),
    (auth.router, "/api/v1/auth", "认证管理"),
    (backup.router, "/api/v1/backup", "数据备份"),
    (footprint.router, "/api/v1/footprint", "碳足迹追踪"),
    (validation.router, "/api/v1/validation", "数据校验"),
    (wizard.router, "/api/v1/wizard", "智能填报向导"),
    (carbon_3d.router, "/api/v1/carbon-3d", "3D碳全景"),
    (footprint_3d.router, "/api/v1/footprint-3d", "碳足迹3D追踪"),
    (digital_twin.router, "/api/v1/digital-twin", "数字孪生工厂"),
    (supply_chain.router, "/api/v1/supply-chain", "供应链碳图谱"),
    (energy_synergy.router, "/api/v1/energy-synergy", "源网荷储协同"),
    (carbon_asset.router, "/api/v1/carbon-asset", "碳资产管理"),
    (ai_carbon_advisor.router, "/api/v1/ai-advisor-v2", "AI碳顾问"),
    (price_alert.router, "/api/v1/price-alert", "碳价预警"),
    (site_map.router, "", "园区地图3D"),
    (smart_butler.router, "/api/v1/butler", "AI碳管家"),
    (workspace.router, "/api/v1/workspace", "个性化工作空间"),
]
for router, prefix, tags in ROUTES:
    app.include_router(router, prefix=prefix, tags=[tags])


@app.get("/health")
@limiter.limit("60/minute")
async def health_check(request: Request):
    return {"status": "healthy", "version": VERSION}


# ========== 可选：由后端托管构建好的前端 ==========
WEB_DIR: Path = config.WEB_DIR
STATIC_PREFIX = config.STATIC_PREFIX

if config.SERVE_FRONTEND and WEB_DIR.is_dir() and (WEB_DIR / "index.html").exists():
    for subdir in ("assets", "screenshots"):
        target = WEB_DIR / subdir
        if target.is_dir():
            app.mount(f"{STATIC_PREFIX}/{subdir}", StaticFiles(directory=str(target)), name=subdir)

    @app.get(f"{STATIC_PREFIX}/{{full_path:path}}", include_in_schema=False)
    async def serve_frontend(full_path: str):
        requested = (WEB_DIR / full_path).resolve()
        try:
            requested.relative_to(WEB_DIR.resolve())
        except ValueError:
            # 越界路径不再静默返回首页掩盖攻击行为
            return JSONResponse(status_code=403, content={"detail": "禁止访问"})
        if requested.is_file():
            return FileResponse(requested)
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/", include_in_schema=False)
    async def frontend_root():
        return FileResponse(WEB_DIR / "index.html")

    logger.info("前端静态资源已加载: %s（访问 / 或 %s/）", WEB_DIR, STATIC_PREFIX)
else:
    @app.get("/")
    @limiter.limit("60/minute")
    async def root(request: Request):
        return {"status": "ok", "message": f"AI碳枢算 API {VERSION} 服务运行中", "version": VERSION}
