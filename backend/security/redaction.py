"""Secret and sensitive data redaction for logs and history."""

from __future__ import annotations

import re
from typing import Any

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bsk-(?:proj-|svcacct-|admin-|or-|tr-v1-)?[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"\bvck_[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_VERCEL_KEY]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"(?i)((?:api[_-]?key|secret|password|token|otp)\s*[:=]\s*)\S+"), r"\1[REDACTED]"),
]


def redact_secrets(text: str) -> str:
    """Redact API keys, bearer tokens, and credential patterns from text."""
    if not text:
        return text
    result = text
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def filter_sensitive_content(
    text: str,
    *,
    is_password_field: bool = False,
    is_notification: bool = False,
    uncertain: bool = False,
) -> tuple[str, bool, str | None]:
    """Filter OCR, UIA, or transcript text; withhold if filtering is uncertain (SC-03)."""
    if uncertain:
        return "", True, "Filtering uncertain; content withheld locally."
    if is_password_field:
        return "[REDACTED_PASSWORD_FIELD]", False, "Masked password field."
    if is_notification:
        return "[REDACTED_NOTIFICATION]", False, "Masked unrelated notification."
    return redact_secrets(text), False, None


def mask_image_regions(image: Any, regions: list[tuple[int, int, int, int]]) -> Any:
    """Mask sensitive bounding boxes locally on a PIL image before remote transmission (SC-03)."""
    if not regions or image is None:
        return image
    from PIL import ImageDraw

    masked = image.copy()
    draw = ImageDraw.Draw(masked)
    for x, y, w, h in regions:
        if w > 0 and h > 0:
            draw.rectangle([x, y, x + w, y + h], fill=(16, 16, 16))
    return masked
