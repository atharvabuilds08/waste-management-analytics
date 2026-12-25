"""Server-side metric calculations with explicit scope, definition, units, and record count."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd


def records_to_dataframe(records: list[dict[str, Any]]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(
            columns=[
                "id",
                "record_date",
                "location_type",
                "location_name",
                "category",
                "quantity",
                "unit",
                "normalized_kg",
                "segregation_status",
                "collected",
                "collection_time",
                "notes",
                "is_valid",
                "validation_issues",
            ]
        )
    df = pd.DataFrame(records)
    for col in [
        "record_date",
        "location_type",
        "location_name",
        "category",
        "unit",
        "segregation_status",
        "collection_time",
        "notes",
    ]:
        if col not in df.columns:
            df[col] = None
    df["normalized_kg"] = pd.to_numeric(df.get("normalized_kg"), errors="coerce")
    df["is_valid"] = pd.to_numeric(df.get("is_valid", 1), errors="coerce").fillna(0).astype(int)
    df["collected"] = pd.to_numeric(df.get("collected"), errors="coerce")
    return df


def _resolve_date_bounds(
    df: pd.DataFrame, date_range: str | None, start_date: str | None, end_date: str | None
) -> tuple[str | None, str | None, str]:
    valid_dates = pd.to_datetime(df["record_date"], errors="coerce").dropna() if not df.empty else pd.Series([], dtype="datetime64[ns]")
    max_day = valid_dates.max().date() if not valid_dates.empty else date.today()
    min_day = valid_dates.min().date() if not valid_dates.empty else max_day

    if start_date or end_date:
        s = start_date or min_day.isoformat()
        e = end_date or max_day.isoformat()
        return s, e, f"{s} to {e}"

    preset = (date_range or "30d").lower()
    if preset in {"7d", "last_7_days"}:
        s = (max_day - timedelta(days=6)).isoformat()
        return s, max_day.isoformat(), "Last 7 days"
    if preset in {"30d", "last_30_days"}:
        s = (max_day - timedelta(days=29)).isoformat()
        return s, max_day.isoformat(), "Last 30 days"
    if preset in {"90d", "last_90_days"}:
        s = (max_day - timedelta(days=89)).isoformat()
        return s, max_day.isoformat(), "Last 90 days"
    if preset in {"last_month"}:
        first_this_month = max_day.replace(day=1)
        last_prev = first_this_month - timedelta(days=1)
        first_prev = last_prev.replace(day=1)
        return first_prev.isoformat(), last_prev.isoformat(), f"Last month ({first_prev.strftime('%b %Y')})"
    # Default: all dates
    return min_day.isoformat(), max_day.isoformat(), "All dates"


def apply_filters(
    records: list[dict[str, Any]],
    date_range: str | None = "30d",
    start_date: str | None = None,
    end_date: str | None = None,
    location_type: str | None = None,
    category: str | None = None,
    segregation_status: str | None = None,
    collected: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Filter records and return (filtered_df, scope_dict)."""
    df = records_to_dataframe(records)
    if df.empty:
        scope = {
            "date_range": date_range or "all",
            "date_label": "No records",
            "start_date": None,
            "end_date": None,
            "location_type": location_type or "All",
            "category": category or "All",
            "segregation_status": segregation_status or "All",
            "collected": collected or "All",
            "total_records": 0,
            "valid_records": 0,
            "invalid_records": 0,
        }
        return df, scope

    s_date, e_date, date_label = _resolve_date_bounds(df, date_range, start_date, end_date)
    # Keep unparseable dates visible in Data Quality when no explicit narrow filter removes them
    if date_range not in {"all", None, ""} or start_date or end_date:
        is_dated = df["record_date"].notna() & (df["record_date"].astype(str).str.len() >= 10)
        in_window = df["record_date"].astype(str).between(s_date, e_date)
        df = df[in_window | (~is_dated)]

    if location_type and location_type.lower() != "all":
        df = df[df["location_type"].fillna("").str.lower() == location_type.lower()]
    if category and category.lower() != "all":
        df = df[df["category"].fillna("").str.lower() == category.lower()]
    if segregation_status and segregation_status.lower() != "all":
        df = df[df["segregation_status"].fillna("").str.lower() == segregation_status.lower()]
    if collected and collected.lower() != "all":
        if collected.lower() in {"yes", "1", "true", "collected"}:
            df = df[df["collected"] == 1]
        elif collected.lower() in {"no", "0", "false", "not_collected", "not collected"}:
            df = df[df["collected"] == 0]

    total_records = int(len(df))
    valid_records = int((df["is_valid"] == 1).sum())
    invalid_records = total_records - valid_records
    scope = {
        "date_range": date_range or "all",
        "date_label": date_label,
        "start_date": s_date,
        "end_date": e_date,
        "location_type": location_type or "All",
        "category": category or "All",
        "segregation_status": segregation_status or "All",
        "collected": collected or "All",
        "total_records": total_records,
        "valid_records": valid_records,
        "invalid_records": invalid_records,
    }
    return df, scope


