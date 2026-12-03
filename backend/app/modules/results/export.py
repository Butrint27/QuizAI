import csv
import io


def csv_text(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    columns = [
        "student",
        "assessment",
        "correct_count",
        "incorrect_count",
        "unanswered_count",
        "accuracy",
        "earned_points",
        "max_points",
        "closed_at",
    ]
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        safe = {
            key: (
                "'" + value
                if isinstance(value, str)
                and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n"))
                else value
            )
            for key, value in row.items()
        }
        writer.writerow(safe)
    return output.getvalue()
