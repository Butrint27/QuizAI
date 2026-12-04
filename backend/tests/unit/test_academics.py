from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.academics.enrollments import request_membership
from app.modules.academics.permissions import owned_classroom
from app.modules.academics.schemas import ClassroomInput


def test_grade_6_and_12_supported_but_invalid_grades_rejected():
    for grade in (6, 7, 8, 9, 10, 11, 12):
        assert (
            ClassroomInput(
                name="Test", academic_year_id=uuid4(), grade_level=grade
            ).grade_level
            == grade
        )
    with pytest.raises(ValidationError):
        ClassroomInput(name="Test", academic_year_id=uuid4(), grade_level=5)


def test_owner_not_assignment_alone_controls_approval():
    db = MagicMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        owned_classroom(db, uuid4(), uuid4(), True)
    assert error.value.status_code == 404


def test_pending_transfer_preserves_approved_membership_until_owner_decision():
    db = MagicMock()
    room = SimpleNamespace(id=uuid4(), academic_year_id=uuid4(), is_active=True)
    db.get.side_effect = [room, SimpleNamespace(is_active=True)]
    old = SimpleNamespace(id=uuid4(), classroom_id=uuid4(), status="approved")
    db.scalar.side_effect = [SimpleNamespace(id=uuid4()), old, None]
    row = request_membership(db, SimpleNamespace(id=uuid4()), room.id)
    assert (
        row.kind == "transfer" and row.status == "pending" and old.status == "approved"
    )


def test_same_classroom_request_is_idempotent():
    db = MagicMock()
    room = SimpleNamespace(id=uuid4(), academic_year_id=uuid4(), is_active=True)
    db.get.side_effect = [room, SimpleNamespace(is_active=True)]
    old = SimpleNamespace(id=uuid4(), classroom_id=room.id, status="approved")
    db.scalar.side_effect = [SimpleNamespace(id=uuid4()), old]
    assert request_membership(db, SimpleNamespace(id=uuid4()), room.id) is old
    db.add.assert_not_called()
