import json
from pathlib import Path

from actmind.core.config import BACKEND_ROOT
from actmind.evaluation.dataset import load_dataset
from actmind.evaluation.metrics import acceptance_gates, calculate_metrics


DATASET_DIR = BACKEND_ROOT / "evaluation" / "datasets"


def test_versioned_route_datasets_are_independent_and_complete() -> None:
    calibration = load_dataset(DATASET_DIR / "route_calibration_v1.jsonl")
    locked_test = load_dataset(DATASET_DIR / "route_test_v1.jsonl")
    rows = calibration + locked_test

    assert len(calibration) == 240
    assert len(locked_test) == 160
    assert len({row.id for row in rows}) == 400
    assert len({row.text for row in rows}) == 400
    assert len({row.expected_primary_intent for row in rows}) == 19
    assert {row.expected_agent for row in rows} == {
        "general_agent", "medicine_agent", "order_agent"
    }


def test_metrics_and_acceptance_gates_for_perfect_predictions() -> None:
    cases = load_dataset(DATASET_DIR / "route_test_v1.jsonl")
    rows = [
        {
            **json.loads(case.model_dump_json()),
            "predicted_primary_intent": case.expected_primary_intent,
            "predicted_secondary_intents": case.expected_secondary_intents,
            "predicted_agent": case.expected_agent,
            "requires_clarification": case.clarification_allowed,
            "decision_source": "llm",
            "latency_ms": 1,
        }
        for case in cases
    ]
    metrics = calculate_metrics(rows)

    assert metrics["primary_accuracy"] == 1.0
    assert metrics["macro_f1"] == 1.0
    assert metrics["agent_accuracy"] == 1.0
    assert acceptance_gates(metrics)["passed"] is True
