"""
AI碳枢算 - 本地离线版启动入口

所有中间件、路由与静态托管都定义在 app.main 中，这里只负责：
1. 保证从 backend/ 目录启动时能 import app 包；
2. 打印友好的访问地址；
3. 用 PORT 环境变量选择端口。

去掉了旧版与主入口重复的 100 多行路由/CORS 注册代码。
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import uvicorn

from app.main import app  # noqa: E402  统一应用定义


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print("=" * 60)
    print("  AI碳枢算 · 本地离线版")
    print(f"  访问地址: http://localhost:{port}/")
    print("  接口文档: http://localhost:{port}/docs".format(port=port))
    print("  按 Ctrl+C 停止服务")
    print("=" * 60)
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)
