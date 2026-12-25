from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analytics.defaults import default_workspace_settings
from backend.analytics.demo_data import generate_demo_records
from backend.analytics.forecasting import compute_forecast
from backend.analytics.validation import validate_batch


def test_forecast_gating_and_holdout():
    settings = default_workspace_settings()
    short_rows = generate_demo_records(days=10, include_flaws=False)
    short_recs = validate_batch(short_rows, settings)["records"]
    fc_short = compute_forecast(short_recs, settings, {"date_range": "all"})
    assert fc_short["available"] is False
    assert fc_short["experimental"] is True
    assert "at least 28" in fc_short["reason"]

    long_rows = generate_demo_records(days=60, include_flaws=False)
    long_recs = validate_batch(long_rows, settings)["records"]
    fc_long = compute_forecast(long_recs, settings, {"date_range": "all"})
    assert fc_long["available"] is True
    assert fc_long["experimental"] is True
    assert fc_long["metrics"]["model_mae_kg"] >= 0
    assert fc_long["metrics"]["baseline_mae_kg"] >= 0
    assert any(pt["kind"] == "holdout" for pt in fc_long["series"])
    assert any(pt["kind"] == "forecast" for pt in fc_long["series"])
