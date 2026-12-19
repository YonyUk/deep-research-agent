from .base import AppBaseSettings


class IngestorSettings(AppBaseSettings):
    document_min_content_length: int = 0


ingestor_settings = IngestorSettings()
