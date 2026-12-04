from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True
    )


class Login(Input):
    email: EmailStr
    password: SecretStr

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        return str(value).lower()


class Registration(Login):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    password_confirmation: SecretStr

    @model_validator(mode="after")
    def passwords(self):
        raw = self.password.get_secret_value()
        if len(raw) < 12 or len(raw) > 128:
            raise ValueError("Use a password with 12–128 characters.")
        if raw != self.password_confirmation.get_secret_value():
            raise ValueError("Passwords must match.")
        return self


class TeacherRegistration(Registration):
    school_access_code: SecretStr


class StudentRegistration(Registration):
    classroom_id: UUID


class Profile(Input):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class Password(Input):
    current_password: SecretStr
    new_password: SecretStr
    password_confirmation: SecretStr

    @model_validator(mode="after")
    def validate_new(self):
        raw = self.new_password.get_secret_value()
        if (
            not 12 <= len(raw) <= 128
            or raw != self.password_confirmation.get_secret_value()
        ):
            raise ValueError("Use matching new passwords with 12–128 characters.")
        return self


class Deactivate(Input):
    password: SecretStr


class UserOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    first_name: str
    last_name: str
    email: EmailStr
    role: str
