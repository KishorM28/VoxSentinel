from copy import deepcopy
POLICY_CONFIG = {
    "v1": {
        "VG-001": {
            "category": "unsupported_guarantee",
            "severity": "high",
            "description": "Agent appears to make an absolute guarantee or promise.",
            "phrases": (
                "guaranteed approval",
                "100% guaranteed",
                "guaranteed returns",
                "you will definitely be approved",
                "i guarantee you will",
            ),
        },
        "VG-002": {
            "category": "sensitive_credential_request",
            "severity": "critical",
            "description": "Agent appears to request a highly sensitive credential.",
            "phrases": (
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
        },
    }
}
# Create an independent v2 configuration from v1.
POLICY_CONFIG["v2"] = deepcopy(POLICY_CONFIG["v1"])
POLICY_CONFIG["v2"]["VG-003"] = {
    "category": "sensitive_personal_information_request",
    "severity": "high",
    "description": "Agent appears to request sensitive personal information.",
    "phrases": (
        "tell me your aadhaar number",
        "share your aadhaar number",
        "provide your pan number",
        "tell me your date of birth",
        "share your full residential address",
        "provide your national identification number",
    ),
}
import re

VALID_SEVERITIES = {"low", "medium", "high", "critical"}


def validate_policy_config(config: dict) -> None:
    if not isinstance(config, dict) or not config:
        raise ValueError("Policy configuration must be a non-empty dictionary")

    for version, rules in config.items():
        if not isinstance(version, str) or not version.strip():
            raise ValueError("Invalid policy version")

        if not isinstance(rules, dict) or not rules:
            raise ValueError(f"Policy version {version} must contain rules")

        for rule_id, rule in rules.items():
            if not re.fullmatch(r"VG-\d{3}", rule_id):
                raise ValueError(f"Invalid policy ID: {rule_id}")

            required = {"category", "severity", "description", "phrases"}

            if not isinstance(rule, dict):
                raise ValueError(f"Rule {rule_id} must be a dictionary")

            missing = required - rule.keys()
            if missing:
                raise ValueError(f"Rule {rule_id} is missing fields: {missing}")

            if rule["severity"] not in VALID_SEVERITIES:
                raise ValueError(f"Invalid severity in rule {rule_id}")

            if not rule["category"] or not rule["description"]:
                raise ValueError(f"Rule {rule_id} has empty metadata")

            phrases = rule["phrases"]
            if not isinstance(phrases, (tuple, list)) or not phrases:
                raise ValueError(f"Rule {rule_id} must contain phrases")

            if any(not isinstance(p, str) or not p.strip() for p in phrases):
                raise ValueError(f"Rule {rule_id} contains an invalid phrase")
            normalized_phrases = [phrase.strip().lower() for phrase in phrases]

            if len(normalized_phrases) != len(set(normalized_phrases)):
                raise ValueError(f"Rule {rule_id} contains duplicate phrases")