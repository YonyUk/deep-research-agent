from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from pydantic import Field, model_validator

from .base import AppBaseSettings


@dataclass(frozen=True)
class GoogleDriveCredentials:
    client_id: str
    token_uri: str
    client_secret: str

    @classmethod
    def from_json_file(cls, file: str) -> GoogleDriveCredentials:
        with open(file, "r") as f:
            data = json.load(f)["web"]
            return cls(
                client_id=data["client_id"],
                token_uri=data["token_uri"],
                client_secret=data["client_secret"],
            )


class GoogleDriveSettings(AppBaseSettings):
    google_drive_api_credentials_file: str = ""
    google_drive_api_scopes: list[str] = Field(default_factory=list)
    google_drive_output_parents: list[str] = Field(default_factory=list)
    credentials: GoogleDriveCredentials | None = None

    @model_validator(mode="after")
    def load_credentials_from_file(self) -> Self:
        creds_path = Path("credentials") / self.google_drive_api_credentials_file
        if self.google_drive_api_credentials_file:
            try:
                self.credentials = GoogleDriveCredentials.from_json_file(
                    str(creds_path)
                )
            except FileNotFoundError:
                raise ValueError(f"Credentials file not found at {creds_path}")
            except KeyError:
                raise ValueError(
                    'Invalid credentials JSON: missing "web" key or required fields'
                )
        return self


google_drive_settings = GoogleDriveSettings()
