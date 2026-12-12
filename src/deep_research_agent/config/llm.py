from .base import AppBaseSettings

class LLMSettings(AppBaseSettings):
    llm_url:str = ''
    llm_api_key:str = ''
    llm_model:str = ''
    llm_maxt_tokens:int = 4096
    llm_timeout_seconds:float = 120.0
    llm_temperature:float = 0.0

llm_settings = LLMSettings()