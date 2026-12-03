
import re


# 1. Email addresses
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


# 2. Indian mobile numbers
# Supports:
# 9876543210
# +919876543210
# +91 9876543210
# +91-9876543210
INDIAN_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"
)


# 3. Labelled bank/account numbers
# Supports:
# Account number: 123456789012
# Account No: 123456789012
# A/C: 123456789012
ACCOUNT_PATTERN = re.compile(
    r"(?i)\b(?:account|a/c)\s*"
    r"(?:number|no\.?|#)?\s*[:\-]?\s*\d{8,18}\b"
)


def redact_pii(text: str) -> str:
    """
    Detect and redact supported personally identifiable information.

    Currently supported:
    - Email addresses
    - Indian mobile numbers
    - Labelled account numbers

    Returns sanitized text without modifying the original string.
    """

    if not isinstance(text, str):
        raise TypeError("Input must be a string")

    # Redact email addresses
    text = EMAIL_PATTERN.sub("[EMAIL_REDACTED]", text)

    # Redact labelled account numbers
    text = ACCOUNT_PATTERN.sub("[ACCOUNT_REDACTED]", text)

    # Redact Indian mobile numbers
    text = INDIAN_PHONE_PATTERN.sub("[PHONE_REDACTED]", text)

    return text
