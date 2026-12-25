"""Lightweight experimental forecasting with minimum-history gating and holdout baseline comparison."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd

from backend.analytics.metrics import apply_filters


def compute_forecast(
    records: list[dict[str, Any]],
    settings: dict[str, Any],
    filters: dict[str, Any],
    is_demo: bool = False,
) -> dict[str, Any]:
    df, scope = apply_filters(records, **filters)
    thresholds = settings.get("thresholds", {})
    min_days = int(thresholds.get("forecast_min_days", 28))
    holdout_days = int(thresholds.get("forecast_holdout_days", 7))
    horizon_days = int(thresholds.get("forecast_horizon_days", 14))

    valid_df = df[(df["is_valid"] == 1) & (df["normalized_kg"].notna()) & (df["normalized_kg"] >= 0)].copy()

    if valid_df.empty:
        return {
            "available": False,
            "experimental": True,
            "is_demo": is_demo,
            "scope": scope,
            "reason": "No valid waste records match the active filter selection.",
            "requirements": {
                "minimum_days_required": min_days,
                "holdout_days": holdout_days,
                "unique_days_available": 0,
            },
            "series": [],
            "metrics": None,
        }

    daily = (
        valid_df.groupby("record_date", sort=True)["normalized_kg"]
        .sum()
        .reset_index()
        .rename(columns={"record_date": "date", "normalized_kg": "actual_kg"})
    )
    daily = daily.sort_values("date").reset_index(drop=True)
    n_days = int(len(daily))

    if n_days < min_days:
        return {
            "available": False,
            "experimental": True,
            "is_demo": is_demo,
            "scope": scope,
            "reason": (
                f"Insufficient historical data for this selection: {n_days} unique valid day(s) found, "
                f"but at least {min_days} unique valid days are required to run the experimental forecast "
                f"and {holdout_days}-day chronological holdout check."
            ),
            "requirements": {
                "minimum_days_required": min_days,
                "holdout_days": holdout_days,
                "unique_days_available": n_days,
            },
            "series": [
                {"date": str(r["date"]), "actual_kg": round(float(r["actual_kg"]), 2), "forecast_kg": None, "baseline_kg": None, "kind": "history"}
                for _, r in daily.iterrows()
            ],
            "metrics": None,
        }

    actuals = daily["actual_kg"].to_numpy(dtype=float)
    split_idx = n_days - holdout_days
    train = actuals[:split_idx]
    test = actuals[split_idx:]

    # Model: Lightweight linear trend + bounded 7-day rolling mean blend
    x_train = np.arange(len(train), dtype=float)
    slope, intercept = np.polyfit(x_train, train, 1)
    x_test = np.arange(len(train), n_days, dtype=float)
    trend_pred = intercept + slope * x_test
    rolling_level = float(np.mean(train[-min(7, len(train)):]))
    model_pred = np.maximum(0.0, 0.55 * trend_pred + 0.45 * rolling_level)

    # Simple Baseline: Trailing 7-day moving average (constant naive forecast)
    baseline_val = max(0.0, rolling_level)
    baseline_pred = np.full(len(test), baseline_val, dtype=float)

    def _mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
        return round(float(np.mean(np.abs(y_true - y_pred))), 2)

    def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
        return round(float(np.sqrt(np.mean((y_true - y_pred) ** 2))), 2)

    def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
        mask = y_true > 0
        if not np.any(mask):
            return None
        return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 1)

    model_mae = _mae(test, model_pred)
    base_mae = _mae(test, baseline_pred)
    model_rmse = _rmse(test, model_pred)
    base_rmse = _rmse(test, baseline_pred)
    model_mape = _mape(test, model_pred)
    base_mape = _mape(test, baseline_pred)
    beats_baseline = model_mae <= base_mae

    # Build combined series (last 30 history + holdout + forward horizon)
    series: list[dict[str, Any]] = []
    history_start = max(0, split_idx - 21)
    for i in range(history_start, split_idx):
        series.append(
            {
                "date": str(daily.loc[i, "date"]),
                "actual_kg": round(float(actuals[i]), 2),
                "forecast_kg": None,
                "baseline_kg": None,
                "kind": "history",
            }
        )
    for j, i in enumerate(range(split_idx, n_days)):
        series.append(
            {
                "date": str(daily.loc[i, "date"]),
                "actual_kg": round(float(actuals[i]), 2),
                "forecast_kg": round(float(model_pred[j]), 2),
                "baseline_kg": round(float(baseline_pred[j]), 2),
                "kind": "holdout",
            }
        )

    # Fit on full history for forward demonstration
    x_full = np.arange(n_days, dtype=float)
    f_slope, f_intercept = np.polyfit(x_full, actuals, 1)
    f_level = float(np.mean(actuals[-min(7, n_days):]))
    last_date = date.fromisoformat(str(daily.loc[n_days - 1, "date"]))
    for step in range(1, horizon_days + 1):
        f_date = last_date + timedelta(days=step)
        f_val = max(0.0, 0.55 * (f_intercept + f_slope * (n_days - 1 + step)) + 0.45 * f_level)
        b_val = max(0.0, f_level)
        series.append(
            {
                "date": f_date.isoformat(),
                "actual_kg": None,
                "forecast_kg": round(float(f_val), 2),
                "baseline_kg": round(float(b_val), 2),
                "kind": "forecast",
            }
        )

    return {
        "available": True,
        "experimental": True,
        "is_demo": is_demo,
        "scope": scope,
        "reason": None,
        "label": "Experimental demonstration — not for automated procurement or regulatory reporting.",
        "model_name": "Trend + 7-day rolling mean blend",
        "baseline_name": "Trailing 7-day naive average",
        "requirements": {
            "minimum_days_required": min_days,
            "holdout_days": holdout_days,
            "unique_days_available": n_days,
            "horizon_days": horizon_days,
        },
        "metrics": {
            "model_mae_kg": model_mae,
            "baseline_mae_kg": base_mae,
            "model_rmse_kg": model_rmse,
            "baseline_rmse_kg": base_rmse,
            "model_mape_pct": model_mape,
            "baseline_mape_pct": base_mape,
            "beats_baseline": beats_baseline,
            "summary": (
                "The trend blend matched or outperformed the 7-day naive baseline on the chronological holdout."
                if beats_baseline
                else "The simple 7-day naive baseline outperformed the trend blend on the chronological holdout; prefer simple averages until more history is collected."
            ),
        },
        "caveats": [
            "Forecasting is an experimental demonstration using aggregate daily kg only.",
            "External factors (holidays, weather, campus breaks, events) are not modeled.",
            "Always combine projections with local operational judgment and human review.",
        ],
        "series": series,
    }
