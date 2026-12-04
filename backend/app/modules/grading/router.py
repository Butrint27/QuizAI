from fastapi import APIRouter
from sqlalchemy import or_, select

from app.api.dependencies import DB, Teacher
from app.modules.grading.models import GradingScale

router = APIRouter(prefix="/api/v1/grading", tags=["Grading policies"])


@router.get("/scales")
def scales(db: DB, user: Teacher):
    return [
        {
            "id": s.id,
            "name": s.name,
            "thresholds": s.thresholds,
            "is_active": s.is_active,
            "can_manage": s.teacher_id == user.id,
        }
        for s in db.scalars(
            select(GradingScale)
            .where(
                or_(
                    GradingScale.teacher_id == user.id,
                    GradingScale.teacher_id.is_(None),
                )
            )
            .order_by(GradingScale.created_at)
        )
    ]


from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.assessments.models import SessionParticipant
from app.modules.assessments.permissions import owned_session
from app.modules.attempts.models import Attempt
from app.modules.audit.service import audit
from app.modules.grading.effective import corrections, effective_grade
from app.modules.grading.models import GradeCorrection
from app.modules.grading.service import validate_scale


class ScaleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    thresholds: list[dict]

    @model_validator(mode="after")
    def valid(self):
        try:
            self.thresholds = validate_scale(self.thresholds)
        except (ValueError, KeyError, TypeError, ArithmeticError):
            raise ValueError(
                "Use descending unique grade thresholds ending at zero; grade points must be 0–4."
            ) from None
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("Enter a policy name.")
        self.thresholds = [
            {
                "minimum": str(r["minimum"]),
                "letter": str(r["letter"]).strip(),
                "points": str(r["points"]),
            }
            for r in self.thresholds
        ]
        return self


@router.post("/scales", status_code=201)
def create_scale(payload: ScaleInput, db: DB, user: Teacher):
    row = GradingScale(teacher_id=user.id, **payload.model_dump())
    db.add(row)
    db.flush()
    audit(db, user.id, "grading_scale_created", row.id)
    return {"id": row.id}


@router.put("/scales/{identifier}")
def edit_scale(identifier: UUID, payload: ScaleInput, db: DB, user: Teacher):
    row = db.scalar(
        select(GradingScale)
        .where(GradingScale.id == identifier, GradingScale.teacher_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Grading policy not found.")
    row.name = payload.name
    row.thresholds = payload.thresholds
    audit(db, user.id, "grading_scale_updated", row.id)
    return {"id": row.id}


@router.post("/scales/{identifier}/archive")
def archive_scale(identifier: UUID, db: DB, user: Teacher):
    row = db.scalar(
        select(GradingScale)
        .where(GradingScale.id == identifier, GradingScale.teacher_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Grading policy not found.")
    row.is_active = False
    audit(db, user.id, "grading_scale_archived", row.id)
    return {"status": "archived"}


class CorrectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    earned_points: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    excused: bool = Field(default=False, strict=True)
    reason: str = Field(min_length=3, max_length=2000)
    feedback: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def valid(self):
        self.reason = self.reason.strip()
        if len(self.reason) < 3:
            raise ValueError("Explain the reason for this correction.")
        if self.excused and self.earned_points is not None:
            raise ValueError("An excused entry cannot also have awarded points.")
        return self


@router.get("/participants/{identifier}/corrections")
def history(identifier: UUID, db: DB, user: Teacher):
    row = db.get(SessionParticipant, identifier)
    if row is None:
        raise HTTPException(404, "Grade entry not found.")
    owned_session(db, user.id, row.session_id)
    return [
        {
            "id": c.id,
            "teacher_id": c.teacher_id,
            "created_at": c.created_at,
            "original_result": c.original_result,
            "earned_points": c.earned_points,
            "excused": c.excused,
            "reason": c.reason,
            "feedback": c.feedback,
        }
        for c in corrections(db, row.id)
    ]


@router.post("/participants/{identifier}/corrections", status_code=201)
def correct(identifier: UUID, payload: CorrectionInput, db: DB, user: Teacher):
    participant = db.get(SessionParticipant, identifier)
    if participant is None:
        raise HTTPException(404, "Grade entry not found.")
    session = owned_session(db, user.id, participant.session_id, True)
    participant = db.scalar(
        select(SessionParticipant)
        .where(SessionParticipant.id == identifier)
        .with_for_update()
    )
    attempt = db.scalar(select(Attempt).where(Attempt.participant_id == identifier))
    if attempt and attempt.status == "in_progress":
        raise HTTPException(409, "Finalize active work before correcting its grade.")
    if not attempt and session.status not in ("closed", "archived"):
        raise HTTPException(
            409, "Wait until assessment closure to resolve a missing entry."
        )
    if payload.earned_points is not None and payload.earned_points > session.max_points:
        raise HTTPException(422, "Awarded points cannot exceed the assessment maximum.")
    original = effective_grade(db, participant, session, attempt)
    row = GradeCorrection(
        participant_id=identifier,
        teacher_id=user.id,
        original_result=original,
        **payload.model_dump(),
    )
    db.add(row)
    db.flush()
    audit(
        db,
        user.id,
        "grade_correction_recorded",
        row.id,
        {"participant_id": str(identifier), "reason": payload.reason},
    )
    return {"id": row.id, **effective_grade(db, participant, session, attempt)}
