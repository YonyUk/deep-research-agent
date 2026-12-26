from __future__ import annotations

from dataclasses import dataclass


class InvalidEmailError(BaseException):
    pass


@dataclass(frozen=True)
class EmptyDocumentError(BaseException):
    url: str
    message: str
