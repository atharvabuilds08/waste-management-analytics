"""Transparent rule-based recommendations with evidence, thresholds, caveats, and view links."""

from __future__ import annotations

from typing import Any

from backend.analytics.metrics import (
    apply_filters,
    compute_core_kpis,
    compute_data_quality,
    compute_segregation,
)


def compute_recommendations(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    kpis = compute_core_kpis(df, settings)
    quality = compute_data_quality(records, settings, filters, is_demo=is_demo)
    seg = compute_segregation(records, settings, filters, is_demo=is_demo)
    thresholds = settings.get("thresholds", {})

    min_seg = float(thresholds.get("min_segregation_rate_pct", 65.0))
    min_comp = float(thresholds.get("min_completeness_pct", 90.0))
    min_col = float(thresholds.get("min_collected_rate_pct", 85.0))
    high_daily = float(thresholds.get("high_daily_avg_kg", 180.0))

    items: list[dict[str, Any]] = []

    if kpis["total_rows"] == 0:
        return {
            "scope": scope,
            "is_demo": is_demo,
            "items": [],
            "note": "No records match the current filters. Upload records or broaden filters to generate evidence-backed recommendations.",
        }

    # Rule 1: Data Quality completeness check
    if quality["summary"]["invalid"] > 0 or kpis["completeness_pct"] < min_comp:
        items.append(
            {
                "id": "rec_data_quality",
                "priority": "high" if quality["summary"]["invalid"] > 0 else "medium",
                "category": "Data Quality",
                "title": "Resolve flagged records before comparing site performance",
                "action": "Review invalid units, unparseable dates, negative quantities, and missing segregation values in Data Quality.",
                "evidence": [
                    f"Completeness: {kpis['completeness_pct']}% ({kpis['complete_rows']}/{kpis['total_rows']} complete rows)",
                    f"Invalid rows flagged: {quality['summary']['invalid']}",
                    f"Total row-level issues: {quality['summary']['issue_count']}",
                ],
                "threshold": f"Target completeness ≥ {min_comp:.0f}% and 0 invalid rows",
                "caveat": "Unknown units and negative weights are excluded from totals rather than guessed, which can under-report waste until corrected.",
                "target_view": "data-quality",
                "target_label": "Open Data Quality",
            }
        )

    # Rule 2: Segregation rate below threshold overall or per location type
    low_seg_locs = [
        l for l in seg["by_location"] if l["record_count"] > 0 and l["rate_pct"] < min_seg
    ]
    if low_seg_locs or kpis["segregation_rate_pct"] < min_seg:
        evidence = [f"Overall segregation rate: {kpis['segregation_rate_pct']}%"]
        for l in low_seg_locs[:3]:
            evidence.append(f"{l['location_type']}: {l['rate_pct']}% ({l['record_count']} rated rows)")
        items.append(
            {
                "id": "rec_segregation",
                "priority": "high" if kpis["segregation_rate_pct"] < min_seg - 10 else "medium",
                "category": "Segregation",
                "title": "Focus source-segregation outreach on lowest-performing location groups",
                "action": "Verify bin signage, stream definitions (Dry vs Recyclable vs Wet), and crew spot-checks at flagged location groups.",
                "evidence": evidence,
                "threshold": f"Minimum segregation rate ≥ {min_seg:.0f}%",
                "caveat": (
                    f"Calculated with recyclable_within_dry={'ON' if kpis['recyclable_within_dry'] else 'OFF'}. "
                    "Rows missing segregation status are excluded from the denominator."
                ),
                "target_view": "segregation",
                "target_label": "Open Segregation",
            }
        )

    # Rule 3: Missed collections
    if kpis["collected_rate_pct"] < min_col and (kpis["collected_count"] + kpis["not_collected_count"]) > 0:
        items.append(
            {
                "id": "rec_collection_rate",
                "priority": "high",
                "category": "Collection Planning",
                "title": "Audit missed pickups and review pickup timing windows",
                "action": "Inspect uncollected dates and peak volumes by location type to coordinate local manual scheduling review.",
                "evidence": [
                    f"Share collected: {kpis['collected_rate_pct']}%",
                    f"Collected rows: {kpis['collected_count']} | Not collected rows: {kpis['not_collected_count']}",
                ],
                "threshold": f"Target collected rate ≥ {min_col:.0f}%",
                "caveat": "Does not account for holiday closures, access issues, or vehicle maintenance logs. Human review is required.",
                "target_view": "collection-planning",
                "target_label": "Open Collection Planning",
            }
        )

    # Rule 4: High-volume location type awareness
    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)]
    if not valid_df.empty:
        grouped = valid_df.groupby("location_type")
        high_locs = []
        for lt, grp in grouped:
            days = max(1, int(grp["record_date"].nunique()))
            avg_kg = float(grp["normalized_kg"].sum()) / days
            if avg_kg >= high_daily:
                high_locs.append((str(lt), round(avg_kg, 1), int(len(grp))))
        if high_locs:
            high_locs.sort(key=lambda x: x[1], reverse=True)
            items.append(
                {
                    "id": "rec_high_volume",
                    "priority": "medium",
                    "category": "Compare",
                    "title": "Review capacity at high-volume location groups",
                    "action": "Compare weekday vs weekend loads and inspect container sizing for sites exceeding the configured daily average threshold.",
                    "evidence": [
                        f"{lt}: {avg} kg/day average ({cnt} valid records)"
                        for lt, avg, cnt in high_locs
                    ],
                    "threshold": f"High daily volume alert ≥ {high_daily:.0f} kg/day",
                    "caveat": "Higher totals may reflect more frequent reporting or larger site populations rather than inefficiency.",
                    "target_view": "compare",
                    "target_label": "Open Compare",
                }
            )

    # Rule 5: Forecast history check
    min_f_days = int(thresholds.get("forecast_min_days", 28))
    if kpis["unique_days"] < min_f_days:
        items.append(
            {
                "id": "rec_more_history",
                "priority": "low",
                "category": "Forecast",
                "title": "Collect additional daily records before relying on trend forecasts",
                "action": "Keep appending validated daily measurements or widen the active Date filter to meet the minimum-history requirement.",
                "evidence": [
                    f"Unique valid days in scope: {kpis['unique_days']}",
                    f"Minimum required: {min_f_days} days",
                ],
                "threshold": f"≥ {min_f_days} unique valid days",
                "caveat": "Even above the threshold, forecasts remain experimental demonstrations.",
                "target_view": "forecast",
                "target_label": "Open Forecast",
            }
        )

    # Positive baseline card when everything passes
    if not items:
        items.append(
            {
                "id": "rec_healthy",
                "priority": "low",
                "category": "Overview",
                "title": "All configured operational thresholds are currently met",
                "action": "Continue routine validation checks after each import and review Methodology definitions with the data owner.",
                "evidence": [
                    f"Completeness: {kpis['completeness_pct']}% (threshold ≥ {min_comp:.0f}%)",
                    f"Segregation rate: {kpis['segregation_rate_pct']}% (threshold ≥ {min_seg:.0f}%)",
                    f"Collected rate: {kpis['collected_rate_pct']}% (threshold ≥ {min_col:.0f}%)",
                ],
                "threshold": "All workspace thresholds passed",
                "caveat": "Passing automated checks does not replace local service standards or field audits.",
                "target_view": "overview",
                "target_label": "Open Overview",
            }
        )

    return {
        "scope": scope,
        "is_demo": is_demo,
        "items": items,
        "note": "Recommendations are deterministic rule-based suggestions grounded in active filters and configured thresholds. Human review remains necessary.",
    }
