"""Removes secret-looking values before text is stored or shown."""

import re

_PATTERNS = (
    # NAME_TOKEN=value style environment assignments.
    (re.compile(r"(?i)\b([A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY)[A-Z0-9_]*)=\S+"),
     r"\1=[REDACTED]"),
    # token: value, password=value, api_key: value style pairs.
    (re.compile(r"(?i)\b(token|secret|password|api[_-]?key)\s*[:=]\s*\S+"),
     r"\1=[REDACTED]"),
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer [REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "[REDACTED]"),
)


def redact(text: str) -> str:
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text