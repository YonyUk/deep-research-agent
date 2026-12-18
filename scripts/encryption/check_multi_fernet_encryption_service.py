from __future__ import annotations

import sys

from cryptography.fernet import Fernet

from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.infrastructure.encryption.multi_fernet import (
    MultiFernetEncryptionService,
)

KEY_CURRENT = Fernet.generate_key().decode()
KEY_OLD = Fernet.generate_key().decode()
KEY_WRONG = Fernet.generate_key().decode()

TEST_TOKEN = "1//0gYHer_MCFyTHq7mLdL4U_G-token-secreto-de-google-drive"


def main() -> None:
    print("🔐 Starting checks for MultiFernetEncryptionService ...")

    print("\n--- Case 1: Encrypt and Decrypt (Happy Path) ---")
    settings = EncryptionSettings(secret_keys=[KEY_CURRENT])
    service = MultiFernetEncryptionService(settings=settings)
    
    encrypted_token = service.encrypt(TEST_TOKEN)
    print(f"Original Token: {TEST_TOKEN}...")
    print(f"Encrypted Token: {encrypted_token}...")
    
    assert encrypted_token != TEST_TOKEN, "❌ The encrypted token is equal to the original"
    
    decrypted_token = service.decrypt(encrypted_token)
    assert decrypted_token == TEST_TOKEN, "❌ The decrypted token doesn't matchs with the original"
    print("✅ Encryption and decryption successfully verified")

    print("\n--- Case 2: Non-deterministic encryption ---")
    encrypted_1 = service.encrypt(TEST_TOKEN)
    encrypted_2 = service.encrypt(TEST_TOKEN)
    
    assert encrypted_1 != encrypted_2, "❌ Two encrypts from the same text are identical (Danger!)"
    print("✅ The encryption uses a random  IV.")

    print("\n--- Case 3: Tampering (Corrupted or modified data) ---")
    # corrupts the data
    tampered_token = encrypted_token[:-5] + "abcde"
    
    tampered_result = service.decrypt(tampered_token)
    
    assert tampered_result == '', "❌ The service should return an empty string when detects tampering"
    print("✅ The service rejected the manipulated token returning '' and logged the error.")

    print("\n--- Case 4: Wrong key ---")
    wrong_settings = EncryptionSettings(secret_keys=[KEY_WRONG])
    service_wrong_key = MultiFernetEncryptionService(settings=wrong_settings)
    
    wrong_key_result = service_wrong_key.decrypt(encrypted_token)
    assert wrong_key_result == '', "❌ The service should return '' with the wrong key"
    print("✅ A wrong key can't decrypt the token.")

    print("\n--- Case 5: Empty values ---")
    
    assert service.encrypt("") == "", "❌ Encrypt an empty string should return an empty string"
    assert service.decrypt("") == "", "❌ Decrypt an empty string should return an empty string"
    
    print("\n--- Case 6: Key rotation (MultiFernet) ---")
    old_settings = EncryptionSettings(secret_keys=[KEY_OLD])
    old_service = MultiFernetEncryptionService(settings=old_settings)
    old_encrypted_token = old_service.encrypt(TEST_TOKEN)
    
    rotated_settings = EncryptionSettings(secret_keys=[KEY_CURRENT, KEY_OLD])
    rotated_service = MultiFernetEncryptionService(settings=rotated_settings)
    
    rotated_decrypted = rotated_service.decrypt(old_encrypted_token)
    assert rotated_decrypted == TEST_TOKEN, "❌ The key rotation failed to decrypt the old token"
    print("✅ Old token decrypted successfully using MultiFernet.")
    
    new_encrypted = rotated_service.encrypt(TEST_TOKEN)
    assert rotated_service.decrypt(new_encrypted) == TEST_TOKEN, "❌ The decryption of the new token failed"
    
    assert old_service.decrypt(new_encrypted) == '', "❌ The new token was encrypted with the old key"
    print("✅ News tokens are encrypted exclusivelly with the current key.")

    print("\nALL CHECKS PASSES")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error on tests: {e}")
        sys.exit(1)