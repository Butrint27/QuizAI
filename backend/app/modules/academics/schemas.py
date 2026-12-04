from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AcademicInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=50)
    is_active: bool = True


class YearInput(AcademicInput):
    starts_on: date
    ends_on: date

    @model_validator(mode="after")
    def ordered_dates(self):
        if self.ends_on <= self.starts_on:
            raise ValueError("End date must follow start date.")
        return self


class SemesterInput(YearInput):
    academic_year_id: UUID


class ClassInput(AcademicInput):
    academic_year_id: UUID
    grade_level: int = Field(ge=9, le=12)


class SubjectInput(AcademicInput):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=4000)


class AssignmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    academic_year_id: UUID
    semester_id: UUID
    class_id: UUID
    subject_id: UUID
    is_active: bool = True
