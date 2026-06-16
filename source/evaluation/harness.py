"""Evaluation harness - compares AI scores to ground truth."""

import json
import os
from datetime import datetime

from source import config


def load_results(path: str = None) -> list[dict]:
    path = path or config.SCORED_PATH
    with open(path) as f:
        return json.load(f)


def compute_metrics(results: list[dict]) -> dict:
    """Compute evaluation metrics from scored results."""
    valid = [r for r in results if isinstance(r["assessment"].get("health_score"), int)]

    if not valid:
        return {"error": "No valid scores to evaluate"}

    scores = [(r["assessment"]["health_score"], r["project"]["ground_truth_score"]) for r in valid]
    diffs = [abs(ai - truth) for ai, truth in scores]

    exact_match = sum(1 for d in diffs if d == 0) / len(diffs)
    within_1 = sum(1 for d in diffs if d <= 1) / len(diffs)
    within_2 = sum(1 for d in diffs if d <= 2) / len(diffs)
    mean_abs_error = sum(diffs) / len(diffs)

    false_positives = sum(1 for ai, truth in scores if ai >= 7 and truth <= 5)
    total_actually_troubled = sum(1 for _, truth in scores if truth <= 5)
    fp_rate = false_positives / total_actually_troubled if total_actually_troubled > 0 else 0

    false_negatives = sum(1 for ai, truth in scores if ai <= 4 and truth >= 7)
    total_actually_healthy = sum(1 for _, truth in scores if truth >= 7)
    fn_rate = false_negatives / total_actually_healthy if total_actually_healthy > 0 else 0

    region_metrics = {}
    for region in ["North America", "Europe", "Middle East"]:
        rr = [r for r in valid if r["project"]["region"] == region]
        if rr:
            rd = [abs(r["assessment"]["health_score"] - r["project"]["ground_truth_score"]) for r in rr]
            region_metrics[region] = {
                "count": len(rr),
                "mean_abs_error": round(sum(rd) / len(rd), 2),
                "within_1": round(sum(1 for d in rd if d <= 1) / len(rd), 2),
                "within_2": round(sum(1 for d in rd if d <= 2) / len(rd), 2),
            }

    category_metrics = {}
    for cat in ["healthy", "hidden_trouble", "troubled_but_explained", "clearly_troubled"]:
        cr = [r for r in valid if r["project"]["health_category"] == cat]
        if cr:
            cs = [(r["assessment"]["health_score"], r["project"]["ground_truth_score"]) for r in cr]
            cd = [abs(ai - t) for ai, t in cs]
            category_metrics[cat] = {
                "count": len(cr),
                "mean_abs_error": round(sum(cd) / len(cd), 2),
                "within_1": round(sum(1 for d in cd if d <= 1) / len(cd), 2),
                "avg_ai_score": round(sum(ai for ai, _ in cs) / len(cs), 1),
                "avg_truth_score": round(sum(t for _, t in cs) / len(cs), 1),
            }

    confidence_metrics = {}
    for conf in ["high", "medium", "low"]:
        cr = [r for r in valid if r["assessment"].get("confidence") == conf]
        if cr:
            cd = [abs(r["assessment"]["health_score"] - r["project"]["ground_truth_score"]) for r in cr]
            confidence_metrics[conf] = {"count": len(cr), "mean_abs_error": round(sum(cd) / len(cd), 2)}

    return {
        "timestamp": datetime.now().isoformat(),
        "total_projects": len(results),
        "valid_scores": len(valid),
        "overall": {
            "exact_match_rate": round(exact_match, 3),
            "within_1_rate": round(within_1, 3),
            "within_2_rate": round(within_2, 3),
            "mean_absolute_error": round(mean_abs_error, 2),
            "false_positive_rate": round(fp_rate, 3),
            "false_negative_rate": round(fn_rate, 3),
        },
        "by_region": region_metrics,
        "by_category": category_metrics,
        "by_confidence": confidence_metrics,
        "latency": _compute_latency_stats(),
    }


def generate_eval_report(metrics: dict) -> str:
    """Generate a human-readable evaluation report."""
    lines = [
        "=" * 60,
        "PROJECT HEALTH SCORING - EVALUATION REPORT",
        f"Generated: {metrics['timestamp']}",
        "=" * 60,
    ]

    o = metrics["overall"]
    lines += [
        f"\nOVERALL ({metrics['valid_scores']}/{metrics['total_projects']} scored)",
        f"  Exact match:         {o['exact_match_rate']:.1%}",
        f"  Within ±1:           {o['within_1_rate']:.1%}",
        f"  Within ±2:           {o['within_2_rate']:.1%}",
        f"  Mean Abs Error:      {o['mean_absolute_error']:.2f}",
        f"  False Positive Rate: {o['false_positive_rate']:.1%}  (AI says healthy, actually troubled)",
        f"  False Negative Rate: {o['false_negative_rate']:.1%}  (AI says troubled, actually healthy)",
    ]

    lines.append("\nBY REGION")
    for region, rm in metrics.get("by_region", {}).items():
        lines.append(f"  {region} (n={rm['count']}): MAE={rm['mean_abs_error']:.2f}, ±1={rm['within_1']:.0%}, ±2={rm['within_2']:.0%}")

    lines.append("\nBY CATEGORY (does the AI catch hidden trouble?)")
    for cat, cm in metrics.get("by_category", {}).items():
        lines.append(f"  {cat} (n={cm['count']}): AI avg={cm['avg_ai_score']:.1f}, Truth avg={cm['avg_truth_score']:.1f}, MAE={cm['mean_abs_error']:.2f}")

    lines.append("\nBY CONFIDENCE")
    for conf, cm in metrics.get("by_confidence", {}).items():
        lines.append(f"  {conf} (n={cm['count']}): MAE={cm['mean_abs_error']:.2f}")

    if metrics.get("latency"):
        lat = metrics["latency"]
        lines.append(f"\nLATENCY  mean={lat['mean_seconds']:.1f}s  p50={lat['p50_seconds']:.1f}s  p95={lat['p95_seconds']:.1f}s  max={lat['max_seconds']:.1f}s")

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)


def _compute_latency_stats() -> dict:
    if not os.path.exists(config.SCORING_LOG_PATH):
        return {}
    latencies = []
    with open(config.SCORING_LOG_PATH) as f:
        for line in f:
            entry = json.loads(line)
            if entry.get("latency_seconds"):
                latencies.append(entry["latency_seconds"])
    if not latencies:
        return {}
    latencies.sort()
    return {
        "mean_seconds": round(sum(latencies) / len(latencies), 2),
        "p50_seconds": round(latencies[len(latencies) // 2], 2),
        "p95_seconds": round(latencies[int(len(latencies) * 0.95)], 2),
        "max_seconds": round(max(latencies), 2),
    }
