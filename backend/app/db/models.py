"""Import the full model registry for migrations and schema inspection."""

from app.modules.academics.models import (
    AcademicYear,
    Enrollment,
    SchoolClass,
    Semester,
    Subject,
    TeachingAssignment,
)
from app.modules.ai.models import GenerationJob
from app.modules.attempts.models import Attempt, StudentAnswer
from app.modules.audit.models import AuditLog
from app.modules.curriculum.models import Chapter, CurriculumProgress, LearningTopic
from app.modules.quizzes.models import Question, QuestionOption, Quiz, QuizTopic
from app.modules.results.models import Result
from app.modules.users.models import AuthSession, User

__all__ = [
    "AcademicYear",
    "Attempt",
    "AuditLog",
    "AuthSession",
    "Chapter",
    "CurriculumProgress",
    "Enrollment",
    "GenerationJob",
    "LearningTopic",
    "Question",
    "QuestionOption",
    "Quiz",
    "QuizTopic",
    "Result",
    "SchoolClass",
    "Semester",
    "StudentAnswer",
    "Subject",
    "TeachingAssignment",
    "User",
]
