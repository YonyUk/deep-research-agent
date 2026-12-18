from __future__ import annotations

import sys
import pytest
from cryptography.fernet import Fernet

from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.infrastructure.encryption.multi_fernet import MultiFernetEncryptionService

class TestEncryption:

    @pytest.fixture(scope='class')
    @classmethod
    def key_current(cls) -> str:
        return Fernet.generate_key().decode()

    @pytest.fixture(scope='class')
    @classmethod
    def key_old(cls) -> str:
        return Fernet.generate_key().decode()

    @pytest.fixture(scope='class')
    @classmethod
    def key_wrong(cls) -> str:
        return Fernet.generate_key().decode()

    @pytest.fixture(scope='class')
    @classmethod
    def test_token(cls) -> str:
        return "1//0gYHer_MCFyTHq7mLdL4U_G-token-secreto-de-google-drive"

    @pytest.fixture(scope='class')
    @classmethod
    def service(cls,key_current:str) -> EncryptionService:
        settings = EncryptionSettings(secret_keys=[key_current])
        return MultiFernetEncryptionService(settings=settings)

    @pytest.fixture(scope='class')
    @classmethod
    def service_wrong_key(cls,key_wrong:str) -> EncryptionService:
        wrong_settings = EncryptionSettings(secret_keys=[key_wrong])
        return MultiFernetEncryptionService(settings=wrong_settings)

    def test_happy_path(self,service:EncryptionService,test_token:str):
        encrypted_token = service.encrypt(test_token)
        assert encrypted_token != test_token, "❌ The encrypted token is equal to the original"
        decrypted_token = service.decrypt(encrypted_token)
        assert decrypted_token == test_token, "❌ The decrypted token doesn't matchs with the original"

    def test_non_deterministic_encryption(self,service:EncryptionService,test_token:str):
        encrypted_1 = service.encrypt(test_token)
        encrypted_2 = service.encrypt(test_token)    
        assert encrypted_1 != encrypted_2, "❌ Two encrypts from the same text are identical (Danger!)"

    def test_tampering(self,service:EncryptionService,test_token:str):
        # tests corrupted or modified data
        encrypted_token = service.encrypt(test_token)
        tampered_token = encrypted_token[:-5] + "abcde"
        tampered_result = service.decrypt(tampered_token)
        assert tampered_result == '', "❌ The service should return an empty string when detects tampering"

    def test_wrong_key(
        self,
        service:EncryptionService,
        service_wrong_key:EncryptionService,
        test_token:str
    ):
        encrypted_token = service.encrypt(test_token)
        wrong_key_result = service_wrong_key.decrypt(encrypted_token)
        assert wrong_key_result == '', "❌ The service should return '' with the wrong key"

    def test_empty_values(self,service:EncryptionService):
        assert service.encrypt("") == "", "❌ Encrypt an empty string should return an empty string"
        assert service.decrypt("") == "", "❌ Decrypt an empty string should return an empty string"

    def test_key_rotation(self,key_old:str,key_current:str,test_token:str):
        old_settings = EncryptionSettings(secret_keys=[key_old])
        old_service = MultiFernetEncryptionService(settings=old_settings)

        old_encrypted_token = old_service.encrypt(test_token)
        
        rotated_settings = EncryptionSettings(secret_keys=[key_current, key_old])
        rotated_service = MultiFernetEncryptionService(settings=rotated_settings)

        # old token decrypted successfully using MultiFernet.
        rotated_decrypted = rotated_service.decrypt(old_encrypted_token)
        assert rotated_decrypted == test_token, "❌ The key rotation failed to decrypt the old token"

        # news tokens are encrypted exclusivelly with the current key
        new_encrypted = rotated_service.encrypt(test_token)
        assert rotated_service.decrypt(new_encrypted) == test_token, "❌ The decryption of the new token failed"
        assert old_service.decrypt(new_encrypted) == '', "❌ The new token was encrypted with the old key"