from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.db import models  # noqa: F401
from app.modules.academics.management import (
    allowed,
    archive_resource,
    output,
    save_resource,
    visible,
)
from app.modules.academics.schemas import (
    AssignmentInput,
    ClassInput,
    SemesterInput,
    SubjectInput,
    YearInput,
)


def year(owner, **extra):
    return SimpleNamespace(
        id=uuid4(),
        created_by_id=owner,
        starts_on=date(2026, 9, 1),
        ends_on=date(2027, 6, 30),
        is_active=True,
        **extra,
    )


@pytest.mark.parametrize(
    "kind,schema,data",
    [
        (
            "years",
            YearInput,
            {"name": "2026–2027", "starts_on": "2026-09-01", "ends_on": "2027-06-30"},
        ),
        (
            "semesters",
            SemesterInput,
            {
                "name": "First semester",
                "starts_on": "2026-09-01",
                "ends_on": "2027-01-31",
                "academic_year_id": uuid4(),
            },
        ),
        (
            "classes",
            ClassInput,
            {"name": "A1", "grade_level": 10, "academic_year_id": uuid4()},
        ),
        ("subjects", SubjectInput, {"name": "History"}),
    ],
)
def test_teacher_creates_owned_academic_resource(kind, schema, data):
    session = MagicMock()
    owner = uuid4()
    session.scalar.return_value = year(owner)
    record = save_resource(session, owner, kind, schema(**data))
    assert record.created_by_id == owner
    assert record.name == data["name"]
    assert session.add.call_args_list[-1].args[0].actor_id == owner
    session.flush.assert_called_once()


def test_create_assignment_binds_only_authenticated_teacher_and_matching_year():
    owner = uuid4()
    academic_year = year(owner)
    term = SimpleNamespace(
        id=uuid4(),
        academic_year_id=academic_year.id,
        is_active=True,
        created_by_id=owner,
    )
    classroom = SimpleNamespace(
        id=uuid4(),
        academic_year_id=academic_year.id,
        is_active=True,
        created_by_id=owner,
    )
    subject = SimpleNamespace(id=uuid4(), is_active=True, created_by_id=owner)
    session = MagicMock()
    session.scalar.side_effect = [academic_year, term, classroom, subject]
    payload = AssignmentInput(
        academic_year_id=academic_year.id,
        semester_id=term.id,
        class_id=classroom.id,
        subject_id=subject.id,
    )
    record = save_resource(session, owner, "assignments", payload)
    assert record.teacher_id == owner and record.subject_id == subject.id


def test_assignment_rejects_cross_year_parent():
    owner = uuid4()
    y = year(owner)
    session = MagicMock()
    session.scalar.side_effect = [
        y,
        SimpleNamespace(
            id=uuid4(), academic_year_id=uuid4(), created_by_id=owner, is_active=True
        ),
    ]
    with pytest.raises(HTTPException) as error:
        save_resource(
            session,
            owner,
            "assignments",
            AssignmentInput(
                academic_year_id=y.id,
                semester_id=uuid4(),
                class_id=uuid4(),
                subject_id=uuid4(),
            ),
        )
    assert error.value.status_code == 422
    session.add.assert_not_called()


@pytest.mark.parametrize("kind", ["years", "semesters", "classes", "subjects"])
def test_other_teachers_resources_are_absent_from_edit_query(kind):
    session = MagicMock()
    session.scalar.return_value = None
    owner = uuid4()
    with pytest.raises(HTTPException) as error:
        allowed(session, kind, owner, uuid4(), editable=True)
    assert error.value.status_code == 404
    statement = session.scalar.call_args.args[0]
    sql = str(
        statement.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )
    assert "created_by_id" in sql and str(owner) in sql and "FOR UPDATE" in sql


def test_semester_dates_must_fit_parent_year():
    session = MagicMock()
    owner = uuid4()
    session.scalar.return_value = year(owner)
    with pytest.raises(HTTPException) as error:
        save_resource(
            session,
            owner,
            "semesters",
            SemesterInput(
                name="Outside",
                academic_year_id=uuid4(),
                starts_on="2026-08-01",
                ends_on="2027-01-01",
            ),
        )
    assert error.value.status_code == 422


def test_year_cannot_shrink_around_existing_semesters():
    session = MagicMock()
    owner = uuid4()
    session.scalar.return_value = year(owner)
    session.scalars.return_value.all.return_value = [
        SimpleNamespace(starts_on=date(2026, 9, 1), ends_on=date(2027, 1, 31))
    ]
    with pytest.raises(HTTPException) as error:
        save_resource(
            session,
            owner,
            "years",
            YearInput(name="Updated", starts_on="2026-10-01", ends_on="2027-06-30"),
            uuid4(),
        )
    assert error.value.status_code == 422


def test_legacy_resource_is_not_implicitly_claimed():
    owner = uuid4()
    record = SimpleNamespace(
        id=uuid4(),
        name="Legacy",
        starts_on=date(2026, 9, 1),
        ends_on=date(2027, 6, 30),
        is_active=True,
        created_by_id=None,
    )
    assert output("years", record, owner)["can_edit"] is False


