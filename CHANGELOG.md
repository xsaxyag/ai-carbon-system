# 优化记录（相对原离线版 / GitHub main）

## 1. 消除“检测异常就删库”的灾难性逻辑
- **改动**：`app/database.py` 移除 `_needs_db_reset()` / `_reset_database()`；健康检查改为只读并记录日志；`init_db()` 使用事务与 `finally` 关闭连接；`__main__` 移到文件末尾；删除空的 `_seed_product_footprint_tables()`。
- **目的**：避免数据库连接被占用、磁盘只读等瞬时异常导致整库被 `os.remove` 删除。
- **影响范围**：启动流程；数据文件本身完全保留。
- **后续注意**：如确需重建数据库，请人工备份后删除或走备份管理接口。

## 2. 配置与路径单点化
- **改动**：新增/重写 `app/config.py`，统一 `DATABASE_PATH`、`UPLOAD_DIR`、`WEB_DIR`；数值配置容错；`CORS_ORIGINS`、`REQUIRE_AUTH`、`BACKUP_ADMIN_ONLY` 等开关集中管理；新增 `backend/.env.example` 与 `.gitignore`。
- **目的**：旧版 3 处各自拼接数据库路径，配置错误会让数据“看起来丢了”；配置文件读取失败曾被静默吞掉。
- **影响范围**：所有模块路径解析、上传目录、CORS 行为。
- **后续注意**：`.env` 不再随包分发；原包中的明文 LLM 密钥需轮换。

## 3. JWT 密钥不再硬编码
- **改动**：`app/services/auth_service.py` 从 `config.JWT_SECRET_KEY` 读取密钥；环境变量缺失时离线生成本机持久化密钥文件；令牌增加 `iss`/`aud` 与 `token_version`；`verify_password` 捕获畸形哈希；用户不存在时执行等量 bcrypt 计算防时序枚举。
- **目的**：旧版密钥明文写在源码，任何人都能伪造任意用户令牌。
- **影响范围**：登录、注册、`/me`、改密、所有依赖鉴权的接口。
- **后续注意**：升级后旧令牌全部失效，用户需重新登录；云端部署务必显式设置强随机 `JWT_SECRET_KEY`。

## 4. 备份恢复/导入的路径穿越与 SQL 注入防护
- **改动**：`app/services/backup_service.py` 备份文件名严格白名单 + 路径包含校验；恢复改为 SQLite 在线备份到临时文件后原子替换并清理 WAL；导入仅允许白名单表、列名校验和事务回滚；导出对 `hashed_password` 脱敏；备份文件名增加随机后缀避免同秒覆盖；连接统一 `with`。
- **目的**：旧版可通过 `filename=../../xxx` 覆盖或删除任意文件；可通过导入 JSON 拼接 SQL 并覆写 `users` 表。
- **影响范围**：`/api/v1/backup/*`；历史备份文件名保持兼容。
- **后续注意**：建议云端开启 `BACKUP_ADMIN_ONLY=true`，并定期异地保存备份。

## 5. 碳排放核算正确性修复
- **改动**：`app/services/carbon_calc.py` 因子查找改为“数据库 > 内置因子”的精确匹配，未知单位不再静默取第一个因子；MWh→kWh、t→kg 等换算仅在精确匹配失败时执行；采购因子口径统一为 kgCO2/元；数据库异常改为记录日志。
- **目的**：旧版给电力填 `MWh` 会拿 kWh 因子直接相乘，少算约 1000 倍且毫无提示。
- **影响范围**：`/api/v1/carbon/calculate`、`/records/` 及所有内部核算调用。
- **后续注意**：使用非标准单位的旧记录不会自动重算。

## 6. 汇总性能与响应一致性
- **改动**：`app/api/carbon.py` 汇总改为 SQL `GROUP BY`；`/factors/` 回退时仍返回数组；未知单位返回 400；`region`/`notes` 字段补齐到 `CarbonRecordCreate`；路由改同步执行以使用线程池；所有连接 `with` 管理；分页参数加上限。
- **目的**：旧版把全量记录拉回 Python 求和，且同一接口在异常时返回字典导致前端解析失败。
- **影响范围**：碳数据 CRUD、汇总、因子查询；请求/响应字段保持兼容并新增可选字段。

