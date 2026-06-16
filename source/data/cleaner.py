"""
Data cleaning pipeline - validates, normalizes, and flags raw project data.

Each project passes through:
  1. Deduplication
  2. Field normalization (dates, currencies, region names)
  3. Range validation
  4. Missing value imputation / flagging
  5. Quality score assignment

Outputs CleaningResult with cleaned projects + a per-field audit report.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from source.config import REGIONAL_BENCHMARKS

# --- Canonical region name lookup ---
_REGION_ALIASES = {
    # Middle East
    "me": "Middle East", "mid east": "Middle East", "mena": "Middle East",
    "gcc": "Middle East", "middle_east": "Middle East",
    # Europe
    "eu": "Europe", "emea": "Europe", "eur": "Europe", "europe": "Europe",
    # North America
    "na": "North America", "north_america": "North America",
    "n. america": "North America", "noam": "North America",
}

_DATE_PATTERNS = [
    ("%Y-%m-%d",  r"^\d{4}-\d{2}-\d{2}$"),
    ("%d/%m/%Y",  r"^\d{2}/\d{2}/\d{4}$"),
    ("%m-%d-%Y",  r"^\d{2}-\d{2}-\d{4}$"),
    ("%b %d %Y",  r"^[A-Za-z]{3} \d{2} \d{4}$"),
    ("%d %B %Y",  r"^\d{2} [A-Za-z]+ \d{4}$"),
]

_CURRENCY_RE = re.compile(r"[A-Z]{3}\s*([\d,]+\.?\d*)")


@dataclass
class ProjectIssue:
    field: str
    issue_type: str   # "missing" | "invalid" | "out_of_range" | "normalized" | "duplicate"
    original_value: Any
    resolved_value: Any
    action: str       # "imputed" | "flagged" | "dropped" | "normalized"


@dataclass
class CleaningResult:
    cleaned: list[dict] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)
    audit: dict = field(default_factory=dict)  # project_id -> list[ProjectIssue]

    def summary(self) -> dict:
        all_issues = [i for issues in self.audit.values() for i in issues]
        by_type = {}
        for issue in all_issues:
            by_type.setdefault(issue.issue_type, 0)
            by_type[issue.issue_type] += 1
        return {
            "total_raw": len(self.cleaned) + len(self.dropped),
            "accepted": len(self.cleaned),
            "dropped": len(self.dropped),
            "total_issues_found": len(all_issues),
            "issues_by_type": by_type,
            "projects_with_issues": sum(1 for v in self.audit.values() if v),
        }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _parse_date(value: str) -> str | None:
    """Try all known date formats; return YYYY-MM-DD or None."""
    if not value:
        return None
    for fmt, pattern in _DATE_PATTERNS:
        if re.match(pattern, value.strip()):
            try:
                return datetime.strptime(value.strip(), fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def _parse_currency_string(value) -> float | None:
    """Convert 'USD 1,500,000' or '1500000.0' to a float."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        m = _CURRENCY_RE.search(value)
        if m:
            return float(m.group(1).replace(",", ""))
        try:
            return float(value.replace(",", ""))
        except ValueError:
            return None
    return None


def _normalize_region(value: str) -> str | None:
    if not value:
        return None
    canonical = _REGION_ALIASES.get(value.strip().lower())
    if canonical:
        return canonical
    # Already canonical
    if value in REGIONAL_BENCHMARKS:
        return value
    return None


# ---------------------------------------------------------------------------
# Cleaning steps
# ---------------------------------------------------------------------------

def _deduplicate(projects: list[dict]) -> tuple[list[dict], list[dict]]:
    """Remove duplicate project IDs, keeping the first occurrence."""
    seen = set()
    unique, dupes = [], []
    for p in projects:
        pid = p.get("id")
        if pid in seen:
            dupes.append(p)
        else:
            seen.add(pid)
            unique.append(p)
    return unique, dupes


