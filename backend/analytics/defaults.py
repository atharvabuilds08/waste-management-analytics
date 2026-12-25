"""Default configurable workspace settings, definitions, and data dictionary."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

DEFAULT_LOCATION_TYPES = ["Residential", "Market", "Campus", "Park"]

DEFAULT_CATEGORIES = ["Dry", "Recyclable", "Wet"]

DEFAULT_UNIT_FACTORS: dict[str, float] = {
    "kg": 1.0,
    "g": 0.001,
    "tonne": 1000.0,
    "lb": 0.45359237,
}

# Accepted aliases mapped to canonical unit keys before lookup
UNIT_ALIASES: dict[str, str] = {
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "g": "g",
    "gm": "g",
    "gms": "g",
    "gram": "g",
    "grams": "g",
    "tonne": "tonne",
    "tonnes": "tonne",
    "metric ton": "tonne",
    "metric tons": "tonne",
    "t": "tonne",
    "mt": "tonne",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
}

DEFAULT_SEGREGATION_VALUES = ["Segregated", "Not Segregated"]

DEFAULT_THRESHOLDS: dict[str, float] = {
    "min_segregation_rate_pct": 65.0,
    "min_completeness_pct": 90.0,
    "min_collected_rate_pct": 85.0,
    "suspect_daily_location_kg": 1200.0,
    "high_daily_avg_kg": 180.0,
    "forecast_min_days": 28.0,
    "forecast_holdout_days": 7.0,
    "forecast_horizon_days": 14.0,
}

DEFAULT_ACCOUNT_POLICY: dict[str, Any] = {
    "account_model": "personal",  # personal | organization (placeholder default)
    "allow_open_signup": True,
    "retention_policy": "until_deleted",
    "retention_note": "Records and chat history remain stored until deleted by the workspace owner.",
}

DEFAULT_SEGREGATION_DEFINITIONS = {
    "Segregated": "Waste separated at source into Dry, Recyclable, or Wet streams prior to collection (placeholder — confirm with data owner).",
    "Not Segregated": "Mixed or contaminated waste not separated into approved streams before collection (placeholder — confirm with data owner).",
    "collection_timestamp_rule": "Time recorded in 24-hour HH:MM local time when the bin or site was cleared (placeholder — confirm with data owner).",
    "dry_recyclable_rule": "When 'Recyclable counted within Dry' is ON, Recyclable rows are treated as a sub-category of Dry for comparable Dry-vs-Wet totals so weights are never double counted (placeholder — confirm with data owner).",
}


def default_workspace_settings() -> dict[str, Any]:
    return deepcopy(
        {
            "location_types": DEFAULT_LOCATION_TYPES,
            "categories": DEFAULT_CATEGORIES,
            "unit_factors": DEFAULT_UNIT_FACTORS,
            "segregation_values": DEFAULT_SEGREGATION_VALUES,
            "recyclable_within_dry": True,
            "thresholds": DEFAULT_THRESHOLDS,
            "segregation_definitions": DEFAULT_SEGREGATION_DEFINITIONS,
            "account_policy": DEFAULT_ACCOUNT_POLICY,
        }
    )


def default_dataset_metadata(is_demo: bool = False) -> dict[str, Any]:
    if is_demo:
        return {
            "source": "Synthetic demonstration generator (deterministic seed)",
            "collection_period": "Trailing 180 days (rolling)",
            "locations": "Residential (4 sites), Market (3 sites), Campus (3 sites), Park (2 sites)",
            "category_definitions": "Dry, Recyclable (counted within Dry by default), Wet — placeholder defaults",
            "units": "kg (1), g (0.001), tonne (1000), lb (0.45359237)",
            "data_owner": "Demo Workspace (synthetic — not real operational data)",
            "is_synthetic": True,
        }
    return {
        "source": "User-uploaded records (placeholder — update in Data Hub)",
        "collection_period": "Not yet confirmed",
        "locations": "Residential, Market, Campus, Park (editable)",
        "category_definitions": "Dry, Recyclable (counted within Dry by default), Wet — confirm with data owner",
        "units": "kg (1), g (0.001), tonne (1000), lb (0.45359237)",
        "data_owner": "Workspace owner (confirm with organization)",
        "is_synthetic": False,
    }


DATA_DICTIONARY = [
    {
        "term": "Segregation Status",
        "status": "Confirm with data owner",
        "definition": "Indicates whether a waste load was separated at source ('Segregated') or mixed/contaminated ('Not Segregated'). Blank or unrecognized entries are flagged in Data Quality and excluded from the segregation-rate denominator.",
        "allowed_values": "Segregated | Not Segregated",
    },
    {
        "term": "Collection Timestamps",
        "status": "Confirm with data owner",
        "definition": "Local date of measurement ('record_date') paired with optional 24-hour pickup time ('collection_time', HH:MM) when 'collected' is Yes. Used to inspect pickup coverage and timing windows, not automated route optimization.",
        "allowed_values": "YYYY-MM-DD and HH:MM (24h)",
    },
    {
        "term": "Relationship between Dry and Recyclable",
        "status": "Confirm with data owner",
        "definition": "When 'Recyclable within Dry' is enabled (default), Recyclable is reported as a subset of Dry in comparable Dry-vs-Wet totals so no kilogram is double counted. Disabling it treats Dry, Recyclable, and Wet as three disjoint streams.",
        "allowed_values": "Boolean setting (recyclable_within_dry)",
    },
]
