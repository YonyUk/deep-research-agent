from dotenv import find_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppBaseSettings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=find_dotenv(usecwd=True),
        extra='ignore',
        arbitrary_types_allowed=True
    )