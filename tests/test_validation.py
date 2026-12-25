from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analytics.defaults import default_workspace_settings
from backend.analytics.io_utils import TEMPLATE_COLUMNS, read_tabular_upload, rows_to_csv_bytes, rows_to_xlsx_bytes
from backend.analytics.validation import auto_map_columns, validate_and_normalize_row, validate_batch


def test_preserves_raw_and_normalizes_units():
    settings = default_workspace_settings()
    row_g = validate_and_normalize_row(
        {
            "record_date": "2026-10-01",
            "location_type": "Campus",
            "location_name": "Main Library",
            "category": "Recyclable",
            "quantity": "2500",
            "unit": "g",
            "segregation_status": "Segregated",
            "collected": "Yes",
            "collection_time": "08:30",
        },
        settings,
    )
    assert row_g["is_valid"] == 1
    assert row_g["quantity_raw"] == "2500"
    assert row_g["unit_raw"] == "g"
    assert row_g["normalized_kg"] == 2.5

    row_tonne = validate_and_normalize_row(
        {
            "record_date": "2026-10-01",
            "location_type": "Market",
            "category": "Wet",
            "quantity": "0.5",
            "unit": "tonne",
            "segregation_status": "Not Segregated",
            "collected": "Yes",
        },
        settings,
    )
    assert row_tonne["is_valid"] == 1
    assert row_tonne["normalized_kg"] == 500.0

    row_lb = validate_and_normalize_row(
        {
            "record_date": "2026-10-01",
            "location_type": "Park",
            "category": "Dry",
            "quantity": "10",
            "unit": "lb",
            "segregation_status": "Segregated",
            "collected": "No",
        },
        settings,
    )
    assert row_lb["is_valid"] == 1
    assert abs(row_lb["normalized_kg"] - 4.5359) < 0.001


def test_unknown_unit_not_converted():
    settings = default_workspace_settings()
    row = validate_and_normalize_row(
        {
            "record_date": "2026-10-02",
            "location_type": "Market",
            "category": "Wet",
            "quantity": "15",
            "unit": "bucket",
            "segregation_status": "Not Segregated",
            "collected": "Yes",
        },
        settings,
    )
    assert row["is_valid"] == 0
    assert row["normalized_kg"] is None
    assert row["unit_raw"] == "bucket"
    assert any(i["code"] == "unknown_unit" for i in row["validation_issues"])


def test_flawed_rows_flagged():
    settings = default_workspace_settings()
    flawed_rows = [
        {"record_date": "bad-date", "location_type": "Park", "category": "Wet", "quantity": "10", "unit": "kg", "segregation_status": "Segregated", "collected": "Yes"},
        {"record_date": "2026-10-03", "location_type": "Campus", "category": "Dry", "quantity": "-5", "unit": "kg", "segregation_status": "Segregated", "collected": "Yes"},
        {"record_date": "2026-10-03", "location_type": "Campus", "category": "", "quantity": "12", "unit": "kg", "segregation_status": "", "collected": "Yes"},
    ]
    batch = validate_batch(flawed_rows, settings)
    assert batch["invalid_rows"] == 3
    codes = {i["code"] for i in batch["issues"]}
    assert {"unparseable_date", "negative_quantity", "missing_category", "missing_segregation"}.issubset(codes)


def test_xlsx_and_csv_roundtrip():
    sample = [
        {
            "record_date": "2026-11-01",
            "location_type": "Residential",
            "location_name": "Oak Block",
            "category": "Wet",
            "quantity": 33.5,
            "unit": "kg",
            "segregation_status": "Segregated",
            "collected": "Yes",
            "collection_time": "07:15",
            "notes": "Clean entry",
        }
    ]
    csv_bytes = rows_to_csv_bytes(sample, columns=TEMPLATE_COLUMNS)
    headers_c, rows_c = read_tabular_upload("test.csv", csv_bytes)
    assert headers_c == TEMPLATE_COLUMNS
    assert len(rows_c) == 1
    assert rows_c[0]["location_name"] == "Oak Block"

    xlsx_bytes = rows_to_xlsx_bytes(sample, columns=TEMPLATE_COLUMNS, metadata_note="Synthetic: Yes")
    headers_x, rows_x = read_tabular_upload("test.xlsx", xlsx_bytes)
    assert headers_x == TEMPLATE_COLUMNS
    assert len(rows_x) == 1
    assert rows_x[0]["category"] == "Wet"

    mapped = auto_map_columns(["Date", "Site Type", "Site Name", "Waste Category", "Amount", "UOM"])
    assert mapped["record_date"] == "Date"
    assert mapped["location_type"] == "Site Type"
    assert mapped["quantity"] == "Amount"
    assert mapped["unit"] == "UOM"
