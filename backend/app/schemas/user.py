from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, StringConstraints, field_validator

from app.enums import UserRole
from app.schemas.common import InputModel, ORMModel, Text

# 3-40 characters: letters, digits, dot, underscore, hyphen. Stored in lower case.
Username = Annotated[str, BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
                     StringConstraints(min_length=3, max_length=40, pattern=r"^[a-z0-9._-]+$")]
# Not stripped: spaces in a password are allowed and count.
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def username_lower(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(ORMModel):
    id: int
    username: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: UserOut


class UserCreate(InputModel):
    username: Username
    full_name: Text(100)
    password: Password
    role: UserRole = UserRole.VIEWER


class UserUpdate(InputModel):
    """PATCH body. Send `password` to reset it."""

    full_name: Text(100) | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    password: Password | None = None
