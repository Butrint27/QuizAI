from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.academics.models import TeachingAssignment


def assigned_classes(session: Session, teacher_id):
    return select(TeachingAssignment.class_id).where(
        TeachingAssignment.teacher_id == teacher_id,
        TeachingAssignment.is_active.is_(True),
    )


def assigned_subjects(session: Session, teacher_id):
    return select(TeachingAssignment.subject_id).where(
        TeachingAssignment.teacher_id == teacher_id,
        TeachingAssignment.is_active.is_(True),
    )
