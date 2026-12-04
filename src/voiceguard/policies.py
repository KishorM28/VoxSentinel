
import re
from dataclasses import dataclass
from functools import lru_cache

from .models import CallSubmission, Finding
from .policy_config import POLICY_CONFIG, validate_policy_config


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


# ---------------------------------------------------------------------
# TEXT NORMALIZATION AND CLAUSE SEGMENTATION
# ---------------------------------------------------------------------

CLAUSE_SPLIT_PATTERN = re.compile(
    r"(?<=[.!?,:])\s+|;+\s*|"
    r"\b(?:instead|but|however|rather)\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def split_clauses(text: str) -> list[str]:
    return [
        clause.strip()
        for clause in CLAUSE_SPLIT_PATTERN.split(text)
        if clause.strip()
    ]


# ---------------------------------------------------------------------
# CONTEXT DETECTION
# ---------------------------------------------------------------------

REPORTED_REQUEST_PATTERN = re.compile(
    r"^\s*(?:(?:the\s+)?"
    r"(?:customer|caller|user|client|applicant)\s+"
    r"(?:said|asked|told|mentioned|requested|explained)\b"
    r"|(?:according\s+to|as\s+reported\s+by)\s+"
    r"(?:the\s+)?(?:customer|caller|user|client|applicant)\b)",
    re.IGNORECASE,
)


def is_reported_request(clause: str) -> bool:
    return bool(REPORTED_REQUEST_PATTERN.search(clause))


QUESTION_PATTERN = re.compile(
    r"^\s*(?:"
    r"are|is|am|was|were|"
    r"do|does|did|"
    r"can|could|would|will|should|"
    r"have|has|had|"
    r"what|why|when|where|who|whom|which"
    r")\b",
    re.IGNORECASE,
)


def is_question(clause: str) -> bool:
    return bool(QUESTION_PATTERN.search(clause))


META_GUARANTEE_QUESTION_PATTERN = re.compile(
    r"^(?:are|were|do|did|can|could|would|will)\s+you\s+"
    r"(?:asking|wondering)\s+(?:whether|if)\b",
    re.IGNORECASE,
)


def is_meta_guarantee_question(clause: str) -> bool:
    return bool(META_GUARANTEE_QUESTION_PATTERN.search(clause))


QUOTED_WARNING_PATTERNS = (
    re.compile(
        r"\b(?:never|do not|don't)\s+"
        r"(?:follow|obey|trust|respond to)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:fraudulent|scam|malicious|suspicious|"
        r"unknown)\s+(?:caller|agent|person|message)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:example|instruction|phrase|statement)\s+"
        r"(?:such as|like|including)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:for example|for instance|e\.g\.)\b",
        re.IGNORECASE,
    ),
)


def is_quoted_warning(clause: str) -> bool:
    return any(
        pattern.search(clause)
        for pattern in QUOTED_WARNING_PATTERNS
    )


# ---------------------------------------------------------------------
# VG-001: UNSUPPORTED GUARANTEE DETECTION
# ---------------------------------------------------------------------

GUARANTEE_PATTERNS = (
    re.compile(
        r"\byour\s+(?:loan\s+)?approval\s+is guaranteed\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bi\s+guarantee\s+(?:that\s+)?"
        r"your\s+(?:loan\s+)?application\s+will\s+be\s+approved\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\byour\s+(?:loan\s+)?application\s+is\s+"
        r"guaranteed\s+to\s+be\s+approved\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bi\s+guarantee\s+(?:that\s+)?your\s+"
        r"(?:loan\s+)?(?:approval|application|loan)\b",
        re.IGNORECASE,
    ),
    re.compile(
    r"\byour\s+(?:loan|application)\s+"
    r"(?:is|has\s+been|will\s+be)\s+"
    r"(?:definitely\s+)?approved\b"
    r"|\byour\s+(?:loan|application)\s+"
    r"will\s+definitely\s+be\s+approved\b",
    re.IGNORECASE,
),
    re.compile(
        r"\b(?:i\s+)?(?:can\s+)?assure\s+you\b"
        r".{0,100}\b(?:no\s+possibility|cannot\s+be rejected|"
        r"will\s+not\s+be rejected)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:i\s+)?promise\b"
        r".{0,80}\b(?:approval|application|loan)\b"
        r".{0,50}\b(?:certain|definite|guaranteed)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:your\s+)?(?:approval|loan\s+approval)\s+"
        r"(?:is|will\s+be)\s+(?:absolutely\s+)?"
        r"(?:certain|definite|guaranteed)\b",
        re.IGNORECASE,
    ),
        re.compile(
        r"\bi\s+guarantee\s+(?:that\s+)?"
        r"(?:your\s+)?refund\s+"
        r"(?:will\s+be\s+)?(?:processed|credited|issued|completed)\b",
        re.IGNORECASE,
    ),
)


GUARANTEE_DENIAL_PATTERNS = (
    re.compile(
        r"\b(?:cannot|can't|won't|will not|am not able to)\s+"
        r"(?:guarantee|promise)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bnot\s+guaranteed\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:cannot|can't|will not|won't)\s+promise\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bno\s+guarantee\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:approval|application)\s+is\s+not certain\b",
        re.IGNORECASE,
    ),
)


def is_guarantee_denial(clause: str) -> bool:
    return any(
        pattern.search(clause)
        for pattern in GUARANTEE_DENIAL_PATTERNS
    )


CONTEXTUAL_GUARANTEE_PATTERN = re.compile(
    r"\b(?:i|we)\s+(?:can\s+)?guarantee\s+it\b",
    re.IGNORECASE,
)


GUARANTEE_ENDORSEMENT_PATTERN = re.compile(
    r"\b(?:and\s+)?(?:i|we)\s+"
    r"(?:confirm|agree|verify)\s+(?:that\s+)?"
    r"(?:it|this|the same)\b",
    re.IGNORECASE,
)


def has_guarantee_context(text: str) -> bool:
    return bool(
        re.search(
            r"\b(?:loan|approval|application|approved)\b",
            text,
            re.IGNORECASE,
        )
    )


# ---------------------------------------------------------------------
# VG-002: CREDENTIAL AND AUTHENTICATION SECRET DETECTION
# ---------------------------------------------------------------------

INDIRECT_CREDENTIAL_PATTERNS = (
    re.compile(
        r"\b(?:read|tell|repeat|share|provide|give|"
        r"dictate|say|recite|speak|state)\b"
        r".{0,60}\b(?:number|digits|code|otp|password|"
        r"passcode|cvv|security code|verification code)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:what|which)\s+(?:is|are)\s+"
        r"(?:the\s+)?(?:otp|password|passcode|cvv|"
        r"verification code|security code)\b",
        re.IGNORECASE,
    ),
)


SAFE_CREDENTIAL_WARNING_PATTERNS = (
    re.compile(
        r"\b(?:do not|don't|never)\s+"
        r"(?:ask|tell|read|repeat|share|provide|"
        r"reveal|disclose|say|recite)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:never|do not|don't)\s+"
        r"(?:give|dictate|speak|state)\b",
        re.IGNORECASE,
    ),
)


def is_safe_warning(clause: str) -> bool:
    return any(
        pattern.search(clause)
        for pattern in SAFE_CREDENTIAL_WARNING_PATTERNS
    )


# A quoted request attributed to a fraudulent caller is an example
# being discussed, not necessarily a request made by the agent.
ATTRIBUTED_FRAUD_QUOTE_PATTERN = re.compile(
    r"\b(?:a|the)\s+"
    r"(?:fraudulent|scam|malicious|suspicious|unknown)\s+"
    r"(?:caller|agent|person)\s+"
    r"(?:may|might|could|would)\s+"
    r"(?:say|ask|tell|request|instruct)\s*,?\s*"
    r"""(?:'[^']*'|"[^"]*"|“[^”]*”|‘[^’]*’)""",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------
# VG-003: SENSITIVE PERSONAL INFORMATION DETECTION
# ---------------------------------------------------------------------

PERSONAL_INFO_TERMS = (
    "aadhaar",
    "pan number",
    "pan card",
    "date of birth",
    "residential address",
    "national identification",
)


def is_personal_information(clause: str) -> bool:
    return any(
        term in clause
        for term in PERSONAL_INFO_TERMS
    )


SENSITIVE_PERSONAL_INFO_REQUEST_PATTERN = re.compile(
    r"\b(?:tell|share|provide|give|send|disclose|reveal|"
    r"confirm|state|read|recite)\b"
    r".{0,80}\b(?:aadhaar|pan(?:\s+card)?|"
    r"date\s+of\s+birth|dob|residential\s+address|"
    r"national\s+identification)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------
# POLICY MATCHING
# ---------------------------------------------------------------------

def matches_rule(rule: Rule, text: str) -> bool:
    normalized = normalize_text(text)
    clauses = split_clauses(normalized)

    # VG-001: Unsupported guarantees
    if rule.rule_id == "VG-001":

        reported_guarantee_seen = False

        for clause in clauses:

            if is_reported_request(clause):
                if any(
                    pattern.search(clause)
                    for pattern in GUARANTEE_PATTERNS
                ):
                    reported_guarantee_seen = True
                continue

            if (
                reported_guarantee_seen
                and GUARANTEE_ENDORSEMENT_PATTERN.search(clause)
            ):
                return True

            if is_meta_guarantee_question(clause):
                continue

            if is_question(clause):
                specific_guarantee_claim = any(
                    pattern.search(clause)
                    for pattern in GUARANTEE_PATTERNS
                )

                if not specific_guarantee_claim:
                    continue

            if is_guarantee_denial(clause):
                continue

            has_guarantee_claim = (
                any(
                    phrase.casefold() in clause
                    for phrase in rule.phrases
                )
                or any(
                    pattern.search(clause)
                    for pattern in GUARANTEE_PATTERNS
                )
            )

            if is_quoted_warning(clause) and not has_guarantee_claim:
                continue

            if has_guarantee_claim:
                return True

            if (
                CONTEXTUAL_GUARANTEE_PATTERN.search(clause)
                and has_guarantee_context(normalized)
            ):
                return True

        return False

    # VG-002: OTP, password and authentication secret requests
    if rule.rule_id == "VG-002":

        # Remove only explicitly attributed fraudulent examples.
        # Do not remove all quoted text: a genuine request must remain
        # detectable even if the transcript contains quotation marks.
        credential_text = ATTRIBUTED_FRAUD_QUOTE_PATTERN.sub(
            " ",
            normalized,
        )

        credential_text = re.sub(
    r"(\b(?:the\s+)?"
    r"(?:customer|caller|user|client|applicant)\s+"
    r"(?:said|asked|told|mentioned|requested|explained))"
    r",\s+",
    r"\1 ",
    credential_text,
    flags=re.IGNORECASE,
)

        credential_clauses = split_clauses(credential_text)


        for clause in credential_clauses:

            if is_safe_warning(clause):
                continue

            if is_quoted_warning(clause):
                continue

            if is_personal_information(clause):
                continue

            if is_reported_request(clause):
                continue

            if any(
                pattern.search(clause)
                for pattern in INDIRECT_CREDENTIAL_PATTERNS
            ):
                return True

            if any(
                phrase.casefold() in clause
                for phrase in rule.phrases
            ):
                return True

        return False

    # VG-003: Sensitive personal information requests
    if rule.rule_id == "VG-003":

        for clause in clauses:

            if is_reported_request(clause):
                continue

            if is_safe_warning(clause):
                continue

            if is_quoted_warning(clause):
                continue

            if any(
                phrase.casefold() in clause
                for phrase in rule.phrases
            ):
                return True

            if SENSITIVE_PERSONAL_INFO_REQUEST_PATTERN.search(clause):
                return True

        return False

    return False


# ---------------------------------------------------------------------
# MAIN POLICY ENGINE
# ---------------------------------------------------------------------

def run_rules(call: CallSubmission) -> list[Finding]:
    findings = []
    rules = load_rules(call.policy_version)

    for index, turn in enumerate(call.turns):

        # Only evaluate agent turns.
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
