from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import load_settings
from backend.main import create_app


def test_chatbot_parity_with_dashboard(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("APP_MODE", "local")
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "chat.db"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("SECRET_KEY", "test-secret-chat")
    client = TestClient(create_app(load_settings()))

    # 1. Total kg parity on demo Campus last month
    ov = client.get("/api/analytics/overview?demo=true&date_range=last_month&location_type=Campus").json()
    chat_total = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "How many kilograms were recorded at the campus locations last month?", "date_range": "30d"},
    ).json()
    assert chat_total["metrics_snapshot"]["total_kg"] == ov["kpis"]["total_kg"]
    assert "synthetic demo data" in chat_total["answer"].lower()
    assert "Synthetic demo data" in chat_total["scope_line"]

    # 2. Highest average daily waste location parity
    cmp_res = client.get("/api/analytics/compare?demo=true&date_range=30d").json()
    chat_top = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "Which location had the highest average daily waste?", "date_range": "30d"},
    ).json()
    assert chat_top["metrics_snapshot"]["top_location_name"] == cmp_res["by_site"][0]["location_name"]
    assert chat_top["metrics_snapshot"]["top_avg_daily_kg"] == cmp_res["by_site"][0]["avg_daily_kg"]

    # 3. Segregation rate definition + value parity
    ov_all = client.get("/api/analytics/overview?demo=true&date_range=30d").json()
    chat_seg = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "What does the segregation rate include?", "date_range": "30d"},
    ).json()
    assert chat_seg["metrics_snapshot"]["segregation_rate_pct"] == ov_all["kpis"]["segregation_rate_pct"]

    # 4. Forecast unavailability parity
    fc_short = client.get("/api/analytics/forecast?demo=true&date_range=7d").json()
    chat_fc = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "Why is the forecast unavailable for this selection?", "date_range": "7d"},
    ).json()
    assert fc_short["available"] is False
    assert chat_fc["metrics_snapshot"]["forecast_available"] is False

    # 5. Flagged records parity
    dq = client.get("/api/analytics/data-quality?demo=true&date_range=all").json()
    chat_dq = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "Show me records with unknown units or missing segregation status.", "date_range": "all"},
    ).json()
    assert chat_dq["metrics_snapshot"]["invalid_rows"] == dq["summary"]["invalid"]

    # 6. Upload FAQ guidance
    chat_faq = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "How do I upload records from a spreadsheet?", "date_range": "30d"},
    ).json()
    assert any(a["view"] == "data-hub" for a in chat_faq["actions"])

    # 7. Refuses silent mutations
    chat_mut = client.post(
        "/api/assistant/ask?demo=true",
        json={"question": "Please delete my invalid records and change my settings.", "date_range": "30d"},
    ).json()
    assert chat_mut["intent"] == "unsupported_or_safety"
