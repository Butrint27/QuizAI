"""Explicit, repeatable import of user-supplied academic configuration (no defaults)."""

import argparse
from datetime import date
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from app.core.exceptions import DatabaseConflict, DatabaseUnavailable
from app.db.session import transaction
from app.modules.academics.models import (
    AcademicYear,
    SchoolClass,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.users.models import User


class Period(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    starts_on: date
    ends_on: date


class ClassInput(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    grade_level: int = Field(ge=9, le=12)


class AssignmentInput(BaseModel):
    teacher_email: str
    class_name: str
    subject_name: str


class Configuration(BaseModel):
    academic_year: Period
    semester: Period
    classes: list[ClassInput]
    subjects: list[str]
    assignments: list[AssignmentInput]


def configure(payload: Configuration):
    year, term = payload.academic_year, payload.semester
    if not year.starts_on <= term.starts_on < term.ends_on <= year.ends_on:
        raise ValueError("Semester dates must be contained within the academic year.")
    with transaction() as session:

        def get_or_add(model, filters, values):
            record = session.scalar(select(model).filter_by(**filters))
            if record is None:
                record = model(id=uuid4(), **filters, **values)
                session.add(record)
                session.flush()
            else:
                for key, value in values.items():
                    if getattr(record, key) != value:
                        raise ValueError(
                            "Existing academic configuration differs; no records were changed."
                        )
            return record

        academic_year = get_or_add(
            AcademicYear,
            {"name": year.name, "created_by_id": None},
            {"starts_on": year.starts_on, "ends_on": year.ends_on},
        )
        semester = get_or_add(
            Semester,
            {
                "academic_year_id": academic_year.id,
                "name": term.name,
                "created_by_id": None,
            },
            {"starts_on": term.starts_on, "ends_on": term.ends_on},
        )
        classes = {
            c.name: get_or_add(
                SchoolClass,
                {
                    "academic_year_id": academic_year.id,
                    "name": c.name,
                    "created_by_id": None,
                },
                {"grade_level": c.grade_level},
            )
            for c in payload.classes
        }
        subjects = {
            name: get_or_add(Subject, {"name": name, "created_by_id": None}, {})
            for name in payload.subjects
            if 0 < len(name) <= 100
        }
        for assignment in payload.assignments:
            teacher = session.scalar(
                select(User).where(
                    User.email == assignment.teacher_email.strip().lower(),
                    User.role == "teacher",
                    User.is_active.is_(True),
                )
            )
            if (
                teacher is None
                or assignment.class_name not in classes
                or assignment.subject_name not in subjects
            ):
                raise ValueError(
                    "An assignment references an unavailable teacher, class or subject."
                )
            get_or_add(
                TeachingAssignment,
                {
                    "teacher_id": teacher.id,
                    "class_id": classes[assignment.class_name].id,
                    "subject_id": subjects[assignment.subject_name].id,
                    "semester_id": semester.id,
                },
                {"academic_year_id": academic_year.id},
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args()
    try:
        configure(Configuration.model_validate_json(args.file.read_text()))
    except (
        ValidationError,
        ValueError,
        OSError,
        DatabaseUnavailable,
        DatabaseConflict,
    ):
        print(
            "Academic configuration failed; no partial import committed. Check input and database readiness."
        )
        return 1
    print("Academic configuration verified and imported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
