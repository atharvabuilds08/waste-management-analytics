"""End-to-end 6-step core journey smoke test against a live HTTP server."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8019"


def main() -> None:
    import os

    env = os.environ.copy()
    env["PORT"] = "8019"
    env["HOST"] = "127.0.0.1"
    env["APP_MODE"] = "local"
    env["SQLITE_PATH"] = str(ROOT / "data" / "smoke_verify.db")
    env["BACKUP_DIR"] = str(ROOT / "data" / "smoke_backups")
    smoke_db = Path(env["SQLITE_PATH"])
    if smoke_db.exists():
        smoke_db.unlink()

    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "start.py")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        # Wait for server health
        ready = False
        for _ in range(30):
            try:
                r = httpx.get(f"{BASE}/api/health", timeout=2.0)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                time.sleep(0.3)
        if not ready:
            raise RuntimeError("Server did not start in time.")

        # Confirm built React SPA serves cleanly
        html = httpx.get(BASE, timeout=5.0)
        assert html.status_code == 200 and "Waste Management Analytics" in html.text
        print("[OK] Live SPA served at /")

        with httpx.Client(base_url=BASE, timeout=10.0) as client:
            # Demo sandbox check (isolated synthetic data)
            demo_ov = client.get("/api/analytics/overview?demo=true&date_range=30d")
            assert demo_ov.status_code == 200 and demo_ov.json()["is_demo"] is True
            print(f"[OK] Demo Overview KPIs: total_kg={demo_ov.json()['kpis']['total_kg']}, seg={demo_ov.json()['kpis']['segregation_rate_pct']}%")

            # Step 1: Sign up
            reg = client.post(
                "/api/auth/register",
                json={
                    "name": "Journey Tester",
                    "email": "journey@example.com",
                    "password": "Password123",
                    "workspace_name": "Campus Pilot",
                },
            )
            assert reg.status_code == 200, reg.text
            print("[OK] Step 1: Created account & session cookie")

            # Step 2: Workspace setup
            ws = reg.json()["workspace"]
            upd = client.put(
                "/api/workspace",
                json={"name": "Campus Pilot", "setup_completed": True, "settings": ws["settings"]},
            )
            assert upd.status_code == 200 and upd.json()["workspace"]["setup_completed"] is True
            print("[OK] Step 2: Confirmed workspace definitions")

            # Step 3: Upload sample CSV with deliberate issues (preview + commit)
            sample_csv = (ROOT / "sample_data" / "issues_sample_synthetic.csv").read_bytes()
            prev = client.post(
                "/api/records/upload-preview",
                files={"file": ("issues_sample_synthetic.csv", sample_csv, "text/csv")},
            )
            assert prev.status_code == 200, prev.text
            p_json = prev.json()
            commit = client.post(
                "/api/records/import-commit",
                json={
                    "filename": p_json["filename"],
                    "mode": "append",
                    "mapping": p_json["mapping"],
                    "rows": p_json["rows"],
                },
            )
            assert commit.status_code == 200, commit.text
            print(f"[OK] Step 3: Previewed & imported {commit.json()['inserted']} rows ({commit.json()['invalid_rows']} invalid flagged)")

            # Step 4: Review all analysis views
            for endpoint in [
                "/api/analytics/overview?date_range=all",
                "/api/analytics/compare?date_range=all",
                "/api/analytics/data-quality?date_range=all",
                "/api/analytics/segregation?date_range=all",
                "/api/analytics/collection-planning?date_range=all",
                "/api/analytics/forecast?date_range=all",
                "/api/analytics/recommendations?date_range=all",
                "/api/analytics/methodology",
            ]:
                resp = client.get(endpoint)
                assert resp.status_code == 200, f"{endpoint} failed: {resp.text}"
            print("[OK] Step 4: All 8 analytics API views responded 200")

            # Step 5: Ask assistant
            ask = client.post(
                "/api/assistant/ask",
                json={"question": "Show me records with unknown units or missing segregation status.", "date_range": "all"},
            )
            assert ask.status_code == 200
            assert "Scope:" in ask.json()["scope_line"]
            print("[OK] Step 5: Grounded assistant answered with scope line")

            # Step 6: Save & export (CSV, XLSX, full JSON bundle) + clean account deletion
            csv_exp = client.get("/api/records/export?fmt=csv&date_range=all")
            xlsx_exp = client.get("/api/records/export?fmt=xlsx&date_range=all")
            json_exp = client.get("/api/account/export")
            assert csv_exp.status_code == 200 and len(csv_exp.content) > 50
            assert xlsx_exp.status_code == 200 and len(xlsx_exp.content) > 500
            assert json_exp.status_code == 200 and len(json_exp.json()["chat_history"]) == 2
            del_acc = client.delete("/api/account")
            assert del_acc.status_code == 200
            print("[OK] Step 6: Exported CSV/XLSX/JSON bundle and deleted test account cleanly")

        print("\nALL 6 CORE JOURNEY STEPS PASSED LIVE!")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if smoke_db.exists():
            smoke_db.unlink()


if __name__ == "__main__":
    main()
