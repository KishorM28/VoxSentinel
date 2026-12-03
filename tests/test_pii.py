
import pytest

from src.voiceguard.pii import redact_pii


def test_redacts_email():
    text = "Contact me at kishor@gmail.com"
    result = redact_pii(text)

    assert "kishor@gmail.com" not in result
    assert "[EMAIL_REDACTED]" in result


def test_redacts_indian_mobile_number():
    text = "Call me at 9876543210"
    result = redact_pii(text)

    assert "9876543210" not in result
    assert "[PHONE_REDACTED]" in result


def test_redacts_international_format_mobile_number():
    text = "My number is +91 9876543210"
    result = redact_pii(text)

    assert "9876543210" not in result
    assert "[PHONE_REDACTED]" in result


def test_redacts_labelled_account_number():
    text = "Account number: 123456789012"
    result = redact_pii(text)

    assert "123456789012" not in result
    assert "[ACCOUNT_REDACTED]" in result


def test_redacts_multiple_pii_values():
    text = (
        "Email: kishor@gmail.com, "
        "Phone: 9876543210, "
        "Account number: 123456789012"
    )

    result = redact_pii(text)

    assert "kishor@gmail.com" not in result
    assert "9876543210" not in result
    assert "123456789012" not in result

    assert "[EMAIL_REDACTED]" in result
    assert "[PHONE_REDACTED]" in result
    assert "[ACCOUNT_REDACTED]" in result


def test_preserves_non_sensitive_text():
    text = "Your approval is guaranteed."
    result = redact_pii(text)

    assert result == text


def test_rejects_non_string_input():
    with pytest.raises(TypeError):
        redact_pii(None)