def test_active_dependencies_prevent_archival():
    session = MagicMock()
    owner = uuid4()
    record = year(owner)
    session.scalar.side_effect = [record, uuid4()]
    with pytest.raises(HTTPException) as error:
        archive_resource(session, owner, "years", record.id)
    assert error.value.status_code == 409 and record.is_active
    session.flush.assert_not_called()


def test_unreferenced_owned_subject_can_be_archived_without_deletion():
    session = MagicMock()
    owner = uuid4()
    record = SimpleNamespace(id=uuid4(), is_active=True, created_by_id=owner)
    session.scalar.side_effect = [record, None]
    archive_resource(session, owner, "subjects", record.id)
    assert record.is_active is False
    session.delete.assert_not_called()


def test_duplicate_errors_are_safe_and_actionable():
    session = MagicMock()
    session.flush.side_effect = IntegrityError(
        "private-driver", {}, Exception("secret")
    )
    with pytest.raises(HTTPException) as error:
        save_resource(session, uuid4(), "subjects", SubjectInput(name="History"))
    assert error.value.status_code == 409 and "duplicate" in error.value.detail.lower()
    assert "secret" not in error.value.detail


@pytest.mark.parametrize(
    "data",
    [
        {"name": " ", "starts_on": "2026-09-01", "ends_on": "2027-06-30"},
        {"name": "Year", "starts_on": "2027-09-01", "ends_on": "2027-06-30"},
        {
            "name": "Year",
            "starts_on": "2026-09-01",
            "ends_on": "2027-06-30",
            "created_by_id": str(uuid4()),
        },
    ],
)
def test_year_input_rejects_invalid_dates_names_and_owner_override(data):
    with pytest.raises(ValidationError):
        YearInput(**data)


def test_assignment_does_not_accept_teacher_override():
    with pytest.raises(ValidationError):
        AssignmentInput(
            academic_year_id=uuid4(),
            semester_id=uuid4(),
            class_id=uuid4(),
            subject_id=uuid4(),
            teacher_id=uuid4(),
        )


def test_catalog_visibility_does_not_select_global_resources():
    owner = uuid4()
    sql = str(
        visible("subjects", owner).compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )
    assert (
        "created_by_id" in sql
        and "teaching_assignments.teacher_id" in sql
        and str(owner) in sql
    )


@pytest.mark.parametrize(
    "kind", ["years", "semesters", "classes", "subjects", "assignments"]
)
def test_students_cannot_create_academic_configuration(kind):
    from fastapi.testclient import TestClient

    from app.api.dependencies import get_session
    from app.main import app
    from app.modules.auth.dependencies import current_user
    from app.modules.users.models import User

    session = MagicMock()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[current_user] = lambda: User(id=uuid4(), role="student")
    try:
        with TestClient(app) as client:
            response = client.post(
                f"/api/v1/academics/{kind}",
                json={},
                headers={"Origin": "http://localhost:5173"},
            )
        assert response.status_code == 403
        session.add.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_an_assignment_cannot_claim_another_teachers_private_parent():
    from unittest.mock import patch

    owner = uuid4()
    y = year(owner)
    foreign = SimpleNamespace(
        id=uuid4(), created_by_id=uuid4(), is_active=True, academic_year_id=y.id
    )
    with (
        patch("app.modules.academics.management.allowed", side_effect=[y, foreign]),
        pytest.raises(HTTPException) as error,
    ):
        save_resource(
            MagicMock(),
            owner,
            "assignments",
            AssignmentInput(
                academic_year_id=y.id,
                semester_id=foreign.id,
                class_id=uuid4(),
                subject_id=uuid4(),
            ),
        )
    assert error.value.status_code == 403


def test_an_assignment_cannot_reclaim_legacy_authority_without_active_association():
    from unittest.mock import patch

    owner = uuid4()
    y = year(owner)
    legacy = SimpleNamespace(
        id=uuid4(), created_by_id=None, is_active=True, academic_year_id=y.id
    )
    session = MagicMock()
    session.scalar.return_value = None
    with (
        patch("app.modules.academics.management.allowed", side_effect=[y, legacy]),
        pytest.raises(HTTPException) as error,
    ):
        save_resource(
            session,
            owner,
            "assignments",
            AssignmentInput(
                academic_year_id=y.id,
                semester_id=legacy.id,
                class_id=uuid4(),
                subject_id=uuid4(),
            ),
        )
    assert error.value.status_code == 403


def test_new_teacher_setup_flags_are_derived_from_empty_scoped_data():
    from app.modules.academics.management import workspace

    session = MagicMock()
    session.scalars.return_value.all.return_value = []
    session.scalar.return_value = 0
    data = workspace(session, uuid4())
    assert not any(data["setup"].values())
    assert all(n == 0 for n in data["counts"].values())


def test_student_search_is_scoped_to_teacher_classes_before_pagination():
    from app.modules.academics.router import student_directory

    owner = uuid4()
    class_id = uuid4()
    session = MagicMock()
    session.execute.return_value.all.return_value = []
    data = student_directory(
        session, SimpleNamespace(id=owner), class_id=class_id, q="Alex", offset=0
    )
    sql = str(
        session.execute.call_args.args[0].compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )
    assert str(owner) in sql and str(class_id) in sql
    assert "teaching_assignments.teacher_id" in sql and "ILIKE" in sql
    assert data == {"items": [], "has_more": False}
