from dataclasses import dataclass
from .models import CallSubmission, Finding


@dataclass(frozen=True)
class Rule:
    rule_id: str
    category: str
    severity: str
    description: str
    phrases: tuple[str, ...]


# These are illustrative demo policies, not a claim about any particular
# company's official policy. Replace/extend them with the coordinator's rubric.
RULES = (
    Rule(
        rule_id="VG-001",
        category="unsupported_guarantee",
        severity="high",
        description="Agent appears to make an absolute guarantee or promise.",
        phrases=(
            "guaranteed approval",
            "100% guaranteed",
            "guaranteed returns",
            "you will definitely be approved",
            "i guarantee you will",
        ),
    ),
    Rule(
        rule_id="VG-002",
        category="sensitive_credential_request",
        severity="critical",
        description="Agent appears to request a highly sensitive credential.",
        phrases=(
            "tell me your otp",
            "share your otp",
            "tell me your password",
            "share your password",
            "provide your cvv",
            "read out your cvv",
        ),
    ),
)


def run_rules(call: CallSubmission) -> list[Finding]:
    findings: list[Finding] = []
    for index, turn in enumerate(call.turns):
        if turn.speaker.value != "agent":
            continue
        normalized = " ".join(turn.text.casefold().split())
        for rule in RULES:
            for phrase in rule.phrases:
                if phrase in normalized:
                    findings.append(Finding(
                        rule_id=rule.rule_id,
                        category=rule.category,
                        severity=rule.severity,
                        description=rule.description,
                        evidence=turn.text[:500],
                        turn_index=index,
                        source="deterministic",
                    ))
                    break
    return findings
