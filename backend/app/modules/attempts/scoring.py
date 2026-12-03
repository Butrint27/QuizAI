from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Score:
    total_questions: int
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    accuracy: Decimal
    max_points: Decimal
    earned_points: Decimal


def calculate_score(
    total: int, correct: int, answered: int, max_points: Decimal
) -> Score:
    if (
        not isinstance(max_points, Decimal)
        or not max_points.is_finite()
        or max_points <= 0
        or not 0 <= correct <= answered <= total
        or total <= 0
    ):
        raise ValueError("Invalid scoring inputs.")
    ratio = Decimal(correct) / Decimal(total)
    return Score(
        total,
        correct,
        answered - correct,
        total - answered,
        (ratio * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        max_points,
        (ratio * max_points).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
    )
