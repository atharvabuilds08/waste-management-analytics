"""Row-level validation, column auto-mapping, and unit normalization."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from backend.analytics.defaults import UNIT_ALIASES

CANONICAL_FIELDS = [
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

REQUIRED_FIELDS = ["record_date", "location_type", "category", "quantity", "unit"]

COLUMN_SYNONYMS: dict[str, list[str]] = {
    "record_date": ["record_date", "date", "timestamp", "datetime", "day", "log_date", "measurement_date"],
    "location_type": ["location_type", "site_type", "group", "location_group", "area_type", "zone_type"],
    "location_name": ["location_name", "location", "site", "site_name", "place", "zone", "station"],
    "category": ["category", "waste_category", "stream", "waste_type", "type"],
    "quantity": ["quantity", "amount", "weight", "value", "mass", "qty"],
    "unit": ["unit", "units", "uom", "measure"],
    "segregation_status": ["segregation_status", "segregation", "segregated", "sorting_status", "sorted"],
    "collected": ["collected", "was_collected", "pickup_status", "is_collected", "picked_up"],
    "collection_time": ["collection_time", "pickup_time", "time", "collected_at"],
    "notes": ["notes", "note", "comment", "comments", "remarks"],
}


def auto_map_columns(headers: list[str]) -> dict[str, str]:
    """Return mapping of canonical_field -> uploaded_header (or '' if unmapped)."""
    normalized = {h: re.sub(r"[^a-z0-9]+", "_", h.strip().lower()).strip("_") for h in headers}
    mapping: dict[str, str] = {}
    used_headers: set[str] = set()

    for canonical in CANONICAL_FIELDS:
        matched = ""
        for syn in COLUMN_SYNONYMS.get(canonical, [canonical]):
            for header, norm in normalized.items():
                if header in used_headers:
                    continue
                if norm == syn:
                    matched = header
                    break
            if matched:
                break
        if not matched:
            for syn in COLUMN_SYNONYMS.get(canonical, [canonical]):
                for header, norm in normalized.items():
                    if header in used_headers:
                        continue
                    if syn in norm and len(syn) >= 4:
                        matched = header
                        break
                if matched:
                    break
        mapping[canonical] = matched
        if matched:
            used_headers.add(matched)
    return mapping


def _parse_date(raw: str) -> str | None:
    text = (raw or "").strip()
    if not text:
        return None
    # Handle ISO datetime strings directly
    candidate = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(candidate).date().isoformat()
    except ValueError:
        pass
    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%d %b %Y",
        "%b %d, %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _parse_time(raw: str) -> tuple[str, bool]:
    text = (raw or "").strip()
    if not text:
        return "", True
    match = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", text)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}", True
    return text, False


def _parse_collected(raw: str) -> tuple[int | None, bool]:
    text = (raw or "").strip().lower()
    if not text:
        return None, True  # optional/missing tracked separately
    if text in {"yes", "y", "true", "1", "collected", "done"}:
        return 1, True
    if text in {"no", "n", "false", "0", "not collected", "pending", "missed"}:
        return 0, True
    return None, False


def _canonical_match(raw: str, allowed: list[str]) -> str | None:
    needle = (raw or "").strip().lower()
    if not needle:
        return None
    for item in allowed:
        if item.strip().lower() == needle:
            return item
    return None


def normalize_unit_key(raw_unit: str, unit_factors: dict[str, float]) -> str | None:
    raw = (raw_unit or "").strip().lower()
    if not raw:
        return None
    # Exact configured key first
    for key in unit_factors:
        if key.strip().lower() == raw:
            return key
    # Alias fallback only if target exists in configured unit_factors
    alias = UNIT_ALIASES.get(raw)
    if alias:
        for key in unit_factors:
            if key.strip().lower() == alias.lower():
                return key
    return None


def validate_and_normalize_row(
    raw_row: dict[str, Any],
    settings: dict[str, Any],
    row_number: int = 1,
    column_mapping: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Validate and normalize a single waste record while keeping all original values."""
    mapping = column_mapping or {k: k for k in CANONICAL_FIELDS}

    def get_raw(field: str) -> str:
        col = mapping.get(field, field)
        if not col:
            return ""
        val = raw_row.get(col, "")
        return "" if val is None else str(val).strip()

    location_types: list[str] = settings.get("location_types", ["Residential", "Market", "Campus", "Park"])
    categories: list[str] = settings.get("categories", ["Dry", "Recyclable", "Wet"])
    unit_factors: dict[str, float] = settings.get("unit_factors", {"kg": 1.0, "g": 0.001, "tonne": 1000.0, "lb": 0.45359237})
    seg_values: list[str] = settings.get("segregation_values", ["Segregated", "Not Segregated"])
    suspect_threshold = float(settings.get("thresholds", {}).get("suspect_daily_location_kg", 1200.0))

    raw_date = get_raw("record_date")
    raw_loc_type = get_raw("location_type")
    raw_loc_name = get_raw("location_name")
    raw_category = get_raw("category")
    raw_qty = get_raw("quantity")
    raw_unit = get_raw("unit")
    raw_seg = get_raw("segregation_status")
    raw_collected = get_raw("collected")
    raw_time = get_raw("collection_time")
    raw_notes = get_raw("notes")

    issues: list[dict[str, Any]] = []

    def add_issue(field: str, severity: str, code: str, message: str) -> None:
        issues.append(
            {
                "row_number": row_number,
                "field": field,
                "severity": severity,  # "error" or "warning"
                "code": code,
                "message": message,
            }
        )

    # 1. Date
    parsed_date = _parse_date(raw_date)
    if not raw_date:
        add_issue("record_date", "error", "missing_date", "Date is missing.")
    elif parsed_date is None:
        add_issue("record_date", "error", "unparseable_date", f"Date '{raw_date}' could not be parsed.")

    # 2. Location type
    norm_loc_type = _canonical_match(raw_loc_type, location_types)
    if not raw_loc_type:
        add_issue("location_type", "error", "missing_location_type", "Location type is missing.")
    elif norm_loc_type is None:
        add_issue(
            "location_type",
            "error",
            "unknown_location_type",
            f"Location type '{raw_loc_type}' is not in configured list ({', '.join(location_types)}).",
        )

    # 3. Location name
    loc_name = raw_loc_name or (norm_loc_type or raw_loc_type or "Unnamed Site")
    if not raw_loc_name:
        add_issue("location_name", "warning", "missing_location_name", "Location name is missing; defaulted to location type.")

    # 4. Category
    norm_category = _canonical_match(raw_category, categories)
    if not raw_category:
        add_issue("category", "error", "missing_category", "Waste category is missing.")
    elif norm_category is None:
        add_issue(
            "category",
            "error",
            "unknown_category",
            f"Category '{raw_category}' is not configured ({', '.join(categories)}).",
        )

    # 5. Quantity
    qty_val: float | None = None
    if not raw_qty:
        add_issue("quantity", "error", "missing_quantity", "Quantity is missing.")
    else:
        try:
            qty_val = float(raw_qty.replace(",", ""))
            if qty_val < 0:
                add_issue("quantity", "error", "negative_quantity", f"Quantity '{raw_qty}' is negative.")
            elif qty_val == 0:
                add_issue("quantity", "warning", "zero_quantity", "Quantity is zero; verify whether a pickup occurred.")
        except ValueError:
            add_issue("quantity", "error", "invalid_quantity", f"Quantity '{raw_qty}' is not a valid number.")

    # 6. Unit normalization (never silently convert unknown units)
    norm_unit = normalize_unit_key(raw_unit, unit_factors)
    normalized_kg: float | None = None
    if not raw_unit:
        add_issue("unit", "error", "missing_unit", "Unit is missing.")
    elif norm_unit is None:
        add_issue(
            "unit",
            "error",
            "unknown_unit",
            f"Unknown unit '{raw_unit}'. Not converted automatically; add a conversion factor in Settings or fix the row.",
        )
    elif qty_val is not None and qty_val >= 0:
        factor = float(unit_factors[norm_unit])
        normalized_kg = round(qty_val * factor, 4)
        if normalized_kg > suspect_threshold:
            add_issue(
                "quantity",
                "warning",
                "suspect_outlier",
                f"Normalized quantity {normalized_kg:.2f} kg exceeds suspect threshold ({suspect_threshold:.0f} kg).",
            )

    # 7. Segregation status
    norm_seg = _canonical_match(raw_seg, seg_values)
    if not raw_seg:
        add_issue(
            "segregation_status",
            "warning",
            "missing_segregation",
            "Segregation status is missing; row excluded from segregation-rate denominator.",
        )
    elif norm_seg is None:
        # Handle common synonyms gently only as validation flag, not silent rewrite
        add_issue(
            "segregation_status",
            "error",
            "invalid_segregation",
            f"Segregation status '{raw_seg}' is not in configured values ({', '.join(seg_values)}).",
        )

    # 8. Collected status
    collected_int, collected_ok = _parse_collected(raw_collected)
    if not raw_collected:
        add_issue("collected", "warning", "missing_collected", "Collected status is missing.")
    elif not collected_ok:
        add_issue(
            "collected",
            "error",
            "invalid_collected",
            f"Collected value '{raw_collected}' is unrecognized (use Yes or No).",
        )

    # 9. Collection time
    parsed_time, time_ok = _parse_time(raw_time)
    if not time_ok:
        add_issue(
            "collection_time",
            "warning",
            "invalid_time",
            f"Collection time '{raw_time}' is not in HH:MM 24-hour format.",
        )

    has_error = any(i["severity"] == "error" for i in issues)

    return {
        "row_number": row_number,
        "record_date": parsed_date,
        "location_type": norm_loc_type or (raw_loc_type or None),
        "location_name": loc_name,
        "category": norm_category or (raw_category or None),
        "quantity_raw": raw_qty,
        "quantity": qty_val,
        "unit_raw": raw_unit,
        "unit": norm_unit or (raw_unit or None),
        "normalized_kg": normalized_kg,
        "segregation_status_raw": raw_seg,
        "segregation_status": norm_seg,
        "collected_raw": raw_collected,
        "collected": collected_int,
        "collection_time": parsed_time,
        "notes": raw_notes,
        "is_valid": 0 if has_error else 1,
        "validation_issues": issues,
        "raw_row": raw_row,
    }


def validate_batch(
    raw_rows: list[dict[str, Any]],
    settings: dict[str, Any],
    column_mapping: dict[str, str] | None = None,
) -> dict[str, Any]:
    processed = [
        validate_and_normalize_row(row, settings, row_number=idx + 1, column_mapping=column_mapping)
        for idx, row in enumerate(raw_rows)
    ]
    all_issues = [iss for item in processed for iss in item["validation_issues"]]
    valid_count = sum(1 for item in processed if item["is_valid"] == 1)
    invalid_count = len(processed) - valid_count
    warning_rows = sum(
        1
        for item in processed
        if item["is_valid"] == 1 and any(i["severity"] == "warning" for i in item["validation_issues"])
    )
    return {
        "records": processed,
        "total_rows": len(processed),
        "valid_rows": valid_count,
        "invalid_rows": invalid_count,
        "warning_rows": warning_rows,
        "issue_count": len(all_issues),
        "issues": all_issues,
    }
