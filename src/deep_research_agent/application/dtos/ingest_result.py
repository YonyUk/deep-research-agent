from __future__ import annotations

from dataclasses import dataclass

from deep_research_agent.application.services.ingestion.ingestion_skip_reason import (
    IngestionSkipReason,
)


@dataclass(frozen=True)
class IngestResult:
    chunks_saved: int
    skipped_reason: IngestionSkipReason | None = None
