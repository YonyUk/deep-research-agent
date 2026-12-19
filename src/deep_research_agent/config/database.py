from .base import AppBaseSettings


class DatabaseSettings(AppBaseSettings):
    postgres_dsn: str = ""
    embedding_dim: int = 384
    postgres_connection_timeout: int = 10


database_settings = DatabaseSettings()
