"""What the accounts API accepts and returns."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)

Proficiency = Literal["beginner", "intermediate", "advanced"]

# Stored in lowercase, so "Me@x.com" and "me@x.com" are the same account.
Email = Annotated[EmailStr, AfterValidator(str.lower)]

NO_CONTROL_CHARACTERS = r"^[^\x00-\x1f\x7f]+$"
DisplayName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=80, pattern=NO_CONTROL_CHARACTERS
    ),
]
Interest = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=50, pattern=NO_CONTROL_CHARACTERS
    ),
]


class RequestModel(BaseModel):
    # Reject unknown fields, so nobody can try to set things like owner_id.
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(RequestModel):
    email: Email
    password: SecretStr = Field(min_length=10, max_length=128)
    display_name: DisplayName


class LoginRequest(RequestModel):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=128)


class DeleteAccountRequest(RequestModel):
    password: SecretStr = Field(min_length=1, max_length=128)


class UpdateProfileRequest(RequestModel):
    """Only the fields that are sent are changed."""

    expected_revision: int
    display_name: DisplayName | None = None
    proficiency: Proficiency | None = None
    interests: list[Interest] | None = Field(default=None, max_length=20)
    external_ai_consent: bool | None = None
    memory_enabled: bool | None = None

    @model_validator(mode="after")
    def reject_explicit_null(self):
        for name in self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ProfileResponse(BaseModel):
    id: UUID
    email: str
    display_name: str
    proficiency: Proficiency | None
    interests: list[str]
    external_ai_consent: bool
    memory_enabled: bool
    revision: int


class SessionResponse(BaseModel):
    expires_in: int