def _comparable_stream(category: str | None, recyclable_within_dry: bool) -> str:
    cat = (category or "Unknown").strip()
    if recyclable_within_dry and cat.lower() == "recyclable":
        return "Dry"
    return cat


def _delta_indicator(
    current: float, previous: float | None, higher_is_favorable: bool, is_rate_pp: bool = False
) -> dict[str, Any]:
    if previous is None:
        return {"pct": None, "direction": "flat", "favorable": True}
    if is_rate_pp:
        diff = round(current - previous, 1)
        if abs(diff) < 0.1:
            return {"pct": 0.0, "direction": "flat", "favorable": True}
        direction = "up" if diff > 0 else "down"
        favorable = (diff > 0) if higher_is_favorable else (diff < 0)
        return {"pct": diff, "direction": direction, "favorable": favorable}
    if previous == 0:
        return {"pct": None, "direction": "flat", "favorable": True}
    pct = round(((current - previous) / abs(previous)) * 100.0, 1)
    if abs(pct) < 0.1:
        return {"pct": 0.0, "direction": "flat", "favorable": True}
    direction = "up" if pct > 0 else "down"
    favorable = (pct > 0) if higher_is_favorable else (pct < 0)
    return {"pct": pct, "direction": direction, "favorable": favorable}


def _previous_period_df(
    records: list[dict[str, Any]],
    scope: dict[str, Any],
) -> pd.DataFrame:
    if not scope.get("start_date") or not scope.get("end_date"):
        return pd.DataFrame()
    try:
        s = date.fromisoformat(scope["start_date"])
        e = date.fromisoformat(scope["end_date"])
    except ValueError:
        return pd.DataFrame()
    span = (e - s).days + 1
    if span <= 0:
        return pd.DataFrame()
    prev_end = s - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    prev_df, _ = apply_filters(
        records,
        date_range="custom",
        start_date=prev_start.isoformat(),
        end_date=prev_end.isoformat(),
        location_type=scope.get("location_type"),
        category=scope.get("category"),
        segregation_status=scope.get("segregation_status"),
        collected=scope.get("collected"),
    )
    return prev_df


