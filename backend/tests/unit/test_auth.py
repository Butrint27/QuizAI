from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.core.security import hash_password, verify_password
from app.modules.auth.schemas import (
    Password,
    Profile,
    StudentRegistration,
    TeacherRegistration,
)


def test_password_hash_and_wrong_password():
    raw = "fictional test password 123"
    encoded = hash_password(raw)
    assert (
        raw not in encoded
        and verify_password(raw, encoded)
        and not verify_password("wrong", encoded)
    )


@pytest.mark.parametrize(
    "extra", [{"role": "teacher"}, {"is_active": True}, {"password_hash": "x"}]
)
def test_profile_cannot_mass_assign(extra):
    with pytest.raises(ValidationError):
        Profile(first_name="Test", last_name="Student", **extra)


def test_email_and_confirmation():
    p = TeacherRegistration(
        first_name="Test",
        last_name="Teacher",
        email="  TEST@Example.COM ",
        password="long password 123",
        password_confirmation="long password 123",
        school_access_code="test",
    )
    assert p.email == "test@example.com"
    with pytest.raises(ValidationError):
        StudentRegistration(
            first_name="Test",
            last_name="Student",
            email="a@example.com",
            password="long password 123",
            password_confirmation="different",
            classroom_id=uuid4(),
        )


def test_teacher_access_code_not_in_user_output():
    from app.modules.auth.schemas import UserOutput

    assert set(UserOutput.model_fields) == {
        "id",
        "first_name",
        "last_name",
        "email",
        "role",
    }


def test_new_password_confirmation_is_required():
    with pytest.raises(ValidationError):
        Password(
            current_password="old",
            new_password="long password 123",
            password_confirmation="different",
        )
