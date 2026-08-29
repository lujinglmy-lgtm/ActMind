from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

from actmind.evaluation.metrics import acceptance_gates, calculate_metrics


def materialize(row: dict, direct: float, margin: float, llm_confidence: float) -> dict:
    base = {
        key: row[key]
        for key in (
            "id", "text", "expected_primary_intent", "expected_secondary_intents",
            "expected_agent", "clarification_allowed", "tags", "latency_ms",
        )
    }
    if row.get("error"):
        return {**base, "error": row["error"]}
    if row.get("pattern_result"):
        result = row["pattern_result"]
        return {
            **base,
            "predicted_primary_intent": result["primary_intent"],
            "predicted_secondary_intents": result.get("secondary_intents", []),
            "predicted_agent": result["target_agent"],
            "requires_clarification": result.get("requires_clarification", False),
            "decision_source": "pattern",
        }
    candidates = row["candidates"]
    top = candidates[0]
    score_margin = top["score"] - candidates[1]["score"] if len(candidates) > 1 else top["score"]
    if top["score"] >= direct and score_margin >= margin:
        return {
            **base,
            "predicted_primary_intent": top["intent"],
            "predicted_secondary_intents": [],
            "predicted_agent": top["target_agent"],
            "requires_clarification": False,
            "decision_source": "embedding",
        }
    decision = row["llm_decision"]
    selected = next(
        (item for item in candidates if item["intent"] == decision["primary_intent"]),
        top,
    )
    clarify = decision.get("requires_clarification", False) or decision["confidence"] < llm_confidence
    return {
        **base,
        "predicted_primary_intent": decision["primary_intent"],
        "predicted_secondary_intents": decision.get("secondary_intents", []),
        "predicted_agent": "general_agent" if clarify else selected["target_agent"],
        "requires_clarification": clarify,
        "decision_source": "llm",
    }


def score(metrics: dict) -> float:
    llm_share = metrics["decision_sources"].get("llm", 0) / metrics["total"]
    return (
        metrics["primary_accuracy"] * 4
        + metrics["macro_f1"] * 3
        + metrics["agent_accuracy"] * 2
        + metrics["high_risk_recall"] * 2
        + metrics["clarification_recall"]
        - metrics["cross_domain_errors"] * 0.1
        - metrics["errors"] * 0.2
        - llm_share * 0.03
    )


def main():
    parser = argparse.ArgumentParser(description="Calibrate shared ActMind route thresholds")
    parser.add_argument("--probe", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    probes = [json.loads(path.read_text(encoding="utf-8")) for path in args.probe]
    grid = itertools.product(
        [round(value / 100, 2) for value in range(70, 93, 2)],
        [round(value / 100, 2) for value in range(0, 17, 4)],
        [round(value / 100, 2) for value in range(50, 81, 5)],
    )
    ranked = []
    for direct, margin, llm_confidence in grid:
        providers = {}
        total_score = 0.0
        for probe in probes:
            rows = [materialize(row, direct, margin, llm_confidence) for row in probe["cases"]]
            metrics = calculate_metrics(rows)
            provider = probe["metadata"]["llm_provider"]
            providers[provider] = {
                "metrics": metrics,
                "acceptance": acceptance_gates(metrics),
            }
            total_score += score(metrics)
        ranked.append({
            "thresholds": {
                "direct_threshold": direct,
                "min_margin": margin,
                "llm_min_confidence": llm_confidence,
            },
            "score": round(total_score / len(probes), 6),
            "all_providers_pass": all(item["acceptance"]["passed"] for item in providers.values()),
            "providers": providers,
        })
    ranked.sort(key=lambda item: (item["all_providers_pass"], item["score"]), reverse=True)
    payload = {
        "probe_files": [str(path) for path in args.probe],
        "grid_size": len(ranked),
        "recommended": ranked[0],
        "top_20": ranked[:20],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["recommended"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
