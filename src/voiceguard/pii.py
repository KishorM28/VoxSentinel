
import re


# 1. Email addresses
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


# 2. Indian mobile numbers
INDIAN_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"
)


# 3. Labelled bank/account numbers
ACCOUNT_PATTERN = re.compile(
    r"(?i)\b(?:account|a/c)\s*"
    r"(?:number|no\.?|#)?\s*[:\-]?\s*\d{8,18}\b"
)


# 4. Aadhaar numbers
# Supports 123456789012, 1234 5678 9012, 1234-5678-9012
AADHAAR_PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:\d{4}[\s-]?){2}\d{4}(?![A-Za-z0-9])"
)


# 5. Indian PAN numbers
# Example: ABCDE1234F
PAN_PATTERN = re.compile(
    r"\b[A-Z]{5}\d{4}[A-Z]\b",
    re.IGNORECASE
)


# 6. Labelled dates of birth
# Supports DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD
DOB_PATTERN = re.compile(
    r"(?i)\b(?:date\s+of\s+birth|birth\s+date|dob)"
    r"(?:\s+is)?\s*[:\-]?\s*"
    r"(?:\d{1,2}[/-]\d{1,2}[/-]\d{4}"
    r"|\d{4}-\d{2}-\d{2})\b"
)


def redact_pii(text: str) -> str:
    """
    Redact supported personally identifiable information.

    Currently supported:
    - Email addresses
    - Indian mobile numbers
    - Labelled bank/account numbers
    - Aadhaar numbers
    - PAN numbers
    - Labelled dates of birth

    Returns sanitized text without modifying the original string.
    """

    if not isinstance(text, str):
        raise TypeError("Input must be a string")

    # Redact specific identifiers before general phone numbers
    # Redact labelled identifiers before generic numeric patterns
    text = EMAIL_PATTERN.sub("[EMAIL_REDACTED]", text)
    text = DOB_PATTERN.sub("[DOB_REDACTED]", text)
    text = ACCOUNT_PATTERN.sub("[ACCOUNT_REDACTED]", text)
    text = AADHAAR_PATTERN.sub("[AADHAAR_REDACTED]", text)
    text = PAN_PATTERN.sub("[PAN_REDACTED]", text)
    text = INDIAN_PHONE_PATTERN.sub("[PHONE_REDACTED]", text)

    return text
def test_redacts_aadhaar_number():
    text = "My Aadhaar number is 1234 5678 9012"
    result = redact_pii(text)

    assert "1234 5678 9012" not in result
    assert "[AADHAAR_REDACTED]" in result


def test_redacts_pan_number():
    text = "My PAN is ABCDE1234F"
    result = redact_pii(text)

    assert "ABCDE1234F" not in result
    assert "[PAN_REDACTED]" in result


def test_redacts_labelled_date_of_birth():
    text = "My DOB is 15/08/2003"
    result = redact_pii(text)

    assert "15/08/2003" not in result
    assert "[DOB_REDACTED]" in result


def test_redacts_multiple_new_pii_values():
    text = (
        "Aadhaar: 1234 5678 9012, "
        "PAN: ABCDE1234F, "
        "DOB: 15/08/2003"
    )

    result = redact_pii(text)

    assert "1234 5678 9012" not in result
    assert "ABCDE1234F" not in result
    assert "15/08/2003" not in result

    assert "[AADHAAR_REDACTED]" in result
    assert "[PAN_REDACTED]" in result
    assert "[DOB_REDACTED]" in result