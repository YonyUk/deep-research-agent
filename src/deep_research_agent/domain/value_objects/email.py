from __future__ import annotations

from dataclasses import dataclass

from email_validator import EmailNotValidError, validate_email

from ..exceptions import InvalidEmailError
from .base import Base


@dataclass(frozen=True)
class Email(Base):
    value: str

    def __post_init__(self):
        try:
            email_info = validate_email(self.value, check_deliverability=False)
        except EmailNotValidError as ex:
            raise InvalidEmailError(f"Invalid email: {self.value}") from ex
        object.__setattr__(self, "value", email_info.normalized)
