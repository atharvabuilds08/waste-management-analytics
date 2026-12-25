"""CSV and XLSX import/export helpers."""

from __future__ import annotations

import csv
import io
from typing import Any

import openpyxl
import pandas as pd

TEMPLATE_COLUMNS = [
    "record_date",
    "location_type",
    "location_name",
    "category",
    "quantity",
    "unit",
    "segregation_status",
    "collected",
    "collection_time",
    "notes",
]


def read_tabular_upload(filename: str, content: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    """Read CSV or XLSX bytes into (columns, list_of_row_dicts) preserving raw strings."""
    lower = (filename or "").lower()
    if lower.endswith(".xlsx") or lower.endswith(".xls"):
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not all_rows:
            return [], []
        headers = [str(h).strip() if h is not None else f"column_{i+1}" for i, h in enumerate(all_rows[0])]
        rows: list[dict[str, Any]] = []
        for raw_row in all_rows[1:]:
            if all(v is None or str(v).strip() == "" for v in raw_row):
                continue
            row_dict = {}
            for i, col in enumerate(headers):
                val = raw_row[i] if i < len(raw_row) else None
                if val is None:
                    row_dict[col] = ""
                elif hasattr(val, "isoformat"):
                    row_dict[col] = val.isoformat()[:10]
                else:
                    row_dict[col] = str(val).strip()
            rows.append(row_dict)
        return headers, rows

    # Default: CSV (try utf-8-sig then latin-1)
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip() for h in (reader.fieldnames or []) if h is not None]
    rows = []
    for raw in reader:
        cleaned = {
            (k.strip() if k is not None else ""): ("" if v is None else str(v).strip())
            for k, v in raw.items()
        }
        if all(v == "" for v in cleaned.values()):
            continue
        rows.append(cleaned)
    return headers, rows


def rows_to_csv_bytes(rows: list[dict[str, Any]], columns: list[str] | None = None) -> bytes:
    """Serialize list of dicts to UTF-8 CSV bytes."""
    buf = io.StringIO()
    if columns is None:
        if rows:
            columns = list(rows[0].keys())
        else:
            columns = list(TEMPLATE_COLUMNS)
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: ("" if row.get(col) is None else row.get(col)) for col in columns})
    return buf.getvalue().encode("utf-8")


def rows_to_xlsx_bytes(
    rows: list[dict[str, Any]],
    columns: list[str] | None = None,
    sheet_name: str = "Waste Records",
    metadata_note: str | None = None,
) -> bytes:
    """Serialize list of dicts to XLSX bytes with optional Metadata sheet."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]
    if columns is None:
        columns = list(rows[0].keys()) if rows else list(TEMPLATE_COLUMNS)
    ws.append(columns)
    for row in rows:
        ws.append([row.get(col, "") for col in columns])

    # Auto-fit approximate column widths
    for idx, col in enumerate(columns, start=1):
        letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[letter].width = max(14, min(36, len(str(col)) + 6))

    if metadata_note:
        meta_ws = wb.create_sheet("Metadata")
        meta_ws.append(["Field", "Value"])
        for line in metadata_note.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta_ws.append([k.strip(), v.strip()])
            else:
                meta_ws.append(["Note", line.strip()])

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")
