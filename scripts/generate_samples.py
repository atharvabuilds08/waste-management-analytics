"""Generate representative CSV and XLSX sample files (blank, clean, and deliberate issues)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analytics.demo_data import generate_demo_records
from backend.analytics.io_utils import TEMPLATE_COLUMNS, rows_to_csv_bytes, rows_to_xlsx_bytes
from backend.config import SAMPLE_DATA_DIR


def generate_all_samples(output_dir: Path | None = None) -> list[Path]:
    out = output_dir or SAMPLE_DATA_DIR
    out.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    datasets = [
        (
            "blank_template",
            [],
            "Dataset: Blank import template\nColumns: record_date, location_type, location_name, category, quantity, unit, segregation_status, collected, collection_time, notes",
        ),
        (
            "clean_sample_synthetic",
            generate_demo_records(days=30, include_flaws=False),
            "Dataset: Clean synthetic sample (30 days)\nSynthetic: Yes — demonstration only",
        ),
        (
            "issues_sample_synthetic",
            generate_demo_records(days=14, include_flaws=True),
            "Dataset: Synthetic sample with deliberate validation flaws\nSynthetic: Yes — demonstration only",
        ),
    ]

    for stem, rows, meta in datasets:
        csv_path = out / f"{stem}.csv"
        xlsx_path = out / f"{stem}.xlsx"
        csv_path.write_bytes(rows_to_csv_bytes(rows, columns=TEMPLATE_COLUMNS))
        xlsx_path.write_bytes(rows_to_xlsx_bytes(rows, columns=TEMPLATE_COLUMNS, metadata_note=meta))
        created.extend([csv_path, xlsx_path])
    return created


if __name__ == "__main__":
    files = generate_all_samples()
    for f in files:
        print(f"Generated: {f}")
