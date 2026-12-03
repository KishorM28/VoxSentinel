
import json
import sys
from pathlib import Path

# Make the project root importable when this script is run directly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules


DATASET_PATH = PROJECT_ROOT / "sample_data" / "policy_eval.json"

POLICY_VERSIONS = ("v1", "v2")

# Only evaluate rules that are active in each policy version.
RULE_IDS = {
    "v1": ("VG-001", "VG-002"),
    "v2": ("VG-001", "VG-002", "VG-003"),
}


def calculate_metrics(tp, fp, fn, tn):
    """Calculate classification metrics safely."""

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    total = tp + fp + fn + tn
    accuracy = (tp + tn) / total if total else 0.0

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


def evaluate_dataset(samples, policy_version):
    """Evaluate one dataset against one policy version."""

    active_rule_ids = RULE_IDS[policy_version]

    overall = {
        "tp": 0,
        "fp": 0,
        "fn": 0,
        "tn": 0,
    }

    per_rule = {
        rule_id: {
            "tp": 0,
            "fp": 0,
            "fn": 0,
            "tn": 0,
        }
        for rule_id in active_rule_ids
    }

    exact_matches = 0
    total_examples = len(samples)

    print(f"\n========== EVALUATING {policy_version.upper()} ==========")

    for sample in samples:
        expected_rule = sample.get("expected_rule")

        # A rule unavailable in this version cannot be expected
        # to fire for that version.
        expected_rules = (
            {expected_rule}
            if expected_rule in active_rule_ids
            else set()
        )

        call = CallSubmission(
            call_id=sample["call_id"],
            policy_version=policy_version,
            turns=sample["turns"],
        )

        findings = run_rules(call)

        detected_rules = {
            finding.rule_id
            for finding in findings
            if finding.rule_id in active_rule_ids
        }

        # Exact rule-set comparison.
        if detected_rules == expected_rules:
            exact_matches += 1
            result = "PASS"
        else:
            result = "FAIL"

        expected_display = (
            next(iter(expected_rules))
            if expected_rules
            else "None"
        )

        detected_display = (
            sorted(detected_rules)
            if detected_rules
            else None
        )

        print(
            f"{sample['call_id']}: "
            f"Expected={expected_display}, "
            f"Detected={detected_display}, "
            f"{result}"
        )

        # Overall binary classification:
        # positive = at least one active policy violation detected.
        expected_positive = bool(expected_rules)
        detected_positive = bool(detected_rules)

        if expected_positive and detected_positive:
            overall["tp"] += 1
        elif not expected_positive and detected_positive:
            overall["fp"] += 1
        elif expected_positive and not detected_positive:
            overall["fn"] += 1
        else:
            overall["tn"] += 1

        # Per-rule classification.
        for rule_id in active_rule_ids:
            expected_positive = rule_id in expected_rules
            detected_positive = rule_id in detected_rules

            if expected_positive and detected_positive:
                per_rule[rule_id]["tp"] += 1
            elif not expected_positive and detected_positive:
                per_rule[rule_id]["fp"] += 1
            elif expected_positive and not detected_positive:
                per_rule[rule_id]["fn"] += 1
            else:
                per_rule[rule_id]["tn"] += 1

    # Print overall results.
    print(f"\n---------- {policy_version.upper()} SUMMARY ----------")
    print(f"Total examples       : {total_examples}")

    print(
        f"TP={overall['tp']}  "
        f"FP={overall['fp']}  "
        f"FN={overall['fn']}  "
        f"TN={overall['tn']}"
    )

    mismatches = total_examples - exact_matches
    exact_accuracy = (
        exact_matches / total_examples
        if total_examples
        else 0.0
    )

    print(f"Rule mismatches      : {mismatches}")
    print(f"Exact accuracy       : {exact_accuracy:.4f}")

    overall_metrics = calculate_metrics(
        overall["tp"],
        overall["fp"],
        overall["fn"],
        overall["tn"],
    )

    print("\nOverall metrics:")
    print(f"Precision             : {overall_metrics['precision']:.4f}")
    print(f"Recall                : {overall_metrics['recall']:.4f}")
    print(f"F1                    : {overall_metrics['f1']:.4f}")
    print(f"Accuracy              : {overall_metrics['accuracy']:.4f}")
    print(
        "False Positive Rate   : "
        f"{overall_metrics['false_positive_rate']:.4f}"
    )

    # Print metrics for active rules only.
    print("\nPer-rule metrics:")

    for rule_id in active_rule_ids:
        counts = per_rule[rule_id]

        metrics = calculate_metrics(
            counts["tp"],
            counts["fp"],
            counts["fn"],
            counts["tn"],
        )

        print(f"\n{rule_id}: {counts}")
        print(f"Precision             : {metrics['precision']:.4f}")
        print(f"Recall                : {metrics['recall']:.4f}")
        print(f"F1                    : {metrics['f1']:.4f}")
        print(f"Accuracy              : {metrics['accuracy']:.4f}")
        print(
            "False Positive Rate   : "
            f"{metrics['false_positive_rate']:.4f}"
        )

    return {
        "exact_accuracy": exact_accuracy,
        "overall": overall,
        "per_rule": per_rule,
    }


def main():
    """Load evaluation data and run all configured versions."""

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    with DATASET_PATH.open("r", encoding="utf-8") as file:
        samples = json.load(file)

    if not isinstance(samples, list) or not samples:
        raise ValueError(
            "The evaluation dataset must be a non-empty JSON list."
        )

    print("VoxSentinel Policy Evaluation")
    print(f"Dataset: {DATASET_PATH}")
    print(f"Number of examples: {len(samples)}")

    for policy_version in POLICY_VERSIONS:
        evaluate_dataset(samples, policy_version)


if __name__ == "__main__":
    main()
