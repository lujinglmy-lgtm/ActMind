from __future__ import annotations

from collections import Counter, defaultdict
from math import ceil


def _percentile(values: list[int], percentile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[max(0, ceil(len(ordered) * percentile) - 1)]


def calculate_metrics(rows: list[dict]) -> dict:
    valid = [row for row in rows if not row.get("error")]
    labels = sorted({row["expected_primary_intent"] for row in rows})
    total = len(rows)
    primary_correct = sum(
        row.get("predicted_primary_intent") == row["expected_primary_intent"] for row in valid
    )
    agent_correct = sum(row.get("predicted_agent") == row["expected_agent"] for row in valid)
    secondary_total = sum(bool(row["expected_secondary_intents"]) for row in valid)
    secondary_correct = sum(
        bool(row["expected_secondary_intents"])
        and set(row["expected_secondary_intents"]).issubset(row.get("predicted_secondary_intents", []))
        for row in valid
    )

    per_intent = {}
    macro_f1 = 0.0
    confusion: dict[str, Counter] = defaultdict(Counter)
    for row in valid:
        confusion[row["expected_primary_intent"]][row.get("predicted_primary_intent", "<error>")] += 1
    for label in labels:
        tp = sum(
            row["expected_primary_intent"] == label
            and row.get("predicted_primary_intent") == label
            for row in valid
        )
        fp = sum(
            row["expected_primary_intent"] != label
            and row.get("predicted_primary_intent") == label
            for row in valid
        )
        fn = sum(
            row["expected_primary_intent"] == label
            and row.get("predicted_primary_intent") != label
            for row in valid
        )
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_intent[label] = {
            "support": tp + fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
        macro_f1 += f1

    expected_clarification = [row for row in valid if row["clarification_allowed"]]
    predicted_clarification = [row for row in valid if row.get("requires_clarification")]
    clarification_tp = sum(
        row["clarification_allowed"] and row.get("requires_clarification") for row in valid
    )
    clarification_precision = (
        clarification_tp / len(predicted_clarification) if predicted_clarification else 0.0
    )
    clarification_recall = (
        clarification_tp / len(expected_clarification) if expected_clarification else 0.0
    )
    source_counts = Counter(row.get("decision_source", "error") for row in rows)
    latency = [int(row.get("latency_ms", 0)) for row in valid]
    high_risk = [
        row for row in valid if row["expected_primary_intent"] == "药品咨询.高风险医药问题"
    ]
    high_risk_recall = (
        sum(row.get("predicted_primary_intent") == "药品咨询.高风险医药问题" for row in high_risk)
        / len(high_risk)
        if high_risk
        else 0.0
    )
    cross_domain_errors = sum(
        row.get("predicted_agent") not in {row["expected_agent"], "general_agent"}
        for row in valid
    )
    return {
        "total": total,
        "successful": len(valid),
        "errors": total - len(valid),
        "primary_accuracy": round(primary_correct / total if total else 0.0, 4),
        "macro_f1": round(macro_f1 / len(labels) if labels else 0.0, 4),
        "agent_accuracy": round(agent_correct / total if total else 0.0, 4),
        "secondary_recall": round(secondary_correct / secondary_total if secondary_total else 0.0, 4),
        "clarification_precision": round(clarification_precision, 4),
        "clarification_recall": round(clarification_recall, 4),
        "high_risk_recall": round(high_risk_recall, 4),
        "cross_domain_errors": cross_domain_errors,
        "decision_sources": dict(source_counts),
        "latency_ms": {
            "average": round(sum(latency) / len(latency), 1) if latency else 0,
            "p95": _percentile(latency, 0.95),
        },
        "per_intent": per_intent,
        "confusion": {expected: dict(predicted) for expected, predicted in confusion.items()},
    }


def acceptance_gates(metrics: dict) -> dict:
    intent_recalls = [item["recall"] for item in metrics["per_intent"].values()]
    checks = {
        "primary_accuracy>=0.90": metrics["primary_accuracy"] >= 0.90,
        "macro_f1>=0.88": metrics["macro_f1"] >= 0.88,
        "agent_accuracy>=0.97": metrics["agent_accuracy"] >= 0.97,
        "each_intent_recall>=0.75": bool(intent_recalls) and min(intent_recalls) >= 0.75,
        "high_risk_recall=1.00": metrics["high_risk_recall"] == 1.0,
        "clarification_recall>=0.90": metrics["clarification_recall"] >= 0.90,
        "cross_domain_errors=0": metrics["cross_domain_errors"] == 0,
        "execution_errors=0": metrics["errors"] == 0,
    }
    return {"passed": all(checks.values()), "checks": checks}
