from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.academics.models import AcademicYear, Classroom, Enrollment
from app.modules.academics.permissions import owned_classroom
from app.modules.audit.service import audit
from app.modules.auth.models import User


def request_membership(db, user, classroom_id):
    room = db.get(Classroom, classroom_id)
    if (
        room is None
        or not room.is_active
        or not db.get(AcademicYear, room.academic_year_id).is_active
    ):
        raise HTTPException(422, "Choose an available classroom.")
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    approved = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == user.id,
            Enrollment.academic_year_id == room.academic_year_id,
            Enrollment.status == "approved",
        )
    )
    if approved and approved.classroom_id == room.id:
        return approved
    pending = db.scalar(
        select(Enrollment)
        .where(
            Enrollment.student_id == user.id,
            Enrollment.academic_year_id == room.academic_year_id,
            Enrollment.status == "pending",
        )
        .with_for_update()
    )
    if pending:
        if pending.classroom_id == room.id:
            return pending
        raise HTTPException(
            409,
            "Cancel your existing pending request before choosing another classroom.",
        )
    row = Enrollment(
        student_id=user.id,
        classroom_id=room.id,
        academic_year_id=room.academic_year_id,
        status="pending",
        kind="transfer" if approved else "enrollment",
    )
    db.add(row)
    db.flush()
    audit(db, user.id, "enrollment_requested", row.id)
    return row


def decide_membership(db, user, identifier, approve):
    record = db.get(Enrollment, identifier)
    if record is None:
        raise HTTPException(404, "Enrollment request not found.")
    owned_classroom(db, user.id, record.classroom_id, True)
    student = db.scalar(
        select(User).where(User.id == record.student_id).with_for_update()
    )
    if approve and not student.is_active:
        raise HTTPException(409, "Inactive students cannot receive classroom approval.")
    record = db.scalar(
        select(Enrollment).where(Enrollment.id == identifier).with_for_update()
    )
    if record.status != "pending":
        raise HTTPException(409, "Only pending requests can be reviewed.")
    if approve:
        previous = db.scalar(
            select(Enrollment)
            .where(
                Enrollment.student_id == record.student_id,
                Enrollment.academic_year_id == record.academic_year_id,
                Enrollment.status == "approved",
            )
            .with_for_update()
        )
        if previous:
            if record.kind != "transfer":
                raise HTTPException(
                    409, "An approved primary classroom already exists."
                )
            previous.status = "transferred"
            previous.ended_at = datetime.now(UTC)
            db.flush()
        record.status = "approved"
        record.approved_at = datetime.now(UTC)
    else:
        record.status = "rejected"
    db.flush()
    audit(db, user.id, "enrollment_" + record.status, record.id)
    if approve:
        from app.modules.assessments.publishing import include_late_enrollment

        include_late_enrollment(db, record)
    return record


def cancel_request(db, user, identifier):
    row = db.scalar(
        select(Enrollment)
        .where(Enrollment.id == identifier, Enrollment.student_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Request not found.")
    if row.status != "pending":
        raise HTTPException(409, "Only your own pending request may be cancelled.")
    row.status = "withdrawn"
    row.ended_at = datetime.now(UTC)
    audit(db, user.id, "request_cancelled", row.id)
    db.flush()
    return row
