from __future__ import annotations

import asyncio
import os
import sys
from typing import Final

from deep_research_agent.config.google_drive import google_drive_settings
from deep_research_agent.infrastructure.cloud_store.cloud_store_type import (
    CloudStoreType,
)
from deep_research_agent.infrastructure.cloud_store.cloud_stores import get_cloud_store

REFRESH_TOKEN: Final[str] = os.getenv("TEST_GOOGLE_DRIVE_REFRESH_TOKEN", '')

TEST_FILENAME: Final[str] = "check_drive_upload_test.txt"
TEST_CONTENT: Final[bytes] = b"Este es un archivo de prueba generado por el Deep Research Agent."
TEST_MIME_TYPE: Final[str] = "text/plain"


def print_result(label: str, response) -> None:
    print(f"\n[{label}]")
    print(f"  URL:     {response.url}")
    print(f"  Error:   {response.error}")
    print(f"  Message: {response.error_message}")


async def main() -> None:
    if not REFRESH_TOKEN:
        print("❌ ERROR: You must provied a valid REFRESH_TOKEN.")
        sys.exit(1)

    try:
        print("=" * 60)
        print("CASE 1: Successfully upload to Google Drive")
        print("=" * 60)
        
        store = get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token=REFRESH_TOKEN,
            settings=google_drive_settings
        )
        
        response = await store.store(
            filename=TEST_FILENAME,
            content=TEST_CONTENT,
            mime_type=TEST_MIME_TYPE
        )
        print_result("Real upload", response)
        
        assert response.error is None, f"Expected success, but an error ocurred: {response.error}"
        assert response.url.startswith("https://drive.google.com/"), "The returned URL isn't valid"
        print("✅ The file was uploaded successfully. Review your Google Drive account.")

        print("\n" + "=" * 60)
        print("CASE 2: Invalid token or revoked (Simulated)")
        print("=" * 60)
        
        bad_store = get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token="fake-token",
            settings=google_drive_settings
        )
        
        bad_response = await bad_store.store(
            filename=TEST_FILENAME,
            content=TEST_CONTENT,
            mime_type=TEST_MIME_TYPE
        )
        print_result("Upload with invalid refresh token", bad_response)
        
        assert bad_response.error is not None, "Expected an error, but the file was uploaded."
        assert bad_response.error.value == "UNAUTHORIZED", f"Expected UNAUTHORIZED, got {bad_response.error}"
        print("✅ The adapter managed successfully the Google Drive rejection.")

        print("\n" + "=" * 60)
        print("CASE 3: Error HTTP from API")
        print("=" * 60)
        
        broken_settings = google_drive_settings.model_copy(deep=True)
        broken_settings.google_drive_output_parents = ["non-existent-folder"]
        
        http_error_store = get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token=REFRESH_TOKEN,
            settings=broken_settings
        )
        
        http_error_response = await http_error_store.store(
            filename=TEST_FILENAME,
            content=TEST_CONTENT,
            mime_type=TEST_MIME_TYPE
        )
        print_result("Upload to a non-existent folder", http_error_response)
        
        assert http_error_response.error is not None
        assert http_error_response.error.value == "HTTP_ERROR", f"Expected HTTP_ERROR, got {http_error_response.error}"
        print("✅ The adapter catched successfully the HttpError from Google Drive.")

        print("\n" + "=" * 60)
        print("CASE 4: Factory Validations")
        print("=" * 60)

        try:
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token="", # Vacío
                settings=google_drive_settings
            )
            assert False, "Expected a ValueError raised by token missing"
        except ValueError as e:
            print(f"✅ Empty token validation catched: {e}")

        try:
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token="some_token",
                settings=None
            )
            assert False, "Expected a ValueError raised by settings missing"
        except ValueError as e:
            print(f"✅ Null settings validation catched: {e}")

        try:
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token="some_token",
                settings={"some": "dict"} # type: ignore
            )
            assert False, "Expected a TypeError raised by type mismatch"
        except TypeError as e:
            print(f"✅ Type mismatch validation catched: {e}")

        print("\nALL CHECK PASSES")

    except AssertionError as e:
        print(f"\n❌ FALLO EN EL CHECK: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERROR INESPERADO: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())