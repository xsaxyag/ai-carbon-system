# AI碳枢算 · 优化版

中小微企业碳中和智能管理系统。本目录基于你提供的离线版 ZIP 与 GitHub 仓库源码整理优化，**原有功能和 API 路由保持兼容**。

## 目录结构

```
AI碳枢算-优化版/
├── backend/
│   ├── app/
│   │   ├── api/          # 路由（统一在 main.py 注册）
│   │   ├── models/       # Pydantic 模型
│   │   ├── services/     # 业务逻辑（核算、备份、LLM、报告等）
│   │   ├── config.py     # 唯一配置入口：路径 / 密钥 / 开关
│   │   ├── database.py   # SQLite 建表与连接（不再自动删库）
│   │   └── main.py       # 统一 FastAPI 应用定义
│   ├── main_local.py     # 离线版启动入口（仅负责端口与提示）
│   ├── tests/            # 回归测试
│   └── requirements.txt
├── frontend/             # Vue 3 源码（来自 GitHub 仓库，可重新构建）
├── web/                  # 已构建的前端静态资源（离线版直接托管）
├── .env.example
└── CHANGELOG.md
```

## 快速启动

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python main_local.py
```

访问 <http://localhost:8000/>，接口文档 <http://localhost:8000/docs>。

纯 API 部署（不托管前端）：

```bash
SERVE_FRONTEND=false uvicorn app.main:app --host 0.0.0.0 --port 8000
```

运行测试：

```bash
cd backend
python -m pytest tests -q
```

## 配置要点

复制 `backend/.env.example` 为 `backend/.env` 后填写：

- `JWT_SECRET_KEY`：**云端部署必须设置**。不设置时离线版会自动在本机生成 `backend/.jwt_secret` 并持久化；该文件不要提交。
- `REQUIRE_AUTH=true`：强制业务接口登录（默认 false，兼容离线演示）。
- `BACKUP_ADMIN_ONLY=true`：备份恢复/导入/删除仅管理员可用（默认 false，保持旧版行为）。
- `LLM_API_KEY`：留空时 AI 顾问使用本地规则降级回答，不会导致服务不可用。
- `CORS_ORIGINS`：生产环境建议填写明确域名；使用 `*` 时不会发送 `Allow-Credentials`。

> ⚠️ 原 ZIP 的 `.env` 中含有明文 LLM 密钥，请**立即在服务商后台轮换该密钥**，不要再把带密钥的 `.env` 分发给他人。

## 保留的功能

碳数据录入与核算（Scope 1/2/3）、OCR 票据识别、ECharts/3D 可视化数据接口、ISO 14064/14067 报告与 Excel 导出、校验与填报向导、措施库、降碳优化、预警、碳资产与碳价预警、AI 顾问、备份恢复、登录注册。前端 `web/` 为原构建产物，路由与资源路径未改动。

## 仍需注意

- 3D 大屏、供应链图谱、碳资产交易价格等模块在旧版中大量使用模拟数据，本版保留接口行为并在 `CHANGELOG.md` 中标注；接入真实数据源前不要用于正式核查。
- 旧版没有用户-企业外键关系，本版未强行改变数据模型。开启 `REQUIRE_AUTH` 后若要进一步做多租户隔离，需要补充 `users.company_id` 并在各业务查询中附加过滤条件。
- 首次启动会在 `backend/carbon.db` 创建全新数据库（含排放因子与措施种子数据）；如需迁移旧数据，请先备份，再用备份接口导入。
