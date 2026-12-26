from enum import StrEnum


class LLMType(StrEnum):
    CUSTOM_KAGGLE_HOSTED = "custom-kaggle-hosted"
    GOOGLE_GEN_AI = "GoogleGenAI"
