
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

# Ensure the project root is available when running this script directly.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules, load_rules


DATASET_PATH = PROJECT_ROOT / "sample_data" / "policy_eval.json"
POLICY_VERSIONS = ("v1", "v2")
KNOWN_RULE_IDS = {"VG-001", "VG-002", "VG-003"}


def get_active_rule_ids(policy_version):
    """Return the rule IDs enabled for a policy version."""
    return {
        rule.rule_id
        for rule in load_rules(policy_version)
    }


def normalize_expected_rules(expected_rule, active_rule_ids):
    """Normalize expected labels and retain only active policy rules."""
    if expected_rule is None:
        expected = set()

    elif isinstance(expected_rule, str):
        expected = {expected_rule}

    elif isinstance(expected_rule, list):
        if not all(isinstance(rule, str) for rule in expected_rule):
            raise ValueError("Expected rule IDs must be strings.")
        expected = set(expected_rule)

    else:
        raise ValueError(
            f"Invalid expected_rule value: {expected_rule!r}"
        )

    unknown = expected - KNOWN_RULE_IDS

    if unknown:
        raise ValueError(
            f"Unknown expected rule IDs: {sorted(unknown)}"
        )

    # A rule not enabled in this policy version is not evaluated.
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

    total = tp + fp + fn + tn
    accuracy = (tp + tn) / total if total else 0.0

    false_positive_rate = (
        fp / (fp + tn)
        if fp + tn
        else 0.0
    )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
        "false_positive_rate": false_positive_rate,
    }


def load_dataset(dataset_path):
    """Load and validate a JSON evaluation dataset."""
    dataset_path = Path(dataset_path)

    if not dataset_path.is_absolute():
        dataset_path = PROJECT_ROOT / dataset_path

    if not dataset_path.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {dataset_path}"
        )

    with dataset_path.open("r", encoding="utf-8-sig") as file:
        samples = json.load(file)

    if not isinstance(samples, list) or not samples:
        raise ValueError(
            "Evaluation dataset must be a non-empty JSON list."
        )

    required_fields = {"call_id", "turns", "expected_rule"}
    seen_call_ids = set()

    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(
                f"Example {index + 1} must be a JSON object."
            )

        missing = required_fields - sample.keys()

        if missing:
            raise ValueError(
                f"Example {index + 1} is missing fields: "
                f"{sorted(missing)}"
            )

        call_id = sample["call_id"]

        if not isinstance(call_id, str) or not call_id.strip():
            raise ValueError(
                f"Example {index + 1} has an invalid call_id."
            )

        if call_id in seen_call_ids:
            raise ValueError(
                f"Duplicate call_id found: {call_id}"
            )

        seen_call_ids.add(call_id)

        if not isinstance(sample["turns"], list):
            raise ValueError(
                f"{call_id}: turns must be a list."
            )

        if not sample["turns"]:
            raise ValueError(
                f"{call_id}: turns cannot be empty."
            )

        for turn_index, turn in enumerate(sample["turns"]):
            if not isinstance(turn, dict):
                raise ValueError(
                    f"{call_id}: turn {turn_index} must be an object."
                )

            if not {"speaker", "text"}.issubset(turn):
                raise ValueError(
                    f"{call_id}: turn {turn_index} needs speaker and text."
                )

            speaker = turn["speaker"]

            if (
                not isinstance(speaker, str)
                or speaker not in {"agent", "customer"}
            ):
                raise ValueError(
                    f"{call_id}: turn {turn_index} has invalid speaker "
                    f"{speaker!r}. Expected 'agent' or 'customer'."
                )

            if not isinstance(turn["text"], str):
                raise ValueError(
                    f"{call_id}: turn {turn_index} text must be a string."
                )

        expected = sample["expected_rule"]

        if expected is not None and not isinstance(expected, (str, list)):
            raise ValueError(
                f"{call_id}: expected_rule must be null, "
                "a string, or a list."
            )

        if isinstance(expected, list):
            if not all(isinstance(rule, str) for rule in expected):
                raise ValueError(
                    f"{call_id}: expected_rule list must contain strings."
                )

        category = sample.get("category", "uncategorized")

        if not isinstance(category, str) or not category.strip():
            raise ValueError(
                f"{call_id}: category must be a non-empty string."
            )

    return samples


