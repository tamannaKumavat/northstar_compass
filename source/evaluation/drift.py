"""Drift simulation — models scoring quality degradation over time."""

import random


def generate_drift_simulation(months: int = 6) -> list[dict]:
    """
    Simulate how scoring accuracy degrades without active maintenance.
    Returns one record per month for the Drift Simulation dashboard page.
    Middle East accuracy degrades fastest due to different reporting culture.
    """
    simulation = []
    for month in range(1, months + 1):
        base_mae = 0.8
        drift_factor = 1 + (month * 0.08) + random.uniform(-0.05, 0.1)

        regional_drift = {
            "North America": drift_factor * 1.0,
            "Europe":        drift_factor * 1.1,
            "Middle East":   drift_factor * 1.4,
        }
        category_drift = {
            "healthy":                drift_factor * 0.8,
            "hidden_trouble":         drift_factor * 1.5,
            "troubled_but_explained": drift_factor * 1.3,
            "clearly_troubled":       drift_factor * 0.9,
        }
        feedback_rate = max(0.15, 0.65 - (month * 0.08) + random.uniform(-0.05, 0.05))

        simulation.append({
            "month": month,
            "overall_mae": round(base_mae * drift_factor, 2),
            "false_positive_rate": round(min(0.35, 0.05 + month * 0.03 + random.uniform(-0.02, 0.03)), 3),
            "false_negative_rate": round(min(0.25, 0.03 + month * 0.02 + random.uniform(-0.01, 0.02)), 3),
            "within_1_rate": round(max(0.3, 0.75 - month * 0.06 + random.uniform(-0.03, 0.03)), 3),
            "regional_mae": {k: round(base_mae * v, 2) for k, v in regional_drift.items()},
            "category_mae": {k: round(base_mae * v, 2) for k, v in category_drift.items()},
            "feedback_rate": round(feedback_rate, 3),
            "feedback_agreement_rate": round(max(0.4, 0.82 - month * 0.05 + random.uniform(-0.03, 0.03)), 3),
            "avg_latency_seconds": round(3.2 + month * 0.4 + random.uniform(-0.3, 0.5), 1),
            "total_projects_scored": 30 + month * 3,
        })
    return simulation
