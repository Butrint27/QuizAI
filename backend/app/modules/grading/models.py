from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, Identity, Timestamps


class GradingScale(Identity, Timestamps, Base):
    __tablename__ = "grading_scales"
    __table_args__ = (
        CheckConstraint("quizai_valid_scale(thresholds)", name="thresholds"),
    )
    teacher_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(100))
    thresholds: Mapped[list] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class GradeCorrection(Identity, Timestamps, Base):
    __tablename__ = "grade_corrections"
    __table_args__ = (
        CheckConstraint("reason <> ''", name="reason"),
        CheckConstraint("earned_points IS NULL OR earned_points >= 0", name="points"),
    )
    participant_id: Mapped[UUID] = mapped_column(
        ForeignKey("session_participants.id", ondelete="RESTRICT"), index=True
    )
    teacher_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    original_result: Mapped[dict] = mapped_column(JSONB)
    earned_points: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    excused: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    reason: Mapped[str] = mapped_column(Text)
    feedback: Mapped[str] = mapped_column(Text, server_default="")