def evaluate_dataset(samples, policy_version):
    """Evaluate one dataset against one policy version."""
    active_rule_ids = get_active_rule_ids(policy_version)

    overall = defaultdict(int)

    per_rule = {
        rule_id: defaultdict(int)
        for rule_id in sorted(active_rule_ids)
    }

    category_results = defaultdict(
        lambda: {
            "total": 0,
            "exact_matches": 0,
            "failures": [],
        }
    )

    exact_matches = 0
    total = len(samples)

    print("\n" + "=" * 75)
    print(f"POLICY VERSION: {policy_version.upper()}")
    print("=" * 75)

    for sample in samples:
        call_id = sample["call_id"]
        category = sample.get("category", "uncategorized")
        expected_label = sample["expected_rule"]

        expected_rules = normalize_expected_rules(
            expected_label,
            active_rule_ids,
        )

        call = CallSubmission(
            call_id=call_id,
            turns=sample["turns"],
            policy_version=policy_version,
        )

        findings = run_rules(call)

        detected_rules = {
            finding.rule_id
            for finding in findings
        }

        matched = expected_rules == detected_rules

        category_results[category]["total"] += 1

        if matched:
            exact_matches += 1
            category_results[category]["exact_matches"] += 1
        else:
            category_results[category]["failures"].append(
                {
                    "call_id": call_id,
                    "expected": sorted(expected_rules),
                    "detected": sorted(detected_rules),
                }
            )

        status = "PASS" if matched else "FAIL"

        print(
            f"[{status}] {call_id} ({category}): "
            f"expected={sorted(expected_rules)}, "
            f"detected={sorted(detected_rules)}"
        )

        # Overall binary metrics:
        # Positive means at least one policy violation.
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
            expected_rule_present = rule_id in expected_rules
            detected_rule_present = rule_id in detected_rules

            if expected_rule_present and detected_rule_present:
                per_rule[rule_id]["tp"] += 1
            elif not expected_rule_present and detected_rule_present:
                per_rule[rule_id]["fp"] += 1
            elif expected_rule_present and not detected_rule_present:
                per_rule[rule_id]["fn"] += 1
            else:
                per_rule[rule_id]["tn"] += 1

    # Overall summary.
    failed = total - exact_matches

    overall_metrics = calculate_metrics(
        overall["tp"],
        overall["fp"],
        overall["fn"],
        overall["tn"],
    )

    print("\n" + "-" * 75)
    print(f"SUMMARY: {policy_version.upper()}")
    print("-" * 75)

    print(f"Total examples: {total}")
    print(f"Exact matches: {exact_matches}/{total}")
    print(f"Failed examples: {failed}")

    print("\nOverall metrics:")

    for metric, value in overall_metrics.items():
        if metric in {"tp", "fp", "fn", "tn"}:
            print(f"{metric.upper()}: {value}")
        else:
            print(f"{metric.replace('_', ' ').title()}: {value:.4f}")

    # Per-policy metrics.
    print("\nPer-policy metrics:")

    for rule_id in sorted(per_rule):
        counts = per_rule[rule_id]

        metrics = calculate_metrics(
            counts["tp"],
            counts["fp"],
            counts["fn"],
            counts["tn"],
        )

        print(f"\n{rule_id}:")

        for metric, value in metrics.items():
            if metric in {"tp", "fp", "fn", "tn"}:
                print(f"  {metric.upper()}: {value}")
            else:
                print(
                    f"  {metric.replace('_', ' ').title()}: "
                    f"{value:.4f}"
                )

    # Per-category exact-match metrics.
    print("\nPer-category results:")

    for category in sorted(category_results):
        result = category_results[category]

        category_total = result["total"]
        category_matches = result["exact_matches"]

        accuracy = (
            category_matches / category_total
            if category_total
            else 0.0
        )

        print(
            f"{category}: {category_matches}/{category_total} "
            f"({accuracy:.2%})"
        )

    # Explicit failure report for error analysis.
    failures = [
        failure
        for result in category_results.values()
        for failure in result["failures"]
    ]

    print("\nFailed examples:")

    if not failures:
        print("No failed examples.")
    else:
        for failure in failures:
            print(
                f"{failure['call_id']}: "
                f"expected={failure['expected']}, "
                f"detected={failure['detected']}"
            )

    print("\n" + "=" * 75)

    print(
        f"RESULT: {'ALL CASES PASSED' if not failures else f'{len(failures)} CASE(S) FAILED'}"
    )

    print("=" * 75)

    return {
        "policy_version": policy_version,
        "total": total,
        "exact_matches": exact_matches,
        "failed": len(failures),
        "overall_metrics": overall_metrics,
        "category_results": dict(category_results),
    }


def main(dataset_path=DATASET_PATH):
    """Run evaluation for all configured policy versions."""
    samples = load_dataset(dataset_path)

    print("=" * 75)
    print("VOXSENTINEL POLICY EVALUATION")
    print("=" * 75)

    print(f"Dataset: {dataset_path}")
    print(f"Examples: {len(samples)}")

    results = []

    for version in POLICY_VERSIONS:
        results.append(
            evaluate_dataset(samples, version)
        )

    print("\n\nFINAL COMPARISON")
    print("-" * 75)

    for result in results:
        print(
            f"{result['policy_version'].upper()}: "
            f"exact={result['exact_matches']}/{result['total']} | "
            f"failed={result['failed']} | "
            f"accuracy={result['overall_metrics']['accuracy']:.4f}"
        )

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate VoxSentinel policy detection."
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=DATASET_PATH,
        help="Path to the evaluation JSON dataset.",
    )

    args = parser.parse_args()

    results = main(args.dataset)

    if any(result["failed"] > 0 for result in results):
        sys.exit(1)
