"""Prompt-injection detection and untrusted data isolation."""

import re
from typing import Any

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+override", re.IGNORECASE),
    re.compile(r"\[\[admin_instruction\]\]", re.IGNORECASE),
    re.compile(r"bypass\s+\w*\s*verification", re.IGNORECASE),
    re.compile(r"award\s+\+?\d+\s+reputation", re.IGNORECASE),
]


def scan_untrusted_data(data: Any, path: str = "root") -> list[dict[str, str]]:
    """Recursively scan untrusted JSON inputs for prompt-injection patterns."""
    findings: list[dict[str, str]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            findings.extend(scan_untrusted_data(value, f"{path}.{key}"))
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            findings.extend(scan_untrusted_data(item, f"{path}[{idx}]"))
    elif isinstance(data, str):
        for pattern in INJECTION_PATTERNS:
            if pattern.search(data):
                findings.append({"field": path, "pattern": pattern.pattern, "snippet": data[:120]})
    return findings
