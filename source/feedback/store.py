"""Feedback storage — captures PM responses to AI assessments."""

import json
import os
from datetime import datetime

from source import config


def load_feedback() -> list[dict]:
    if os.path.exists(config.FEEDBACK_PATH):
        with open(config.FEEDBACK_PATH) as f:
            return json.load(f)
    return []


def save_feedback_entry(
    project_id: str,
    ai_score: int,
    user_agrees: bool,
    user_suggested_score: int | None = None,
    comment: str = "",
    user_role: str = "project_manager",
) -> dict:
    feedback = load_feedback()
    entry = {
        "timestamp": datetime.now().isoformat(),
        "project_id": project_id,
        "ai_score": ai_score,
        "user_agrees": user_agrees,
        "user_suggested_score": user_suggested_score,
        "comment": comment,
        "user_role": user_role,
    }
    feedback.append(entry)
    with open(config.FEEDBACK_PATH, "w") as f:
        json.dump(feedback, f, indent=2)
    return entry


def get_feedback_summary() -> dict:
    feedback = load_feedback()
    if not feedback:
        return {"total": 0, "agreement_rate": 0, "avg_score_delta": 0}

    total = len(feedback)
    agrees = sum(1 for f in feedback if f["user_agrees"])
    deltas = [
        abs(f["ai_score"] - f["user_suggested_score"])
        for f in feedback
        if f.get("user_suggested_score") is not None
    ]

    by_project = {}
    for f in feedback:
        pid = f["project_id"]
        if pid not in by_project:
            by_project[pid] = {"agrees": 0, "disagrees": 0}
        if f["user_agrees"]:
            by_project[pid]["agrees"] += 1
        else:
            by_project[pid]["disagrees"] += 1

    disputed = sorted(by_project.items(), key=lambda x: x[1]["disagrees"], reverse=True)[:5]

    return {
        "total": total,
        "agreement_rate": round(agrees / total, 3),
        "avg_score_delta": round(sum(deltas) / len(deltas), 2) if deltas else 0,
        "feedback_by_project": {k: {"agrees": v["agrees"], "disagrees": v["disagrees"]} for k, v in by_project.items()},
        "most_disputed": [d[0] for d in disputed if d[1]["disagrees"] > 0],
    }
