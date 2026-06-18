"""Deterministic truncation for the Sterling WRITE path (doc §4 "Truncation rules").

The WRITE translator must enforce hard Sterling field limits before XML generation,
preferring sentence-safe cuts but never exceeding the platform limit. Every truncation
is recorded as an event so the sync log can store original + truncated lengths.
"""

from __future__ import annotations

from dataclasses import dataclass

# Boundary characters we prefer to cut on, best (end of sentence) first.
_SENTENCE_ENDERS = (". ", "! ", "? ", "; ", ", ", " ")


@dataclass(frozen=True)
class TruncationEvent:
    """Recorded when a field was shortened to fit a Sterling limit."""

    field: str
    limit: int
    original_length: int
    truncated_length: int


def truncate(
    value: str | None,
    limit: int,
    field: str,
    *,
    sentence_safe: bool = True,
) -> tuple[str | None, TruncationEvent | None]:
    """Truncate ``value`` to ``limit`` chars.

    Returns ``(value, event)`` where ``event`` is ``None`` if no truncation was needed.
    With ``sentence_safe`` we cut at the latest sentence/word boundary at or before the
    limit when one exists past the halfway point; otherwise we hard-cut. We never exceed
    ``limit``.
    """
    if value is None:
        return None, None
    if len(value) <= limit:
        return value, None

    cut = value[:limit]
    if sentence_safe:
        best = -1
        for ender in _SENTENCE_ENDERS:
            idx = cut.rfind(ender)
            if idx > best:
                best = idx + (len(ender) - 1 if ender != " " else 0)
        # Only honor a boundary if it keeps a meaningful amount of the text.
        if best >= limit // 2:
            cut = cut[: best + 1]
    truncated = cut.rstrip()

    event = TruncationEvent(
        field=field,
        limit=limit,
        original_length=len(value),
        truncated_length=len(truncated),
    )
    return truncated, event
