"""测试环境隔离：在任何 app 模块导入前，把数据库指向临时目录。"""
import os
import tempfile

import pytest

_TEST_ROOT = tempfile.mkdtemp(prefix="ai-carbon-tests-")
os.environ.setdefault("DATABASE_PATH", os.path.join(_TEST_ROOT, "carbon.db"))
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-not-for-production-1234567890")
os.environ.setdefault("REQUIRE_AUTH", "false")
os.environ.setdefault("SERVE_FRONTEND", "false")


@pytest.fixture(scope="session", autouse=True)
def init_test_database():
    """全部测试共用一个临时库，避免污染真实数据。"""
    from app.database import init_db

    init_db()
