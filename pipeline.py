"""
NorthStar Pipeline - clean -> score -> eval -> feedback

Expects raw project data at data/raw_projects.json.
To create test data: python scripts/generate_data.py
                  or: python scripts/generate_messy_data.py

Usage:
    python pipeline.py
    python pipeline.py --steps clean,score
"""

import argparse
import json
import os
import sys
import time

from source import config
from source.data import clean_projects, generate_cleaning_report
from source.scoring import score_all_projects
from source.evaluation import compute_metrics, generate_eval_report, generate_drift_simulation
from source.feedback import get_feedback_summary

os.makedirs(config.DATA_DIR, exist_ok=True)
os.makedirs(config.LOG_DIR, exist_ok=True)

STEPS = ["clean", "score", "eval", "feedback"]


def _header(title: str):
    print(f"\n{'=' * 55}")
    print(f"  {title}")
    print(f"{'=' * 55}")


def _check(path: str, label: str) -> bool:
    if not os.path.exists(path):
        print(f"  [MISSING] {label} not found at {path}")
        return False
    return True


# Step 1 - Clean

def step_clean():
    _header("STEP 1 - Data Cleaning")

    if not _check(config.RAW_PROJECTS_PATH, "raw_projects.json"):
        print("  Place raw project data at data/raw_projects.json")
        print("  Or run: python scripts/generate_messy_data.py")
        return False

    with open(config.RAW_PROJECTS_PATH) as f:
        raw = json.load(f)

    result = clean_projects(raw)
    report = generate_cleaning_report(result)

    with open(config.PROJECTS_PATH, "w") as f:
        json.dump(result.cleaned, f, indent=2)
    with open(config.CLEANING_REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    print(report)
    s = result.summary()
    print(f"  Accepted: {s['accepted']}  Dropped: {s['dropped']}  Issues fixed: {s['total_issues_found']}")
    print(f"  Cleaned data    -> {config.PROJECTS_PATH}")
    print(f"  Cleaning report -> {config.CLEANING_REPORT_PATH}")
    return True


# Step 2 - Score

def step_score():
    _header("STEP 2 - Hybrid Scoring (Rules + AI)")

    if not _check(config.PROJECTS_PATH, "projects.json"):
        print("  Run the clean step first.")
        return False
    if not _check(config.HISTORICAL_PATH, "historical_projects.json"):
        print("  Run: python source/data/scripts/generate_messy_data.py")
        return False

    with open(config.PROJECTS_PATH) as f:
        projects = json.load(f)
    with open(config.HISTORICAL_PATH) as f:
        historical = json.load(f)

    print(f"  Scoring {len(projects)} projects  [rules always | AI when warranted]")
    t0 = time.time()
    results = score_all_projects(projects, historical)

    with open(config.SCORED_PATH, "w") as f:
        json.dump(results, f, indent=2)

    elapsed = time.time() - t0
    success = sum(1 for r in results if r["assessment"].get("health_score") is not None)
    print(f"\n  Done in {elapsed:.1f}s  |  {success}/{len(results)} scored successfully")
    print(f"  Saved -> {config.SCORED_PATH}")

    # Table: Rule | AI | Final | Truth | Delta | Method
    print(f"\n  {'ID':<18} | {'Project':<36} | Rule | AI  | Final | Truth | Delta | Method")
    print("  " + "-" * 100)
    for r in results:
        p, a = r["project"], r["assessment"]
        rule  = str(a.get("rule_score", "?"))
        ai    = str(a.get("ai_score")) if a.get("ai_score") is not None else "-"
        final = str(a.get("health_score")) if a.get("health_score") is not None else "ERR"
        truth = str(p.get("ground_truth_score", "?"))
        hs    = a.get("health_score")
        gt    = p.get("ground_truth_score")
        delta = str(abs(hs - gt)) if isinstance(hs, int) and isinstance(gt, int) else "N/A"
        method = a.get("scoring_method", "?")[:10]
        print(f"  {p['id']:<18} | {p['name']:<36} | {rule:>4} | {ai:>3} | {final:>5} | {truth:>5} | {delta:>5} | {method}")

    return True


# Step 3 - Evaluate

def step_eval():
    _header("STEP 3 - Evaluation")

    if not _check(config.SCORED_PATH, "scored_projects.json"):
        print("  Run the score step first.")
        return False

    with open(config.SCORED_PATH) as f:
        results = json.load(f)

    metrics = compute_metrics(results)

    with open(config.EVAL_METRICS_PATH, "w") as f:
        json.dump(metrics, f, indent=2)

    report = generate_eval_report(metrics)
    with open(config.EVAL_REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    drift = generate_drift_simulation()
    with open(config.DRIFT_SIMULATION_PATH, "w") as f:
        json.dump(drift, f, indent=2)

    print(report)
    print(f"  Saved -> {config.EVAL_METRICS_PATH}")
    print(f"  Saved -> {config.EVAL_REPORT_PATH}")
    print(f"  Saved -> {config.DRIFT_SIMULATION_PATH}")
    return True


# Step 4 - Feedback summary

def step_feedback():
    _header("STEP 4 - Feedback Summary")

    summary = get_feedback_summary()

    if summary["total"] == 0:
        print("  No feedback collected yet. Submit feedback via the dashboard.")
        return True

    print(f"  Total entries:    {summary['total']}")
    print(f"  Agreement rate:   {summary['agreement_rate']:.1%}")
    print(f"  Avg score delta:  {summary['avg_score_delta']:.2f}")
    if summary["most_disputed"]:
        print(f"  Most disputed:    {', '.join(summary['most_disputed'])}")

    return True


# Entrypoint

_STEP_FNS = {
    "clean":    step_clean,
    "score":    step_score,
    "eval":     step_eval,
    "feedback": step_feedback,
}


def main():
    parser = argparse.ArgumentParser(description="NorthStar scoring pipeline")
    parser.add_argument(
        "--steps",
        default=",".join(STEPS),
        help=f"Comma-separated steps. Available: {', '.join(STEPS)}",
    )
    args = parser.parse_args()

    requested = [s.strip() for s in args.steps.split(",")]
    unknown = [s for s in requested if s not in STEPS]
    if unknown:
        print(f"Unknown steps: {unknown}. Valid: {STEPS}")
        sys.exit(1)

    print(f"\nNorthStar Pipeline  |  steps: {', '.join(requested)}")

    run_results = {}
    for step in requested:
        ok = _STEP_FNS[step]()
        run_results[step] = "OK" if ok else "FAILED"

    _header("PIPELINE COMPLETE")
    for step, status in run_results.items():
        icon = "[OK]  " if status == "OK" else "[FAIL]"
        print(f"  {icon}  {step}: {status}")

    if "FAILED" in run_results.values():
        sys.exit(1)


if __name__ == "__main__":
    main()
