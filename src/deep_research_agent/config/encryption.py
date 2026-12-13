from __future__ import annotations

from typing import List

from .base import AppBaseSettings

class EncryptionSettings(AppBaseSettings):

    secret_keys:List[str] = []

encryption_settings = EncryptionSettings()