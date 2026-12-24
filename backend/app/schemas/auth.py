"""Authentication request and token response schemas."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserProfileOut


class CitizenRegisterRequest(BaseModel):
    """Payload for citizen self-registration (FR-01.1).

    Notice there is NO `role` field here: self-registration always creates a
    `CITIZEN` account so no caller can escalate themselves to staff or admin.
    """

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=20)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class LoginRequest(BaseModel):
    """Payload for logging in as any registered user (citizen or municipal role)."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(BaseModel):
    """Payload for exchanging a valid refresh token for a new token pair."""

    refresh_token: str = Field(min_length=10)


class TokenPairResponse(BaseModel):
    """Returned upon successful registration, login, or token refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserProfileOut


class MessageResponse(BaseModel):
    """Simple human-readable confirmation message."""

    message: str
