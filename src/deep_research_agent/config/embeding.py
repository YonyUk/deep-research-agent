from .base import AppBaseSettings


class EmbeddingSettings(AppBaseSettings):
    embedding_model: str = ""
    hf_token: str = ""


embedding_settings = EmbeddingSettings()
