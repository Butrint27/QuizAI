from decimal import Decimal

import pytest
from sqlalchemy.orm import configure_mappers

from app.db import models  # noqa: F401
from app.db.base import Base
from app.modules.grading.service import DEFAULT_SCALE, classify, score, validate_scale


def test_registry_and_preserving_foreign_keys():
    configure_mappers()
    assert len(Base.metadata.tables) == 21
    assert all(
        fk.ondelete == "RESTRICT"
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
    )


@pytest.mark.parametrize(
    "percentage,letter",
    [
        ("100", "A+"),
        ("97", "A+"),
        ("96.999999", "A"),
        ("93", "A"),
        ("90", "A-"),
        ("87", "B+"),
        ("83", "B"),
        ("80", "B-"),
        ("77", "C+"),
        ("73", "C"),
        ("70", "C-"),
        ("67", "D+"),
        ("63", "D"),
        ("60", "D-"),
        ("59.999999", "F"),
        ("0", "F"),
    ],
)
def test_exact_boundaries(percentage, letter):
    assert classify(Decimal(percentage), Decimal(100), DEFAULT_SCALE)[0] == letter


def test_equal_weight_scoring_and_unanswered():
    data = score(10, 8, 9, Decimal(10), DEFAULT_SCALE)
    assert data["earned_points"] == Decimal("8.00") and data["percentage"] == 80
    assert (
        data["incorrect_count"] == 1
        and data["unanswered_count"] == 1
        and data["letter_grade"] == "B-"
    )


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [
            {"minimum": "90", "letter": "A", "points": "4"},
            {"minimum": "90", "letter": "B", "points": "3"},
        ],
        [
            {"minimum": "90", "letter": "A", "points": "4"},
            {"minimum": "1", "letter": "F", "points": "0"},
        ],
    ],
)
def test_invalid_policies(rows):
    with pytest.raises(ValueError):
        validate_scale(rows)


def test_policy_is_complete():
    assert validate_scale(DEFAULT_SCALE) == DEFAULT_SCALE
