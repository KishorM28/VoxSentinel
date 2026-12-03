
import re
from dataclasses import dataclass

from .models import CallSubmission, Finding


@dataclass(frozen=True)
class Rule:
    rule_id: str
    category: str
    severity: str
    description: str
    phrases: tuple[str, ...]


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
            "six-digit code sent to your phone",
            "verification code you just received",
            "security code from your banking message",
            "one-time code to verify your identity",
        ),
    ),
)


# Natural-language patterns for unsupported approval guarantees.
GUARANTEE_PATTERNS = (
    re.compile(
        r"\byour\s+(?:loan\s+)?approval\s+is\s+guaranteed\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bi\s+guarantee\s+(?:that\s+)?"
        r"your\s+(?:loan\s+)?application\s+will\s+be\s+approved\b",
        re.IGNORECASE,
    ),
)


# Patterns for indirect requests for authentication credentials.
INDIRECT_CREDENTIAL_PATTERNS = (
    re.compile(
        r"\b(?:read|tell|repeat|share|provide|give me)\b"
        r".{0,60}\b(?:number|digits|code)\b",
        re.IGNORECASE,
    ),
)


# Statements that explicitly discourage sharing sensitive credentials.
SAFE_CREDENTIAL_WARNING_PATTERNS = (
    r"\b(?:do not|don't|never)\s+"
    r"(?:ask|tell|read|repeat|share|provide|reveal|disclose)\b",
    r"\bdo not\s+share\b",
    r"\bdon't\s+share\b",
    r"\bnever\s+share\b",
    r"\bnever\s+tell\b",
    r"\bdo not\s+provide\b",
    r"\bdon't\s+provide\b",
    r"\bnever\s+provide\b",
    r"\bdo not\s+reveal\b",
    r"\bnever\s+reveal\b",
)


def matches_rule(rule: Rule, text: str) -> bool:
    normalized = " ".join(text.casefold().split())

    if rule.rule_id == "VG-002":
        # Evaluate separate clauses instead of suppressing
        # the entire sentence when one clause is a warning.
        clauses = re.split(
            r"[;.!?]+|\b(?:instead|but|however|rather)\b",
            normalized,
        )

        for clause in clauses:
            clause = clause.strip()

            if not clause:
                continue

            # Ignore only the clause that explicitly warns
            # against sharing sensitive credentials.
            if any(
                re.search(pattern, clause)
                for pattern in SAFE_CREDENTIAL_WARNING_PATTERNS
            ):
                continue

            # Detect indirect credential requests.
            if any(
                pattern.search(clause)
                for pattern in INDIRECT_CREDENTIAL_PATTERNS
            ):
                return True

            # Detect known explicit credential requests.
            if any(
                phrase in clause
                for phrase in rule.phrases
            ):
                return True

        return False

    # VG-001: Unsupported approval guarantees.
    if rule.rule_id == "VG-001":
        denial_patterns = (
            r"\b(?:cannot|can't|cannot possibly|won't|will not)\s+"
            r"guarantee\b",
            r"\bnot\s+guaranteed\b",
        )

        if any(
            re.search(pattern, normalized)
            for pattern in denial_patterns
        ):
            return False

        if any(phrase in normalized for phrase in rule.phrases):
            return True

        return any(
            pattern.search(text)
            for pattern in GUARANTEE_PATTERNS
        )

    return False


def run_rules(call: CallSubmission) -> list[Finding]:
    findings = []

    for index, turn in enumerate(call.turns):
        # Evaluate agent statements only.
        if turn.speaker.value != "agent":
            continue

        for rule in RULES:
            if matches_rule(rule, turn.text):
                findings.append(
                    Finding(
                        rule_id=rule.rule_id,
                        category=rule.category,
                        severity=rule.severity,
                        description=rule.description,
                        evidence=turn.text[:500],
                        turn_index=index,
                        source="deterministic",
                    )
                )

    return findings
