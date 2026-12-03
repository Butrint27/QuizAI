from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.quizzes.schemas import QuestionInput


class GeneratedQuestion(QuestionInput):
    language: Literal["en", "sq"] | None = None
    chapter_id: UUID
    topic_id: UUID | None
    is_approved: Literal[False] = False


class GeneratedBatch(BaseModel):
    questions: list[GeneratedQuestion] = Field(min_length=1, max_length=10)
