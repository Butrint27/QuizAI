"""Run the unchanged finalizer on only this verification's four new fixtures."""

import json
import sys
import time
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from app.workers.finalization import run_once

state = json.loads((ROOT / "backend/.env.scheduling-verification").read_text())
ids = [UUID(value) for value in state["quizzes"].values()]
try:
    while True:
        for quiz_id in ids:
            run_once(quiz_id)
        time.sleep(1)
except KeyboardInterrupt:
    pass
