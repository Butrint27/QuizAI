from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.text import clean_option


class QuizInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    assignment_id: UUID
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    language: Literal["en", "sq"] = "en"
    question_count: int = Field(ge=1, le=30)
    max_points: Decimal = Field(gt=0, le=10000, decimal_places=2)
    chapter_ids: list[UUID] = Field(min_length=1, max_length=50)
    topic_ids: list[UUID] = Field(default_factory=list, max_length=200)


class QuestionInput(BaseModel):
    chapter_id: UUID | None = None
    topic_id: UUID | None = None
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=2000)
    explanation: str = Field(min_length=1, max_length=4000)
    difficulty: Literal["easy", "medium", "hard"]
    options: list[str] = Field(min_length=4, max_length=4)
    correct_answer_index: int = Field(ge=0, le=3, strict=True)
    is_approved: bool = False

    @field_validator("options")
    @classmethod
    def options_valid(cls, value):
        clean = [clean_option(item) for item in value]
        if (
            any(not item or len(item) > 1000 for item in clean)
            or len({item.casefold() for item in clean}) != 4
        ):
            raise ValueError("Provide four distinct, nonempty options.")
        return clean


class ScheduleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schedule_mode: Literal["immediate", "scheduled"] = "scheduled"
    duration_minutes: int | None = Field(default=None, ge=1, le=1440, strict=True)
    opens_at: datetime | None = None
    closes_at: datetime | None = None

    @model_validator(mode="after")
    def schedule(self):
        if self.schedule_mode == "immediate":
            if (
                self.duration_minutes is None
                or self.opens_at is not None
                or self.closes_at is not None
            ):
                raise ValueError(
                    "Immediate publishing requires a duration and no client timestamps."
                )
            return self
        if self.opens_at is None or self.opens_at.utcoffset() is None:
            raise ValueError("Provide a timezone-aware opening time.")
        if self.duration_minutes is not None:
            if self.closes_at is not None:
                raise ValueError("Provide a duration or a closing time, not both.")
            try:
                self.opens_at + timedelta(minutes=self.duration_minutes)
            except OverflowError:
                raise ValueError(
                    "The closing time exceeds the supported date range."
                ) from None
            return self
        if (
            self.closes_at is None
            or self.closes_at.utcoffset() is None
            or self.closes_at <= self.opens_at
        ):
            raise ValueError(
                "Use timezone-aware timestamps with a closing time after opening."
            )
        if (self.closes_at - self.opens_at).total_seconds() > 86400:
            raise ValueError("Assessment duration must not exceed 24 hours.")
        return self
