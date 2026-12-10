from .base import AppBaseSettings

class EmbedingSettings(AppBaseSettings):
    embeding_model:str = ''

embeding_settings = EmbedingSettings()