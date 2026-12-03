from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return str(value).strip().lower()


class RegisterInput(LoginInput):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(min_length=12, max_length=128)
    class_id: UUID

    @field_validator("first_name", "last_name")
    @classmethod
    def names(cls, value):
        if not value.strip():
            raise ValueError("Name must not be blank.")
        return value.strip()

    @model_validator(mode="after")
    def validate_registration(self):
        if self.email.rsplit("@", 1)[1] != "gmail.com":
            raise ValueError(
                "Student registration requires a Gmail address; this does not verify email ownership."
            )
        if self.password != self.password_confirmation:
            raise ValueError("Passwords do not match.")
        return self


class UserOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    first_name: str
    last_name: str
    email: str
    role: str


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class PasswordInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
    password_confirmation: str = Field(max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.password_confirmation:
            raise ValueError("Passwords do not match.")
        return self
