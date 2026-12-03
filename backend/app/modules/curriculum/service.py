from fastapi import HTTPException

from app.modules.academics.repository import assigned_subjects
from app.modules.curriculum.models import Chapter


def require_subject(session, user_id, subject_id):
    if subject_id not in session.scalars(assigned_subjects(session, user_id)).all():
        raise HTTPException(404, "Subject not found.")


def require_chapter(session, user_id, chapter_id):
    record = session.get(Chapter, chapter_id)
    if record is None:
        raise HTTPException(404, "Chapter not found.")
    require_subject(session, user_id, record.subject_id)
    return record
