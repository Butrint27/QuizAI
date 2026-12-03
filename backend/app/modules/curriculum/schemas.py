from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChapterInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    subject_id: UUID
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    position: int = Field(ge=0, le=10000)


class TopicInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    position: int = Field(ge=0, le=10000)


class ProgressInput(BaseModel):
    class_id: UUID
    chapter_id: UUID
    topic_id: UUID | None = None
    is_completed: bool
