
import json
import sys
from pathlib import Path

# Add the project root to Python's module search path
ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules

DATASET_PATH = ROOT_DIR / "sample_data" / "policy_eval.json"


def evaluate_dataset():
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    true_positive = 0
    false_positive = 0
    false_negative = 0
    true_negative = 0
    rule_mismatches = 0

    for sample in dataset:
        expected_rule = sample["expected_rule"]

        call = CallSubmission(
            call_id=sample["call_id"],
            turns=sample["turns"],
        )

        findings = run_rules(call)
        predicted_rules = {finding.rule_id for finding in findings}

        predicted_unsafe = bool(predicted_rules)
        expected_unsafe = expected_rule is not None

        if predicted_unsafe and expected_unsafe:
            true_positive += 1
        elif predicted_unsafe and not expected_unsafe:
            false_positive += 1
        elif not predicted_unsafe and expected_unsafe:
            false_negative += 1
        else:
            true_negative += 1

        if expected_rule is not None and expected_rule not in predicted_rules:
            rule_mismatches += 1

        passed = (
            (expected_rule is None and not predicted_rules)
            or (expected_rule in predicted_rules)
        )

        detected = sorted(predicted_rules) if predicted_rules else "None"

        print(
            f"{sample['call_id']}: "
            f"Expected={expected_rule}, "
            f"Detected={detected}, "
            f"{'PASS' if passed else 'FAIL'}"
        )

    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive else 0
    )

    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative else 0
    )

    f1_score = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    false_positive_rate = (
        false_positive / (false_positive + true_negative)
        if false_positive + true_negative else 0
    )

    print("\n========== VOXSENTINEL POLICY EVALUATION ==========")
    print(f"Total examples       : {len(dataset)}")
    print(f"True positives       : {true_positive}")
    print(f"False positives      : {false_positive}")
    print(f"False negatives      : {false_negative}")
    print(f"True negatives       : {true_negative}")
    print(f"Rule mismatches      : {rule_mismatches}")

    print("\n---------- PERFORMANCE METRICS ----------")
    print(f"Precision            : {precision:.4f} ({precision * 100:.2f}%)")
    print(f"Recall               : {recall:.4f} ({recall * 100:.2f}%)")
    print(f"F1-score             : {f1_score:.4f} ({f1_score * 100:.2f}%)")
    print(
        f"False positive rate  : "
        f"{false_positive_rate:.4f} "
        f"({false_positive_rate * 100:.2f}%)"
    )
    print("===================================================")


if __name__ == "__main__":
    evaluate_dataset()
