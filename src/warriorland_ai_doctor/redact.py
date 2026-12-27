"""Conservative redaction helpers for diagnostic exports.

This is a best-effort filter, not a guarantee that every secret is removed.
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # High-risk URL/token formats first.
    (re.compile(r"https?://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks/[^\s\"'<>]+", re.IGNORECASE), "[REDACTED_DISCORD_WEBHOOK]"),
    (re.compile(r"(?i)\bgh[pousr]_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_ACCESS_KEY]"),
    (re.compile(r"(?i)\b(xox[baprs]-[A-Za-z0-9-]{10,})\b"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"(?i)(\bAuthorization\s*:\s*)(?:Bearer\s+|Basic\s+)?[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]+=*"), r"\1[REDACTED]"),
    # Credentials embedded in common connection URLs.
    (re.compile(r"(?i)(jdbc:[^:\s]+://[^:/\s]+:)[^@/\s]+(@)"), r"\1[REDACTED]\2"),
    (re.compile(r"(?i)(://[^:/\s]+:)[^@/\s]+(@)"), r"\1[REDACTED]\2"),
    # Config keys. Redact only the value on the current line.
    (re.compile(r"(?im)(\b(?:password|passwd|pwd|token|secret(?:[_-]?key)?|api[_-]?key|webhook(?:[_-]?url)?|access[_-]?key|client[_-]?secret|private[_-]?key|rcon[_-]?password|database[_-]?password)\b\s*[:=]\s*)(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\r\n]+)"), r"\1[REDACTED]"),
    # Common PEM key blocks.
    (re.compile(r"(?s)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY_BLOCK]"),
]


def redact_text(value: str) -> str:
    """Mask common credential-like values while preserving diagnostic context."""
    result = value
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result
