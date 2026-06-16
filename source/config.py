"""Central configuration — all settings and static reference data live here."""

import os
from dotenv import load_dotenv

# Resolve paths relative to this file so commands work from any working directory
_PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))   # .../source/
_PROJECT_ROOT = os.path.dirname(_PACKAGE_DIR)               # .../northstar_compass/

load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))

# AI Model — loaded from .env
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
MODEL = os.environ.get("MODEL", "llama-3.3-70b-versatile")
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "1500"))
REQUEST_DELAY_SECONDS = float(os.environ.get("REQUEST_DELAY_SECONDS", "0.5"))


# Data Paths — absolute so they work regardless of working directory
DATA_DIR            = os.path.join(_PROJECT_ROOT, "data")
LOG_DIR             = os.path.join(_PROJECT_ROOT, "data", "logs")
RAW_PROJECTS_PATH   = os.path.join(_PROJECT_ROOT, "data", "raw_projects.json")
PROJECTS_PATH       = os.path.join(_PROJECT_ROOT, "data", "projects.json")
HISTORICAL_PATH     = os.path.join(_PROJECT_ROOT, "data", "historical_projects.json")
SCORED_PATH         = os.path.join(_PROJECT_ROOT, "data", "scored_projects.json")
EVAL_METRICS_PATH   = os.path.join(_PROJECT_ROOT, "data", "eval_metrics.json")
EVAL_REPORT_PATH    = os.path.join(_PROJECT_ROOT, "data", "eval_report.txt")
FEEDBACK_PATH       = os.path.join(_PROJECT_ROOT, "data", "feedback.json")
SCORING_LOG_PATH    = os.path.join(_PROJECT_ROOT, "data", "logs", "scoring_log.jsonl")
CLEANING_REPORT_PATH = os.path.join(_PROJECT_ROOT, "data", "cleaning_report.txt")
DRIFT_SIMULATION_PATH = os.path.join(_PROJECT_ROOT, "data", "drift_simulation.json")

# Reference Data — regions, project types, phases
REGIONS = {
    "North America": {"currency": "USD", "fx_to_usd": 1.0,   "code": "NA"},
    "Europe":        {"currency": "EUR", "fx_to_usd": 1.08,  "code": "EU"},
    "Middle East":   {"currency": "SAR", "fx_to_usd": 0.267, "code": "ME"},
}

PROJECT_TYPES = [
    "Highway Construction", "Commercial Building", "Bridge Rehabilitation",
    "Water Treatment Plant", "Rail Extension", "Airport Terminal",
    "Residential Complex", "Industrial Facility", "Power Substation",
    "Pipeline Installation",
]

PHASES = [
    "Planning", "Design", "Early Construction",
    "Mid Construction", "Late Construction", "Commissioning",
]

CITY_MAP = {
    "North America": ["Houston", "Denver", "Toronto", "Chicago", "Phoenix", "Atlanta", "Seattle", "Miami", "Dallas", "Vancouver"],
    "Europe":        ["London", "Munich", "Amsterdam", "Madrid", "Stockholm", "Milan", "Paris", "Dublin", "Zurich", "Warsaw"],
    "Middle East":   ["Dubai", "Riyadh", "Abu Dhabi", "Doha", "Jeddah", "Muscat", "Kuwait City", "Manama", "Sharjah", "Dammam"],
}

REPORTING_CADENCE = {
    "North America": "weekly",
    "Europe":        "bi-weekly",
    "Middle East":   "monthly",
}

# Regional Benchmarks — acceptable thresholds per region
REGIONAL_BENCHMARKS = {
    "North America": {
        "acceptable_budget_variance": 0.10,
        "acceptable_schedule_variance_days": 20,
        "safety_incident_rate_per_quarter": 1.5,
        "change_order_rate_per_quarter": 2.0,
        "rfi_response_days": 5,
    },
    "Europe": {
        "acceptable_budget_variance": 0.08,
        "acceptable_schedule_variance_days": 15,
        "safety_incident_rate_per_quarter": 1.0,
        "change_order_rate_per_quarter": 1.5,
        "rfi_response_days": 4,
    },
    "Middle East": {
        "acceptable_budget_variance": 0.15,
        "acceptable_schedule_variance_days": 30,
        "safety_incident_rate_per_quarter": 2.0,
        "change_order_rate_per_quarter": 3.0,
        "rfi_response_days": 7,
    },
}