def compute_core_kpis(
    df: pd.DataFrame,
    settings: dict[str, Any],
    prev_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Compute core KPIs from filtered dataframe."""
    total_rows = int(len(df))
    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)]
    valid_rows = int(len(valid_df))
    invalid_rows = total_rows - int((df["is_valid"] == 1).sum())

    total_kg = round(float(valid_df["normalized_kg"].sum()), 2) if not valid_df.empty else 0.0
    unique_days = int(valid_df["record_date"].dropna().nunique()) if not valid_df.empty else 0
    avg_daily_kg = round(total_kg / unique_days, 2) if unique_days > 0 else 0.0

    # Segregation rate uses valid rows with known segregation status
    known_seg = valid_df[valid_df["segregation_status"].isin(["Segregated", "Not Segregated"])]
    seg_total_kg = float(known_seg["normalized_kg"].sum()) if not known_seg.empty else 0.0
    seg_yes_kg = (
        float(known_seg[known_seg["segregation_status"] == "Segregated"]["normalized_kg"].sum())
        if not known_seg.empty
        else 0.0
    )
    segregation_rate_pct = round((seg_yes_kg / seg_total_kg) * 100.0, 1) if seg_total_kg > 0 else 0.0

    # Share collected uses valid rows with known collected flag
    known_col = valid_df[valid_df["collected"].isin([0, 1])]
    collected_rate_pct = (
        round((float((known_col["collected"] == 1).sum()) / len(known_col)) * 100.0, 1)
        if not known_col.empty
        else 0.0
    )
    collected_count = int((known_col["collected"] == 1).sum()) if not known_col.empty else 0
    not_collected_count = int((known_col["collected"] == 0).sum()) if not known_col.empty else 0

    # Data completeness: valid rows without missing key operational fields / total rows
    if total_rows > 0:
        complete_mask = (
            (df["is_valid"] == 1)
            & df["record_date"].notna()
            & df["location_type"].notna()
            & df["category"].notna()
            & df["normalized_kg"].notna()
            & df["segregation_status"].isin(["Segregated", "Not Segregated"])
            & df["collected"].isin([0, 1])
        )
        completeness_pct = round((float(complete_mask.sum()) / total_rows) * 100.0, 1)
        complete_rows = int(complete_mask.sum())
    else:
        completeness_pct = 0.0
        complete_rows = 0

    prev_metrics = None
    if prev_df is not None and not prev_df.empty:
        prev_valid = prev_df[(prev_df["is_valid"] == 1) & (prev_df["normalized_kg"].notna()) & (prev_df["normalized_kg"] >= 0)]
        p_total_kg = float(prev_valid["normalized_kg"].sum()) if not prev_valid.empty else 0.0
        p_days = int(prev_valid["record_date"].dropna().nunique()) if not prev_valid.empty else 0
        p_avg = p_total_kg / p_days if p_days > 0 else 0.0
        p_known_seg = prev_valid[prev_valid["segregation_status"].isin(["Segregated", "Not Segregated"])]
        p_seg_tot = float(p_known_seg["normalized_kg"].sum()) if not p_known_seg.empty else 0.0
        p_seg_yes = float(p_known_seg[p_known_seg["segregation_status"] == "Segregated"]["normalized_kg"].sum()) if not p_known_seg.empty else 0.0
        p_seg_rate = (p_seg_yes / p_seg_tot) * 100.0 if p_seg_tot > 0 else 0.0
        p_known_col = prev_valid[prev_valid["collected"].isin([0, 1])]
        p_col_rate = (float((p_known_col["collected"] == 1).sum()) / len(p_known_col)) * 100.0 if not p_known_col.empty else 0.0
        p_comp = round((float(((prev_df["is_valid"] == 1) & prev_df["segregation_status"].isin(["Segregated", "Not Segregated"]) & prev_df["collected"].isin([0, 1])).sum()) / len(prev_df)) * 100.0, 1) if len(prev_df) > 0 else 0.0
        prev_metrics = {
            "total_kg": p_total_kg,
            "avg_daily_kg": p_avg,
            "segregation_rate_pct": p_seg_rate,
            "collected_rate_pct": p_col_rate,
            "completeness_pct": p_comp,
        }

    return {
        "total_kg": total_kg,
        "avg_daily_kg": avg_daily_kg,
        "unique_days": unique_days,
        "segregation_rate_pct": segregation_rate_pct,
        "segregated_kg": round(seg_yes_kg, 2),
        "not_segregated_kg": round(seg_total_kg - seg_yes_kg, 2),
        "completeness_pct": completeness_pct,
        "complete_rows": complete_rows,
        "collected_rate_pct": collected_rate_pct,
        "collected_count": collected_count,
        "not_collected_count": not_collected_count,
        "total_rows": total_rows,
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "recyclable_within_dry": bool(settings.get("recyclable_within_dry", True)),
        "deltas": {
            # Rising waste total is orange up-triangle (not favorable)
            "total_kg": _delta_indicator(total_kg, prev_metrics["total_kg"] if prev_metrics else None, higher_is_favorable=False),
            "avg_daily_kg": _delta_indicator(avg_daily_kg, prev_metrics["avg_daily_kg"] if prev_metrics else None, higher_is_favorable=False),
            # Rising segregation / completeness / collection rate is lime up-triangle (favorable)
            "segregation_rate_pct": _delta_indicator(segregation_rate_pct, prev_metrics["segregation_rate_pct"] if prev_metrics else None, higher_is_favorable=True, is_rate_pp=True),
            "completeness_pct": _delta_indicator(completeness_pct, prev_metrics["completeness_pct"] if prev_metrics else None, higher_is_favorable=True, is_rate_pp=True),
            "collected_rate_pct": _delta_indicator(collected_rate_pct, prev_metrics["collected_rate_pct"] if prev_metrics else None, higher_is_favorable=True, is_rate_pp=True),
        },
        "definitions": {
            "total_kg": "Sum of normalized_kg across valid, non-negative records in the active filter scope. Recyclable rows are included once.",
            "avg_daily_kg": "total_kg divided by the number of unique valid dates present in the active filter scope.",
            "segregation_rate_pct": "Weight (kg) of valid 'Segregated' records divided by total weight (kg) of valid records with known segregation status.",
            "completeness_pct": "Share of total rows that are valid and contain date, location type, category, quantity, segregation status, and collected flag.",
            "collected_rate_pct": "Share of valid records with known collected status marked as collected ('Yes').",
        },
    }


def compute_overview(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    prev_df = _previous_period_df(records, scope)
    kpis = compute_core_kpis(df, settings, prev_df)

    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)].copy()
    recyclable_within_dry = bool(settings.get("recyclable_within_dry", True))

    # Daily trend series (lime = segregated/collected kg, orange = not segregated kg, white = total kg)
    trend: list[dict[str, Any]] = []
    if not valid_df.empty:
        grouped = valid_df.groupby("record_date", sort=True)
        for day, grp in grouped:
            seg_kg = float(grp[grp["segregation_status"] == "Segregated"]["normalized_kg"].sum())
            non_seg_kg = float(grp[grp["segregation_status"] == "Not Segregated"]["normalized_kg"].sum())
            tot_kg = float(grp["normalized_kg"].sum())
            trend.append(
                {
                    "date": str(day),
                    "total_kg": round(tot_kg, 2),
                    "segregated_kg": round(seg_kg, 2),
                    "not_segregated_kg": round(non_seg_kg, 2),
                    "collected_kg": round(float(grp[grp["collected"] == 1]["normalized_kg"].sum()), 2),
                    "record_count": int(len(grp)),
                }
            )

    # Category mix (both raw categories and comparable Dry-vs-Wet rollup respecting recyclable_within_dry)
    category_mix: list[dict[str, Any]] = []
    comparable_mix: list[dict[str, Any]] = []
    if not valid_df.empty:
        tot = float(valid_df["normalized_kg"].sum()) or 1.0
        for cat, grp in valid_df.groupby("category"):
            kg = float(grp["normalized_kg"].sum())
            category_mix.append(
                {
                    "category": str(cat),
                    "kg": round(kg, 2),
                    "share_pct": round((kg / tot) * 100.0, 1),
                    "record_count": int(len(grp)),
                }
            )
        category_mix.sort(key=lambda x: x["kg"], reverse=True)

        valid_df["comparable_stream"] = valid_df["category"].apply(lambda c: _comparable_stream(c, recyclable_within_dry))
        for stream, grp in valid_df.groupby("comparable_stream"):
            kg = float(grp["normalized_kg"].sum())
            comparable_mix.append(
                {
                    "stream": str(stream),
                    "kg": round(kg, 2),
                    "share_pct": round((kg / tot) * 100.0, 1),
                    "record_count": int(len(grp)),
                }
            )
        comparable_mix.sort(key=lambda x: x["kg"], reverse=True)

    # Location-type comparison
    location_types = settings.get("location_types", ["Residential", "Market", "Campus", "Park"])
    location_summary: list[dict[str, Any]] = []
    for lt in location_types:
        sub = valid_df[valid_df["location_type"] == lt] if not valid_df.empty else pd.DataFrame()
        if sub.empty:
            location_summary.append(
                {
                    "location_type": lt,
                    "total_kg": 0.0,
                    "avg_daily_kg": 0.0,
                    "segregation_rate_pct": 0.0,
                    "collected_rate_pct": 0.0,
                    "record_count": 0,
                    "days": 0,
                }
            )
            continue
        tot_kg = float(sub["normalized_kg"].sum())
        days = max(1, int(sub["record_date"].nunique()))
        k_seg = sub[sub["segregation_status"].isin(["Segregated", "Not Segregated"])]
        seg_rate = (
            float(k_seg[k_seg["segregation_status"] == "Segregated"]["normalized_kg"].sum()) / float(k_seg["normalized_kg"].sum()) * 100.0
            if not k_seg.empty and float(k_seg["normalized_kg"].sum()) > 0
            else 0.0
        )
        k_col = sub[sub["collected"].isin([0, 1])]
        col_rate = float((k_col["collected"] == 1).sum()) / len(k_col) * 100.0 if not k_col.empty else 0.0
        location_summary.append(
            {
                "location_type": lt,
                "total_kg": round(tot_kg, 2),
                "avg_daily_kg": round(tot_kg / days, 2),
                "segregation_rate_pct": round(seg_rate, 1),
                "collected_rate_pct": round(col_rate, 1),
                "record_count": int(len(sub)),
                "days": days,
            }
        )

    # Top named locations
    top_locations: list[dict[str, Any]] = []
    if not valid_df.empty:
        for (ltype, lname), grp in valid_df.groupby(["location_type", "location_name"]):
            tot_kg = float(grp["normalized_kg"].sum())
            days = max(1, int(grp["record_date"].nunique()))
            top_locations.append(
                {
                    "location_type": str(ltype),
                    "location_name": str(lname),
                    "total_kg": round(tot_kg, 2),
                    "avg_daily_kg": round(tot_kg / days, 2),
                    "record_count": int(len(grp)),
                }
            )
        top_locations.sort(key=lambda x: x["avg_daily_kg"], reverse=True)

    return {
        "scope": scope,
        "is_demo": is_demo,
        "kpis": kpis,
        "trend": trend,
        "category_mix": category_mix,
        "comparable_mix": comparable_mix,
        "location_summary": location_summary,
        "top_locations": top_locations[:10],
    }


def compute_compare(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    prev_df = _previous_period_df(records, scope)
    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)]
    prev_valid = prev_df[(prev_df["is_valid"] == 1) & (prev_df["normalized_kg"].notna()) & (prev_df["normalized_kg"] >= 0)] if not prev_df.empty else pd.DataFrame()

    location_types = settings.get("location_types", ["Residential", "Market", "Campus", "Park"])
    by_location_type: list[dict[str, Any]] = []
    for lt in location_types:
        cur = valid_df[valid_df["location_type"] == lt] if not valid_df.empty else pd.DataFrame()
        prv = prev_valid[prev_valid["location_type"] == lt] if not prev_valid.empty else pd.DataFrame()
        cur_kg = float(cur["normalized_kg"].sum()) if not cur.empty else 0.0
        cur_days = max(1, int(cur["record_date"].nunique())) if not cur.empty else 0
        cur_avg = round(cur_kg / cur_days, 2) if cur_days > 0 else 0.0
        prv_kg = float(prv["normalized_kg"].sum()) if not prv.empty else 0.0
        prv_days = max(1, int(prv["record_date"].nunique())) if not prv.empty else 0
        prv_avg = round(prv_kg / prv_days, 2) if prv_days > 0 else 0.0

        seg_sub = cur[cur["segregation_status"].isin(["Segregated", "Not Segregated"])] if not cur.empty else pd.DataFrame()
        seg_rate = (
            round(float(seg_sub[seg_sub["segregation_status"] == "Segregated"]["normalized_kg"].sum()) / float(seg_sub["normalized_kg"].sum()) * 100.0, 1)
            if not seg_sub.empty and float(seg_sub["normalized_kg"].sum()) > 0
            else 0.0
        )
        col_sub = cur[cur["collected"].isin([0, 1])] if not cur.empty else pd.DataFrame()
        col_rate = round(float((col_sub["collected"] == 1).sum()) / len(col_sub) * 100.0, 1) if not col_sub.empty else 0.0

        by_location_type.append(
            {
                "location_type": lt,
                "current_total_kg": round(cur_kg, 2),
                "previous_total_kg": round(prv_kg, 2),
                "current_avg_daily_kg": cur_avg,
                "previous_avg_daily_kg": prv_avg,
                "segregation_rate_pct": seg_rate,
                "collected_rate_pct": col_rate,
                "record_count": int(len(cur)),
                "delta": _delta_indicator(cur_kg, prv_kg if prv_kg > 0 else None, higher_is_favorable=False),
            }
        )

    by_site: list[dict[str, Any]] = []
    if not valid_df.empty:
        for (lt, name), grp in valid_df.groupby(["location_type", "location_name"]):
            kg = float(grp["normalized_kg"].sum())
            days = max(1, int(grp["record_date"].nunique()))
            seg_sub = grp[grp["segregation_status"].isin(["Segregated", "Not Segregated"])]
            seg_rate = (
                round(float(seg_sub[seg_sub["segregation_status"] == "Segregated"]["normalized_kg"].sum()) / float(seg_sub["normalized_kg"].sum()) * 100.0, 1)
                if not seg_sub.empty and float(seg_sub["normalized_kg"].sum()) > 0
                else 0.0
            )
            col_sub = grp[grp["collected"].isin([0, 1])]
            col_rate = round(float((col_sub["collected"] == 1).sum()) / len(col_sub) * 100.0, 1) if not col_sub.empty else 0.0
            by_site.append(
                {
                    "location_type": str(lt),
                    "location_name": str(name),
                    "total_kg": round(kg, 2),
                    "avg_daily_kg": round(kg / days, 2),
                    "min_record_kg": round(float(grp["normalized_kg"].min()), 2),
                    "max_record_kg": round(float(grp["normalized_kg"].max()), 2),
                    "segregation_rate_pct": seg_rate,
                    "collected_rate_pct": col_rate,
                    "days": days,
                    "record_count": int(len(grp)),
                }
            )
        by_site.sort(key=lambda x: x["avg_daily_kg"], reverse=True)

    return {
        "scope": scope,
        "is_demo": is_demo,
        "by_location_type": by_location_type,
        "by_site": by_site,
        "total_records": int(len(valid_df)),
    }


def compute_data_quality(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    total = int(len(df))
    valid = int((df["is_valid"] == 1).sum()) if total > 0 else 0
    invalid = total - valid

    # Collect row-level issues
    issues_log: list[dict[str, Any]] = []
    issue_counts: dict[str, int] = {}
    field_counts: dict[str, int] = {}

    if not df.empty:
        for _, row in df.iterrows():
            raw_issues = row.get("validation_issues") or []
            if not isinstance(raw_issues, list):
                continue
            for iss in raw_issues:
                entry = {
                    "record_id": row.get("id"),
                    "record_date": row.get("record_date") or "Unparseable/Missing",
                    "location_type": row.get("location_type") or "Missing",
                    "location_name": row.get("location_name") or "Missing",
                    "category": row.get("category") or "Missing",
                    "quantity_raw": row.get("quantity_raw"),
                    "unit_raw": row.get("unit_raw"),
                    "field": iss.get("field", "unknown"),
                    "severity": iss.get("severity", "warning"),
                    "code": iss.get("code", "issue"),
                    "message": iss.get("message", ""),
                }
                issues_log.append(entry)
                code = str(entry["code"])
                issue_counts[code] = issue_counts.get(code, 0) + 1
                fld = str(entry["field"])
                field_counts[fld] = field_counts.get(fld, 0) + 1

    # Capsule range breakdown by location type: Total vs Valid vs Invalid
    loc_types = settings.get("location_types", ["Residential", "Market", "Campus", "Park"])
    by_location: list[dict[str, Any]] = []
    for lt in loc_types:
        sub = df[df["location_type"] == lt] if not df.empty else pd.DataFrame()
        t_cnt = int(len(sub))
        v_cnt = int((sub["is_valid"] == 1).sum()) if t_cnt > 0 else 0
        i_cnt = t_cnt - v_cnt
        by_location.append(
            {
                "location_type": lt,
                "total": t_cnt,
                "valid": v_cnt,
                "invalid": i_cnt,
            }
        )

    completeness_pct = compute_core_kpis(df, settings)["completeness_pct"]

    return {
        "scope": scope,
        "is_demo": is_demo,
        "summary": {
            "total": total,
            "valid": valid,
            "invalid": invalid,
            "completeness_pct": completeness_pct,
            "issue_count": len(issues_log),
            "error_count": sum(1 for i in issues_log if i["severity"] == "error"),
            "warning_count": sum(1 for i in issues_log if i["severity"] == "warning"),
        },
        "by_location": by_location,
        "issue_counts": [
            {"code": k, "count": v}
            for k, v in sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "field_counts": [
            {"field": k, "count": v}
            for k, v in sorted(field_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "issues_log": issues_log[:300],
    }


def compute_segregation(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    prev_df = _previous_period_df(records, scope)
    kpis = compute_core_kpis(df, settings, prev_df)
    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)].copy()
    recyclable_within_dry = bool(settings.get("recyclable_within_dry", True))

    by_location: list[dict[str, Any]] = []
    for lt in settings.get("location_types", ["Residential", "Market", "Campus", "Park"]):
        sub = valid_df[valid_df["location_type"] == lt] if not valid_df.empty else pd.DataFrame()
        known = sub[sub["segregation_status"].isin(["Segregated", "Not Segregated"])] if not sub.empty else pd.DataFrame()
        seg_kg = float(known[known["segregation_status"] == "Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
        non_kg = float(known[known["segregation_status"] == "Not Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
        miss_cnt = int((~sub["segregation_status"].isin(["Segregated", "Not Segregated"])).sum()) if not sub.empty else 0
        tot = seg_kg + non_kg
        by_location.append(
            {
                "location_type": lt,
                "segregated_kg": round(seg_kg, 2),
                "not_segregated_kg": round(non_kg, 2),
                "rate_pct": round((seg_kg / tot) * 100.0, 1) if tot > 0 else 0.0,
                "missing_status_count": miss_cnt,
                "record_count": int(len(known)),
            }
        )

    stream_breakdown: list[dict[str, Any]] = []
    if not valid_df.empty:
        valid_df["stream"] = valid_df["category"].apply(lambda c: _comparable_stream(c, recyclable_within_dry))
        for stream, grp in valid_df.groupby("stream"):
            known = grp[grp["segregation_status"].isin(["Segregated", "Not Segregated"])]
            seg_kg = float(known[known["segregation_status"] == "Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
            non_kg = float(known[known["segregation_status"] == "Not Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
            tot = seg_kg + non_kg
            stream_breakdown.append(
                {
                    "stream": str(stream),
                    "segregated_kg": round(seg_kg, 2),
                    "not_segregated_kg": round(non_kg, 2),
                    "rate_pct": round((seg_kg / tot) * 100.0, 1) if tot > 0 else 0.0,
                    "record_count": int(len(known)),
                }
            )

    trend: list[dict[str, Any]] = []
    if not valid_df.empty:
        for day, grp in valid_df.groupby("record_date", sort=True):
            known = grp[grp["segregation_status"].isin(["Segregated", "Not Segregated"])]
            seg_kg = float(known[known["segregation_status"] == "Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
            non_kg = float(known[known["segregation_status"] == "Not Segregated"]["normalized_kg"].sum()) if not known.empty else 0.0
            tot = seg_kg + non_kg
            trend.append(
                {
                    "date": str(day),
                    "rate_pct": round((seg_kg / tot) * 100.0, 1) if tot > 0 else 0.0,
                    "segregated_kg": round(seg_kg, 2),
                    "not_segregated_kg": round(non_kg, 2),
                }
            )

    return {
        "scope": scope,
        "is_demo": is_demo,
        "recyclable_within_dry": recyclable_within_dry,
        "definitions": settings.get("segregation_definitions", {}),
        "kpis": kpis,
        "by_location": by_location,
        "stream_breakdown": stream_breakdown,
        "trend": trend,
    }


def compute_collection_planning(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)].copy()

    kpis = compute_core_kpis(df, settings)

    # Capsule timeline: recent daily rows grouped by date + dominant location type
    timeline: list[dict[str, Any]] = []
    if not valid_df.empty:
        recent_dates = sorted(valid_df["record_date"].dropna().unique())[-12:]
        for d_str in reversed(recent_dates):
            day_grp = valid_df[valid_df["record_date"] == d_str]
            for lt, lt_grp in day_grp.groupby("location_type"):
                if len(timeline) >= 18:
                    break
                kg = float(lt_grp["normalized_kg"].sum())
                col_known = lt_grp[lt_grp["collected"].isin([0, 1])]
                all_collected = bool(not col_known.empty and (col_known["collected"] == 1).all())
                any_missed = bool(not col_known.empty and (col_known["collected"] == 0).any())
                times = [t for t in lt_grp["collection_time"].dropna().astype(str).tolist() if t]
                status = "not_collected" if any_missed else ("collected" if all_collected else "unknown")
                timeline.append(
                    {
                        "date": str(d_str),
                        "location_type": str(lt),
                        "total_kg": round(kg, 1),
                        "status": status,
                        "sample_time": sorted(times)[0] if times else "",
                        "record_count": int(len(lt_grp)),
                        "collected_count": int((col_known["collected"] == 1).sum()) if not col_known.empty else 0,
                        "missed_count": int((col_known["collected"] == 0).sum()) if not col_known.empty else 0,
                    }
                )
            if len(timeline) >= 18:
                break

    # Collection time windows (hour distribution)
    time_windows: list[dict[str, Any]] = []
    if not valid_df.empty:
        with_time = valid_df[valid_df["collection_time"].fillna("").str.match(r"^\d{2}:\d{2}$")]
        if not with_time.empty:
            hours = with_time["collection_time"].str.slice(0, 2).value_counts().sort_index()
            for hr, cnt in hours.items():
                time_windows.append({"window": f"{hr}:00–{hr}:59", "count": int(cnt)})

    # By location type pickup reliability
    by_location: list[dict[str, Any]] = []
    for lt in settings.get("location_types", ["Residential", "Market", "Campus", "Park"]):
        sub = valid_df[valid_df["location_type"] == lt] if not valid_df.empty else pd.DataFrame()
        known = sub[sub["collected"].isin([0, 1])] if not sub.empty else pd.DataFrame()
        yes = int((known["collected"] == 1).sum()) if not known.empty else 0
        no = int((known["collected"] == 0).sum()) if not known.empty else 0
        by_location.append(
            {
                "location_type": lt,
                "collected_count": yes,
                "not_collected_count": no,
                "collected_rate_pct": round((yes / (yes + no)) * 100.0, 1) if (yes + no) > 0 else 0.0,
                "total_kg": round(float(sub["normalized_kg"].sum()), 2) if not sub.empty else 0.0,
            }
        )

    return {
        "scope": scope,
        "is_demo": is_demo,
        "kpis": kpis,
        "timeline": timeline,
        "time_windows": time_windows,
        "by_location": by_location,
        "note": "Collection Planning summarizes recorded pickup status and timing windows for decision support. It does not perform automated route optimization.",
    }
