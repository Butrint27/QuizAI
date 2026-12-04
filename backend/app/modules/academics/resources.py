from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import (
    AcademicYear,
    Classroom,
    Enrollment,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.audit.service import audit

MODELS = {
    "years": AcademicYear,
    "semesters": Semester,
    "classrooms": Classroom,
    "subjects": Subject,
}


def create_year(db, user, payload):
    year = AcademicYear(manager_id=user.id, **payload.model_dump())
    db.add(year)
    db.flush()
    midpoint = year.starts_on + (year.ends_on - year.starts_on) // 2
    for number, start, end in [
        (1, year.starts_on, midpoint),
        (2, midpoint + timedelta(days=1), year.ends_on),
    ]:
        db.add(
            Semester(
                academic_year_id=year.id, number=number, starts_on=start, ends_on=end
            )
        )
    audit(db, user.id, "year_created", year.id)
    db.flush()
    return year


def edit_resource(db, user, kind, identifier, payload):
    model = MODELS[kind]
    record = db.scalar(select(model).where(model.id == identifier).with_for_update())
    if record is None:
        raise HTTPException(404, "Academic resource not found.")
    manager = (
        record.owner_id
        if kind == "classrooms"
        else db.get(AcademicYear, record.academic_year_id).manager_id
        if kind == "semesters"
        else record.manager_id
    )
    if manager != user.id:
        raise HTTPException(403, "Only the resource owner/manager may change it.")
    values = payload.model_dump()
    if kind == "classrooms" and values["academic_year_id"] != record.academic_year_id:
        raise HTTPException(409, "An existing classroom cannot move to another year.")
    if kind == "years":
        children = db.scalars(
            select(Semester).where(Semester.academic_year_id == record.id)
        ).all()
        if any(
            not values["starts_on"] <= s.starts_on < s.ends_on <= values["ends_on"]
            for s in children
        ):
            raise HTTPException(422, "Year dates must contain both semesters.")
    if kind == "semesters":
        year = db.get(AcademicYear, record.academic_year_id)
        if (
            not year.starts_on
            <= values["starts_on"]
            < values["ends_on"]
            <= year.ends_on
        ):
            raise HTTPException(422, "Semester dates must fit the academic year.")
        db.scalar(
            select(AcademicYear).where(AcademicYear.id == year.id).with_for_update()
        )
        siblings = db.scalars(
            select(Semester).where(
                Semester.academic_year_id == year.id, Semester.id != record.id
            )
        ).all()
        if any(
            values["starts_on"] <= s.ends_on and values["ends_on"] >= s.starts_on
            for s in siblings
        ):
            raise HTTPException(422, "Semesters cannot overlap.")
    for key, value in values.items():
        setattr(record, key, value)
    audit(db, user.id, "academic_updated", record.id, {"kind": kind})
    db.flush()
    return record


def archive_resource(db, user, kind, identifier):
    model = MODELS[kind]
    record = db.scalar(select(model).where(model.id == identifier).with_for_update())
    if record is None:
        raise HTTPException(404, "Resource not found.")
    manager = (
        record.owner_id
        if kind == "classrooms"
        else db.get(AcademicYear, record.academic_year_id).manager_id
        if kind == "semesters"
        else record.manager_id
    )
    if manager != user.id:
        raise HTTPException(403, "Only the resource manager may archive it.")
    if kind == "years" and db.scalar(
        select(Enrollment.id)
        .where(
            Enrollment.academic_year_id == record.id,
            Enrollment.status.in_(["pending", "approved"]),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Resolve active year memberships before archiving.")
    if kind == "classrooms" and db.scalar(
        select(Enrollment.id)
        .where(
            Enrollment.classroom_id == record.id,
            Enrollment.status.in_(["pending", "approved"]),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Resolve classroom memberships before archiving it.")
    column = {
        "classrooms": TeachingAssignment.classroom_id,
        "subjects": TeachingAssignment.subject_id,
        "years": TeachingAssignment.academic_year_id,
        "semesters": TeachingAssignment.semester_id,
    }[kind]
    if db.scalar(
        select(TeachingAssignment.id)
        .where(
            column == record.id,
            TeachingAssignment.is_active.is_(True),
            TeachingAssignment.status == "approved",
        )
        .limit(1)
    ):
        raise HTTPException(
            409, "Archive the active teaching assignments before this shared resource."
        )
    record.is_active = False
    audit(db, user.id, "academic_archived", record.id, {"kind": kind})
    db.flush()
    return record
