"""Synthetic demo data generator (~6 months of daily records + deliberate flawed rows)."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

import pandas as pd

LOCATION_CATALOG: dict[str, list[str]] = {
    "Residential": ["Greenwood Heights", "Oakridge Block A", "Riverbend Flats", "Maple Court"],
    "Market": ["Central Farmers Market", "Station Bazaar", "Harbor Fish & Produce"],
    "Campus": ["North Engineering Quad", "Main Library Hub", "Student Dining Commons"],
    "Park": ["Lakeside Park East", "Botanical Promenade"],
}

BASE_DAILY_KG: dict[str, tuple[float, float]] = {
    "Residential": (82.0, 145.0),
    "Market": (195.0, 340.0),
    "Campus": (95.0, 185.0),
    "Park": (38.0, 88.0),
}

COLLECTION_WINDOWS: dict[str, list[str]] = {
    "Residential": ["06:30", "07:00", "07:30", "08:00"],
    "Market": ["05:30", "06:00", "17:30", "18:15"],
    "Campus": ["08:30", "09:15", "16:30", "17:00"],
    "Park": ["09:00", "10:30", "15:30"],
}


def generate_demo_records(
    days: int = 180,
    end_date: date | None = None,
    seed: int = 202604,
    include_flaws: bool = True,
) -> list[dict[str, Any]]:
    """Generate deterministic synthetic waste records across Residential, Market, Campus, and Park."""
    rng = random.Random(seed)
    final_day = end_date or date.today()
    start_day = final_day - timedelta(days=days - 1)

    rows: list[dict[str, Any]] = []
    unit_choices = ["kg", "kg", "kg", "kg", "kg", "g", "lb", "tonne"]
    category_weights = {
        "Residential": [("Wet", 0.48), ("Dry", 0.30), ("Recyclable", 0.22)],
        "Market": [("Wet", 0.62), ("Dry", 0.23), ("Recyclable", 0.15)],
        "Campus": [("Dry", 0.34), ("Recyclable", 0.36), ("Wet", 0.30)],
        "Park": [("Dry", 0.42), ("Wet", 0.35), ("Recyclable", 0.23)],
    }
    seg_prob = {
        "Residential": 0.68,
        "Market": 0.56,
        "Campus": 0.78,
        "Park": 0.61,
    }
    collect_prob = {
        "Residential": 0.92,
        "Market": 0.95,
        "Campus": 0.90,
        "Park": 0.80,
    }

    for day_offset in range(days):
        current = start_day + timedelta(days=day_offset)
        weekday = current.weekday()
        weekend_mult = 1.18 if weekday >= 5 else 1.0
        trend_mult = 1.0 + (day_offset / max(days, 1)) * 0.06  # subtle seasonal rise

        for loc_type, sites in LOCATION_CATALOG.items():
            # Sample 1-2 sites per location type each day to keep row volume brisk & realistic
            site = sites[(day_offset + hash(loc_type)) % len(sites)]
            # Market peaks on weekends, Campus dips on weekends
            type_mult = weekend_mult
            if loc_type == "Campus" and weekday >= 5:
                type_mult = 0.58
            elif loc_type == "Park" and weekday >= 5:
                type_mult = 1.42
            elif loc_type == "Market" and weekday >= 5:
                type_mult = 1.32

            low, high = BASE_DAILY_KG[loc_type]
            daily_total_kg = rng.uniform(low, high) * type_mult * trend_mult

            # Produce 2 category rows per location/day
            cats = category_weights[loc_type]
            chosen_cats = [cats[0][0], cats[1][0]] if day_offset % 2 == 0 else [cats[0][0], cats[2][0]]

            for idx, cat in enumerate(chosen_cats):
                share = rng.uniform(0.36, 0.64) if idx == 0 else rng.uniform(0.28, 0.52)
                qty_kg = round(max(6.0, daily_total_kg * share), 2)

                unit = rng.choice(unit_choices)
                if unit == "g":
                    quantity = round(qty_kg * 1000.0, 1)
                elif unit == "lb":
                    quantity = round(qty_kg / 0.45359237, 2)
                elif unit == "tonne":
                    quantity = round(qty_kg / 1000.0, 4)
                else:
                    quantity = qty_kg

                # Gentle upward segregation improvement in recent months
                seg_chance = min(0.92, seg_prob[loc_type] + (day_offset / max(days, 1)) * 0.12)
                segregated = "Segregated" if rng.random() < seg_chance else "Not Segregated"
                collected = rng.random() < collect_prob[loc_type]
                col_time = rng.choice(COLLECTION_WINDOWS[loc_type]) if collected else ""

                rows.append(
                    {
                        "record_date": current.isoformat(),
                        "location_type": loc_type,
                        "location_name": site,
                        "category": cat,
                        "quantity": quantity,
                        "unit": unit,
                        "segregation_status": segregated,
                        "collected": "Yes" if collected else "No",
                        "collection_time": col_time,
                        "notes": "Synthetic demonstration record",
                    }
                )

    if include_flaws:
        # Inject realistic flawed rows spread across recent & mid dates for Data Quality demos
        d1 = (final_day - timedelta(days=2)).isoformat()
        d2 = (final_day - timedelta(days=5)).isoformat()
        d3 = (final_day - timedelta(days=9)).isoformat()
        d4 = (final_day - timedelta(days=14)).isoformat()
        d5 = (final_day - timedelta(days=20)).isoformat()
        d6 = (final_day - timedelta(days=33)).isoformat()
        d7 = (final_day - timedelta(days=41)).isoformat()

        flawed = [
            {
                "record_date": d1,
                "location_type": "Market",
                "location_name": "Central Farmers Market",
                "category": "Wet",
                "quantity": 18.5,
                "unit": "bucket",  # unknown unit
                "segregation_status": "Not Segregated",
                "collected": "Yes",
                "collection_time": "06:45",
                "notes": "Synthetic flaw: unknown unit 'bucket'",
            },
            {
                "record_date": d2,
                "location_type": "Campus",
                "location_name": "Main Library Hub",
                "category": "Dry",
                "quantity": 64.0,
                "unit": "kg",
                "segregation_status": "",  # missing segregation status
                "collected": "Yes",
                "collection_time": "09:10",
                "notes": "Synthetic flaw: missing segregation status",
            },
            {
                "record_date": d3,
                "location_type": "Residential",
                "location_name": "Greenwood Heights",
                "category": "Dry",
                "quantity": -24.5,  # negative quantity
                "unit": "kg",
                "segregation_status": "Segregated",
                "collected": "Yes",
                "collection_time": "07:20",
                "notes": "Synthetic flaw: negative quantity entry",
            },
            {
                "record_date": "not-a-date",  # unparseable date
                "location_type": "Park",
                "location_name": "Lakeside Park East",
                "category": "Wet",
                "quantity": 29.0,
                "unit": "kg",
                "segregation_status": "Not Segregated",
                "collected": "No",
                "collection_time": "",
                "notes": "Synthetic flaw: unparseable date string",
            },
            {
                "record_date": d4,
                "location_type": "Residential",
                "location_name": "Maple Court",
                "category": "",  # missing category
                "quantity": 52.0,
                "unit": "kg",
                "segregation_status": "Segregated",
                "collected": "Yes",
                "collection_time": "07:50",
                "notes": "Synthetic flaw: missing waste category",
            },
            {
                "record_date": d5,
                "location_type": "Campus",
                "location_name": "North Engineering Quad",
                "category": "Recyclable",
                "quantity": 12.0,
                "unit": "bag",  # unknown unit
                "segregation_status": "",  # missing segregation status
                "collected": "Yes",
                "collection_time": "08:40",
                "notes": "Synthetic flaw: unknown unit and missing segregation",
            },
            {
                "record_date": d6,
                "location_type": "Market",
                "location_name": "Station Bazaar",
                "category": "Hazardous?",  # unknown category
                "quantity": 9.4,
                "unit": "kg",
                "segregation_status": "Not Segregated",
                "collected": "No",
                "collection_time": "",
                "notes": "Synthetic flaw: unconfigured category",
            },
            {
                "record_date": d7,
                "location_type": "Park",
                "location_name": "Botanical Promenade",
                "category": "Dry",
                "quantity": 1520.0,  # suspect high outlier
                "unit": "kg",
                "segregation_status": "Segregated",
                "collected": "Yes",
                "collection_time": "10:15",
                "notes": "Synthetic flaw: suspect extreme quantity outlier",
            },
        ]
        rows.extend(flawed)

    return rows


def generate_demo_dataframe(**kwargs: Any) -> pd.DataFrame:
    return pd.DataFrame(generate_demo_records(**kwargs))
