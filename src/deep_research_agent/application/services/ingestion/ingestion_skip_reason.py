from enum import StrEnum


class IngestionSkipReason(StrEnum):
    CONTENT_TOO_SHORT = "content too short"
    NO_CHUNKS = "no chunks"
    DOCUMENT_CACHED = "document cached"
