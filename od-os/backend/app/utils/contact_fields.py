"""Validators shared by the public forms."""
import re
from typing import Optional

_PHONE = re.compile(r"^\+?[0-9 ()\-]+$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def check_phone(value: str) -> str:
    value = value.strip()
    if not _PHONE.match(value) or not 7 <= sum(c.isdigit() for c in value) <= 15:
        raise ValueError("Enter a valid phone number")
    return value


def check_email(value: Optional[str]) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if not _EMAIL.match(value):
        raise ValueError("Enter a valid email address")
    return value
