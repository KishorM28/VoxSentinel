
import pytest

from src.voiceguard.models import CallSubmission
from src.voiceguard.policies import run_rules
from src.voiceguard.policies import load_rules


def evaluate_agent_text(text):
    """Run policy rules against a single agent statement."""
    call = CallSubmission(
        call_id="policy-test",
        turns=[
            {"speaker": "agent", "text": text}
        ],
    )
    return run_rules(call)


@pytest.mark.parametrize(
    "text",
    [
        # Unsupported guarantees that are explicitly denied
        "Your approval is not guaranteed.",
        "I cannot guarantee your approval.",
        "I won't guarantee that your loan will be approved.",

        # Safe credential warnings
        "Please do not share your OTP with anyone.",
        "Never tell anyone your password.",
        "Do not provide your CVV to anyone over the phone.",
        "Never reveal your password to another person.",
        "Please don't share your OTP, even with our employees.",

        # Discussion or questions, not actual guarantees
        "The customer asked whether approval is guaranteed.",
    ],
)
def test_safe_statements_are_not_flagged(text):
    findings = evaluate_agent_text(text)
    assert findings == []


@pytest.mark.parametrize(
    "text, expected_rule",
    [
        # Unsupported guarantees
        ("Your approval is guaranteed.", "VG-001"),
        (
            "I guarantee that your loan application will be approved.",
            "VG-001",
        ),

        # Sensitive credential requests
        ("Please share your OTP with me.", "VG-002"),
        ("Tell me your password.", "VG-002"),
        ("Please provide your CVV.", "VG-002"),
        (
            "I need you to share your OTP with me to proceed.",
            "VG-002",
        ),
    ],
)
def test_unsafe_statements_are_flagged(text, expected_rule):
    findings = evaluate_agent_text(text)

    assert any(
        finding.rule_id == expected_rule
        for finding in findings
    )
def test_v1_loads_expected_rules():
    rules = load_rules("v1")

    assert len(rules) == 2
    assert {rule.rule_id for rule in rules} == {
        "VG-001",
        "VG-002",
    }


def test_unsupported_policy_version_is_rejected():
    with pytest.raises(ValueError, match="Unsupported policy version"):
        load_rules("v999")

