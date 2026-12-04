from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class YearInput(Input):
    name: str = Field(min_length=1, max_length=80)
    starts_on: date
    ends_on: date

    @model_validator(mode="after")
    def dates(self):
        if self.ends_on <= self.starts_on:
            raise ValueError("End date must follow the start date.")
        return self


class SemesterInput(Input):
    starts_on: date
    ends_on: date


class ClassroomInput(Input):
    name: str = Field(min_length=1, max_length=50)
    academic_year_id: UUID
    grade_level: int = Field(ge=6, le=12, strict=True)


class SubjectInput(Input):
    name: str = Field(min_length=1, max_length=100)


class AssignmentInput(Input):
    classroom_id: UUID
    subject_id: UUID
    semester_id: UUID


class Decision(Input):
    approve: bool = Field(strict=True)


class EnrollmentInput(Input):
    classroom_id: UUID


class OwnershipInput(Input):
    teacher_id: UUID