# Narrative Templates — designed to test "AI catches what numbers miss"
NARRATIVES = {
    "healthy": [
        "Project continues to track well against plan. Team coordination is strong and stakeholder engagement remains positive. Minor weather delays last week were absorbed within float. Supply chain for structural steel is confirmed through Q3.",
        "Good progress on foundations this period. Client is responsive to RFIs and design clarifications are being resolved within SLA. Subcontractor performance is meeting expectations. No concerns to escalate.",
        "Milestone 4 completed two days ahead of schedule. Resource utilization is optimal and we've built a small buffer. The team has proactively identified and mitigated a potential permit delay for Phase 3.",
        "Steady execution this quarter. Budget tracking is clean and forecast remains within contingency. The new safety protocols from the regional office have been well received by the site team.",
        "All workstreams on track. Procurement lead times are stable. Client satisfaction survey came back positive. We're confident in hitting the next milestone window.",
    ],
    "hidden_trouble": [
        "We're working through some alternatives on the eastern foundation design after the geotech report flagged unexpected soil conditions. Team is managing, but we may need to revisit the approach if the next round of testing confirms the initial findings. Client has been understanding so far.",
        "Progress continues but I want to flag that we've had three subcontractor coordination issues this month that we've absorbed. The team is stretched but delivering. We're exploring options for additional support if the current pace continues. Morale is holding.",
        "Schedule is technically on track but we're achieving this through significant overtime. The team has been flexible but I'm watching for fatigue. Two key engineers have flagged personal scheduling conflicts for next month. We'll manage.",
        "Budget remains within tolerance. However, we're seeing material cost escalation that isn't yet reflected in the forecast. I've raised this with procurement and we're working through alternatives. May need to have a conversation about contingency access in the next review.",
        "Delivery continues on plan. I should note we've replaced the electrical subcontractor -- third party on this scope in six months. The new team is capable but the knowledge transfer overhead is real. We've built workarounds but this pattern concerns me.",
    ],
    "troubled_but_explained": [
        "Budget shows a 22% variance which I know looks alarming. This is entirely the planned acceleration we discussed with the client in the October review -- they're paying for fast-tracking Phase 2 to meet their tenant commitments. Revised budget baseline submitted for approval.",
        "Schedule shows 18 days behind which reflects the approved design hold while the client finalizes their anchor tenant requirements. This is a client-directed pause, not a performance issue. We resume full pace on the 15th with a revised schedule.",
        "Safety incidents spiked this quarter -- 4 reported. However, this reflects our new near-miss reporting culture, not deteriorating conditions. Three of four were near-miss reports that previously would have gone unlogged. Our actual incident rate has improved.",
        "Change orders are elevated at 5 this quarter. All are client-initiated scope additions for the additional parking structure. These are fully funded additions, not scope creep. Net margin on the project has actually improved.",
        "Resource utilization dropped to 72% this month. This is planned demobilization between Phase 1 completion and Phase 2 mobilization. Team is using the gap for training and equipment maintenance. Phase 2 crew arrives next Monday.",
    ],
    "clearly_troubled": [
        "Continued challenges with the curtain wall installation. The design team and contractor are not aligned on tolerances and we've had two failed inspections. I've escalated to the regional engineering lead but resolution timeline is unclear. Client is aware and increasingly frustrated.",
        "I need to be direct -- this project is under significant pressure. We've lost our lead structural engineer, the concrete supplier has notified us of a 4-week delay, and the client has added scope without agreeing to a timeline extension. I need support from the regional office.",
        "Payment disputes with two major subcontractors are affecting site productivity. Work has slowed on the mechanical scope and I'm concerned about knock-on effects to the electrical and finishing trades. Cash flow management is becoming a daily issue.",
        "Weather delays have consumed all remaining float and we are now on the critical path with no buffer. Any further disruption will push the completion date. I've prepared a recovery schedule but it requires weekend work which has cost and labor relations implications.",
        "Quality issues on the concrete pours are requiring remediation work. We've had to demolish and repour two sections. Root cause investigation points to a batching issue at the supplier. We've switched suppliers but the rework has schedule and cost implications that aren't fully quantified yet.",
    ],
}

