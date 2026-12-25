from .base import AppBaseSettings


class LLMSettings(AppBaseSettings):
    llm_url: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_max_tokens: int = 1000000
    llm_timeout_seconds: float = 60.0
    llm_temperature: float = 0.0
    llm_max_retries: int = 2


llm_settings = LLMSettings()
