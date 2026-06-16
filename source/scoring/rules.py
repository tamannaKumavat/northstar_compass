"""Rule-based quantitative risk engine — deterministic, zero API cost."""


def score_project_rules(project: dict) -> dict:
    """
    Score a project using only structured metrics and thresholds.

    Derived metrics are computed here from raw fields — they are not
    pre-baked into the data so that computation and comparison stay out
    of the LLM and in deterministic, auditable code.
    """
    benchmarks = project["regional_benchmarks"]
    region = project["region"]
    factors = {}
    flags = []
    score = 10.0

    # Compute derived metrics from raw fields 
    budget   = project.get("budget_local")
    forecast = project.get("budget_forecast_local")   # Estimated Cost at Completion
    fx       = project.get("fx_to_usd", 1.0)

    # Budget variance % = (Forecast at Completion - Approved Budget) / Approved Budget
    # This is the standard EAC vs BAC measure used in infrastructure PM.
    # actual_spend_local is spend-to-date and does NOT indicate overrun on its own.
    if budget and isinstance(budget, (int, float)) and budget > 0 \
            and forecast is not None and isinstance(forecast, (int, float)):
        bv = round((forecast - budget) / budget, 4)
    else:
        bv = None   # data gap — flagged below

    # Resource utilization = actual_headcount / planned_headcount
    planned_hc = project.get("resource_planned_headcount")
    actual_hc  = project.get("resource_actual_headcount")
    if planned_hc and isinstance(planned_hc, int) and planned_hc > 0 \
            and actual_hc is not None and isinstance(actual_hc, int):
        ru = round(actual_hc / planned_hc, 4)
    else:
        ru = None   # data gap — flagged below

    # Budget and forecast in USD (display only — not used in scoring thresholds)
    budget_usd   = round(budget * fx, -3)   if budget   and isinstance(budget,   (int, float)) else None
    forecast_usd = round(forecast * fx, -3) if forecast and isinstance(forecast, (int, float)) else None

    # Expose computed values so agent.py can pass them to the LLM prompt
    computed = {
        "budget_variance_pct":  bv,
        "resource_utilization": ru,
        "budget_usd":           budget_usd,
        "forecast_usd":         forecast_usd,
    }

    #  Budget Variance 
    if bv is None:
        factors["budget"] = {"score": None, "status": "no_data", "detail": "Budget variance unavailable"}
        flags.append({"type": "data_gap", "field": "budget_variance", "severity": "high",
                      "message": "Cannot assess budget health -- data missing"})
    else:
        t = benchmarks["acceptable_budget_variance"]
        abs_bv = abs(bv)
        if abs_bv <= t * 0.5:   deduction, status = 0.0, "good"
        elif abs_bv <= t:        deduction, status = 0.5, "watch"
        elif abs_bv <= t * 1.5: deduction, status = 1.5, "warning"
        elif abs_bv <= t * 2.0: deduction, status = 2.5, "critical"
        else:                    deduction, status = 3.5, "severe"
        score -= deduction
        factors["budget"] = {"score": round(10 - deduction, 1), "status": status,
                             "value": bv, "threshold": t, "deduction": deduction,
                             "detail": f"Budget variance {bv:+.1%} vs {region} threshold +/-{t:.0%}"}
        if status in ("critical", "severe"):
            flags.append({"type": "threshold_breach", "field": "budget_variance", "severity": "high",
                          "message": f"Budget variance {bv:+.1%} exceeds {region} threshold by {((abs_bv/t)-1)*100:.0f}%"})

    #  Schedule Variance 
    sv = project.get("schedule_variance_days")
    if sv is None:
        factors["schedule"] = {"score": None, "status": "no_data", "detail": "Schedule variance unavailable"}
        flags.append({"type": "data_gap", "field": "schedule_variance", "severity": "high",
                      "message": "Cannot assess schedule health -- data missing"})
    else:
        t = benchmarks["acceptable_schedule_variance_days"]
        if sv <= 0:              deduction, status = 0.0, "good"
        elif sv <= t * 0.5:     deduction, status = 0.3, "good"
        elif sv <= t:            deduction, status = 0.8, "watch"
        elif sv <= t * 1.5:     deduction, status = 1.5, "warning"
        elif sv <= t * 2.0:     deduction, status = 2.5, "critical"
        else:                    deduction, status = 3.0, "severe"
        score -= deduction
        factors["schedule"] = {"score": round(10 - deduction, 1), "status": status,
                               "value": sv, "threshold": t, "deduction": deduction,
                               "detail": f"Schedule variance {sv} days vs {region} threshold {t} days"}
        if status in ("critical", "severe"):
            flags.append({"type": "threshold_breach", "field": "schedule_variance", "severity": "high",
                          "message": f"Schedule {sv} days behind -- exceeds {region} tolerance of {t} days"})

    #  Safety 
    safety = project.get("safety_incidents_this_quarter")
    if safety is None:
        factors["safety"] = {"score": None, "status": "no_data", "detail": "Safety data unavailable"}
        flags.append({"type": "data_gap", "field": "safety", "severity": "medium",
                      "message": "Cannot assess safety -- data missing"})
    else:
        t = benchmarks["safety_incident_rate_per_quarter"]
        if safety <= t * 0.5:   deduction, status = 0.0, "good"
        elif safety <= t:        deduction, status = 0.5, "watch"
        elif safety <= t * 2:   deduction, status = 1.5, "warning"
        else:                    deduction, status = 2.5, "critical"
        score -= deduction
        factors["safety"] = {"score": round(10 - deduction, 1), "status": status,
                             "value": safety, "threshold": t, "deduction": deduction,
                             "detail": f"{safety} incidents vs {region} benchmark {t}/quarter"}
        if status == "critical":
            flags.append({"type": "threshold_breach", "field": "safety", "severity": "high",
                          "message": f"{safety} safety incidents -- well above {region} benchmark of {t}"})

    #  Subcontractor Payment Delays 
    pd_days = project.get("subcontractor_payment_delay_avg_days")
    if pd_days is not None:
        if pd_days <= 5:        deduction, status = 0.0, "good"
        elif pd_days <= 10:     deduction, status = 0.5, "watch"
        elif pd_days <= 15:     deduction, status = 1.5, "warning"
        else:                   deduction, status = 2.5, "critical"
        score -= deduction
        factors["payment_delay"] = {"score": round(10 - deduction, 1), "status": status,
                                    "value": pd_days, "deduction": deduction,
                                    "detail": f"Avg {pd_days} day payment delay"}
        if status == "critical":
            flags.append({"type": "threshold_breach", "field": "payment_delay", "severity": "high",
                          "message": f"Payment delays avg {pd_days} days -- risk of subcontractor disputes"})

    #  Resource Utilization (computed from headcounts above) 
    if ru is not None:
        if 0.75 <= ru <= 0.90:          deduction, status = 0.0, "good"
        elif 0.65 <= ru < 0.75 or 0.90 < ru <= 0.95: deduction, status = 0.5, "watch"
        elif ru > 0.95:
            deduction, status = 1.5, "warning"
            flags.append({"type": "pattern", "field": "resource_utilization", "severity": "medium",
                          "message": f"Utilization at {ru:.0%} -- risk of burnout and quality degradation"})
        else:                            deduction, status = 1.0, "warning"
        score -= deduction
        factors["resource_utilization"] = {"score": round(10 - deduction, 1), "status": status,
                                           "value": ru, "deduction": deduction,
                                           "detail": f"Resource utilization at {ru:.0%}"}

    #  Change Orders 
    co = project.get("change_orders_this_quarter")
    if co is not None:
        t = benchmarks["change_order_rate_per_quarter"]
        if co <= t:             deduction, status = 0.0, "good"
        elif co <= t * 2:       deduction, status = 0.5, "watch"
        else:                   deduction, status = 1.5, "warning"
        score -= deduction
        factors["change_orders"] = {"score": round(10 - deduction, 1), "status": status,
                                    "value": co, "threshold": t, "deduction": deduction,
                                    "detail": f"{co} change orders vs {region} benchmark {t}/quarter"}

    #  RFI Volume (leading indicator) 
    rfi = project.get("rfi_count_this_quarter")
    if rfi is not None:
        if rfi <= 10:           deduction, status = 0.0, "good"
        elif rfi <= 18:         deduction, status = 0.3, "watch"
        else:
            deduction, status = 0.8, "warning"
            flags.append({"type": "leading_indicator", "field": "rfi_volume", "severity": "medium",
                          "message": f"Elevated RFI volume ({rfi}) may indicate design coordination issues"})
        score -= deduction
        factors["rfi_volume"] = {"score": round(10 - deduction, 1), "status": status,
                                 "value": rfi, "deduction": deduction,
                                 "detail": f"{rfi} RFIs this quarter"}

    #  Data Staleness 
    staleness = project.get("days_since_last_update", 0)
    if staleness > 21:
        score -= 0.5
        flags.append({"type": "data_staleness", "field": "last_update", "severity": "high",
                      "message": f"Data is {staleness} days old -- score reliability reduced"})
        factors["data_freshness"] = {"status": "stale", "value": staleness, "deduction": 0.5}
    elif staleness > 14:
        score -= 0.3
        flags.append({"type": "data_staleness", "field": "last_update", "severity": "medium",
                      "message": f"Data is {staleness} days old -- approaching stale"})
        factors["data_freshness"] = {"status": "aging", "value": staleness, "deduction": 0.3}
    else:
        factors["data_freshness"] = {"status": "fresh", "value": staleness, "deduction": 0}

    #  Combine 
    rule_score = max(1, min(10, round(score)))

    if rule_score >= 7:   risk_level = "green"
    elif rule_score >= 5: risk_level = "yellow"
    elif rule_score >= 3: risk_level = "orange"
    else:                 risk_level = "red"

    if rule_score <= 3:   escalation = "portfolio_review"
    elif rule_score <= 4: escalation = "regional_director"
    elif rule_score <= 5: escalation = "monitor"
    else:                 escalation = "none"

    data_gaps = sum(1 for f in factors.values() if f.get("status") == "no_data")

    none_count = sum(1 for v in [bv, sv, safety, pd_days, ru, co, rfi] if v is None)
    data_quality = max(0.0, 1.0 - none_count * 0.1)
    if data_quality >= 0.85 and data_gaps <= 1: confidence = "high"
    elif data_quality >= 0.65 and data_gaps <= 3: confidence = "medium"
    else: confidence = "low"

    hist = project.get("historical_scores", [])
    if hist:
        prev = hist[-1]
        trend = "improving" if rule_score > prev else ("declining" if rule_score < prev else "stable")
    else:
        trend = "unknown"

    severity_order = {"high": 0, "medium": 1, "low": 2}
    flags.sort(key=lambda x: severity_order.get(x.get("severity", "low"), 2))

    return {
        "rule_score": rule_score,
        "risk_level": risk_level,
        "confidence": confidence,
        "escalation_level": escalation,
        "trend": trend,
        "factors": factors,
        "flags": flags,
        "data_gaps": data_gaps,
        "total_deductions": round(10 - score, 2),
        "data_quality_score": round(data_quality, 2),
        "computed": computed,   # derived metrics for LLM prompt and display
        "requires_llm_analysis": _should_use_llm(project, factors, flags),
    }


def _should_use_llm(project: dict, factors: dict, flags: list) -> dict:
    """Decide whether this project warrants an LLM call."""
    reasons = []
    priority = "low"

    narrative = project.get("pm_status_narrative", "") or ""
    if len(narrative) > 150:
        reasons.append("Substantive PM narrative available for analysis")
        priority = "medium"
    elif len(narrative) < 30:
        reasons.append("No substantive narrative -- rule score sufficient")
        return {"needed": False, "priority": "skip", "reasons": reasons}

    statuses = [f.get("status") for f in factors.values() if f.get("status")]
    has_good = any(s == "good" for s in statuses)
    has_bad = any(s in ("warning", "critical", "severe") for s in statuses)
    if has_good and has_bad:
        reasons.append("Mixed signals across metrics -- narrative needed to disambiguate")
        priority = "high"

    risk_entries = project.get("risk_register_entries", [])
    if risk_entries:
        reasons.append(f"{len(risk_entries)} risk register entries need qualitative assessment")
        if priority == "low":
            priority = "medium"

    if any(f.get("type") == "data_gap" for f in flags):
        reasons.append("Data gaps present -- narrative may fill missing context")
        if priority == "low":
            priority = "medium"

    return {"needed": True, "priority": priority, "reasons": reasons}
