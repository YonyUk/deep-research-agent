from enum import StrEnum


class CloudStoreResponseError(StrEnum):
    UNKNOWN = "UNKNOWN"
    UNAUTHORIZED = "UNAUTHORIZED"
    HTTP_ERROR = "HTTP_ERROR"
