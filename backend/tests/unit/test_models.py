from sqlalchemy import ForeignKeyConstraint, Numeric, UniqueConstraint
from sqlalchemy.orm import configure_mappers

from app.db import models  # noqa: F401
from app.db.base import Base


def test_complete_registry_and_no_destructive_cascades():
    configure_mappers()
    assert len(Base.metadata.tables) == 20
    for table in Base.metadata.tables.values():
        assert table.primary_key.columns.keys() == ["id"]
        for foreign_key in table.foreign_keys:
            assert foreign_key.ondelete == "RESTRICT"


def test_answer_composite_foreign_keys():
    table = Base.metadata.tables["student_answers"]
    local_keys = {
        tuple(c.parent.name for c in fk.elements)
        for fk in table.constraints
        if isinstance(fk, ForeignKeyConstraint)
    }
    assert ("attempt_id", "quiz_id") in local_keys
    assert ("question_id", "quiz_id") in local_keys
    assert ("selected_option_id", "question_id") in local_keys


def test_attempt_and_result_idempotency_keys():
    def keys(name):
        return {
            tuple(c.columns.keys())
            for c in Base.metadata.tables[name].constraints
            if isinstance(c, UniqueConstraint)
        }

    assert ("quiz_id", "student_id") in keys("attempts")
    assert ("attempt_id",) in keys("results")
    assert ("attempt_id", "question_id") in keys("student_answers")


def test_scoring_columns_use_fixed_precision():
    for name in ("max_points", "earned_points", "accuracy"):
        assert isinstance(Base.metadata.tables["results"].c[name].type, Numeric)
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if column.name.endswith("_at"):
                assert column.type.timezone is True
