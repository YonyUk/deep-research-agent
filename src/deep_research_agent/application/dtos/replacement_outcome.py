from __future__ import annotations

from dataclasses import dataclass

from .replacement_error import ReplacementError


@dataclass(frozen=True)
class ReplacementOutcome:
    source_url: str
    changed: bool
    chunks_saved: int
    error: ReplacementError | None = None
