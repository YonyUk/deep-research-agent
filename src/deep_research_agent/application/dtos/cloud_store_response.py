from __future__ import annotations

from dataclasses import dataclass

from ..dtos.cloud_store_response_error import CloudStoreResponseError


@dataclass(frozen=True)
class CloudStoreResponse:
    url: str
    error: CloudStoreResponseError | None = None
    error_message: str | None = None
