from pydantic_settings import BaseSettings,SettingsConfigDict
from dotenv import find_dotenv

class AppBaseSettings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=find_dotenv(usecwd=True),
        extra='ignore',
        arbitrary_types_allowed=True
    )