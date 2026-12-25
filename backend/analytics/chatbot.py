"""Deterministic, data-grounded assistant with optional server-side LLM layer hook."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.analytics.forecasting import compute_forecast
from backend.analytics.metrics import apply_filters, compute_core_kpis, compute_data_quality
from backend.config import FAQ_PATH, Settings


def load_faq() -> list[dict[str, Any]]:
    path = Path(FAQ_PATH)
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _format_scope_line(
    scope: dict[str, Any],
    is_demo: bool,
    units: str = "kg (normalized)",
    record_count: int | None = None,
) -> str:
    cnt = scope.get("total_records", 0) if record_count is None else record_count
    source = "Synthetic demo data" if is_demo else "Workspace saved records"
    date_part = f"{scope.get('start_date')} to {scope.get('end_date')}" if scope.get("start_date") else scope.get("date_label", "All dates")
    return (
        f"Scope: Location={scope.get('location_type', 'All')} · "
        f"Date={date_part} · "
        f"Records={cnt} · "
        f"Units={units} · "
        f"Source={source}"
    )


def answer_question(
    question: str,
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool,
    app_settings: Settings,
) -> dict[str, Any]:
    """Answer user question using strictly deterministic server-side metrics and editable FAQ."""
    q = (question or "").strip()
    ql = q.lower()
    if not q:
        return {
            "answer": "Ask a question about your waste totals, top locations, segregation rate, forecast availability, flagged records, or how to upload spreadsheets.",
            "scope_line": None,
            "data_source": "demo" if is_demo else "workspace",
            "intent": "empty",
            "actions": [{"label": "Open Overview", "view": "overview"}],
            "engine": "deterministic",
            "caveats": [],
        }

    # Check if question explicitly asks about a specific location type or "last month"
    eff_filters = dict(filters or {})
    for lt in settings.get("location_types", ["Residential", "Market", "Campus", "Park"]):
        if lt.lower() in ql:
            eff_filters["location_type"] = lt
            break
    if "last month" in ql:
        eff_filters["date_range"] = "last_month"
        eff_filters.pop("start_date", None)
        eff_filters.pop("end_date", None)

    df, scope = apply_filters(records, **eff_filters)
    kpis = compute_core_kpis(df, settings)
    source_label = "synthetic demo data" if is_demo else "your workspace records"

    # Guardrail: unsupported mutation / route optimization / compliance claims
    if any(w in ql for w in ["delete my", "change my setting", "update record", "modify", "route optim", "shortest route", "regulatory cert", "tax"]):
        return {
            "answer": (
                "I cannot modify records, change settings, generate automated collection routes, or certify regulatory compliance. "
                "To edit data or settings, use **Data Hub** or **Settings** directly. All automated suggestions in this app are decision support only."
            ),
            "scope_line": _format_scope_line(scope, is_demo),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "unsupported_or_safety",
            "actions": [
                {"label": "Open Data Hub", "view": "data-hub"},
                {"label": "Open Settings", "view": "settings"},
            ],
            "engine": "deterministic",
            "caveats": ["Chatbot output never mutates saved records or workspace settings."],
        }

    # Intent 1: Flagged records / unknown units / missing segregation status
    if any(w in ql for w in ["unknown unit", "missing segregation", "flagged", "invalid", "bad row", "error", "data quality", "issues"]):
        dq = compute_data_quality(records, settings, eff_filters, is_demo=is_demo)
        issues = dq["issues_log"]
        unknown_unit_rows = [i for i in issues if i["code"] == "unknown_unit"]
        missing_seg_rows = [i for i in issues if i["code"] == "missing_segregation"]
        neg_rows = [i for i in issues if i["code"] == "negative_quantity"]
        bad_dates = [i for i in issues if i["code"] == "unparseable_date"]
        missing_cats = [i for i in issues if i["code"] in {"missing_category", "unknown_category"}]

        parts = [
            f"From {source_label}, I found **{dq['summary']['invalid']} invalid record(s)** and **{dq['summary']['issue_count']} total row-level issue(s)** out of {dq['summary']['total']} rows:",
            f"- Unknown units: **{len(unknown_unit_rows)}**",
            f"- Missing segregation status: **{len(missing_seg_rows)}**",
            f"- Negative quantities: **{len(neg_rows)}**",
            f"- Unparseable dates: **{len(bad_dates)}**",
            f"- Missing/unknown categories: **{len(missing_cats)}**",
        ]
        sample_flagged = (unknown_unit_rows + missing_seg_rows + neg_rows)[:4]
        if sample_flagged:
            parts.append("Sample flagged entries:")
            for s in sample_flagged:
                parts.append(f"• {s['record_date']} · {s['location_name']} ({s['location_type']}) — {s['message']}")

        return {
            "answer": "\n".join(parts),
            "scope_line": _format_scope_line(scope, is_demo, units="row count", record_count=dq["summary"]["total"]),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "flagged_records",
            "actions": [{"label": "Review in Data Quality", "view": "data-quality"}],
            "engine": "deterministic",
            "caveats": ["Unknown units are never silently converted; fix them or add a factor in Settings."],
            "metrics_snapshot": {
                "invalid_rows": dq["summary"]["invalid"],
                "issue_count": dq["summary"]["issue_count"],
                "unknown_units": len(unknown_unit_rows),
                "missing_segregation": len(missing_seg_rows),
            },
        }

    # Intent 2: Why is forecast unavailable / forecast summary
    if any(w in ql for w in ["forecast", "predict", "holdout", "baseline", "unavailable"]):
        fc = compute_forecast(records, settings, eff_filters, is_demo=is_demo)
        if not fc["available"]:
            ans = (
                f"**Forecast is unavailable** for this selection using {source_label}.\n\n"
                f"Reason: {fc['reason']}\n\n"
                f"Try widening the date range filter (e.g., to **Last 90 days** or **All dates**) or importing more historical days."
            )
            caveats = ["Forecasting enforces a strict minimum-history gate before comparing against the naive baseline."]
        else:
            m = fc["metrics"]
            ans = (
                f"**Experimental forecast is available** using {source_label} ({fc['requirements']['unique_days_available']} unique valid days).\n\n"
                f"- Model ({fc['model_name']}): MAE **{m['model_mae_kg']} kg**, RMSE **{m['model_rmse_kg']} kg**\n"
                f"- Baseline ({fc['baseline_name']}): MAE **{m['baseline_mae_kg']} kg**, RMSE **{m['baseline_rmse_kg']} kg**\n\n"
                f"{m['summary']}"
            )
            caveats = fc["caveats"]
        return {
            "answer": ans,
            "scope_line": _format_scope_line(scope, is_demo, units="kg (daily aggregate)", record_count=kpis["valid_rows"]),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "forecast_status",
            "actions": [{"label": "Open Forecast", "view": "forecast"}],
            "engine": "deterministic",
            "caveats": caveats,
            "metrics_snapshot": {"forecast_available": fc["available"]},
        }

    # Intent 3: Segregation rate definition / value
    if "segregation" in ql:
        if any(w in ql for w in ["include", "what is", "what does", "define", "definition", "meaning", "calculate", "double count"]):
            rec_rule = (
                "currently **ON** (Recyclable is rolled into Dry without double counting)"
                if kpis["recyclable_within_dry"]
                else "currently **OFF** (Dry, Recyclable, and Wet are disjoint streams)"
            )
            ans = (
                f"The **Segregation Rate** is the normalized weight (kg) of valid records marked `Segregated` "
                f"divided by the total normalized weight (kg) of valid records with a known status (`Segregated` or `Not Segregated`). "
                f"Rows with missing/unknown status or validation errors are excluded from the denominator.\n\n"
                f"In this workspace, **Recyclable within Dry** is {rec_rule}. "
                f"For the active scope ({source_label}), the segregation rate is **{kpis['segregation_rate_pct']}%** "
                f"({kpis['segregated_kg']:,.1f} kg segregated vs {kpis['not_segregated_kg']:,.1f} kg not segregated)."
            )
        else:
            ans = (
                f"Using {source_label}, the **Segregation Rate** is **{kpis['segregation_rate_pct']}%** "
                f"({kpis['segregated_kg']:,.1f} kg segregated, {kpis['not_segregated_kg']:,.1f} kg not segregated)."
            )
        return {
            "answer": ans,
            "scope_line": _format_scope_line(scope, is_demo, units="% by normalized kg", record_count=kpis["valid_rows"]),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "segregation",
            "actions": [
                {"label": "Open Segregation", "view": "segregation"},
                {"label": "View Methodology", "view": "methodology"},
            ],
            "engine": "deterministic",
            "caveats": ["Confirm the Dry vs Recyclable rule with your data owner in Settings or Methodology."],
            "metrics_snapshot": {"segregation_rate_pct": kpis["segregation_rate_pct"]},
        }

    # Intent 4: Which location had the highest average daily waste?
    if any(w in ql for w in ["highest", "most", "top location", "largest", "biggest", "max"]):
        valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)]
        if valid_df.empty:
            return {
                "answer": f"There are no valid records in the current filter scope ({source_label}) to rank locations.",
                "scope_line": _format_scope_line(scope, is_demo),
                "data_source": "demo" if is_demo else "workspace",
                "intent": "highest_location",
                "actions": [{"label": "Open Data Hub", "view": "data-hub"}],
                "engine": "deterministic",
                "caveats": [],
            }
        ranked = []
        for (ltype, lname), grp in valid_df.groupby(["location_type", "location_name"]):
            tot_kg = float(grp["normalized_kg"].sum())
            days = max(1, int(grp["record_date"].nunique()))
            ranked.append((str(lname), str(ltype), round(tot_kg / days, 2), round(tot_kg, 2), int(len(grp))))
        ranked.sort(key=lambda x: x[2], reverse=True)
        top = ranked[0]
        runner_up = f"\n\nNext highest: **{ranked[1][0]}** ({ranked[1][1]}) at **{ranked[1][2]:,.2f} kg/day**." if len(ranked) > 1 else ""
        ans = (
            f"From {source_label}, **{top[0]}** ({top[1]}) had the highest average daily waste at "
            f"**{top[2]:,.2f} kg/day** ({top[3]:,.2f} kg total across {top[4]} valid record(s))."
            f"{runner_up}"
        )
        return {
            "answer": ans,
            "scope_line": _format_scope_line(scope, is_demo, units="kg/day (normalized)", record_count=int(len(valid_df))),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "highest_location",
            "actions": [
                {"label": "Open Compare", "view": "compare"},
                {"label": "Open Overview", "view": "overview"},
            ],
            "engine": "deterministic",
            "caveats": ["Differences may reflect reporting frequency or site size; check record counts in Compare."],
            "metrics_snapshot": {
                "top_location_name": top[0],
                "top_location_type": top[1],
                "top_avg_daily_kg": top[2],
            },
        }

    # Intent 5: How many kilograms / total waste / average daily waste
    if any(w in ql for w in ["how many kg", "how many kilogram", "total kg", "total waste", "recorded", "kilogram", "average daily"]):
        caveats = []
        if kpis["invalid_rows"] > 0:
            caveats.append(f"{kpis['invalid_rows']} invalid record(s) in this scope were excluded from the kilogram total.")
        if kpis["unique_days"] < 7:
            caveats.append(f"Small sample warning: only {kpis['unique_days']} unique valid day(s) in this scope.")
        ans = (
            f"In {source_label}, **{kpis['total_kg']:,.2f} kg** were recorded across "
            f"**{kpis['valid_rows']} valid record(s)** ({kpis['unique_days']} unique day(s)), "
            f"averaging **{kpis['avg_daily_kg']:,.2f} kg/day**."
        )
        return {
            "answer": ans,
            "scope_line": _format_scope_line(scope, is_demo, units="kg (normalized)", record_count=kpis["valid_rows"]),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "total_kg",
            "actions": [
                {"label": "Open Overview", "view": "overview"},
                {"label": "Open Compare", "view": "compare"},
            ],
            "engine": "deterministic",
            "caveats": caveats,
            "metrics_snapshot": {
                "total_kg": kpis["total_kg"],
                "avg_daily_kg": kpis["avg_daily_kg"],
                "valid_rows": kpis["valid_rows"],
            },
        }

    # Intent 6: Collection status
    if any(w in ql for w in ["collected", "missed", "pickup"]):
        ans = (
            f"In {source_label}, **{kpis['collected_rate_pct']}%** of valid records with known status were marked collected "
            f"({kpis['collected_count']} collected vs {kpis['not_collected_count']} not collected)."
        )
        return {
            "answer": ans,
            "scope_line": _format_scope_line(scope, is_demo, units="% of known records", record_count=kpis["collected_count"] + kpis["not_collected_count"]),
            "data_source": "demo" if is_demo else "workspace",
            "intent": "collection_rate",
            "actions": [{"label": "Open Collection Planning", "view": "collection-planning"}],
            "engine": "deterministic",
            "caveats": ["Collection summaries are for human review and do not optimize routes."],
            "metrics_snapshot": {"collected_rate_pct": kpis["collected_rate_pct"]},
        }

    # FAQ lookup
    faq_items = load_faq()
    best_item = None
    best_score = 0
    for item in faq_items:
        score = sum(1 for kw in item.get("keywords", []) if kw.lower() in ql)
        if score > best_score:
            best_score = score
            best_item = item
    if best_item and best_score > 0:
        return {
            "answer": best_item["answer"],
            "scope_line": f"Source: Editable FAQ ({best_item['id']}) · Active workspace uses {source_label}",
            "data_source": "demo" if is_demo else "workspace",
            "intent": f"faq_{best_item['id']}",
            "actions": [best_item["action"]] if best_item.get("action") else [],
            "engine": "deterministic",
            "caveats": [],
        }

    # Clean fallback explaining supported queries
    llm_note = (
        f"Optional external LLM layer is enabled ({app_settings.ai_provider})."
        if app_settings.ai_enabled
        else "External AI service is disabled by default; answers come strictly from controlled server-side queries and the editable FAQ."
    )
    return {
        "answer": (
            "I could not match that to a verified calculation or FAQ topic. Try asking one of the guided questions:\n"
            "• \"How many kilograms were recorded at the campus locations last month?\"\n"
            "• \"Which location had the highest average daily waste?\"\n"
            "• \"What does the segregation rate include?\"\n"
            "• \"Why is the forecast unavailable for this selection?\"\n"
            "• \"Show me records with unknown units or missing segregation status.\"\n"
            "• \"How do I upload records from a spreadsheet?\""
        ),
        "scope_line": _format_scope_line(scope, is_demo),
        "data_source": "demo" if is_demo else "workspace",
        "intent": "fallback",
        "actions": [
            {"label": "Open Overview", "view": "overview"},
            {"label": "Open Methodology", "view": "methodology"},
        ],
        "engine": "deterministic",
        "caveats": [llm_note],
    }
