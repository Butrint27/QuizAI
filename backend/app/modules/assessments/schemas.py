import re
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DEFAULT_SCALE_ID = UUID("00000000-0000-4000-8000-000000000001")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QuizInput(Input):
    classroom_id: UUID
    subject_id: UUID
    semester_id: UUID
    grading_scale_id: UUID = DEFAULT_SCALE_ID
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=4000)
    assessment_type: Literal["practice", "quiz", "test", "midterm", "final"] = "quiz"
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    question_count: int = Field(ge=1, le=30, strict=True)
    max_points: Decimal = Field(gt=0, le=10000, decimal_places=2)
    duration_minutes: int = Field(default=20, ge=1, le=1440, strict=True)
    chapter_ids: list[UUID] = Field(default_factory=list, max_length=50)
    topic_ids: list[UUID] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def curriculum(self):
        if not self.chapter_ids and not self.topic_ids:
            raise ValueError("Select covered curriculum.")
        return self


class QuizEdit(Input):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(default="", max_length=4000)
    assessment_type: Literal["practice", "quiz", "test", "midterm", "final"]
    difficulty: Literal["easy", "medium", "hard", "mixed"]
    question_count: int = Field(ge=1, le=30, strict=True)
    max_points: Decimal = Field(gt=0, le=10000, decimal_places=2)
    duration_minutes: int = Field(ge=1, le=1440, strict=True)
    grading_scale_id: UUID


class Option(Input):
    id: Literal["A", "B", "C", "D"]
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def normalize(cls, value):
        return re.sub(r"\s+", " ", value).strip()


class QuestionInput(Input):
    scope_id: UUID
    text: str = Field(min_length=3, max_length=2000)
    options: list[Option] = Field(min_length=4, max_length=4)
    correct_option: Literal["A", "B", "C", "D"]
    explanation: str = Field(min_length=1, max_length=4000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    approved: bool = Field(default=False, strict=True)

    @field_validator("text", "explanation")
    @classmethod
    def normalize(cls, value):
        return re.sub(r"\s+", " ", value).strip()

    @model_validator(mode="after")
    def four_distinct(self):
        if {o.id for o in self.options} != {"A", "B", "C", "D"} or len(
            {o.text.casefold() for o in self.options}
        ) != 4:
            raise ValueError("Use four distinct A/B/C/D options.")
        self.options.sort(key=lambda option: option.id)
        return self


class Publish(Input):
    request_id: UUID
    schedule_mode: Literal["immediate", "scheduled"] = "immediate"
    duration_minutes: int = Field(ge=1, le=1440, strict=True)
    opens_at: datetime | None = None
    counts_for_credit: bool | None = None

    @model_validator(mode="after")
    def schedule(self):
        if self.schedule_mode == "immediate" and self.opens_at is not None:
            raise ValueError(
                "Immediate opening uses the server clock, not a client timestamp."
            )
        if self.schedule_mode == "scheduled" and (
            self.opens_at is None or self.opens_at.utcoffset() is None
        ):
            raise ValueError("Choose a timezone-aware future opening.")
        return self


class Reopen(Publish):
    counts_for_credit: bool = Field(default=False, strict=True)
    acknowledge_reused_answers: Literal[True]


class Reorder(Input):
    question_ids: list[UUID] = Field(min_length=1, max_length=30)


class Extend(Input):
    additional_minutes: int = Field(ge=1, le=1440, strict=True)
