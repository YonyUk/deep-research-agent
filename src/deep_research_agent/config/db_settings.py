from .base import AppBaseSettings

class DatabaseSettings(AppBaseSettings):
    postgres_dsn:str = ''
    embedding_dim:int = 384

database_settings = DatabaseSettings()