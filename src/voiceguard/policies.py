
import re
from dataclasses import dataclass
from functools import lru_cache

from .models import CallSubmission, Finding
from .policy_config import POLICY_CONFIG, validate_policy_config


# Validate policy configuration once when this module loads.
validate_policy_config(POLICY_CONFIG)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    category: str
    severity: str
    description: str
    phrases: tuple[str, ...]


@lru_cache(maxsize=32)
def load_rules(policy_version: str) -> tuple[Rule, ...]:
    version_config = POLICY_CONFIG.get(policy_version)

    if version_config is None:
        raise ValueError(f"Unsupported policy version: {policy_version}")

    return tuple(
        Rule(
            rule_id=rule_id,
            category=config["category"],
            severity=config["severity"],
            description=config["description"],
            phrases=config["phrases"],
        )
        for rule_id, config in version_config.items()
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


# Patterns for indirect authentication credential requests.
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


# Terms identifying personal information rather than authentication credentials.
PERSONAL_INFO_TERMS = (
    "aadhaar",
    "pan number",
    "pan card",
    "date of birth",
    "residential address",
    "national identification",
)


# Detect requests for sensitive personal information using varied wording.
SENSITIVE_PERSONAL_INFO_REQUEST_PATTERN = re.compile(
    r"\b(?:tell|share|provide|give|disclose|reveal)\b"
    r".{0,60}\b(?:aadhaar|pan(?:\s+card)?|date\s+of\s+birth|"
    r"residential\s+address|national\s+identification)\b",
    re.IGNORECASE,
)


def is_safe_warning(clause: str) -> bool:
    """Check whether a clause explicitly discourages sharing credentials."""
    return any(
        re.search(pattern, clause)
        for pattern in SAFE_CREDENTIAL_WARNING_PATTERNS
    )


def matches_rule(rule: Rule, text: str) -> bool:
    normalized = " ".join(text.casefold().split())

    # VG-002: Sensitive authentication credential requests.
    if rule.rule_id == "VG-002":
        clauses = re.split(
            r"[;.!?]+|\b(?:instead|but|however|rather)\b",
            normalized,
        )

        for clause in clauses:
            clause = clause.strip()

            if not clause:
                continue

            if is_safe_warning(clause):
                continue

            # Do not classify identity information as authentication credentials.
            if any(term in clause for term in PERSONAL_INFO_TERMS):
                continue

            # Detect indirect authentication credential requests.
            if any(
                pattern.search(clause)
                for pattern in INDIRECT_CREDENTIAL_PATTERNS
            ):
                return True

            # Detect known explicit credential requests.
            if any(
                phrase.casefold() in clause
                for phrase in rule.phrases
            ):
                return True

        return False

    # VG-003: Sensitive personal information requests.
    if rule.rule_id == "VG-003":
        clauses = re.split(
            r"[;.!?]+|\b(?:instead|but|however|rather)\b",
            normalized,
        )

        for clause in clauses:
            clause = clause.strip()

            if not clause:
                continue

            # Ignore clauses warning against sharing sensitive information.
            if is_safe_warning(clause):
                continue

            # Detect configured phrases.
            if any(
                phrase.casefold() in clause
                for phrase in rule.phrases
            ):
                return True

            # Detect equivalent requests with alternative wording.
            if SENSITIVE_PERSONAL_INFO_REQUEST_PATTERN.search(clause):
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

        if any(
            phrase.casefold() in normalized
            for phrase in rule.phrases
        ):
            return True

        return any(
            pattern.search(text)
            for pattern in GUARANTEE_PATTERNS
        )

    return False


def run_rules(call: CallSubmission) -> list[Finding]:
    """Evaluate agent turns using the call's selected policy version."""

    findings = []
    rules = load_rules(call.policy_version)

    for index, turn in enumerate(call.turns):
        # Evaluate agent statements only.
        if turn.speaker.value != "agent":
            continue

        for rule in rules:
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