## 7. 配额风险预警真正可用
- **改动**：`app/services/price_alert_service.py` 日期过滤由 `strftime('%Y', record_date)` 改为 `substr(record_date,1,4)`；`database.py` 补充缺失的 `carbon_quota` 表。
- **目的**：旧版因 `YYYY-MM` 格式与 `strftime` 不匹配，年度排放恒为 0，且引用的表根本不存在。
- **影响范围**：碳价预警模块；首次启动会自动建表，历史配额数据需自行补录。
- **附带修复**：入口补注册了 `price_alert` 路由（前端页面一直在调用它，旧版却未挂载）。

## 8. 前端静态托管与限流
- **改动**：`app/main.py` 统一入口，单一 CORS 中间件，`allow_origins=*` 时不再同时发送 `Allow-Credentials`；静态资源越界访问返回 403 而非静默返回首页；`/uploads` 使用绝对路径；`main_local.py` 精简为薄入口；登录接口增加限流。
- **目的**：旧版两套 CORS 叠加产生非法响应头；两份入口 100 多行重复注册容易漂移。
- **影响范围**：所有页面访问与认证接口；前端资源前缀 `/ai-carbon-system` 保持不变。

## 9. LLM 调用弹性
- **改动**：`app/services/llm_service.py` 增加指数退避重试、60 秒冷却后自动恢复、网络异常统一处理；`config.py` 支持超时/重试次数配置；密钥缺失时明确降级。
- **目的**：旧版一次网络抖动就把 LLM 永久标记为不可用，直到重启进程。
- **影响范围**：AI 顾问与 OCR 智能提取；降级行为会明确标注。

## 10. OCR 上传保护
- **改动**：`app/api/ocr.py` 增加 10MB 上传上限、Base64 严格解码、图片扩展名白名单、OCR 放入线程池执行、异常不再回显内部错误。
- **目的**：防止大文件打满内存，防止 CPU 密集 OCR 阻塞事件循环。
- **影响范围**：`/api/v1/ocr/recognize` 与 `/recognize/base64`；合法图片行为不变。

## 11. 前端 API 地址改为同源（含重新构建）
- **改动**：从 GitHub 仓库补齐 `frontend/` Vue 3 源码；`src/utils/auth.js` 的 `API_BASE` 由硬编码 `localhost:8000` / 旧 Render 域名改为 `window.location.origin + /api/v1`，支持 `VITE_API_BASE` 构建时覆盖；重新执行 `npm install && npm run build`，把产物同步到 `web/`。
- **目的**：离线版通过局域网 IP 或公网地址访问时，旧版仍会把 API 请求发到 localhost 或已失效的 Render 域名，导致页面全部报错。
- **影响范围**：所有前端页面的 API 请求地址；开发模式仍由 Vite 代理 `/api` 到本地后端。
- **后续注意**：前后端分离部署时，构建前设置 `VITE_API_BASE=https://你的域名/api/v1`。

## 12. 其他正确性/可维护性修复
- 优化算法：修复“最优解”选取目标索引错误与单条措施时 `randint(1,0)` 崩溃；路由改为线程池执行。
- `wizard.py`：`regex=` 改为 Pydantic v2 的 `pattern=`。
- `schemas.py`：补齐 `region`/`notes` 与 `ConfigDict`；移除未使用导入。
- `auth.py`：令牌 `sub` 解析异常不再 500；注册不回显用户名是否存在；统一用户对象构造；改密后旧令牌失效。
- 删除未注册且与 carbon 模块重复的 `api/company.py`。
- 76 个无 `await` 的 async 路由改为同步函数，由 FastAPI 自动放入线程池，减少事件循环阻塞。
- 新增 `tests/test_regressions.py` 覆盖关键修复点。

## 仍保留的已知限制
- 3D/可视化、碳资产行情等模块的部分接口仍返回模拟数据（原项目设计如此），未接入真实数据源。
- 尚未实现用户与企业的一对一数据隔离；需要多租户生产部署时，应补充 `users.company_id` 并在所有查询中过滤。
- 两个 ZIP 中只有前端构建产物，本版从 GitHub 仓库补齐了 `frontend/` Vue 源码并重新构建；其余前端交互逻辑保持原样。
