from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analytics.defaults import default_workspace_settings
from backend.analytics.metrics import apply_filters, compute_core_kpis, compute_overview
from backend.analytics.recommendations import compute_recommendations
from backend.analytics.validation import validate_batch


def _make_sample():
    settings = default_workspace_settings()
    raw = [
        {"record_date": "2026-10-01", "location_type": "Campus", "location_name": "Quad", "category": "Dry", "quantity": 60, "unit": "kg", "segregation_status": "Segregated", "collected": "Yes"},
        {"record_date": "2026-10-01", "location_type": "Campus", "location_name": "Quad", "category": "Recyclable", "quantity": 40, "unit": "kg", "segregation_status": "Segregated", "collected": "Yes"},
        {"record_date": "2026-10-02", "location_type": "Campus", "location_name": "Quad", "category": "Wet", "quantity": 100, "unit": "kg", "segregation_status": "Not Segregated", "collected": "No"},
        {"record_date": "2026-10-02", "location_type": "Campus", "location_name": "Quad", "category": "Wet", "quantity": 50, "unit": "bucket", "segregation_status": "", "collected": "Yes"},
    ]
    return settings, validate_batch(raw, settings)["records"]


def test_core_kpis_and_avg_daily():
    settings, records = _make_sample()
    df, _ = apply_filters(records, date_range="all")
    kpis = compute_core_kpis(df, settings)
    assert kpis["total_kg"] == 200.0
    assert kpis["unique_days"] == 2
    assert kpis["avg_daily_kg"] == 100.0
    assert kpis["segregation_rate_pct"] == 50.0  # 100 / (100 + 100)


def test_recyclable_within_dry_no_double_counting():
    settings, records = _make_sample()
    settings["recyclable_within_dry"] = True
    ov_on = compute_overview(records, settings, {"date_range": "all"})
    streams_on = {s["stream"]: s["kg"] for s in ov_on["comparable_mix"]}
    assert streams_on == {"Dry": 100.0, "Wet": 100.0}
    assert sum(streams_on.values()) == ov_on["kpis"]["total_kg"]

    settings["recyclable_within_dry"] = False
    ov_off = compute_overview(records, settings, {"date_range": "all"})
    streams_off = {s["stream"]: s["kg"] for s in ov_off["comparable_mix"]}
    assert streams_off == {"Dry": 60.0, "Recyclable": 40.0, "Wet": 100.0}
    assert sum(streams_off.values()) == ov_off["kpis"]["total_kg"]


def test_completeness_and_collection_rate():
    settings, records = _make_sample()
    df, _ = apply_filters(records, date_range="all")
    kpis = compute_core_kpis(df, settings)
    assert kpis["completeness_pct"] == 75.0  # 3 complete valid rows out of 4 total
    assert kpis["collected_rate_pct"] == 66.7  # 2 Yes / 3 valid known collected


def test_delta_favorability_semantics():
    settings = default_workspace_settings()
    raw = [
        {"record_date": "2026-10-01", "location_type": "Market", "category": "Wet", "quantity": 100, "unit": "kg", "segregation_status": "Not Segregated", "collected": "Yes"},
        {"record_date": "2026-10-02", "location_type": "Market", "category": "Wet", "quantity": 150, "unit": "kg", "segregation_status": "Segregated", "collected": "Yes"},
    ]
    recs = validate_batch(raw, settings)["records"]
    ov = compute_overview(recs, settings, {"date_range": "custom", "start_date": "2026-10-02", "end_date": "2026-10-02"})
    # Rising total waste -> up & NOT favorable (orange)
    assert ov["kpis"]["deltas"]["total_kg"]["direction"] == "up"
    assert ov["kpis"]["deltas"]["total_kg"]["favorable"] is False
    # Rising segregation rate -> up & favorable (lime)
    assert ov["kpis"]["deltas"]["segregation_rate_pct"]["direction"] == "up"
    assert ov["kpis"]["deltas"]["segregation_rate_pct"]["favorable"] is True


def test_recommendations_include_evidence():
    settings, records = _make_sample()
    recs = compute_recommendations(records, settings, {"date_range": "all"})
    assert len(recs["items"]) >= 2
    for item in recs["items"]:
        assert item["evidence"]
        assert item["threshold"]
        assert item["caveat"]
        assert item["target_view"]
