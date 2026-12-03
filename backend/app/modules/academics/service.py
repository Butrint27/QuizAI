from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.academics.models import Enrollment, TeachingAssignment
from app.modules.academics.repository import assigned_classes
from app.modules.audit.models import AuditLog


def require_assignment(
    session: Session, teacher_id: UUID, assignment_id: UUID
) -> TeachingAssignment:
    assignment = session.scalar(
        select(TeachingAssignment).where(
            TeachingAssignment.id == assignment_id,
            TeachingAssignment.teacher_id == teacher_id,
            TeachingAssignment.is_active.is_(True),
        )
    )
    if assignment is None:
        raise HTTPException(404, "Teaching assignment not found.")
    return assignment


def decide_enrollment(
    session: Session, teacher_id: UUID, enrollment_id: UUID, approve: bool
):
    record = session.scalar(
        select(Enrollment)
        .where(
            Enrollment.id == enrollment_id,
            Enrollment.class_id.in_(assigned_classes(session, teacher_id)),
        )
        .with_for_update()
    )
    if record is None:
        raise HTTPException(404, "Enrollment not found.")
    if record.status != "pending":
        raise HTTPException(409, "Only pending enrollments can be reviewed.")
    record.status = "approved" if approve else "rejected"
    if approve:
        record.approved_at = datetime.now(UTC)
        record.approved_by_id = teacher_id
    session.add(
        AuditLog(
            actor_id=teacher_id,
            action="enrollment_" + record.status,
            resource_type="enrollment",
            resource_id=record.id,
            details={},
        )
    )
    session.flush()
    return record


def transfer_enrollment(
    session: Session, teacher_id: UUID, enrollment_id: UUID, target_class_id: UUID
):
    from app.modules.academics.models import SchoolClass

    record = session.scalar(
        select(Enrollment)
        .where(
            Enrollment.id == enrollment_id,
            Enrollment.class_id.in_(assigned_classes(session, teacher_id)),
        )
        .with_for_update()
    )
    if record is None:
        raise HTTPException(404, "Enrollment not found.")
    target = session.scalar(
        select(SchoolClass).where(
            SchoolClass.id == target_class_id,
            SchoolClass.id.in_(assigned_classes(session, teacher_id)),
            SchoolClass.is_active.is_(True),
        )
    )
    if target is None:
        raise HTTPException(404, "Target class not found in your teaching assignments.")
    if record.status != "approved" or record.class_id == target.id:
        raise HTTPException(409, "Select a different class for an approved enrollment.")
    now = datetime.now(UTC)
    record.status = "transferred"
    record.ended_at = now
    session.flush()
    replacement = Enrollment(
        student_id=record.student_id,
        class_id=target.id,
        status="approved",
        approved_by_id=teacher_id,
        approved_at=now,
    )
    session.add(replacement)
    session.add(
        AuditLog(
            actor_id=teacher_id,
            action="enrollment_transferred",
            resource_type="enrollment",
            resource_id=record.id,
            details={"target_class_id": str(target.id)},
        )
    )
    session.flush()
    return replacement
