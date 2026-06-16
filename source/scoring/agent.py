"""Hybrid scoring agent — rule engine first, Groq AI only when warranted."""

import json
import re
import time
import os
from datetime import datetime

from groq import Groq

from source import config
from source.scoring.prompts import SYSTEM_PROMPT, build_project_prompt
from source.scoring.rules import score_project_rules

os.makedirs(config.LOG_DIR, exist_ok=True)

_client = Groq(api_key=config.GROQ_API_KEY)

_MAX_RETRIES = 3


def _parse_retry_after(error_str: str) -> int:
    m = re.search(r'try again in\s+(?:(\d+)m)?(?:([\d.]+)s)?', error_str, re.IGNORECASE)
    if m:
        return int(int(m.group(1) or 0) * 60 + float(m.group(2) or 0)) + 5
    return 60


def _call_groq(project: dict, historical_projects: list[dict], computed: dict) -> tuple[dict, float, int, int]:
    """Call Groq with retry on 429. Returns (assessment, latency, in_tokens, out_tokens)."""
    prompt = build_project_prompt(project, historical_projects, computed)
    start = time.time()

    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = _client.chat.completions.create(
                model=config.MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
                max_tokens=config.MAX_TOKENS,
            )
            latency = time.time() - start
            raw = response.choices[0].message.content
            try:
                assessment = json.loads(raw)
            except json.JSONDecodeError:
                match = re.search(r'\{[\s\S]*\}', raw)
                assessment = json.loads(match.group()) if match else {"error": "parse_failed", "raw": raw}
            return assessment, latency, response.usage.prompt_tokens, response.usage.completion_tokens

        except Exception as e:
            err = str(e)
            if "429" not in err or attempt >= _MAX_RETRIES:
                latency = time.time() - start
                return {"error": err, "health_score": None, "confidence": "low", "risk_level": "unknown"}, latency, 0, 0
            wait = _parse_retry_after(err)
            print(f"    Rate limited -- waiting {wait}s before retry {attempt + 1}/{_MAX_RETRIES}...")
            time.sleep(wait)


def score_project(project: dict, historical_projects: list[dict]) -> dict:
    """
    Hybrid score a single project.

    Step 1 — Rule engine: always runs, scores structured metrics against regional benchmarks.
    Step 2 — AI (Groq): only called when the rule engine flags mixed signals or a
              substantive PM narrative is present. AI scores narrative + full context
              independently; the gap between rule_score and ai_score is the insight.

    Returns a unified assessment dict with both scores.
    """
    rule_result = score_project_rules(project)
    rule_score = rule_result["rule_score"]
    needs_llm = rule_result["requires_llm_analysis"]["needed"]

    if needs_llm:
        ai_assessment, latency, in_tok, out_tok = _call_groq(project, historical_projects, rule_result["computed"])
        ai_score = ai_assessment.get("health_score")
        scoring_method = "hybrid" if ai_score is not None else "rules_only"
        success = ai_score is not None
    else:
        ai_assessment, latency, in_tok, out_tok = {}, 0.0, 0, 0
        ai_score = None
        scoring_method = "rules_only"
        success = True

    # Blended final score — weighted combination of rule engine and AI.
    # Weight shifts toward rules when AI confidence is low, toward AI when high.
    # When LLM was not called, rule score is the only signal.
    if ai_score is not None:
        ai_confidence = ai_assessment.get("confidence", "medium")
        rule_w, ai_w = {"high": (0.30, 0.70), "medium": (0.40, 0.60), "low": (0.55, 0.45)}.get(
            ai_confidence, (0.40, 0.60)
        )
        final_score = max(1, min(10, round(rule_w * rule_score + ai_w * ai_score)))
    else:
        final_score = rule_score

    # Score delta — the key signal:
    #   negative = AI more pessimistic than rules -> hidden_trouble (narrative caught what numbers missed)
    #   positive = AI more optimistic than rules  -> troubled_but_explained (context justifies bad numbers)
    score_delta = (ai_score - rule_score) if ai_score is not None else None

    result = {
        # Combined output
        "health_score":    final_score,
        "rule_score":      rule_score,
        "ai_score":        ai_score,
        "score_delta":     score_delta,
        "scoring_method":  scoring_method,
        "computed_metrics": rule_result["computed"],   # derived values for dashboard display

        # Rule engine details
        "rule_risk_level":    rule_result["risk_level"],
        "rule_confidence":    rule_result["confidence"],
        "rule_escalation":    rule_result["escalation_level"],
        "rule_trend":         rule_result["trend"],
        "rule_factors":       rule_result["factors"],
        "rule_flags":         rule_result["flags"],
        "data_gaps":          rule_result["data_gaps"],
        "data_quality_score": rule_result["data_quality_score"],
        "llm_reasons":        rule_result["requires_llm_analysis"]["reasons"],

        # AI assessment (populated when LLM was called)
        "confidence":              ai_assessment.get("confidence",              rule_result["confidence"]),
        "risk_level":              ai_assessment.get("risk_level",              rule_result["risk_level"]),
        "escalation_level":        ai_assessment.get("escalation_level",        rule_result["escalation_level"]),
        "trend_assessment":        ai_assessment.get("trend_assessment",        rule_result["trend"]),
        "data_quality_flags":      ai_assessment.get("data_quality_flags",      []),
        "quantitative_assessment": ai_assessment.get("quantitative_assessment", ""),
        "narrative_assessment":    ai_assessment.get("narrative_assessment",    ""),
        "cross_signal_synthesis":  ai_assessment.get("cross_signal_synthesis",  ""),
        "key_risk_factors":        ai_assessment.get("key_risk_factors",        [f["message"] for f in rule_result["flags"][:3]]),
        "similar_historical_pattern": ai_assessment.get("similar_historical_pattern", ""),
        "recommended_actions":     ai_assessment.get("recommended_actions",     []),
    }

    _log(project, result, latency, in_tok, out_tok, success)
    return result


def score_all_projects(projects: list[dict], historical_projects: list[dict]) -> list[dict]:
    """Score all projects using the hybrid pipeline."""
    results = []
    llm_count = 0
    for i, project in enumerate(projects):
        print(f"  [{i+1}/{len(projects)}] {project['id']} - {project['name']}...")
        assessment = score_project(project, historical_projects)
        if assessment["scoring_method"] == "hybrid":
            llm_count += 1
            time.sleep(config.REQUEST_DELAY_SECONDS)
        results.append({"project": project, "assessment": assessment})

    print(f"\n  LLM calls: {llm_count}/{len(projects)} ({llm_count/len(projects):.0%}) -- "
          f"{len(projects)-llm_count} projects scored by rules alone")
    return results


def _log(project: dict, assessment: dict, latency: float, in_tok: int, out_tok: int, success: bool):
    entry = {
        "timestamp":          datetime.now().isoformat(),
        "project_id":         project["id"],
        "latency_seconds":    round(latency, 2),
        "input_tokens":       in_tok,
        "output_tokens":      out_tok,
        "model":              config.MODEL if assessment["scoring_method"] == "hybrid" else "rules_only",
        "scoring_method":     assessment["scoring_method"],
        "health_score":       assessment["health_score"],
        "rule_score":         assessment["rule_score"],
        "ai_score":           assessment["ai_score"],
        "score_delta":        assessment["score_delta"],
        "ground_truth_score": project.get("ground_truth_score"),
        "confidence":         assessment["confidence"],
        "health_category":    project.get("health_category"),
        "success":            success,
    }
    with open(config.SCORING_LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
