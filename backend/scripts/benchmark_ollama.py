"""Bounded sequential local benchmarks; no academic database writes."""

import argparse
import json
import threading
import time
from pathlib import Path

import httpx

from app.core.config import ROOT, Settings


def memory_snapshot():
    info = {
        line.split(":", 1)[0]: int(line.split()[1]) * 1024
        for line in Path("/proc/meminfo").read_text().splitlines()
        if len(line.split()) >= 2 and line.split()[1].isdigit()
    }
    group = Path("/sys/fs/cgroup/system.slice/ollama.service")

    def read(name):
        try:
            return int((group / name).read_text())
        except (OSError, ValueError):
            return None

    return {
        "available_bytes": info.get("MemAvailable"),
        "swap_used_bytes": info.get("SwapTotal", 0) - info.get("SwapFree", 0),
        "ollama_cgroup_bytes": read("memory.current"),
        "ollama_swap_bytes": read("memory.swap.current"),
    }


def run_case(client, model, name, prompt, limit, context, timeout, schema=None):
    done = threading.Event()
    samples = []

    def sample():
        while not done.is_set():
            samples.append(memory_snapshot())
            done.wait(0.5)

    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    before = time.monotonic()
    record = {
        "case": name,
        "model": model,
        "context": context,
        "output_limit": limit,
        "timeout_seconds": timeout,
        "memory_before": memory_snapshot(),
    }
    try:
        body = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {
                "num_ctx": context,
                "num_predict": limit,
                "num_thread": 2,
                "temperature": 0.2,
            },
        }
        if schema:
            body["format"] = schema
        response = client.post(
            "/api/generate", json=body, timeout=httpx.Timeout(timeout, connect=5)
        )
        record["http_status"] = response.status_code
        if response.is_error:
            record["failure"] = "ollama_http_" + str(response.status_code)
            record["runtime_error"] = str(response.json().get("error", "unspecified"))[
                :500
            ]
        else:
            payload = response.json()
            for key in (
                "done",
                "done_reason",
                "load_duration",
                "prompt_eval_count",
                "prompt_eval_duration",
                "eval_count",
                "eval_duration",
                "total_duration",
            ):
                record[key] = payload.get(key)
            duration = payload.get("eval_duration") or 0
            record["tokens_per_second"] = (
                round(payload.get("eval_count", 0) / (duration / 1e9), 3)
                if duration
                else None
            )
            record["text"] = payload.get("response", "")
            if name != "preload" and not record["text"].strip():
                record["failure"] = "empty_completion"
    except httpx.HTTPError as error:
        record["failure"] = type(error).__name__
    except (ValueError, KeyError):
        record["failure"] = "invalid_runtime_response"
    finally:
        record["wall_seconds"] = round(time.monotonic() - before, 3)
        done.set()
        thread.join(timeout=2)
        record["memory_after"] = memory_snapshot()
        record["peak_ollama_cgroup_bytes"] = max(
            (s["ollama_cgroup_bytes"] or 0 for s in samples), default=0
        )
        record["minimum_available_bytes"] = min(
            (s["available_bytes"] for s in samples if s["available_bytes"] is not None),
            default=None,
        )
        record["peak_swap_used_bytes"] = max(
            (s["swap_used_bytes"] for s in samples), default=0
        )
    try:
        loaded = client.get("/api/ps", timeout=5).json().get("models", [])
        record["loaded_models"] = [
            {k: m.get(k) for k in ("name", "size", "size_vram", "context_length")}
            for m in loaded
        ]
    except (httpx.HTTPError, ValueError):
        pass
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT.parent / "docs/verification/ollama-benchmarks.json",
    )
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--minimal-only", action="store_true")
    parser.add_argument("--preload", action="store_true")
    parser.add_argument("--context", type=int, default=None)
    parser.add_argument("--load-timeout", type=int, default=180)
    args = parser.parse_args()
    settings = Settings()
    records = []
    schema = {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "options": {
                            "type": "array",
                            "items": {"type": "string"},
                            "minItems": 4,
                            "maxItems": 4,
                        },
                        "correct_answer_index": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 3,
                        },
                        "explanation": {"type": "string"},
                    },
                    "required": [
                        "question",
                        "options",
                        "correct_answer_index",
                        "explanation",
                    ],
                },
            }
        },
        "required": ["questions"],
    }
    cases = [
        ("plain_cold", "Reply only: Ready.", 16, 1024, None),
        ("plain_warm", "Reply only: Ready.", 16, 1024, None),
    ]
    if not args.minimal_only:
        cases += [
            (
                "educational",
                "Write one short factual high-school History question about World War I. No reasoning.",
                64,
                2048,
                None,
            ),
            (
                "multiple_choice",
                "Write one short high-school History question about World War II with four options A-D and identify the one correct option. No reasoning.",
                160,
                2048,
                None,
            ),
        ]
        for count in (1, 3, 5, 10):
            cases.append(
                (
                    f"json_{count}",
                    f"Generate exactly {count} distinct factual English high-school History multiple-choice questions about World War I and II. Four distinct options, one correct index, concise explanation. Return the JSON object only.",
                    min(4096, 240 * count + 64),
                    4096,
                    schema,
                )
            )
    if args.preload:
        cases = [("preload", "", 1, 2048, None)] + [
            (
                name.replace("plain_cold", "plain_warm_after_load"),
                prompt,
                limit,
                2048 if name.startswith("plain") else context,
                schema,
            )
            for name, prompt, limit, context, schema in cases
        ]
    with httpx.Client(base_url=settings.ollama_base_url, timeout=5) as client:
        if client.get("/api/ps").json().get("models"):
            print(
                "A model is already loaded; cold load must not be assumed.", flush=True
            )
        for name, prompt, limit, context, format_schema in cases:
            context = args.context or context
            case_timeout = args.load_timeout if name == "preload" else args.timeout
            print(f"Starting {name}; bounded at {case_timeout}s.", flush=True)
            record = run_case(
                client,
                settings.ollama_model,
                name,
                prompt,
                limit,
                context,
                case_timeout,
                format_schema,
            )
            if format_schema and "text" in record:
                try:
                    generated = json.loads(record["text"])["questions"]
                    record["json_valid"] = True
                    record["valid_questions"] = sum(
                        bool(q.get("question", "").strip())
                        and len(q.get("options", [])) == 4
                        and len({o.strip().casefold() for o in q["options"]}) == 4
                        and type(q.get("correct_answer_index")) is int
                        and 0 <= q["correct_answer_index"] < 4
                        and bool(q.get("explanation", "").strip())
                        for q in generated
                    )
                    if len(generated) != int(name.split("_")[1]) or record[
                        "valid_questions"
                    ] != len(generated):
                        record["failure"] = "invalid_question_batch"
                except (ValueError, KeyError, TypeError):
                    record.update(json_valid=False, failure="invalid_json")
            records.append(record)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(records, indent=2) + "\n")
            print(
                json.dumps(
                    {
                        k: v
                        for k, v in record.items()
                        if k
                        in (
                            "case",
                            "http_status",
                            "wall_seconds",
                            "tokens_per_second",
                            "failure",
                            "runtime_error",
                            "valid_questions",
                        )
                    }
                ),
                flush=True,
            )
            if record.get("failure"):
                print(
                    "Stopping progressive workload after failure; no automatic repeat.",
                    flush=True,
                )
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
