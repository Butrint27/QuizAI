"""Replay invalid publish requests against an unpublished new preview fixture.
Run from repository root using backend/.venv/bin/python. No accepted publish or
existing academic write is performed; credentials/state remain private.
"""

import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
state = json.loads((ROOT / "backend/.env.scheduling-verification").read_text())
cases = [
    ("missing duration", {"schedule_mode": "immediate"}),
    ("zero duration", {"schedule_mode": "immediate", "duration_minutes": 0}),
    ("fractional duration", {"schedule_mode": "immediate", "duration_minutes": 1.5}),
    ("excessive duration", {"schedule_mode": "immediate", "duration_minutes": 1441}),
    (
        "client-controlled immediate opening",
        {
            "schedule_mode": "immediate",
            "duration_minutes": 1,
            "opens_at": "2030-01-01T10:00:00Z",
        },
    ),
    ("timezone missing", {"duration_minutes": 1, "opens_at": "2030-01-01T10:00:00"}),
    ("invalid hour", {"duration_minutes": 1, "opens_at": "2030-01-01T25:00:00Z"}),
    ("invalid date", {"duration_minutes": 1, "opens_at": "2030-02-30T10:00:00Z"}),
    (
        "ambiguous duration/closing",
        {
            "duration_minutes": 1,
            "opens_at": "2030-01-01T10:00:00Z",
            "closes_at": "2030-01-01T11:00:00Z",
        },
    ),
    ("past opening", {"duration_minutes": 1, "opens_at": "2000-01-01T10:00:00Z"}),
    ("closing overflow", {"duration_minutes": 20, "opens_at": "9999-12-31T23:59:00Z"}),
]
records = []
with httpx.Client(
    base_url="http://localhost:8000/api/v1",
    headers={"Origin": "http://localhost:5173"},
    timeout=20,
) as client:
    response = client.post(
        "/auth/login",
        json={key: state["teacher"][key] for key in ("email", "password")},
    )
    assert response.status_code == 200
    client.headers["X-CSRF-Token"] = client.cookies["quizai_csrf"]
    quiz_id = state["quizzes"]["firefox_preview"]
    for name, payload in cases:
        response = client.post(f"/quizzes/{quiz_id}/publish", json=payload)
        records.append(
            {
                "case": name,
                "method": "POST",
                "endpoint": f"/api/v1/quizzes/{quiz_id}/publish",
                "request": payload,
                "expected_status": 422,
                "actual_status": response.status_code,
                "response": response.json(),
            }
        )
        assert response.status_code == 422, name
    detail = client.get(f"/quizzes/{quiz_id}").json()
    assert detail["published_at"] is None
out = ROOT / "docs/verification/scheduling/invalid-publish-contract.json"
out.write_text(
    json.dumps({"cases": records, "unpublished_after_all_requests": True}, indent=2)
    + "\n"
)
print(
    "PASS: 11 invalid publish contracts returned 422; preview draft remains unpublished."
)
