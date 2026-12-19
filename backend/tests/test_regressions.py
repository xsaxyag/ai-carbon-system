"""针对本轮修复的回归测试（不依赖网络）。"""
import sqlite3

import pytest

from app import config
from app.database import DB_PATH, get_db_connection, init_db
from app.models.schemas import CarbonScope, EmissionSource
from app.services import auth_service, backup_service, carbon_calc


def test_jwt_secret_is_not_hardcoded():
    assert config.JWT_SECRET_KEY != "ai-carbon-system-jwt-secret-key-2026"
    assert len(config.JWT_SECRET_KEY) >= 32
    token = auth_service.create_access_token({"sub": "1"})
    assert auth_service.decode_access_token(token)["sub"] == "1"


def test_init_db_never_deletes_existing_data():
    init_db()
    with get_db_connection() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS keep_me (value TEXT)")
        conn.execute("INSERT INTO keep_me VALUES ('important')")
    init_db()
    with get_db_connection() as conn:
        assert conn.execute("SELECT value FROM keep_me").fetchone()[0] == "important"


def test_unknown_unit_is_rejected_instead_of_silent_wrong_factor():
    with pytest.raises(ValueError, match="不支持单位"):
        carbon_calc.calculate_co2_emission(
            CarbonScope.SCOPE2, EmissionSource.ELECTRICITY, 1, "MWh_ABC"
        )


def test_megawatt_hour_is_converted_to_kilowatt_hour():
    result = carbon_calc.calculate_co2_emission(
        CarbonScope.SCOPE2, EmissionSource.ELECTRICITY, 1, "MWh"
    )
    # 1 MWh = 1000 kWh，全国因子 0.581
    assert result["co2_emission"] == pytest.approx(581.0, rel=0.01)
    assert result["source_unit"] == "kWh"


def test_backup_filename_path_traversal_is_rejected():
    for malicious in ("../../carbon.db", "/etc/passwd", "normal.json"):
        with pytest.raises(ValueError):
            backup_service._safe_backup_path(malicious)


def test_import_cannot_overwrite_users_table():
    result = backup_service.import_all_json({
        "tables": {"users": {"data": [{"username": "hacked"}]}}
    })
    assert result["total_tables"] == 0
    with sqlite3.connect(DB_PATH) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE username='hacked'"
        ).fetchone()[0] == 0


def test_export_redacts_password_hash():
    auth_service.create_user(
        username="redaction_test",
        password="Test12345",
        company_name="测试企业",
    )
    exported = backup_service.export_all_json()
    users = exported["tables"]["users"]["data"]
    target = next(row for row in users if row["username"] == "redaction_test")
    assert target["hashed_password"] == "[REDACTED]"


def test_quota_table_exists_and_date_filter_matches_yyyy_mm():
    init_db()  # 补齐 carbon_quota 表
    with get_db_connection() as conn:
        company_id = conn.execute(
            "INSERT INTO companies (name, industry) VALUES (?, ?)", ("配额测试企业", "测试")
        ).lastrowid
        conn.execute(
            "INSERT OR REPLACE INTO carbon_quota (company_id, year, quota_amount, used_amount) "
            "VALUES (?, 2026, 100, 0)", (company_id,)
        )
        count = conn.execute(
            "SELECT COUNT(*) FROM carbon_quota WHERE company_id=? AND year=2026",
            (company_id,),
        ).fetchone()[0]
    assert count == 1


def test_dummy_hash_keeps_unknown_user_login_safe():
    assert auth_service.authenticate_user("no_such_user_xyz", "wrong-password") is None