# Risk Register Templates
RISK_REGISTER_ENTRIES = {
    "low": [
        "Minor permit renewal -- standard process, no concerns",
        "Seasonal weather risk -- mitigated through schedule float",
        "Material price escalation -- locked in through fixed-price contracts",
    ],
    "medium": [
        "Subcontractor capacity constraints possible in Q3 -- monitoring market availability",
        "Client decision pending on Phase 2 scope -- may affect procurement timeline",
        "New environmental regulation may require additional compliance documentation",
        "Key personnel transition planned -- knowledge transfer in progress",
    ],
    "high": [
        "Design coordination gaps between structural and MEP -- unresolved for 3 weeks",
        "Subcontractor threatening work stoppage over payment terms dispute",
        "Permit approval significantly delayed -- regulatory body unresponsive to follow-ups",
        "Geotechnical conditions worse than anticipated -- redesign may be required",
        "Client relationship deteriorating -- escalation calls now weekly",
    ],
}

# Historical Projects — completed projects used for pattern matching by the AI
HISTORICAL_PROJECTS = [
    {"name": "Dubai Highway Extension (2023)",    "type": "Highway Construction",  "region": "Middle East",   "final_budget_variance": 0.22, "final_schedule_variance_days": 45,  "outcome": "Over budget due to subcontractor disputes starting month 6"},
    {"name": "London Commercial Tower (2022)",     "type": "Commercial Building",   "region": "Europe",        "final_budget_variance": 0.04, "final_schedule_variance_days": -5,  "outcome": "Completed ahead of schedule and under budget"},
    {"name": "Houston Water Treatment (2023)",     "type": "Water Treatment Plant", "region": "North America", "final_budget_variance": 0.31, "final_schedule_variance_days": 60,  "outcome": "Major redesign required after geotech issues in month 4"},
    {"name": "Munich Rail Station (2022)",         "type": "Rail Extension",        "region": "Europe",        "final_budget_variance": 0.07, "final_schedule_variance_days": 10,  "outcome": "Minor delays from permit issues, well managed"},
    {"name": "Riyadh Industrial Complex (2024)",   "type": "Industrial Facility",   "region": "Middle East",   "final_budget_variance": 0.18, "final_schedule_variance_days": 30,  "outcome": "Material cost escalation absorbed most contingency"},
    {"name": "Toronto Airport Terminal (2023)",    "type": "Airport Terminal",      "region": "North America", "final_budget_variance": 0.09, "final_schedule_variance_days": 15,  "outcome": "Steady delivery despite supply chain pressures"},
    {"name": "Amsterdam Bridge Rehab (2022)",      "type": "Bridge Rehabilitation", "region": "Europe",        "final_budget_variance": -0.02,"final_schedule_variance_days": -10, "outcome": "Excellent execution, became internal benchmark"},
    {"name": "Abu Dhabi Pipeline (2023)",          "type": "Pipeline Installation", "region": "Middle East",   "final_budget_variance": 0.40, "final_schedule_variance_days": 90,  "outcome": "Payment delays cascaded into subcontractor walkoffs"},
    {"name": "Denver Residential (2024)",          "type": "Residential Complex",   "region": "North America", "final_budget_variance": 0.12, "final_schedule_variance_days": 20,  "outcome": "Change order volume from client drove overrun, margins preserved"},
    {"name": "Madrid Power Station (2023)",        "type": "Power Substation",      "region": "Europe",        "final_budget_variance": 0.25, "final_schedule_variance_days": 35,  "outcome": "Quality issues in concrete work required extensive rework"},
]
