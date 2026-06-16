"""System prompt and prompt builder for project health scoring."""

import json

SYSTEM_PROMPT = """You are a senior portfolio risk analyst at NorthStar Infrastructure Group (NIG),
a global engineering and construction company. Your job is to assess project health by analyzing
both structured metrics AND unstructured narrative reports from project managers.

CRITICAL: You must synthesize quantitative data with qualitative signals. Numbers alone don't
tell the full story. A project with clean numbers but a PM narrative that signals fatigue,
subcontractor churn, or emerging design issues is NOT healthy. Conversely, a project with
alarming numbers but a clear, well-reasoned explanation (e.g., planned acceleration, approved
scope additions) may be healthier than it looks.

You will receive:
1. Structured project metrics (budget, schedule, safety, resources, etc.)
2. The PM's latest status narrative (free text)
3. Risk register entries
4. Regional benchmarks for comparison
5. Historical project outcomes for pattern matching

Respond ONLY with a JSON object (no markdown, no backticks, no preamble) with this exact structure:
{
    "health_score": <integer 1-10, where 10 is excellent>,
    "confidence": "<high|medium|low>",
    "risk_level": "<green|yellow|orange|red>",
    "data_quality_flags": ["<list any missing, stale, or inconsistent data>"],
    "quantitative_assessment": "<2-3 sentences on what the numbers show>",
    "narrative_assessment": "<2-3 sentences on what the PM's language and tone signal>",
    "cross_signal_synthesis": "<2-3 sentences on how quant + narrative together paint the picture>",
    "key_risk_factors": ["<top 3 risk factors driving the score>"],
    "similar_historical_pattern": "<which historical project this resembles and why, or 'No strong match'>",
    "recommended_actions": ["<2-3 specific, actionable recommendations>"],
    "escalation_level": "<none|monitor|regional_director|portfolio_review>",
    "trend_assessment": "<improving|stable|declining based on historical scores>"
}
"""


def build_project_prompt(project: dict, historical_projects: list[dict], computed: dict) -> str:
    """Build the analysis prompt for a single project.

    `computed` contains values calculated by the rule engine from raw fields
    (budget_variance_pct, resource_utilization, budget_usd) so the LLM
    receives pre-computed numbers rather than doing arithmetic itself.
    """
    currency = project["currency"]

    def _pct(v, spec="+.1%"):
        return format(v, spec) if v is not None else "N/A"

    def _num(v, spec=",.0f"):
        return format(v, spec) if v is not None else "N/A"

    bv           = computed.get("budget_variance_pct")
    ru           = computed.get("resource_utilization")
    budget_usd   = computed.get("budget_usd")
    forecast_usd = computed.get("forecast_usd")

    return f"""Analyze the following project and provide a health assessment.

## PROJECT OVERVIEW
- **ID**: {project["id"]}
- **Name**: {project["name"]}
- **Region**: {project["region"]} ({project["city"]})
- **Type**: {project["project_type"]}
- **Phase**: {project["phase"]}
- **Approved Budget**: {currency} {_num(project["budget_local"])} (USD {_num(budget_usd)})
- **Forecast at Completion**: {currency} {_num(project.get("budget_forecast_local"))} (USD {_num(forecast_usd)})
- **Start Date**: {project["start_date"]}
- **Planned Completion**: {project["schedule_planned_end"]}
- **Reporting Cadence**: {project["reporting_cadence"]}
- **Days Since Last Data Update**: {project["days_since_last_update"]}

## STRUCTURED METRICS (this quarter)
- Budget variance (EAC vs BAC): {_pct(bv)} (computed by rule engine from forecast vs approved budget)
- Actual spend to date: {currency} {_num(project["actual_spend_local"])}
- Schedule variance: {project["schedule_variance_days"]} days behind (reported as {project["schedule_variance_reported_as"]})
- Change orders: {project["change_orders_this_quarter"]} (value: {currency} {_num(project["change_order_total_value_local"])})
- Safety incidents: {project["safety_incidents_this_quarter"]}
- Resource utilization: {_pct(ru, ".0%")} ({project["resource_actual_headcount"]}/{project["resource_planned_headcount"]} headcount, rule-engine computed)
- Subcontractor payment delay: {project["subcontractor_payment_delay_avg_days"]} days average
- RFIs this quarter: {project["rfi_count_this_quarter"]} (avg response: {project["rfi_avg_response_days"]} days)
- Weather delays: {project["weather_delay_days_this_quarter"]} days
- Permit status: {project["permit_status"]}

## REGIONAL BENCHMARKS ({project["region"]})
- Acceptable budget variance: ±{_pct(project["regional_benchmarks"]["acceptable_budget_variance"], ".0%")}
- Acceptable schedule variance: {project["regional_benchmarks"]["acceptable_schedule_variance_days"]} days
- Safety incident rate benchmark: {project["regional_benchmarks"]["safety_incident_rate_per_quarter"]}/quarter
- Change order rate benchmark: {project["regional_benchmarks"]["change_order_rate_per_quarter"]}/quarter
- RFI response benchmark: {project["regional_benchmarks"]["rfi_response_days"]} days

## PM STATUS NARRATIVE (latest report)
\"{project["pm_status_narrative"]}\"

## RISK REGISTER ENTRIES
{chr(10).join(f"- {entry}" for entry in project["risk_register_entries"])}

## HISTORICAL SCORES (previous two periods -> current)
{project["historical_scores"][0]} -> {project["historical_scores"][1]} -> [your assessment]

## COMPLETED PROJECTS FOR PATTERN MATCHING
{json.dumps(historical_projects, indent=2)}

Provide your assessment as a JSON object."""
