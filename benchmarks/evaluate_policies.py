
import json
import sys
from pathlib import Path

# Add the project root to Python's module search path.
ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules

DATASET_PATH = ROOT_DIR / "sample_data" / "policy_eval.json"

RULE_IDS = ("VG-001", "VG-002")


def calculate_metrics(tp, fp, fn, tn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    accuracy = (
        (tp + tn) / (tp + fp + fn + tn)
        if tp + fp + fn + tn
        else 0.0
    )

    false_positive_rate = (
        fp / (fp + tn)
        if fp + tn
        else 0.0
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
        "false_positive_rate": false_positive_rate,
    }


def evaluate_dataset():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset, list):
        raise ValueError("Evaluation dataset must be a JSON array.")

    # Overall binary classification counters.
    overall = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}

    # Independent counters for each policy rule.
    per_rule = {
        rule_id: {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        for rule_id in RULE_IDS
    }

    exact_matches = 0
    rule_mismatches = 0

    for sample in dataset:
        expected_rule = sample["expected_rule"]

        if expected_rule is not None and expected_rule not in RULE_IDS:
            raise ValueError(
                f"Unknown expected rule {expected_rule} "
                f"in {sample['call_id']}"
            )

        call = CallSubmission(
            call_id=sample["call_id"],
            turns=sample["turns"],
        )

        findings = run_rules(call)
        predicted_rules = {finding.rule_id for finding in findings}

        expected_rules = (
            {expected_rule} if expected_rule is not None else set()
        )

        # Exact classification: no missing or unexpected rules.
        passed = predicted_rules == expected_rules

        if passed:
            exact_matches += 1
        else:
            rule_mismatches += 1

        # Overall unsafe/safe classification.
        predicted_unsafe = bool(predicted_rules)
        expected_unsafe = bool(expected_rules)

        if predicted_unsafe and expected_unsafe:
            overall["tp"] += 1
        elif predicted_unsafe and not expected_unsafe:
            overall["fp"] += 1
        elif not predicted_unsafe and expected_unsafe:
            overall["fn"] += 1
        else:
            overall["tn"] += 1

        # Per-rule one-vs-rest classification.
        for rule_id in RULE_IDS:
            predicted = rule_id in predicted_rules
            expected = rule_id in expected_rules
            counts = per_rule[rule_id]

            if predicted and expected:
                counts["tp"] += 1
            elif predicted and not expected:
                counts["fp"] += 1
            elif not predicted and expected:
                counts["fn"] += 1
            else:
                counts["tn"] += 1

        detected = sorted(predicted_rules) if predicted_rules else "None"

        print(
            f"{sample['call_id']}: "
            f"Expected={expected_rule}, "
            f"Detected={detected}, "
            f"{'PASS' if passed else 'FAIL'}"
        )

    # Overall metrics.
    overall_metrics = calculate_metrics(
        overall["tp"],
        overall["fp"],
        overall["fn"],
        overall["tn"],
    )

    exact_accuracy = (
        exact_matches / len(dataset)
        if dataset else 0.0
    )

    print("\n========== VOXSENTINEL POLICY EVALUATION ==========")
    print(f"Total examples       : {len(dataset)}")
    print(f"True positives       : {overall['tp']}")
    print(f"False positives      : {overall['fp']}")
    print(f"False negatives      : {overall['fn']}")
    print(f"True negatives       : {overall['tn']}")
    print(f"Rule mismatches      : {rule_mismatches}")
    print(
        f"Exact accuracy       : "
        f"{exact_accuracy:.4f} ({exact_accuracy * 100:.2f}%)"
    )

    print("\n---------- OVERALL PERFORMANCE ----------")
    for metric, value in overall_metrics.items():
        print(f"{metric.replace('_', ' ').title():22}: {value:.4f} ({value * 100:.2f}%)")

    print("\n---------- PER-RULE PERFORMANCE ----------")

    for rule_id, counts in per_rule.items():
        metrics = calculate_metrics(
            counts["tp"],
            counts["fp"],
            counts["fn"],
            counts["tn"],
        )

        print(f"\n{rule_id}")
        print(
            f"TP={counts['tp']}  FP={counts['fp']}  "
            f"FN={counts['fn']}  TN={counts['tn']}"
        )

        for metric, value in metrics.items():
            print(
                f"{metric.replace('_', ' ').title():22}: "
                f"{value:.4f} ({value * 100:.2f}%)"
            )

    print("\n===================================================")

    return rule_mismatches == 0


if __name__ == "__main__":
    success = evaluate_dataset()
    sys.exit(0 if success else 1)
