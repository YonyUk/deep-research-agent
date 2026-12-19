from __future__ import annotations

from pydantic import Field

from .base import AppBaseSettings


class EncryptionSettings(AppBaseSettings):
    secret_keys: list[str] = Field(default_factory=list)


encryption_settings = EncryptionSettings()
