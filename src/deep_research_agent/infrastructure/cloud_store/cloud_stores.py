from __future__ import annotations

import asyncio
import io
import logging

from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseUpload

from deep_research_agent.application.dtos.cloud_store_response import CloudStoreResponse
from deep_research_agent.application.dtos.cloud_store_response_error import (
    CloudStoreResponseError,
)
from deep_research_agent.application.ports.cloud_store import CloudStore
from deep_research_agent.config.google_drive import GoogleDriveSettings

from .cloud_store_type import CloudStoreType

logger = logging.getLogger(__name__)


class GoogleDriveStore(CloudStore):
    def __init__(self, refresh_token: str, settings: GoogleDriveSettings):
        self._parents = settings.google_drive_output_parents

        if settings.credentials is None:
            raise ValueError("No credentials provided")
        else:
            creds = Credentials(
                token=None,
                refresh_token=refresh_token,
                token_uri=settings.credentials.token_uri,
                client_id=settings.credentials.client_id,
                client_secret=settings.credentials.client_secret,
                scopes=settings.google_drive_api_scopes,
            )
            self._service = build(
                "drive", "v3", credentials=creds, cache_discovery=False
            )

    def _upload_sync(
        self, filename: str, content: bytes, mime_type: str
    ) -> CloudStoreResponse:
        try:
            file_link = (
                self._service.files()
                .create(
                    body={"parents": self._parents, "name": filename},
                    media_body=MediaIoBaseUpload(
                        io.BytesIO(content), mimetype=mime_type
                    ),
                    fields="id,webViewLink",
                )
                .execute()
                .get("webViewLink")
            )

            if not file_link:
                logger.warning(f"File {filename} uploaded but no link was returned")
                return CloudStoreResponse(
                    url="",
                    error=CloudStoreResponseError.UNKNOWN,
                    error_message="Upload succeeded but webViewLink is missing",
                )

            return CloudStoreResponse(url=file_link)

        except RefreshError:
            logger.warning("Google Drive refresh token revoked or expired")
            return CloudStoreResponse(
                url="",
                error=CloudStoreResponseError.UNAUTHORIZED,
                error_message="user has revoked access",
            )
        except HttpError as ex:
            logger.error(
                f"Google Drive API error: {ex.status_code} - {ex.reason}",
                extra={"error_details": ex.error_details},
            )
            return CloudStoreResponse(
                url="",
                error=CloudStoreResponseError.HTTP_ERROR,
                error_message=f"Google Drive API error: {ex.reason}",
            )
        except Exception as ex:
            logger.exception("Unexpected error uploading to Google Drive")
            return CloudStoreResponse(
                url="", error=CloudStoreResponseError.UNKNOWN, error_message=str(ex)
            )

    async def store(
        self, filename: str, content: bytes, mime_type: str
    ) -> CloudStoreResponse:
        return await asyncio.to_thread(self._upload_sync, filename, content, mime_type)


def get_cloud_store(
    store_type: CloudStoreType, *, refresh_token: str = "", settings: object = None
) -> CloudStore:

    def _google_drive() -> GoogleDriveStore:
        if not refresh_token:
            raise ValueError(
                "No refresh token provided for google drive store."
                "Use refresh_token=token."
            )
        if settings is None:
            raise ValueError(
                "No settings provided for google drive store configuration."
                "Use settings=settings."
            )
        if isinstance(settings, GoogleDriveSettings):
            return GoogleDriveStore(refresh_token=refresh_token, settings=settings)
        raise TypeError(f"settings must be of type {GoogleDriveSettings.__name__}")

    cloud_stores = {CloudStoreType.GOOGLE_DRIVE: lambda: _google_drive()}

    factory = cloud_stores.get(store_type)
    if factory is None:
        raise ValueError(f"Unsupported cloud store {store_type}")
    return factory()
