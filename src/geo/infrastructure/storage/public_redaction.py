"""Small, deterministic redaction audit for public storage projections.

The audit operates on metadata and structured receipts only.  It never reads
the private object payload and it fails closed when a likely identifier or
secret-shaped field is present.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

EMAIL = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")
PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d ()-]{7,}\d)(?!\d)")
SECRET = re.compile(
    r"(?:api[_-]?key|access[_-]?token|password|secret|private[_-]?key)",
    re.IGNORECASE,
)
PRIVATE_FIELDS = {
    "raw",
    "path",
    "username",
    "hostname",
    "question",
    "answer",
    "quote",
    "payload",
    "content",
    "body",
    "response",
    "messages",
    "prompt",
    "weights",
    "credential",
    "credentials",
}


@dataclass(frozen=True)
class RedactionFinding:
    path: str
    code: str
    detail: str


@dataclass(frozen=True)
class RedactionAudit:
    passed: bool
    findings: tuple[RedactionFinding, ...]
    checked_fields: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checked_fields": self.checked_fields,
            "findings": [finding.__dict__ for finding in self.findings],
        }


def audit_public_projection(value: Any) -> RedactionAudit:
    """Audit JSON-like public material without changing it."""

    findings: list[RedactionFinding] = []
    checked = 0

    def walk(item: Any, path: str) -> None:
        nonlocal checked
        if isinstance(item, Mapping):
            for key, child in item.items():
                key = str(key)
                child_path = f"{path}.{key}" if path else key
                checked += 1
                if key.lower() in PRIVATE_FIELDS:
                    findings.append(RedactionFinding(child_path, "PRIVATE_FIELD", key))
                    continue
                if SECRET.search(key):
                    findings.append(RedactionFinding(child_path, "SECRET_FIELD", key))
                    continue
                walk(child, child_path)
        elif isinstance(item, (list, tuple)):
            for index, child in enumerate(item):
                walk(child, f"{path}[{index}]")
        elif isinstance(item, str):
            if re.search(
                r"(?i)(?:[a-z]:[\\/]|\\\\|/(?:home|users|mnt)/|bearer\s+\S+)", item
            ):
                findings.append(
                    RedactionFinding(path, "PRIVATE_VALUE", "path or authorization")
                )
            if EMAIL.search(item):
                findings.append(RedactionFinding(path, "EMAIL", "email-shaped value"))
            if PHONE.search(item):
                findings.append(RedactionFinding(path, "PHONE", "phone-shaped value"))

    walk(value, "")
    return RedactionAudit(not findings, tuple(findings), checked)
