"""
Northstar Compass Project Health Dashboard — Enhanced
Main Streamlit application with A/B comparison, drift simulation, and improved UX.
"""

import os

import streamlit as st
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from source import config
from source.feedback import save_feedback_entry, get_feedback_summary

st.set_page_config(
    page_title="Northstar Compass Project Health",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

#  Custom CSS 
st.markdown("""
<style>
    .stMetric { border: 1px solid #e0e0e0; border-radius: 8px; padding: 10px; }
    div[data-testid="stMetricValue"] { font-size: 1.8rem; }
</style>
""", unsafe_allow_html=True)

#  Data Loading 
# Paths come from config.py (absolute, resolved relative to source/config.py's
# own location) so the dashboard works regardless of the working directory
# the user launches `streamlit run` from.
@st.cache_data
def load_scored_projects():
    if os.path.exists(config.SCORED_PATH):
        with open(config.SCORED_PATH) as f:
            return json.load(f)
    return []

@st.cache_data
def load_eval_metrics():
    if os.path.exists(config.EVAL_METRICS_PATH):
        with open(config.EVAL_METRICS_PATH) as f:
            return json.load(f)
    return {}

@st.cache_data
def load_drift_simulation():
    if os.path.exists(config.DRIFT_SIMULATION_PATH):
        with open(config.DRIFT_SIMULATION_PATH) as f:
            return json.load(f)
    return []

def load_log_entries():
    if not os.path.exists(config.SCORING_LOG_PATH):
        return []
    entries = []
    with open(config.SCORING_LOG_PATH) as f:
        for line in f:
            entries.append(json.loads(line))
    return entries


#  Sidebar 
st.sidebar.title("🏗️ Northstar Compass")
st.sidebar.caption("Project Health Intelligence")

page = st.sidebar.radio(
    "Navigate",
    [
        "📊 Portfolio Overview",
        "🔍 Project Detail",
        "⚖️ Rule vs Blended Score",
        "📈 Evaluation & Monitoring",
        "📉 Drift Simulation",
        "🔧 System Health",
    ],
    index=0,
)

results = load_scored_projects()

if not results:
    st.error("No scored projects found. Run `python pipeline.py --steps score` first.")
    st.stop()


def _budget_usd(p: dict) -> float:
    """Compute budget in USD from raw fields (budget_usd no longer stored in data)."""
    return p["budget_local"] * p.get("fx_to_usd", 1.0)


# Sidebar filters
st.sidebar.markdown("---")
st.sidebar.subheader("Filters")
regions = sorted(set(r["project"]["region"] for r in results))
selected_regions = st.sidebar.multiselect("Region", regions, default=regions)

risk_levels = ["green", "yellow", "orange", "red"]
selected_risks = st.sidebar.multiselect("Risk Level", risk_levels, default=risk_levels)

filtered = [
    r for r in results
    if r["project"]["region"] in selected_regions
    and r["assessment"].get("risk_level", "unknown") in selected_risks
]


#  Helper Functions 
def risk_badge(level):
    return {"green": "🟢", "yellow": "🟡", "orange": "🟠", "red": "🔴"}.get(level, "⚪")

def trend_arrow(historical_scores, current):
    if not historical_scores or current is None:
        return "—"
    prev = historical_scores[-1]
    if current > prev:
        return "📈 Improving"
    elif current < prev:
        return "📉 Declining"
    return "➡️ Stable"

def format_currency(value, currency):
    if currency == "SAR":
        return f"SAR {value:,.0f}"
    elif currency == "EUR":
        return f"€{value:,.0f}"
    return f"${value:,.0f}"



# PAGE: Portfolio Overview
if page == "📊 Portfolio Overview":
    st.title("Portfolio Health Overview")

    scores = [r["assessment"].get("health_score") for r in filtered if r["assessment"].get("health_score")]

    # KPI row
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Projects", len(filtered))
    col2.metric("Avg Health Score", f"{sum(scores)/len(scores):.1f}/10" if scores else "N/A")
    col3.metric("🔴 Red Projects", sum(1 for r in filtered if r["assessment"].get("risk_level") == "red"))
    col4.metric("🚨 Needs Escalation", sum(1 for r in filtered if r["assessment"].get("escalation_level") in ["regional_director", "portfolio_review"]))
    stale = sum(1 for r in filtered if r["project"]["days_since_last_update"] > 14)
    col5.metric("⚠️ Stale Data", stale)

    # Total budget exposure
    total_budget = sum(_budget_usd(r["project"]) for r in filtered)
    at_risk_budget = sum(_budget_usd(r["project"]) for r in filtered if r["assessment"].get("risk_level") in ["orange", "red"])
    st.markdown(f"**Total portfolio value:** ${total_budget/1e9:.1f}B · **At-risk exposure:** ${at_risk_budget/1e6:.0f}M ({at_risk_budget/total_budget:.0%})")

    st.markdown("---")

    # Portfolio table
    table_data = []
    for r in filtered:
        p = r["project"]
        a = r["assessment"]
        score = a.get("health_score", "—")
        rule  = a.get("rule_score", "—")
        delta = a.get("score_delta")
        table_data.append({
            "ID": p["id"],
            "Project": p["name"],
            "Region": p["region"],
            "Phase": p["phase"],
            "Budget (USD)": f"${_budget_usd(p):,.0f}",
            "Final Score": score,
            "Rule": rule,
            "AI": a.get("ai_score", "—"),
            "Δ (AI−Rule)": delta if delta is not None else "—",
            "Risk": f"{risk_badge(a.get('risk_level', 'unknown'))} {a.get('risk_level', 'unknown')}",
            "Confidence": a.get("confidence", "—"),
            "Trend": trend_arrow(p["historical_scores"], score),
            "Escalation": a.get("escalation_level", "none"),
            "Data Age": f"{p['days_since_last_update']}d",
        })

    df = pd.DataFrame(table_data)
    df = df.sort_values("Final Score", ascending=True)
    st.dataframe(df, use_container_width=True, hide_index=True, height=500)

    # Charts
    st.markdown("---")
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Health Distribution by Region")
        chart_data = [{"Region": r["project"]["region"], "Health Score": r["assessment"]["health_score"], "Project": r["project"]["name"]}
                      for r in filtered if r["assessment"].get("health_score")]
        if chart_data:
            fig = px.box(pd.DataFrame(chart_data), x="Region", y="Health Score", color="Region", points="all", hover_data=["Project"])
            fig.update_layout(showlegend=False, height=400)
            st.plotly_chart(fig, use_container_width=True)

    with chart_col2:
        st.subheader("Budget Exposure by Risk Level")
        exposure = []
        for r in filtered:
            exposure.append({"Risk Level": r["assessment"].get("risk_level", "unknown"), "Budget (USD M)": _budget_usd(r["project"]) / 1e6})
        if exposure:
            edf = pd.DataFrame(exposure).groupby("Risk Level")["Budget (USD M)"].sum().reset_index()
            fig = px.bar(edf, x="Risk Level", y="Budget (USD M)", color="Risk Level",
                         color_discrete_map={"green": "#22c55e", "yellow": "#f59e0b", "orange": "#f97316", "red": "#ef4444"})
            fig.update_layout(showlegend=False, height=400)
            st.plotly_chart(fig, use_container_width=True)

    # ── Signal Divergence ─────────────────────────────────────────────────────
    # Projects where AI and rule engine disagree most: the core differentiating
    # signal. Negative delta = hidden trouble (AI more pessimistic than numbers).
    # Positive delta = troubled but explained (AI more optimistic than numbers).
    divergent = [
        r for r in filtered
        if r["assessment"].get("score_delta") is not None
        and abs(r["assessment"]["score_delta"]) >= 2
    ]

    if divergent:
        st.markdown("---")
        st.subheader("📡 Signal Divergence — Where AI and Rules Disagree")
        st.caption(
            "Large gaps between AI and rule scores are the system's most valuable output. "
            "**Negative delta** = hidden trouble: PM narrative revealed risks the numbers missed. "
            "**Positive delta** = context explains bad numbers: AI read the PM's explanation."
        )

        hidden_trouble      = sorted([r for r in divergent if r["assessment"]["score_delta"] < 0],
                                     key=lambda r: r["assessment"]["score_delta"])
        troubled_explained  = sorted([r for r in divergent if r["assessment"]["score_delta"] > 0],
                                     key=lambda r: r["assessment"]["score_delta"], reverse=True)

        dcol1, dcol2 = st.columns(2)

        with dcol1:
            st.markdown("**🔴 Hidden Trouble** — AI more pessimistic than numbers")
            if hidden_trouble:
                for r in hidden_trouble[:5]:
                    p, a = r["project"], r["assessment"]
                    d = a["score_delta"]
                    st.error(
                        f"**{p['name']}** ({p['region']})  \n"
                        f"Rule: {a['rule_score']} | AI: {a['ai_score']} | Final: {a['health_score']} | Δ = {d:+.0f}"
                    )
            else:
                st.success("No hidden trouble signals detected.")

        with dcol2:
            st.markdown("**🟢 Troubled but Explained** — AI more optimistic than numbers")
            if troubled_explained:
                for r in troubled_explained[:5]:
                    p, a = r["project"], r["assessment"]
                    d = a["score_delta"]
                    st.success(
                        f"**{p['name']}** ({p['region']})  \n"
                        f"Rule: {a['rule_score']} | AI: {a['ai_score']} | Final: {a['health_score']} | Δ = {d:+.0f}"
                    )
            else:
                st.info("No explained-anomaly signals detected.")


# PAGE: Project Detail
elif page == "🔍 Project Detail":
    st.title("Project Detail View")

    project_options = {f"{r['project']['id']} — {r['project']['name']}": i for i, r in enumerate(filtered)}
    selected = st.selectbox("Select Project", list(project_options.keys()))

    if selected:
        idx = project_options[selected]
        r = filtered[idx]
        p = r["project"]
        a = r["assessment"]

        score     = a.get("health_score", "—")
        rule_score = a.get("rule_score", "—")
        ai_score   = a.get("ai_score")
        delta      = a.get("score_delta")
        method     = a.get("scoring_method", "rules_only")

        # Header
        hcol1, hcol2, hcol3, hcol4, hcol5, hcol6 = st.columns(6)
        hcol1.metric("Final Score", f"{score}/10", help="Weighted blend of rule engine + AI (or rules-only when LLM not called)")
        hcol2.metric("Rule Score", f"{rule_score}/10", help="Numbers-only rule engine score")
        hcol3.metric("AI Score", f"{ai_score}/10" if ai_score is not None else "—", help="Raw AI assessment score (before blending)")
        hcol4.metric("Risk Level", f"{risk_badge(a.get('risk_level'))} {a.get('risk_level', '').upper()}")
        hcol5.metric("Confidence", a.get("confidence", "—").upper())
        hcol6.metric("Trend", trend_arrow(p["historical_scores"], score))
        method_label = "🤖 Hybrid (Rule + AI)" if method == "hybrid" else "📐 Rules Only"
        st.caption(f"Scoring method: {method_label}")

        # Score delta insight — the core differentiating signal
        if delta is not None and abs(delta) >= 2:
            if delta < 0:
                st.error(
                    f"⚠️ **Hidden Trouble Signal:** AI scored {abs(delta):.0f} pts below rule engine "
                    f"(Rule: {rule_score}, AI: {ai_score}, Blended: {score}) — "
                    "narrative detected risks not visible in structured metrics."
                )
            else:
                st.success(
                    f"✅ **Context Explains Numbers:** AI scored {delta:.0f} pts above rule engine "
                    f"(Rule: {rule_score}, AI: {ai_score}, Blended: {score}) — "
                    "PM narrative justifies what alarming metrics suggest."
                )
        elif method == "rules_only":
            st.info("ℹ️ Scored by rule engine only (no substantive narrative to analyse).")

        st.markdown("---")
        left, right = st.columns(2)

        with left:
            st.subheader("📋 Project Info")
            computed = a.get("computed_metrics", {})
            bv = computed.get("budget_variance_pct")
            ru = computed.get("resource_utilization")
            st.markdown(f"""
| Field | Value |
|---|---|
| Region | {p['region']} ({p['city']}) |
| Type | {p['project_type']} |
| Phase | {p['phase']} |
| Budget | {format_currency(p['budget_local'], p['currency'])} (USD {_budget_usd(p):,.0f}) |
| Start | {p['start_date']} |
| Planned End | {p['schedule_planned_end']} |
| Reporting | {p['reporting_cadence']} |
| Last Update | {p['days_since_last_update']} days ago |
            """)

            st.subheader("📊 Key Metrics")
            mcol1, mcol2 = st.columns(2)
            forecast_local = p.get("budget_forecast_local")
            mcol1.metric("Budget Variance (EAC vs BAC)", f"{bv:+.1%}" if bv is not None else "N/A",
                         help=f"Forecast at completion: {format_currency(forecast_local, p['currency']) if forecast_local else 'N/A'}")
            mcol2.metric("Schedule Variance", f"{p['schedule_variance_days']} days")
            mcol3, mcol4 = st.columns(2)
            mcol3.metric("Safety Incidents", p['safety_incidents_this_quarter'])
            mcol4.metric("Change Orders", p['change_orders_this_quarter'])
            mcol5, mcol6 = st.columns(2)
            mcol5.metric("Resource Utilization", f"{ru:.0%}" if ru is not None else "N/A",
                         help=f"{p['resource_actual_headcount']}/{p['resource_planned_headcount']} headcount")
            mcol6.metric("Payment Delay", f"{p['subcontractor_payment_delay_avg_days']}d")
            mcol7, mcol8 = st.columns(2)
            mcol7.metric("RFI Count", p['rfi_count_this_quarter'])
            mcol8.metric("RFI Response", f"{p['rfi_avg_response_days']}d avg")
            mcol9, mcol10 = st.columns(2)
            mcol9.metric("Weather Delay", f"{p['weather_delay_days_this_quarter']}d this quarter")
            mcol10.metric("Permit Status", p.get("permit_status", "Unknown"))

        with right:
            st.subheader("🤖 AI Assessment")

            flags = a.get("data_quality_flags", [])
            if flags and flags != ["No data quality issues detected"]:
                st.warning("⚠️ **Data Quality:** " + "; ".join(flags))

            st.markdown("**Quantitative Assessment**")
            st.info(a.get("quantitative_assessment", "N/A"))
            st.markdown("**Narrative Assessment**")
            st.info(a.get("narrative_assessment", "N/A"))
            st.markdown("**Cross-Signal Synthesis**")
            st.success(a.get("cross_signal_synthesis", "N/A"))

            if a.get("similar_historical_pattern") and "No strong" not in a.get("similar_historical_pattern", ""):
                st.markdown("**🔍 Historical Pattern Match**")
                st.warning(a["similar_historical_pattern"])

        # Risk & recommendations
        st.markdown("---")
        rcol1, rcol2 = st.columns(2)
        with rcol1:
            st.subheader("⚠️ Risk Factors")
            for risk in a.get("key_risk_factors", []):
                st.markdown(f"- {risk}")
        with rcol2:
            st.subheader("✅ Recommended Actions")
            for action in a.get("recommended_actions", []):
                st.markdown(f"- {action}")

        # Escalation
        esc = a.get("escalation_level", "none")
        if esc in ["regional_director", "portfolio_review"]:
            st.error(f"🚨 **Escalation Required:** {esc.replace('_', ' ').title()}")
        elif esc == "monitor":
            st.warning("👁️ **Status: Active Monitoring**")

        # PM Narrative
        st.markdown("---")
        st.subheader("📝 PM Status Report (raw input)")
        st.text_area("", p["pm_status_narrative"], height=120, disabled=True, label_visibility="collapsed")

        st.subheader("Risk Register")
        for entry in p.get("risk_register_entries", []):
            st.markdown(f"- {entry}")

        # Feedback
        st.markdown("---")
        st.subheader("💬 Feedback on This Assessment")
        st.caption("Your feedback improves scoring accuracy. It feeds directly into our evaluation pipeline.")

        with st.form(f"feedback_{p['id']}"):
            agrees = st.radio("Do you agree with the AI assessment?", ["Agree", "Disagree"], horizontal=True)
            suggested = st.slider("Your suggested score", 1, 10, score if isinstance(score, int) else 5)
            comment = st.text_area("Comments (optional)")
            submitted = st.form_submit_button("Submit Feedback")
            if submitted:
                save_feedback_entry(
                    project_id=p["id"], ai_score=score,
                    user_agrees=(agrees == "Agree"),
                    user_suggested_score=suggested if agrees == "Disagree" else None,
                    comment=comment,
                )
                st.success("✅ Feedback recorded!")


# PAGE: AI vs Numbers-Only
elif page == "⚖️ Rule vs Blended Score":
    st.title("AI Scoring vs Rule Engine Comparison")
    st.markdown("""
    This comparison shows why narrative analysis matters. The **Rule Engine** uses only structured metrics
    (budget variance, schedule, safety, etc.) — the spreadsheet approach. The **AI scorer** also reads PM narratives,
    risk registers, and cross-references historical patterns. The **Final Score** is a weighted blend of both.

    The key question: **does the AI catch things numbers miss?** Large deltas (AI - Rule) reveal hidden trouble or explained anomalies.
    """)

    # Comparison table — rule_score = numbers-only baseline, ai_score = AI assessment
    comparison_data = []
    for r in results:
        p = r["project"]
        a = r["assessment"]
        final = a.get("health_score")
        rule  = a.get("rule_score")
        ai    = a.get("ai_score")
        truth = p["ground_truth_score"]
        if final is not None and rule is not None:
            comparison_data.append({
                "Project": p["name"],
                "Region": p["region"],
                "Category": p["health_category"],
                "Method": a.get("scoring_method", "rules_only"),
                "Final Score": final,
                "Rule Score": rule,
                "AI Score": ai if ai is not None else "—",
                "Δ (AI−Rule)": a.get("score_delta", "—"),
                "Ground Truth": truth,
                "Final Error": abs(final - truth),
                "Rule Error": abs(rule - truth),
                "Final Better By": abs(rule - truth) - abs(final - truth),
            })

    cdf = pd.DataFrame(comparison_data)

    # Summary stats
    col1, col2, col3, col4 = st.columns(4)
    final_mae = cdf["Final Error"].mean()
    rule_mae  = cdf["Rule Error"].mean()
    col1.metric("Final (Blended) MAE", f"{final_mae:.2f}")
    col2.metric("Rule-Only MAE", f"{rule_mae:.2f}")
    col3.metric("Blended Wins vs Rules", f"{(cdf['Final Better By'] > 0).sum()}/{len(cdf)}")
    col4.metric("Improvement", f"{((rule_mae - final_mae) / rule_mae * 100):.0f}%" if rule_mae > 0 else "N/A")

    st.markdown("---")

    # Scatter: AI vs Numbers-Only accuracy by category
    st.subheader("Accuracy by Project Category")
    st.markdown("Each dot is a project. Closer to 0 error = better. Watch the **hidden_trouble** and **troubled_but_explained** categories.")

    fig = go.Figure()
    categories = cdf["Category"].unique()
    colors = {"healthy": "#22c55e", "hidden_trouble": "#f97316", "troubled_but_explained": "#3b82f6", "clearly_troubled": "#ef4444"}

    for cat in categories:
        subset = cdf[cdf["Category"] == cat]
        fig.add_trace(go.Scatter(
            x=subset["Rule Error"], y=subset["Final Error"],
            mode="markers", name=cat.replace("_", " ").title(),
            marker=dict(size=12, color=colors.get(cat, "gray"), opacity=0.8),
            text=subset["Project"],
            hovertemplate="<b>%{text}</b><br>Rule Error: %{x}<br>Final Error: %{y}<extra></extra>",
        ))

    fig.add_shape(type="line", x0=0, y0=0, x1=8, y1=8, line=dict(dash="dash", color="gray"))
    fig.add_annotation(x=6, y=1, text="Blended is better ↓", showarrow=False, font=dict(size=12, color="green"))
    fig.add_annotation(x=1, y=6, text="Rules is better ↑", showarrow=False, font=dict(size=12, color="red"))
    fig.update_layout(height=500, xaxis_title="Rule-Only Error (vs Ground Truth)", yaxis_title="Final (Blended) Error (vs Ground Truth)")
    st.plotly_chart(fig, use_container_width=True)

    # Category breakdown table
    st.subheader("Where Does Blending Add Value?")
    cat_summary = cdf.groupby("Category").agg(
        Count=("Project", "count"),
        Final_MAE=("Final Error", "mean"),
        Rule_MAE=("Rule Error", "mean"),
        Blended_Wins=("Final Better By", lambda x: (x > 0).sum()),
    ).round(2).reset_index()
    cat_summary.columns = ["Category", "Projects", "Final MAE", "Rule-Only MAE", "Blended Wins"]
    st.dataframe(cat_summary, use_container_width=True, hide_index=True)

    st.markdown("""
    **Key insight:** For **hidden trouble** projects (numbers look fine, narrative signals problems), the rule-only
    approach is blind — it rates them 9-10 while the AI catches the warning signs. The blended final score weights
    AI higher when AI confidence is high, so the final score correctly rates these 4-6.
    For **troubled but explained** projects, the AI reads the PM's explanation and the blended score avoids false alarms.
    """)

    # Detailed comparison table
    st.markdown("---")
    st.subheader("Full Comparison Table")
    display_df = cdf[["Project", "Region", "Category", "Method", "Final Score", "Rule Score", "AI Score", "Δ (AI−Rule)", "Ground Truth", "Final Error", "Rule Error", "Final Better By"]]
    display_df = display_df.sort_values("Final Better By", ascending=False)
    st.dataframe(display_df, use_container_width=True, hide_index=True, height=400)


# PAGE: Evaluation & Monitoring
elif page == "📈 Evaluation & Monitoring":
    st.title("Evaluation & Quality Monitoring")

    metrics = load_eval_metrics()
    if not metrics:
        st.warning("No evaluation metrics found. Run `python pipeline.py --steps score eval` first.")
        st.stop()

    # Overall
    st.subheader("Overall Scoring Accuracy")
    o = metrics.get("overall", {})
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("Exact Match", f"{o.get('exact_match_rate', 0):.0%}")
    col2.metric("Within ±1", f"{o.get('within_1_rate', 0):.0%}")
    col3.metric("Within ±2", f"{o.get('within_2_rate', 0):.0%}")
    col4.metric("Mean Abs Error", f"{o.get('mean_absolute_error', 0):.2f}")
    col5.metric("False Positive", f"{o.get('false_positive_rate', 0):.0%}")
    col6.metric("False Negative", f"{o.get('false_negative_rate', 0):.0%}")

    # Threshold traffic lights
    st.markdown("---")
    st.subheader("🚦 Quality Thresholds")
    thresholds = {
        "False Positive Rate": {"value": o.get("false_positive_rate", 0), "warn": 0.10, "critical": 0.20, "lower_better": True},
        "False Negative Rate": {"value": o.get("false_negative_rate", 0), "warn": 0.05, "critical": 0.15, "lower_better": True},
        "Within ±2 Rate": {"value": o.get("within_2_rate", 0), "warn": 0.80, "critical": 0.60, "lower_better": False},
        "Mean Abs Error": {"value": o.get("mean_absolute_error", 0), "warn": 1.5, "critical": 2.5, "lower_better": True},
    }
    tcols = st.columns(len(thresholds))
    for i, (name, t) in enumerate(thresholds.items()):
        with tcols[i]:
            val = t["value"]
            if t["lower_better"]:
                if val >= t["critical"]: st.error(f"🔴 {name}\n\n**{val:.2f}** (critical: {t['critical']})")
                elif val >= t["warn"]: st.warning(f"🟡 {name}\n\n**{val:.2f}** (warn: {t['warn']})")
                else: st.success(f"🟢 {name}\n\n**{val:.2f}**")
            else:
                if val <= t["critical"]: st.error(f"🔴 {name}\n\n**{val:.2f}** (critical: {t['critical']})")
                elif val <= t["warn"]: st.warning(f"🟡 {name}\n\n**{val:.2f}** (warn: {t['warn']})")
                else: st.success(f"🟢 {name}\n\n**{val:.2f}**")

    # Regional & Category breakdown
    st.markdown("---")
    rcol, ccol = st.columns(2)
    with rcol:
        st.subheader("Accuracy by Region")
        rdata = metrics.get("by_region", {})
        if rdata:
            rdf = pd.DataFrame([{"Region": k, "Projects": v["count"], "MAE": v["mean_abs_error"],
                                  "Within ±1": f"{v['within_1']:.0%}", "Within ±2": f"{v['within_2']:.0%}"}
                                 for k, v in rdata.items()])
            st.dataframe(rdf, use_container_width=True, hide_index=True)

    with ccol:
        st.subheader("Accuracy by Category")
        cdata = metrics.get("by_category", {})
        if cdata:
            cdf = pd.DataFrame([{"Category": k, "n": v["count"], "Avg Final": v["avg_ai_score"],
                                  "Avg Truth": v["avg_truth_score"], "MAE": v["mean_abs_error"]}
                                 for k, v in cdata.items()])
            st.dataframe(cdf, use_container_width=True, hide_index=True)

    # Confidence accuracy breakdown
    st.markdown("---")
    st.subheader("Accuracy by Confidence Level")
    st.caption("Validates that the system's confidence signal is calibrated — high confidence should have lower MAE.")
    conf_data = metrics.get("by_confidence", {})
    if conf_data:
        conf_cols = st.columns(len(conf_data))
        order = ["high", "medium", "low"]
        for i, conf in enumerate([c for c in order if c in conf_data]):
            v = conf_data[conf]
            conf_cols[i].metric(f"{conf.title()} Confidence", f"MAE {v['mean_abs_error']:.2f}",
                                 help=f"{v['count']} projects")

    # Scatter plot
    st.markdown("---")
    st.subheader("Final Score vs Ground Truth")
    scatter = [{"Final Score": r["assessment"]["health_score"], "Ground Truth": r["project"]["ground_truth_score"],
                "Project": r["project"]["name"], "Category": r["project"]["health_category"], "Region": r["project"]["region"]}
               for r in results if r["assessment"].get("health_score")]
    if scatter:
        sdf = pd.DataFrame(scatter)
        fig = px.scatter(sdf, x="Ground Truth", y="Final Score", color="Category", hover_data=["Project", "Region"], opacity=0.8)
        fig.add_shape(type="line", x0=0, y0=0, x1=10, y1=10, line=dict(dash="dash", color="gray"))
        fig.update_layout(height=450)
        st.plotly_chart(fig, use_container_width=True)

    # Feedback summary
    st.markdown("---")
    st.subheader("📬 User Feedback Summary")
    fb = get_feedback_summary()
    if fb["total"] > 0:
        fcol1, fcol2, fcol3 = st.columns(3)
        fcol1.metric("Total Feedback", fb["total"])
        fcol2.metric("Agreement Rate", f"{fb['agreement_rate']:.0%}")
        fcol3.metric("Avg Score Delta", fb["avg_score_delta"])
        if fb.get("most_disputed"):
            st.warning(f"Most disputed: {', '.join(fb['most_disputed'])}")
    else:
        st.info("No feedback yet. PMs can submit feedback on the Project Detail page.")


# PAGE: Drift Simulation
elif page == "📉 Drift Simulation":
    st.title("Drift Simulation & Early Warning")
    st.markdown("""
    This simulates what happens to scoring quality over 6 months **without active maintenance**. 
    Accuracy degrades as new project types appear, regional patterns shift, PM narrative styles evolve, 
    and the model encounters cases it wasn't calibrated for. 
    
    **This is the 'who notices when it gets worse' answer.** The thresholds below define when automated 
    alerts fire and when human intervention is required.
    """)

    drift = load_drift_simulation()
    if not drift:
        st.warning("No drift simulation data. Run `python pipeline.py --steps score eval` first.")
        st.stop()

    ddf = pd.DataFrame(drift)

    # Overall accuracy drift
    st.subheader("Scoring Accuracy Over Time")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ddf["month"], y=ddf["overall_mae"], mode="lines+markers", name="Mean Abs Error", line=dict(color="#ef4444", width=3)))
    fig.add_trace(go.Scatter(x=ddf["month"], y=ddf["within_1_rate"], mode="lines+markers", name="Within ±1 Rate", line=dict(color="#22c55e", width=3)))
    fig.add_trace(go.Scatter(x=ddf["month"], y=ddf["false_positive_rate"], mode="lines+markers", name="False Positive Rate", line=dict(color="#f97316", width=3)))

    # Threshold lines
    fig.add_hline(y=1.5, line_dash="dash", line_color="red", annotation_text="MAE Warning (1.5)")
    fig.add_hline(y=2.5, line_dash="dash", line_color="darkred", annotation_text="MAE Critical (2.5)")
    fig.add_hline(y=0.10, line_dash="dot", line_color="orange", annotation_text="FP Rate Warning (10%)")

    fig.update_layout(height=450, xaxis_title="Month", yaxis_title="Value", legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig, use_container_width=True)

    # When thresholds are breached
    st.subheader("🚨 Threshold Breach Timeline")
    breaches = []
    for d in drift:
        if d["overall_mae"] > 1.5:
            breaches.append({"Month": d["month"], "Metric": "MAE", "Value": d["overall_mae"], "Threshold": 1.5, "Level": "⚠️ Warning"})
        if d["overall_mae"] > 2.5:
            breaches.append({"Month": d["month"], "Metric": "MAE", "Value": d["overall_mae"], "Threshold": 2.5, "Level": "🔴 Critical"})
        if d["false_positive_rate"] > 0.10:
            breaches.append({"Month": d["month"], "Metric": "False Positive Rate", "Value": d["false_positive_rate"], "Threshold": 0.10, "Level": "⚠️ Warning"})
        if d["feedback_rate"] < 0.25:
            breaches.append({"Month": d["month"], "Metric": "Feedback Rate", "Value": d["feedback_rate"], "Threshold": 0.25, "Level": "⚠️ Warning"})

    if breaches:
        bdf = pd.DataFrame(breaches)
        st.dataframe(bdf, use_container_width=True, hide_index=True)
        first_breach = min(b["Month"] for b in breaches)
        st.error(f"Without intervention, first quality threshold is breached at **Month {first_breach}**. This is when automated alerts would fire and recalibration would be triggered.")
    else:
        st.success("No threshold breaches in the simulation period.")

    # Regional drift
    st.markdown("---")
    st.subheader("Regional Accuracy Drift")

    regional_data = []
    for d in drift:
        for region, mae in d["regional_mae"].items():
            regional_data.append({"Month": d["month"], "Region": region, "MAE": mae})
    rdf = pd.DataFrame(regional_data)
    if not rdf.empty:
        last_month = rdf[rdf["Month"] == rdf["Month"].max()]
        worst_region = last_month.loc[last_month["MAE"].idxmax(), "Region"]
        st.caption(f"By month {rdf['Month'].max()}, **{worst_region}** has the highest MAE — indicating this region's projects are hardest to score accurately as the model ages.")
    fig = px.line(rdf, x="Month", y="MAE", color="Region", markers=True)
    fig.add_hline(y=1.5, line_dash="dash", line_color="red", annotation_text="Warning")
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

    # Feedback rate decay
    st.markdown("---")
    st.subheader("Feedback Engagement Decay")
    st.markdown("User feedback is the oxygen of the operating model. When feedback drops, the system can't self-correct.")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ddf["month"], y=ddf["feedback_rate"], mode="lines+markers", name="Feedback Rate", line=dict(color="#3b82f6", width=3)))
    fig.add_trace(go.Scatter(x=ddf["month"], y=ddf["feedback_agreement_rate"], mode="lines+markers", name="Agreement Rate", line=dict(color="#8b5cf6", width=3)))
    fig.add_hline(y=0.25, line_dash="dash", line_color="red", annotation_text="Min Viable Feedback Rate")
    fig.add_hline(y=0.60, line_dash="dash", line_color="orange", annotation_text="Min Agreement Rate")
    fig.update_layout(height=400, xaxis_title="Month", yaxis_title="Rate")
    st.plotly_chart(fig, use_container_width=True)


