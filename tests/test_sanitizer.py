import pytest
from ai_log_analyzer import sanitize_logs, FailureAnalysis, FailureCategory


def test_sanitize_bearer_token():
    raw = "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig\nStatus: 401"
    cleaned = sanitize_logs(raw)
    assert "eyJhbGciOiJIUzI1NiIs" not in cleaned
    assert "Bearer [REDACTED_TOKEN]" in cleaned


def test_sanitize_bank_card_numbers():
    raw = "Transfer failed from card 4276 3800 1234 5678 to 8600123456789012"
    cleaned = sanitize_logs(raw)
    assert "4276 3800 1234 5678" not in cleaned
    assert "8600123456789012" not in cleaned
    assert cleaned.count("[REDACTED_CARD]") == 2


def test_sanitize_email():
    raw = "User client.test@fincube.uz failed login attempt"
    cleaned = sanitize_logs(raw)
    assert "client.test@fincube.uz" not in cleaned
    assert "[REDACTED_EMAIL]" in cleaned


def test_truncate_long_logs():
    long_log = "A" * 6000
    cleaned = sanitize_logs(long_log)
    assert len(cleaned) == 4000


def test_failure_analysis_schema_validation():
    sample_data = {
        "category": "LOCATOR_CHANGED",
        "confidence": 92,
        "root_cause": "Изменился ID кнопки подтверждения платежа.",
        "suggested_fix": "Обновить локатор в Page Object.",
        "is_flaky_candidate": False,
    }
    parsed = FailureAnalysis(**sample_data)
    assert parsed.category == FailureCategory.LOCATOR_CHANGED
    assert parsed.confidence == 92
    assert parsed.is_flaky_candidate is False
