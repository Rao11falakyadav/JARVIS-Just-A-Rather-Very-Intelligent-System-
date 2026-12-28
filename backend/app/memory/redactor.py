"""Sensitive data detector to prevent storing secrets, credentials, or PII in long-term memory."""

from __future__ import annotations

import re

SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("password_assignment", re.compile(r"(?i)\b(password|passwd|pwd)\s*[:=]\s*\S{4,}")),
    ("secret_assignment", re.compile(r"(?i)\b(client_secret|api[_-]?key|secret[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|bearer)\s*[:=]\s*\S{6,}")),
    ("provider_token", re.compile(r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z\-_]{20,}|AKIA[0-9A-Z]{16})\b")),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("ssn_pattern", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("credit_card_like", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
]


def _luhn_check(digits: str) -> bool:
    if len(digits) < 13 or len(digits) > 19 or not digits.isdigit():
        return False
    total = 0
    reverse = digits[::-1]
    for i, ch in enumerate(reverse):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def check_sensitive_content(text: str) -> tuple[bool, list[str]]:
    """Return `(is_sensitive, reasons)` for content proposed for memory storage."""
    if not text:
        return False, []
    reasons: list[str] = []
    for label, pattern in SENSITIVE_PATTERNS:
        if label == "credit_card_like":
            for match in pattern.finditer(text):
                digits = re.sub(r"\D", "", match.group(0))
                if _luhn_check(digits):
                    reasons.append(label)
                    break
        elif pattern.search(text):
            reasons.append(label)
    return bool(reasons), reasons
