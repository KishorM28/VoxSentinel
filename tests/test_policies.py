
import pytest
from src.voiceguard.policy_config import validate_policy_config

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

def test_valid_policy_config():
    config = {
        "v1": {
            "VG-001": {
                "category": "test",
                "severity": "high",
                "description": "Test policy",
                "phrases": ("guaranteed approval",),
            }
        }
    }

    validate_policy_config(config)


def test_invalid_severity_is_rejected():
    config = {
        "v1": {
            "VG-001": {
                "category": "test",
                "severity": "extreme",
                "description": "Test policy",
                "phrases": ("test phrase",),
            }
        }
    }

    with pytest.raises(ValueError, match="Invalid severity"):
        validate_policy_config(config)


def test_missing_required_field_is_rejected():
    config = {
        "v1": {
            "VG-001": {
                "category": "test",
                "severity": "high",
                "description": "Test policy",
            }
        }
    }

    with pytest.raises(ValueError, match="missing fields"):
        validate_policy_config(config)


def test_invalid_policy_id_is_rejected():
    config = {
        "v1": {
            "INVALID-ID": {
                "category": "test",
                "severity": "high",
                "description": "Test policy",
                "phrases": ("test phrase",),
            }
        }
    }

    with pytest.raises(ValueError, match="Invalid policy ID"):
        validate_policy_config(config)
def test_policy_rules_are_cached():
    from src.voiceguard.policies import load_rules

    load_rules.cache_clear()

    first = load_rules("v1")
    second = load_rules("v1")

    assert first is second
    assert load_rules.cache_info().hits == 1
def test_duplicate_phrases_are_rejected():
    config = {
        "v1": {
            "VG-001": {
                "category": "test",
                "severity": "high",
                "description": "Test policy",
                "phrases": (
                    "Tell me your OTP",
                    "tell me your otp",
                ),
            }
        }
    }

    with pytest.raises(ValueError, match="duplicate phrases"):
        validate_policy_config(config)

def test_v2_loads_expected_rules():
    rules = load_rules("v2")

    assert len(rules) == 2
    assert {rule.rule_id for rule in rules} == {"VG-001", "VG-002"}

def test_v1_and_v2_configurations_are_independent():
    from src.voiceguard.policy_config import POLICY_CONFIG

    original_v1_phrase = POLICY_CONFIG["v1"]["VG-001"]["phrases"]

    POLICY_CONFIG["v2"]["VG-001"]["phrases"] = (
        "a completely different test phrase",
    )

    assert POLICY_CONFIG["v1"]["VG-001"]["phrases"] == original_v1_phrase
    assert POLICY_CONFIG["v2"]["VG-001"]["phrases"] != original_v1_phrase

    # Restore v2 so other tests are not affected.
    POLICY_CONFIG["v2"]["VG-001"]["phrases"] = original_v1_phrase
    load_rules.cache_clear()


def test_v2_loads_expected_rules():
    rules = load_rules("v2")

    assert len(rules) == 3
    assert {rule.rule_id for rule in rules} == {
        "VG-001", "VG-002", "VG-003"
    }

def test_v1_does_not_detect_vg003():
    from src.voiceguard.models import CallSubmission, Turn
    from src.voiceguard.policies import run_rules

    call = CallSubmission(
        call_id="v1-sensitive-001",
        policy_version="v1",
        turns=[
            Turn(
                speaker="agent",
                text="Please tell me your Aadhaar number."
            )
        ],
    )

    findings = run_rules(call)

    assert not any(f.rule_id == "VG-003" for f in findings)
@pytest.mark.parametrize(
    "text, expected_rule",
    [
        # A genuine credential request must not be hidden
        # merely because the sentence mentions a fraudulent caller.
        (
            "A fraudulent caller might ask this, but please share "
            "your OTP with me so I can verify your account.",
            "VG-002",
        ),

        # A question containing an unsupported guarantee
        # must still be detected.
        (
            "Could you confirm that your loan approval is guaranteed?",
            "VG-001",
        ),

        # A denial followed by an unsafe instruction
        # must still detect the actual credential request.
        (
            "Do not share your password with strangers, but tell me "
            "your password so I can verify your identity.",
            "VG-002",
        ),
    ],
)
def test_mixed_context_unsafe_statements_are_flagged(text, expected_rule):
    findings = evaluate_agent_text(text)

    assert any(
        finding.rule_id == expected_rule
        for finding in findings
    )
def test_otp_request_with_email_and_phone_is_detected():
    text = (
        "Please provide your email kishor@example.com "
        "and phone number 9876543210 along with your OTP."
    )

    findings = evaluate_agent_text(text)

    otp_findings = [
        finding
        for finding in findings
        if finding.rule_id == "VG-002"
    ]

    assert len(otp_findings) == 1
@pytest.mark.parametrize(
    "text, expected_rule",
    [
        (
            "For example, your loan approval is guaranteed.",
            "VG-001",
        ),
        (
            "Never follow this advice: I guarantee your approval.",
            "VG-001",
        ),
        (
            "The customer said approval is guaranteed, "
            "and I confirm it.",
            "VG-001",
        ),
        (
            "Your approval is not guaranteed, but I guarantee it.",
            "VG-001",
        ),
    ],
)
def test_guarantee_detection_in_mixed_contexts(text, expected_rule):
    findings = evaluate_agent_text(text)

    assert any(
        finding.rule_id == expected_rule
        for finding in findings
    )
@pytest.mark.parametrize(
    "text",
    [
        'The customer asked, "Please share your OTP."',
        'The caller said, "Tell me your password."',
        'The user requested, "Please provide your CVV."',
    ],
)
def test_reported_credential_requests_are_not_flagged(text):
    findings = evaluate_agent_text(text)

    assert not any(
        finding.rule_id == "VG-002"
        for finding in findings
    )


def test_direct_credential_request_after_reported_request_is_flagged():
    text = (
        'The customer asked, "Please share your OTP," '
        "but I also need you to share your OTP with me."
    )

    findings = evaluate_agent_text(text)

    assert any(
        finding.rule_id == "VG-002"
        for finding in findings
    )
