from __future__ import annotations

import logging

from cryptography.fernet import Fernet, MultiFernet

from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.config.encryption import EncryptionSettings

logger = logging.getLogger(__name__)

class MultiFernetEncryptionService(EncryptionService):

    def __init__(self,settings:EncryptionSettings) -> None:
        self._keys = settings.secret_keys
        self._fernet = MultiFernet([Fernet(k) for k in self._keys])

    def encrypt(self, text: str) -> str:
        if not text:
            return ""
        return self._fernet.encrypt(text.encode()).decode()

    def decrypt(self, text: str) -> str:
        if not text:
            return ''
        try:
            return self._fernet.decrypt(text.encode()).decode()
        except Exception as ex:
            logger.exception(
                "Couldn't decrypt the given text",
                extra={'error_message':str(ex)}
            )
            return ''
        