# PAGE: System Health
elif page == "🔧 System Health":
    st.title("System Health & Operations")

    log_entries = load_log_entries()
    if not log_entries:
        st.info("No log data available yet.")
        st.stop()

    # Latency
    st.subheader("API Performance")
    latencies = [e["latency_seconds"] for e in log_entries if e.get("latency_seconds")]
    if latencies:
        lcol1, lcol2, lcol3, lcol4 = st.columns(4)
        lcol1.metric("Mean Latency", f"{sum(latencies)/len(latencies):.1f}s")
        sorted_lat = sorted(latencies)
        lcol2.metric("P50", f"{sorted_lat[len(sorted_lat)//2]:.1f}s")
        lcol3.metric("P95", f"{sorted_lat[int(len(sorted_lat)*0.95)]:.1f}s")
        lcol4.metric("Max", f"{max(sorted_lat):.1f}s")

    # Token usage & cost
    st.subheader("Cost Tracking")
    input_tokens = sum(e.get("input_tokens", 0) for e in log_entries)
    output_tokens = sum(e.get("output_tokens", 0) for e in log_entries)
    # Groq llama-3.1-8b-instant pricing: $0.05/M input, $0.08/M output
    est_cost = (input_tokens * 0.05 / 1_000_000) + (output_tokens * 0.08 / 1_000_000)
    hybrid_count = sum(1 for e in log_entries if e.get("scoring_method") == "hybrid")

    ccol1, ccol2, ccol3, ccol4, ccol5 = st.columns(5)
    ccol1.metric("Input Tokens", f"{input_tokens:,}")
    ccol2.metric("Output Tokens", f"{output_tokens:,}")
    ccol3.metric("LLM Calls", hybrid_count)
    ccol4.metric("Est. Cost (this run)", f"${est_cost:.4f}", help="Groq llama-3.1-8b-instant: $0.05/M input, $0.08/M output")
    ccol5.metric("Est. Monthly (weekly runs)", f"${est_cost * 4:.4f}")

    # Success rate & method breakdown
    st.subheader("Reliability & Method Breakdown")
    total = len(log_entries)
    success = sum(1 for e in log_entries if e.get("success"))
    rules_only_count = sum(1 for e in log_entries if e.get("scoring_method") == "rules_only")
    rcol1, rcol2, rcol3 = st.columns(3)
    rcol1.metric("Scoring Success Rate", f"{success}/{total} ({success/total:.0%})" if total > 0 else "N/A")
    rcol2.metric("Hybrid (Rule + AI)", f"{hybrid_count}/{total} ({hybrid_count/total:.0%})" if total > 0 else "N/A")
    rcol3.metric("Rules Only", f"{rules_only_count}/{total} ({rules_only_count/total:.0%})" if total > 0 else "N/A")

    # Data freshness
    st.markdown("---")
    st.subheader("Data Freshness Monitor")
    fresh_data = [{"Project": r["project"]["name"], "Region": r["project"]["region"],
                   "Days Since Update": r["project"]["days_since_last_update"],
                   "Cadence": r["project"]["reporting_cadence"]}
                  for r in results]
    fdf = pd.DataFrame(fresh_data).sort_values("Days Since Update", ascending=False)
    stale = fdf[fdf["Days Since Update"] > 14]
    if not stale.empty:
        st.warning(f"⚠️ {len(stale)} projects have stale data (>14 days)")
        st.dataframe(stale, use_container_width=True, hide_index=True)
    else:
        st.success("✅ All projects have fresh data")

    # Escalation rules
    st.markdown("---")
    st.subheader("📋 Escalation Rules")
    st.markdown("""
| Trigger | Action | Owner | SLA |
|---|---|---|---|
| Health score ≤ 3 | Flag for Portfolio Review | Regional Director | 24 hours |
| Health score ≤ 4 | Notify Regional Director | Platform team (auto) | Immediate |
| Two consecutive declines | Root cause investigation | Project Controls | 48 hours |
| Data stale > 14 days | Dashboard flag + PM notification | Platform team (auto) | Immediate |
| False positive rate > 10% | Prompt recalibration review | AI Engineering | 1 week |
| Feedback agreement < 60% | Scoring model review | AI Eng + Business | 2 weeks |
| Feedback rate < 25% | Engagement intervention | Business owner | 2 weeks |
    """)
