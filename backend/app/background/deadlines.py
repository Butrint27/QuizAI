import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.time import now
from app.db.session import transaction
from app.modules.assessments.models import QuizSession, SessionParticipant
from app.modules.attempts.models import Attempt
from app.modules.attempts.service import score_attempt

log = logging.getLogger("quizai.deadlines")


def finalize_session(db, session):
    attempts = db.scalars(
        select(Attempt).where(Attempt.session_id == session.id).with_for_update()
    ).all()
    for attempt in attempts:
        if attempt.status == "in_progress":
            score_attempt(db, attempt, session, True)
        else:
            attempt.status = "finalized"
    started = {a.student_id for a in attempts}
    for p in db.scalars(
        select(SessionParticipant).where(SessionParticipant.session_id == session.id)
    ):
        if p.student_id not in started and p.status == "eligible":
            p.status = "missing"
    session.status = "closed"
    db.flush()


def run_once():
    with transaction() as db:
        session = db.scalar(
            select(QuizSession)
            .where(QuizSession.status == "scheduled", QuizSession.closes_at <= now())
            .order_by(QuizSession.closes_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if session is None:
            return False
        finalize_session(db, session)
        return True


async def deadline_loop():
    while True:
        try:
            processed = await asyncio.to_thread(run_once)
            if not processed:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            raise
        except (SQLAlchemyError, ValueError):
            log.warning(
                "Deadline processing unavailable; retrying without exposing database details."
            )
            await asyncio.sleep(3)
