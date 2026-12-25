from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import load_settings
from backend.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("APP_MODE", "local")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-pytest-only")
    monkeypatch.setenv("MAX_LOGIN_ATTEMPTS", "3")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    cfg = load_settings()
    app = create_app(cfg)
    return TestClient(app)


def test_cross_account_isolation(tmp_path: Path, monkeypatch):
    client_a = _make_client(tmp_path, monkeypatch)
    # Register Account A
    r_a = client_a.post(
        "/api/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "Password1", "workspace_name": "Alice Ops"},
    )
    assert r_a.status_code == 200
    # Add private record for Alice
    add_r = client_a.post(
        "/api/records",
        json={
            "record_date": "2026-10-10",
            "location_type": "Campus",
            "location_name": "Alice Secret Lab",
            "category": "Dry",
            "quantity": 123,
            "unit": "kg",
            "segregation_status": "Segregated",
            "collected": "Yes",
        },
    )
    assert add_r.status_code == 200
    alice_recs = client_a.get("/api/records?date_range=all").json()["records"]
    assert len(alice_recs) == 1
    alice_rec_id = alice_recs[0]["id"]

    # Register Account B in a separate cookie jar
    client_b = TestClient(client_a.app)
    r_b = client_b.post(
        "/api/auth/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "Password2", "workspace_name": "Bob Ops"},
    )
    assert r_b.status_code == 200
    bob_recs = client_b.get("/api/records?date_range=all").json()["records"]
    assert bob_recs == []

    # Bob cannot delete Alice's record
    del_attempt = client_b.delete(f"/api/records/{alice_rec_id}")
    assert del_attempt.status_code == 404

    # Bob's assistant cannot read Alice's totals
    bob_chat = client_b.post("/api/assistant/ask", json={"question": "How many kg were recorded?", "date_range": "all"}).json()
    assert "0.00 kg" in bob_chat["answer"]

    # Alice still owns her record
    assert len(client_a.get("/api/records?date_range=all").json()["records"]) == 1


def test_login_throttling_and_generic_errors(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    client.post(
        "/api/auth/register",
        json={"name": "Sam", "email": "sam@example.com", "password": "Password1", "workspace_name": "Sam WS"},
    )
    client.post("/api/auth/logout")

    # Wrong password for existing account & nonexistent email return identical generic error
    r1 = client.post("/api/auth/login", json={"email": "sam@example.com", "password": "WrongPassword1"})
    r2 = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r1.json()["detail"] == r2.json()["detail"]

    # Third failed attempt hits throttle limit
    client.post("/api/auth/login", json={"email": "sam@example.com", "password": "WrongPassword1"})
    r_throttled = client.post("/api/auth/login", json={"email": "sam@example.com", "password": "Password1"})
    assert r_throttled.status_code == 429


def test_password_reset_flow(tmp_path: Path, monkeypatch, capsys):
    client = _make_client(tmp_path, monkeypatch)
    client.post(
        "/api/auth/register",
        json={"name": "Dana", "email": "dana@example.com", "password": "Password1", "workspace_name": "Dana WS"},
    )
    # Forgot password response must be identical for real and missing emails
    f_real = client.post("/api/auth/forgot-password", json={"email": "dana@example.com"})
    captured = capsys.readouterr().out
    f_fake = client.post("/api/auth/forgot-password", json={"email": "fake@example.com"})
    assert f_real.status_code == 200 and f_fake.status_code == 200
    assert f_real.json()["message"] == f_fake.json()["message"]
    assert "reset_token=" in captured
    token = captured.split("reset_token=")[1].splitlines()[0].strip()

    r_reset = client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassword9"})
    assert r_reset.status_code == 200
    r_login = client.post("/api/auth/login", json={"email": "dana@example.com", "password": "NewPassword9"})
    assert r_login.status_code == 200


def test_export_and_account_deletion(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    client.post(
        "/api/auth/register",
        json={"name": "Lee", "email": "lee@example.com", "password": "Password1", "workspace_name": "Lee WS"},
    )
    # Commit import
    client.post(
        "/api/records/import-commit",
        json={
            "filename": "batch.csv",
            "mode": "append",
            "mapping": {
                "record_date": "record_date",
                "location_type": "location_type",
                "location_name": "location_name",
                "category": "category",
                "quantity": "quantity",
                "unit": "unit",
                "segregation_status": "segregation_status",
                "collected": "collected",
                "collection_time": "collection_time",
                "notes": "notes",
            },
            "rows": [
                {"record_date": "2026-10-05", "location_type": "Park", "location_name": "East", "category": "Wet", "quantity": "20", "unit": "kg", "segregation_status": "Segregated", "collected": "Yes", "collection_time": "09:00", "notes": ""},
            ],
        },
    )
    # Ask assistant to save chat history
    client.post("/api/assistant/ask", json={"question": "How many kilograms were recorded?", "date_range": "all"})

    # Check account export includes records, import logs, and chat history
    exp = client.get("/api/account/export")
    assert exp.status_code == 200
    bundle = exp.json()
    assert len(bundle["records"]) == 1
    assert len(bundle["import_logs"]) == 1
    assert len(bundle["chat_history"]) == 2

    # Permanent delete purges account & data
    del_res = client.delete("/api/account")
    assert del_res.status_code == 200
    me_res = client.get("/api/auth/me").json()
    assert me_res["authenticated"] is False


def test_legacy_sqlite_migration(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "local")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "new.db"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("SECRET_KEY", "test-secret")

    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.execute(
        "CREATE TABLE waste_records (date TEXT, site_type TEXT, site_name TEXT, category TEXT, amount REAL, unit TEXT, segregated TEXT, collected TEXT)"
    )
    conn.execute(
        "INSERT INTO waste_records VALUES ('2026-09-01', 'Campus', 'Hall A', 'Dry', 45.0, 'kg', 'Segregated', 'Yes')"
    )
    conn.commit()
    conn.close()

    from scripts.migrate_legacy_sqlite import migrate_legacy_db

    dry = migrate_legacy_db(legacy_db, "migrated@example.com", "Migrated WS", dry_run=True)
    assert dry["rows_found"] == 1

    res = migrate_legacy_db(legacy_db, "migrated@example.com", "Migrated WS", dry_run=False)
    assert res["inserted"] == 1
    assert res["valid_rows"] == 1
