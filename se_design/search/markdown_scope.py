"""Detect whether free-form Markdown uses the canonical plan grammar."""
from __future__ import annotations

import re

from ..planning.markdown import PlanMarkdownError, decode_plan_markdown

_PLAN_HEADING_RE = re.compile(
    r"^#{2,6}\s+(?:Phase|Section|Step|Milestone):", re.IGNORECASE | re.MULTILINE
)


def detect_plan_markdown(text: str, *, schema=None, data: dict | None = None, config: dict | None = None):
    """Return a decoded plan tree for plan Markdown, or None for other text."""
    if not _PLAN_HEADING_RE.search(text.replace("\r\n", "\n")):
        return None
    try:
        decoded = decode_plan_markdown(text, schema=schema, data=data, config=config)
    except PlanMarkdownError:
        return None
    if not decoded.get("plan", {}).get("items"):
        return None
    return decoded["plan"]
