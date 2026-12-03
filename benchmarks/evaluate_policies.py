
import json
import sys
from pathlib import Path
from collections import defaultdict

# Ensure the project root is available when running this script directly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules, load_rules


DATASET_PATH = PROJECT_ROOT / "sample_data" / "policy_eval.json"
POLICY_VERSIONS = ("v1", "v2")


def get_active_rule_ids(policy_version):
    """Get rule IDs configured for a policy version."""
    return {rule.rule_id for rule in load_rules(policy_version)}


def normalize_expected_rules(expected_rule, active_rule_ids):
    """Convert the expected label into a set of active policy IDs."""
    if expected_rule is None:
        return set()

    if expected_rule == "MULTIPLE":
        expected = {"VG-001", "VG-002"}
        return expected & active_rule_ids

    if isinstance(expected_rule, str):
        expected = {expected_rule}
    elif isinstance(expected_rule, list):
        expected = set(expected_rule)
    else:
        raise ValueError(
            f"Invalid expected_rule value: {expected_rule!r}"
        )

    unknown = expected - {"VG-001", "VG-002", "VG-003"}
    if unknown:
        raise ValueError(
            f"Unknown expected rule IDs: {sorted(unknown)}"
        )

    # A rule not configured in this version is not expected to fire.
    return expected & active_rule_ids


def calculate_metrics(tp, fp, fn, tn):
    """Calculate binary classification metrics safely."""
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


def evaluate_dataset(samples, policy_version):
    """Evaluate one dataset against one policy version."""
    active_rule_ids = get_active_rule_ids(policy_version)

    overall = defaultdict(int)
    per_rule = {
        rule_id: defaultdict(int)
        for rule_id in sorted(active_rule_ids)
    }

    exact_matches = 0
    total = len(samples)

    print("\n" + "=" * 75)
    print(f"POLICY VERSION: {policy_version.upper()}")
    print(f"ACTIVE RULES: {', '.join(sorted(active_rule_ids))}")
    print(f"TOTAL EXAMPLES: {total}")
    print("=" * 75)

    for sample in samples:
        call_id = sample["call_id"]
        expected_label = sample.get("expected_rule")

        expected_rules = normalize_expected_rules(
            expected_label,
            active_rule_ids,
        )

        call = CallSubmission(
            call_id=call_id,
            policy_version=policy_version,
            turns=sample["turns"],
        )

        findings = run_rules(call)

        detected_rules = {
            finding.rule_id
            for finding in findings
            if finding.rule_id in active_rule_ids
        }

        matched = expected_rules == detected_rules

        if matched:
            exact_matches += 1

        status = "PASS" if matched else "FAIL"

        print(
            f"[{status}] {call_id}: "
            f"expected={sorted(expected_rules)}, "
            f"detected={sorted(detected_rules)}"
        )

        # Overall binary metrics:
        # positive = at least one policy violation.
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

        # Per-rule metrics.
        for rule_id in active_rule_ids:
            expected = rule_id in expected_rules
            detected = rule_id in detected_rules

            if expected and detected:
                per_rule[rule_id]["tp"] += 1
            elif not expected and detected:
                per_rule[rule_id]["fp"] += 1
            elif expected and not detected:
                per_rule[rule_id]["fn"] += 1
            else:
                per_rule[rule_id]["tn"] += 1

    # Summary.
    print("\n" + "-" * 75)
    print(f"SUMMARY: {policy_version.upper()}")
    print("-" * 75)

    exact_accuracy = exact_matches / total if total else 0.0

    print(
        f"Exact matches: {exact_matches}/{total} "
        f"({exact_accuracy:.2%})"
    )

    overall_metrics = calculate_metrics(
        overall["tp"],
        overall["fp"],
        overall["fn"],
        overall["tn"],
    )

    print("\nOverall binary metrics:")
    print(
        f"TP={overall['tp']} | "
        f"FP={overall['fp']} | "
        f"FN={overall['fn']} | "
        f"TN={overall['tn']}"
    )

    for metric, value in overall_metrics.items():
        print(f"{metric.replace('_', ' ').title()}: {value:.4f}")

    print("\nPer-policy metrics:")

    for rule_id in sorted(per_rule):
        counts = per_rule[rule_id]

        metrics = calculate_metrics(
            counts["tp"],
            counts["fp"],
            counts["fn"],
            counts["tn"],
        )

        print(f"\n{rule_id}")
        print(
            f"TP={counts['tp']} | "
            f"FP={counts['fp']} | "
            f"FN={counts['fn']} | "
            f"TN={counts['tn']}"
        )

        for metric, value in metrics.items():
            print(f"{metric.replace('_', ' ').title()}: {value:.4f}")

    failed = total - exact_matches

    print("\n" + "=" * 75)
    print(
        f"RESULT: {'ALL CASES PASSED' if failed == 0 else f'{failed} CASE(S) FAILED'}"
    )
    print("=" * 75)

    return {
        "policy_version": policy_version,
        "total": total,
        "exact_matches": exact_matches,
        "failed": failed,
        "overall_metrics": overall_metrics,
    }


def main():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    with DATASET_PATH.open("r", encoding="utf-8") as file:
        samples = json.load(file)

    if not isinstance(samples, list) or not samples:
        raise ValueError(
            "Evaluation dataset must be a non-empty JSON list."
        )

    # Validate each sample before evaluation.
    required_fields = {"call_id", "turns", "expected_rule"}
    seen_call_ids = set()

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"Example {index + 1} must be a JSON object.")

        missing = required_fields - sample.keys()
        if missing:
            raise ValueError(
                f"Example {index + 1} is missing fields: {sorted(missing)}"
            )

        call_id = sample["call_id"]

        if not isinstance(call_id, str) or not call_id.strip():
            raise ValueError(f"Example {index + 1} has an invalid call_id.")

        if call_id in seen_call_ids:
            raise ValueError(f"Duplicate call_id found: {call_id}")

        seen_call_ids.add(call_id)

        if not isinstance(sample["turns"], list):
            raise ValueError(f"{call_id}: turns must be a list.")

        expected = sample["expected_rule"]

        if expected is not None and not isinstance(expected, (str, list)):
            raise ValueError(
                f"{call_id}: expected_rule must be null, a string, or a list."
            )

    print("=" * 75)
    print("VOXSENTINEL POLICY EVALUATION")
    print("=" * 75)
    print(f"Dataset: {DATASET_PATH}")
    print(f"Examples: {len(samples)}")

    results = []

    for version in POLICY_VERSIONS:
        try:
            results.append(evaluate_dataset(samples, version))
        except ValueError as error:
            print(f"\nCould not evaluate {version}: {error}")
            raise

    print("\n\nFINAL COMPARISON")
    print("-" * 75)

    for result in results:
        print(
            f"{result['policy_version'].upper()}: "
            f"{result['exact_matches']}/{result['total']} exact matches, "
            f"accuracy={result['overall_metrics']['accuracy']:.4f}"
        )


if __name__ == "__main__":
    main()
