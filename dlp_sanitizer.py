import re
from typing import List, Tuple

DLP_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    # Bearer & JWT tokens
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "[REDACTED_JWT]"),
    # Secrets, passwords, OTP, PIN, CVV in logs/JSON/XML
    (
        re.compile(
            r"""(["']?(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|otp|pin|cvv|cvc)["']?\s*[:=]\s*["']?)([^"'\s,}\]]+)""",
            re.IGNORECASE,
        ),
        r"\1[REDACTED_SECRET]",
    ),
    # 16-digit card numbers (with optional spaces/dashes: Uzcard 8600, Humo 9860, Visa, MC)
    (re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b"), "[REDACTED_CARD]"),
    # Phone numbers (+998 XX XXX-XX-XX)
    (re.compile(r"\+998[\s-]?\(?\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b"), "[REDACTED_PHONE]"),
    # 14-digit PINFL in XML/text values
    (re.compile(r"""((?:text|value|label)=["'])\d{14}(["'])""", re.IGNORECASE), r"\1[REDACTED_PINFL]\2"),
    # Email addresses
    (re.compile(r"[\w.\-]+@[\w.\-]+\.\w+"), "[REDACTED_EMAIL]"),
]


def sanitize_payload(text: str) -> str:
    """Centralized Pre-LLM & Pre-Alerting DLP sanitizer gate."""
    if not text:
        return text
    sanitized = text
    for pattern, replacement in DLP_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized
