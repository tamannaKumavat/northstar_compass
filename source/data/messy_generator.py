"""
Messy data generator — takes clean projects and introduces realistic data quality issues.

Simulates what raw project data actually looks like when ingested from:
- PM spreadsheets (inconsistent formats, free-text numbers)
- Regional ERP exports (different date formats, missing fields)
- Manual data entry (typos, out-of-range values, duplicates)
"""

import copy
import random
from datetime import datetime

random.seed(99)

# Probability of each issue being injected per project
_ISSUE_RATES = {
    "missing_narrative":         0.15,
    "missing_actual_spend":      0.15,   # actual_spend_local missing (spend-to-date)
    "missing_forecast":          0.10,   # budget_forecast_local (EAC) missing — rule engine can't compute budget variance
    "missing_safety_incidents":  0.10,
    "string_currency_budget":    0.25,   # e.g. "USD 1,500,000" instead of 1500000
    "string_currency_spend":     0.15,   # same corruption on actual_spend_local
    "inconsistent_date_format":  0.30,   # mix of YYYY-MM-DD, DD/MM/YYYY, "Jan 15 2025"
    "wrong_region_name":         0.15,   # "ME" instead of "Middle East"
    "missing_rfi_response":      0.20,
    "stale_data_flag_missing":   0.15,   # days_since_last_update missing
    "duplicate_entry":           0.08,   # duplicate project injected
    "historical_score_oob":      0.12,   # score outside 1-10 (e.g. 0 or 11)
    "missing_headcount":         0.12,   # resource_actual_headcount missing — can't compute utilization
    "negative_schedule_days":    0.08,   # nonsensical negative value
}

_DATE_FORMATS = [
    lambda d: d,                                          # YYYY-MM-DD (correct)
    lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m/%Y"),
    lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%m-%d-%Y"),
    lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%b %d %Y"),
    lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%d %B %Y"),
]

_WRONG_REGION_NAMES = {
    "Middle East": ["ME", "middle_east", "Mid East", "MENA", "GCC"],
    "Europe":      ["EU", "europe", "EUR", "EMEA"],
    "North America": ["NA", "north_america", "N. America", "NOAM"],
}


def _coin(rate: float) -> bool:
    return random.random() < rate


def inject_issues(project: dict) -> tuple[dict, list[str]]:
    """Inject realistic data quality issues into a single project. Returns (messy_project, issues_list)."""
    p = copy.deepcopy(project)
    issues = []

    if _coin(_ISSUE_RATES["missing_narrative"]):
        p["pm_status_narrative"] = None
        issues.append("missing_narrative")

    if _coin(_ISSUE_RATES["missing_actual_spend"]):
        p["actual_spend_local"] = None
        issues.append("missing_actual_spend")

    if _coin(_ISSUE_RATES["missing_forecast"]):
        p["budget_forecast_local"] = None
        issues.append("missing_forecast")

    if _coin(_ISSUE_RATES["missing_safety_incidents"]):
        p["safety_incidents_this_quarter"] = None
        issues.append("missing_safety_incidents")

    if _coin(_ISSUE_RATES["string_currency_budget"]):
        currency = p.get("currency", "USD")
        raw = p["budget_local"]
        p["budget_local"] = f"{currency} {raw:,.0f}"
        issues.append("string_currency_budget")

    if _coin(_ISSUE_RATES["string_currency_spend"]) and p.get("actual_spend_local") is not None:
        currency = p.get("currency", "USD")
        raw = p["actual_spend_local"]
        p["actual_spend_local"] = f"{currency} {raw:,.0f}"
        issues.append("string_currency_spend")

    if _coin(_ISSUE_RATES["inconsistent_date_format"]):
        fmt = random.choice(_DATE_FORMATS[1:])
        try:
            p["schedule_planned_end"] = fmt(p["schedule_planned_end"])
            issues.append("inconsistent_date_format")
        except Exception:
            pass

    if _coin(_ISSUE_RATES["wrong_region_name"]):
        region = p.get("region", "")
        if region in _WRONG_REGION_NAMES:
            p["region"] = random.choice(_WRONG_REGION_NAMES[region])
            issues.append("wrong_region_name")

    if _coin(_ISSUE_RATES["missing_rfi_response"]):
        p["rfi_avg_response_days"] = None
        issues.append("missing_rfi_response")

    if _coin(_ISSUE_RATES["stale_data_flag_missing"]):
        p["days_since_last_update"] = None
        issues.append("stale_data_flag_missing")

    if _coin(_ISSUE_RATES["historical_score_oob"]):
        p["historical_scores"] = [
            random.choice([0, 11, -1, 15]),
            random.choice([0, 11, -1, 15]),
        ]
        issues.append("historical_score_oob")

    if _coin(_ISSUE_RATES["missing_headcount"]):
        p["resource_actual_headcount"] = None
        issues.append("missing_headcount")

    if _coin(_ISSUE_RATES["negative_schedule_days"]):
        p["schedule_variance_days"] = -999
        issues.append("negative_schedule_days")

    p["_raw_issues"] = issues
    return p, issues


def generate_messy_projects(clean_projects: list[dict]) -> list[dict]:
    """Inject issues into all clean projects and optionally add duplicates."""
    messy = []
    duplicates_added = []

    for project in clean_projects:
        p, issues = inject_issues(project)
        messy.append(p)

        # Randomly duplicate some projects (simulates double-export from ERP)
        if _coin(_ISSUE_RATES["duplicate_entry"]):
            dup = copy.deepcopy(p)
            dup["_raw_issues"] = (dup.get("_raw_issues") or []) + ["duplicate"]
            duplicates_added.append(dup["id"])
            messy.append(dup)

    if duplicates_added:
        # Shuffle so duplicates aren't obviously adjacent
        random.shuffle(messy)

    return messy
