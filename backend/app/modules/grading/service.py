"""Exact ratios decide letter boundaries; display rounding never changes a letter."""

from decimal import ROUND_HALF_UP, Decimal

DEFAULT_SCALE = [
    {"minimum": str(m), "letter": letter, "points": points}
    for m, letter, points in [
        (97, "A+", "4.0"),
        (93, "A", "4.0"),
        (90, "A-", "3.7"),
        (87, "B+", "3.3"),
        (83, "B", "3.0"),
        (80, "B-", "2.7"),
        (77, "C+", "2.3"),
        (73, "C", "2.0"),
        (70, "C-", "1.7"),
        (67, "D+", "1.3"),
        (63, "D", "1.0"),
        (60, "D-", "0.7"),
        (0, "F", "0.0"),
    ]
]


def validate_scale(rows):
    if not 2 <= len(rows) <= 30:
        raise ValueError("Use 2–30 ordered thresholds ending at 0%.")
    last = Decimal(101)
    labels = set()
    for row in rows:
        minimum = Decimal(str(row["minimum"]))
        points = Decimal(str(row["points"]))
        label = str(row["letter"]).strip()
        if (
            not minimum.is_finite()
            or not points.is_finite()
            or not 0 <= minimum <= 100
            or minimum >= last
            or not 0 <= points <= 4
            or not label
            or label in labels
        ):
            raise ValueError(
                "Thresholds must decrease, use unique labels and valid percentages/grade points."
            )
        last = minimum
        labels.add(label)
    if last != 0:
        raise ValueError("The last threshold must be 0%.")
    return rows


def classify(earned, maximum, policy):
    if maximum <= 0 or not 0 <= earned <= maximum:
        raise ValueError("Invalid grade ratio.")
    for band in policy:
        # Cross multiplication avoids rounded percentage boundary errors.
        if earned * 100 >= Decimal(band["minimum"]) * maximum:
            return band["letter"], Decimal(band["points"])
    raise ValueError("Incomplete grading policy.")


def score(total, correct, answered, maximum, policy):
    if total < 1 or not 0 <= correct <= answered <= total:
        raise ValueError("Invalid question counts.")
    letter, grade_points = classify(Decimal(correct), Decimal(total), policy)
    return {
        "correct_count": correct,
        "incorrect_count": answered - correct,
        "unanswered_count": total - answered,
        "earned_points": (maximum * correct / total).quantize(
            Decimal(".01"), rounding=ROUND_HALF_UP
        ),
        "max_points": maximum,
        "percentage": (Decimal(correct) * 100 / total).quantize(
            Decimal(".000001"), rounding=ROUND_HALF_UP
        ),
        "letter_grade": letter,
        "grade_points": grade_points,
    }