def _clean_project(raw: dict) -> tuple[dict, list[ProjectIssue]]:
    """Clean a single project. Returns (cleaned_project, issues)."""
    p = dict(raw)
    issues: list[ProjectIssue] = []

    # Remove internal messy-generator tracking field
    p.pop("_raw_issues", None)

    def record(fld, issue_type, original, resolved, action):
        issues.append(ProjectIssue(fld, issue_type, original, resolved, action))
        return resolved

    # --- Region ---
    region_raw = p.get("region")
    region_clean = _normalize_region(str(region_raw)) if region_raw else None
    if region_clean != region_raw:
        p["region"] = record("region", "normalized", region_raw, region_clean, "normalized")
    if not p["region"]:
        p["region"] = record("region", "missing", region_raw, "Unknown", "flagged")

    # Attach regional benchmarks if missing or mismatched
    if p["region"] in REGIONAL_BENCHMARKS and (
        not p.get("regional_benchmarks") or p["region"] != region_raw
    ):
        p["regional_benchmarks"] = REGIONAL_BENCHMARKS[p["region"]]

    # --- Budget local (may be a string like "USD 1,500,000") ---
    budget_raw = p.get("budget_local")
    budget_clean = _parse_currency_string(budget_raw)
    if budget_clean is None:
        p["budget_local"] = record("budget_local", "missing", budget_raw, 0.0, "imputed_zero")
    elif budget_clean != budget_raw:
        p["budget_local"] = record("budget_local", "normalized", budget_raw, budget_clean, "normalized")
    else:
        p["budget_local"] = budget_clean

    # --- Actual spend to date (raw measurement) ---
    spend_raw = p.get("actual_spend_local")
    spend_clean = _parse_currency_string(spend_raw)
    if spend_clean is None:
        p["actual_spend_local"] = record("actual_spend_local", "missing", spend_raw, None, "flagged")
    elif spend_clean != spend_raw:
        p["actual_spend_local"] = record("actual_spend_local", "normalized", spend_raw, spend_clean, "normalized")
    else:
        p["actual_spend_local"] = spend_clean

    # --- Forecast at completion (rule engine computes budget variance from this vs budget_local) ---
    forecast_raw = p.get("budget_forecast_local")
    forecast_clean = _parse_currency_string(forecast_raw)
    if forecast_clean is None:
        p["budget_forecast_local"] = record("budget_forecast_local", "missing", forecast_raw, None, "flagged")
    elif forecast_clean != forecast_raw:
        p["budget_forecast_local"] = record("budget_forecast_local", "normalized", forecast_raw, forecast_clean, "normalized")
    else:
        p["budget_forecast_local"] = forecast_clean

    # --- Schedule planned end date ---
    date_raw = p.get("schedule_planned_end")
    date_clean = _parse_date(str(date_raw)) if date_raw else None
    if date_clean and date_clean != date_raw:
        p["schedule_planned_end"] = record("schedule_planned_end", "normalized", date_raw, date_clean, "normalized")
    elif not date_clean:
        p["schedule_planned_end"] = record("schedule_planned_end", "invalid", date_raw, None, "flagged")

    # --- Schedule variance days ---
    svd = p.get("schedule_variance_days")
    if isinstance(svd, int) and svd < -90:
        p["schedule_variance_days"] = record("schedule_variance_days", "out_of_range", svd, None, "flagged")

    # --- Safety incidents ---
    si = p.get("safety_incidents_this_quarter")
    if si is None:
        p["safety_incidents_this_quarter"] = record("safety_incidents_this_quarter", "missing", None, 0, "imputed_zero")

    # --- PM narrative ---
    narrative = p.get("pm_status_narrative")
    if not narrative:
        p["pm_status_narrative"] = record("pm_status_narrative", "missing", narrative, "[No narrative provided]", "flagged")

    # --- RFI response days ---
    rfi_resp = p.get("rfi_avg_response_days")
    if rfi_resp is None:
        # Impute from regional benchmark
        benchmark_rfi = (p.get("regional_benchmarks") or {}).get("rfi_response_days", 5)
        p["rfi_avg_response_days"] = record("rfi_avg_response_days", "missing", None, benchmark_rfi, "imputed_benchmark")

    # --- Days since last update ---
    dsu = p.get("days_since_last_update")
    if dsu is None:
        p["days_since_last_update"] = record("days_since_last_update", "missing", None, 99, "imputed_stale")

    # --- Historical scores ---
    hs = p.get("historical_scores", [])
    cleaned_hs = []
    for s in hs:
        if isinstance(s, int) and 1 <= s <= 10:
            cleaned_hs.append(s)
        else:
            record("historical_scores", "out_of_range", s, None, "dropped_value")
    if len(cleaned_hs) < len(hs):
        p["historical_scores"] = cleaned_hs if cleaned_hs else [5, 5]

    # --- Headcount (raw inputs — rule engine computes utilization from these) ---
    actual_hc = p.get("resource_actual_headcount")
    planned_hc = p.get("resource_planned_headcount")
    if actual_hc is None:
        record("resource_actual_headcount", "missing", None, None, "flagged")
    elif not isinstance(actual_hc, int) or actual_hc < 0:
        p["resource_actual_headcount"] = record("resource_actual_headcount", "out_of_range", actual_hc, None, "flagged")
    if planned_hc is None or planned_hc <= 0:
        record("resource_planned_headcount", "missing", planned_hc, None, "flagged")

    return p, issues


