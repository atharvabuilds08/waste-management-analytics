"""One-command launcher for Waste Management Analytics.

Initializes database migrations, generates sample CSV/XLSX files if absent,
and starts FastAPI (serving both /api/* and the built React frontend).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn

from backend.config import SAMPLE_DATA_DIR, load_settings
from backend.database import Database
from scripts.generate_samples import generate_all_samples


def main() -> None:
    cfg = load_settings()
    db = Database(cfg)
    applied = db.run_migrations()
    if applied:
        print(f"[DB] Applied migrations: {applied}")
    if not SAMPLE_DATA_DIR.exists() or not any(SAMPLE_DATA_DIR.iterdir()):
        generate_all_samples(SAMPLE_DATA_DIR)
        print(f"[Samples] Generated CSV/XLSX samples in {SAMPLE_DATA_DIR}")

    print("=" * 64)
    print(f"  {cfg.app_name}")
    print(f"  Active mode: {cfg.mode_summary['label']}")
    print(f"  Storage:     {cfg.mode_summary['storage']}")
    print(f"  AI layer:    {cfg.mode_summary['ai_layer']}")
    print(f"  URL:         http://{cfg.host}:{cfg.port}")
    print("=" * 64)
    uvicorn.run("backend.main:app", host=cfg.host, port=cfg.port, reload=False)


if __name__ == "__main__":
    main()
