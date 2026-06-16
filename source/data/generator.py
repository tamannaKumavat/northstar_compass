"""Synthetic project data generator."""

import random
from datetime import datetime, timedelta

from source.config import (
    REGIONS, PROJECT_TYPES, PHASES, CITY_MAP, REPORTING_CADENCE,
    REGIONAL_BENCHMARKS, NARRATIVES, RISK_REGISTER_ENTRIES, HISTORICAL_PROJECTS,
)

# Reproducible generation
random.seed(42)

# Portfolio distribution: how many projects per health category
CATEGORY_DISTRIBUTION = {
    "healthy": 10,
    "hidden_trouble": 6,
    "troubled_but_explained": 5,
    "clearly_troubled": 9,
}

# Metric ranges per health category
_METRIC_PROFILES = {
    "healthy": {
        "budget_variance":               (-.03,  .08),
        "schedule_variance_days":        (-5,    12),
        "change_orders":                 (0,     2),
        "safety_incidents":              (0,     1),
        "resource_utilization":          (.78,   .90),
        "subcontractor_payment_delay":   (0,     5),
        "rfi_count":                     (3,     10),
        "rfi_avg_response_days":         (2.0,   5.0),
        "weather_delay_days":            (0,     3),
        "ground_truth_score":            (7,     9),
        "risk_levels":                   ("low", "low"),
    },
    "hidden_trouble": {
        "budget_variance":               (.02,   .09),
        "schedule_variance_days":        (0,     10),
        "change_orders":                 (1,     2),
        "safety_incidents":              (0,     1),
        "resource_utilization":          (.88,   .96),
        "subcontractor_payment_delay":   (3,     8),
        "rfi_count":                     (8,     18),
        "rfi_avg_response_days":         (3.0,   6.0),
        "weather_delay_days":            (0,     5),
        "ground_truth_score":            (4,     5),
        "risk_levels":                   ("medium", "high"),
    },
    "troubled_but_explained": {
        "budget_variance":               (.15,   .28),
        "schedule_variance_days":        (12,    25),
        "change_orders":                 (3,     6),
        "safety_incidents":              (2,     4),
        "resource_utilization":          (.65,   .78),
        "subcontractor_payment_delay":   (0,     5),
        "rfi_count":                     (5,     12),
        "rfi_avg_response_days":         (3.0,   5.0),
        "weather_delay_days":            (2,     8),
        "ground_truth_score":            (6,     8),
        "risk_levels":                   ("low", "low"),
    },
    "clearly_troubled": {
        "budget_variance":               (.15,   .35),
        "schedule_variance_days":        (15,    45),
        "change_orders":                 (3,     7),
        "safety_incidents":              (2,     5),
        "resource_utilization":          (.55,   .75),
        "subcontractor_payment_delay":   (10,    25),
        "rfi_count":                     (15,    30),
        "rfi_avg_response_days":         (6.0,   14.0),
        "weather_delay_days":            (5,     15),
        "ground_truth_score":            (2,     4),
        "risk_levels":                   ("high", "medium"),
    },
}


def generate_project(project_id: int, health_category: str) -> dict:
    """Generate a single synthetic project for the given health category."""
    if health_category not in _METRIC_PROFILES:
        raise ValueError(f"Unknown category: {health_category!r}. Choose from {list(_METRIC_PROFILES)}")

    p = _METRIC_PROFILES[health_category]
    region_name = random.choice(list(REGIONS))
    region = REGIONS[region_name]

    budget_local = round(random.uniform(50_000_000, 500_000_000), -5)
    budget_variance = round(random.uniform(*p["budget_variance"]), 3)
    resource_utilization = round(random.uniform(*p["resource_utilization"]), 2)
    change_orders = random.randint(*p["change_orders"])
    ground_truth = random.randint(*p["ground_truth_score"])

    city = random.choice(CITY_MAP[region_name])
    project_type = random.choice(PROJECT_TYPES)
    phase = random.choice(PHASES)

    start_date = datetime.now() - timedelta(days=random.randint(90, 540))
    expected_end = start_date + timedelta(days=random.randint(365, 1095))

    prev_prev = max(1, min(10, ground_truth + random.randint(-1, 1)))
    prev = max(1, min(10, ground_truth + random.randint(-1, 1)))

    risk_low, risk_high = p["risk_levels"]
    risk_entries = (
        random.sample(RISK_REGISTER_ENTRIES[risk_low], min(2, len(RISK_REGISTER_ENTRIES[risk_low])))
        + (random.sample(RISK_REGISTER_ENTRIES[risk_high], 1) if risk_low != risk_high else [])
    )

    troubled_statuses = ["clearly_troubled", "hidden_trouble"]
    permit_status = (
        random.choice(["On Track", "On Track", "Delayed", "At Risk"])
        if health_category in troubled_statuses
        else "On Track"
    )

    days_stale = (
        random.randint(14, 35)
        if health_category == "clearly_troubled" and random.random() > 0.6
        else random.randint(1, 7)
    )

    planned_headcount = random.randint(80, 400)

    project = {
        "id": f"NIG-{region['code']}-{project_id:03d}",
        "name": f"{city} {project_type}",
        "region": region_name,
        "city": city,
        "project_type": project_type,
        "phase": phase,
        "currency": region["currency"],
        "fx_to_usd": region["fx_to_usd"],
        "budget_local": budget_local,
        "actual_spend_local": round(budget_local * (0.4 + random.uniform(0, 0.3)), -4),
        "budget_forecast_local": round(budget_local * (1 + budget_variance), -4),
        "schedule_planned_end": expected_end.strftime("%Y-%m-%d"),
        "schedule_variance_days": random.randint(*p["schedule_variance_days"]),
        "schedule_variance_reported_as": "days" if region_name != "Europe" else "percentage",
        "change_orders_this_quarter": change_orders,
        "change_order_total_value_local": round(budget_local * 0.01 * change_orders * random.uniform(0.5, 2.0), -3),
        "safety_incidents_this_quarter": random.randint(*p["safety_incidents"]),
        "resource_planned_headcount": planned_headcount,
        "resource_actual_headcount": int(planned_headcount * resource_utilization),
        "subcontractor_payment_delay_avg_days": random.randint(*p["subcontractor_payment_delay"]),
        "rfi_count_this_quarter": random.randint(*p["rfi_count"]),
        "rfi_avg_response_days": round(random.uniform(*p["rfi_avg_response_days"]), 1),
        "weather_delay_days_this_quarter": random.randint(*p["weather_delay_days"]),
        "permit_status": permit_status,
        "pm_status_narrative": random.choice(NARRATIVES[health_category]),
        "risk_register_entries": risk_entries,
        "reporting_cadence": REPORTING_CADENCE[region_name],
        "days_since_last_update": days_stale,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "health_category": health_category,
        "ground_truth_score": ground_truth,
        "historical_scores": [prev_prev, prev],
        "regional_benchmarks": REGIONAL_BENCHMARKS[region_name],
    }
    return project


def generate_all_projects() -> list[dict]:
    """Generate the full portfolio using the configured category distribution."""
    categories = []
    for category, count in CATEGORY_DISTRIBUTION.items():
        categories.extend([category] * count)
    random.shuffle(categories)

    return [generate_project(i + 1, cat) for i, cat in enumerate(categories)]


def generate_historical_projects() -> list[dict]:
    """Return the historical completed project reference set."""
    return HISTORICAL_PROJECTS