def _is_droppable(project: dict, issues: list[ProjectIssue]) -> str | None:
    """Return a reason string if the project should be dropped, else None."""
    if not project.get("id"):
        return "missing_id"
    if not project.get("name"):
        return "missing_name"
    # Drop if budget is 0 and was flagged (not just imputed from a real 0)
    if project.get("budget_local") == 0.0:
        flagged_budget = any(i.field == "budget_local" and i.action == "imputed_zero" for i in issues)
        if flagged_budget:
            return "unresolvable_budget"
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def clean_projects(raw_projects: list[dict]) -> CleaningResult:
    """Run the full cleaning pipeline on a list of raw projects."""
    result = CleaningResult()

    # Step 1: Deduplication
    unique, dupes = _deduplicate(raw_projects)
    for d in dupes:
        result.dropped.append(d)
        result.audit.setdefault(d.get("id", "unknown"), []).append(
            ProjectIssue("id", "duplicate", d.get("id"), None, "dropped")
        )

    # Steps 2-5: Field cleaning per project
    for raw in unique:
        cleaned, issues = _clean_project(raw)
        pid = cleaned.get("id", "unknown")
        result.audit[pid] = issues

        drop_reason = _is_droppable(cleaned, issues)
        if drop_reason:
            cleaned["_drop_reason"] = drop_reason
            result.dropped.append(cleaned)
        else:
            result.cleaned.append(cleaned)

    return result


def generate_cleaning_report(result: CleaningResult) -> str:
    """Generate a human-readable cleaning report."""
    s = result.summary()
    lines = [
        "=" * 60,
        "DATA CLEANING REPORT",
        f"Generated: {datetime.now().isoformat()}",
        "=" * 60,
        f"\nINPUT / OUTPUT",
        f"  Raw records:          {s['total_raw']}",
        f"  Accepted (cleaned):   {s['accepted']}",
        f"  Dropped:              {s['dropped']}",
        f"  Projects with issues: {s['projects_with_issues']}",
        f"  Total issues found:   {s['total_issues_found']}",
        f"\nISSUES BY TYPE",
    ]
    for issue_type, count in sorted(s["issues_by_type"].items(), key=lambda x: -x[1]):
        lines.append(f"  {issue_type:<35} {count}")

    lines.append("\nPER-PROJECT AUDIT (issues only)")
    for pid, issues in result.audit.items():
        if issues:
            lines.append(f"\n  {pid}")
            for i in issues:
                orig = str(i.original_value)[:40]
                resolved = str(i.resolved_value)[:40]
                lines.append(f"    [{i.issue_type}] {i.field}: {orig!r} -> {resolved!r} ({i.action})")

    if result.dropped:
        lines.append("\nDROPPED RECORDS")
        for p in result.dropped:
            reason = p.get("_drop_reason", "duplicate")
            lines.append(f"  {p.get('id', 'unknown')} - {reason}")

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)
