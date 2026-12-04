"""Run repeatable local quality gates and retain their actual outputs."""

import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    python = ROOT / "backend/.venv/bin/python"
    ruff = ROOT / "backend/.venv/bin/ruff"
    commands = [
        (
            "backend_unit",
            [str(python), "-m", "pytest", "tests/unit", "-q"],
            ROOT / "backend",
        ),
        (
            "backend_lint",
            [str(ruff), "check", "app", "tests", "scripts"],
            ROOT / "backend",
        ),
        (
            "backend_format",
            [str(ruff), "format", "--check", "app", "tests", "scripts"],
            ROOT / "backend",
        ),
        ("python_dependencies", [str(python), "-m", "pip", "check"], ROOT / "backend"),
        ("frontend_tests", ["npm", "test"], ROOT / "frontend"),
        ("frontend_lint", ["npm", "run", "lint"], ROOT / "frontend"),
        ("frontend_typecheck", ["npm", "run", "typecheck"], ROOT / "frontend"),
        ("frontend_build", ["npm", "run", "build"], ROOT / "frontend"),
    ]
    results = []
    for name, command, cwd in commands:
        started = time.monotonic()
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=120, check=False
        )
        results.append(
            {
                "check": name,
                "command": command,
                "cwd": str(cwd),
                "status": "PASS" if result.returncode == 0 else "FAIL",
                "exit_code": result.returncode,
                "seconds": round(time.monotonic() - started, 2),
                "output": result.stdout + result.stderr,
            }
        )
        print(name, results[-1]["status"], flush=True)
    target = ROOT / "docs/verification/v2-phase11/quality-gates.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {"recorded_at_utc": datetime.now(UTC).isoformat(), "results": results},
            indent=2,
        )
        + "\n"
    )
    assert all(r["exit_code"] == 0 for r in results), (
        "See quality-gates.json for actual failures."
    )


if __name__ == "__main__":
    main()
