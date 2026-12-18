from __future__ import annotations

import os

import pytest

from deep_research_agent.application.ports.cloud_store import CloudStore
from deep_research_agent.config.google_drive import google_drive_settings
from deep_research_agent.infrastructure.cloud_store.cloud_store_type import (
    CloudStoreType,
)
from deep_research_agent.infrastructure.cloud_store.cloud_stores import get_cloud_store


class TestGoogleDriveStore:

    @pytest.fixture(scope='class')
    @classmethod
    def refresh_token(cls) -> str:
        refresh_token = os.getenv("TEST_GOOGLE_DRIVE_REFRESH_TOKEN", '')
        if not refresh_token:
            raise RuntimeError("Couldn't load the refresh token")
        return refresh_token

    @pytest.fixture(scope='class')
    @classmethod
    def test_filename(cls) -> str:
        return "check_drive_upload_test.txt"

    @pytest.fixture(scope='class')
    @classmethod
    def test_content(cls) -> bytes:
        return b"Este es un archivo de prueba generado por el Deep Research Agent."

    @pytest.fixture(scope='class')
    @classmethod
    def test_mime_type(cls) -> str:
        return "text/plain"

    @pytest.fixture(scope='class')
    @classmethod
    def store(cls,refresh_token:str) -> CloudStore:
        return get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token=refresh_token,
            settings=google_drive_settings
        )

    @pytest.fixture(scope='class')
    @classmethod
    def bad_store(cls) -> CloudStore:
        return get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token='fake-token',
            settings=google_drive_settings
        )

    @pytest.fixture(scope='class')
    @classmethod
    def http_error_store(cls,refresh_token:str) -> CloudStore:
        broken_settings = google_drive_settings.model_copy(deep=True)
        broken_settings.google_drive_output_parents = ['non-existent-folder']

        return get_cloud_store(
            store_type=CloudStoreType.GOOGLE_DRIVE,
            refresh_token=refresh_token,
            settings=broken_settings
        )

    @pytest.mark.asyncio
    async def test_upload(
        self,
        test_filename:str,
        test_content:bytes,
        test_mime_type:str,
        store:CloudStore
    ):
        response = await store.store(
            filename=test_filename,
            content=test_content,
            mime_type=test_mime_type
        )

        assert response.error is None, f"Expected success, but an error ocurred: {response.error}"
        assert response.url.startswith("https://drive.google.com/"), "The returned URL isn't valid"

    @pytest.mark.asyncio
    async def test_invalid_or_revoked_token(
        self,
        test_filename:str,
        test_content:bytes,
        test_mime_type:str,
        bad_store:CloudStore
    ):
        
        bad_response = await bad_store.store(
            filename=test_filename,
            content=test_content,
            mime_type=test_mime_type
        )

        assert bad_response.error is not None, "Expected an error, but the file was uploaded."
        assert bad_response.error.value == "UNAUTHORIZED", f"Expected UNAUTHORIZED, got {bad_response.error}"

    @pytest.mark.asyncio
    async def test_http_api_error(
        self,
        test_filename:str,
        test_content:bytes,
        test_mime_type:str,
        http_error_store:CloudStore
    ):
        http_error_response = await http_error_store.store(
            filename=test_filename,
            content=test_content,
            mime_type=test_mime_type
        )
        assert http_error_response.error is not None
        assert http_error_response.error.value == "HTTP_ERROR", f"Expected HTTP_ERROR, got {http_error_response.error}"

    def test_factory_validations(self):

        with pytest.raises(ValueError):
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token='',
                settings=google_drive_settings
            )

        with pytest.raises(ValueError):
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token='some_token',
                settings=None
            )

        with pytest.raises(TypeError):
            get_cloud_store(
                store_type=CloudStoreType.GOOGLE_DRIVE,
                refresh_token='some_token',
                settings={"some":"dict"}
            )