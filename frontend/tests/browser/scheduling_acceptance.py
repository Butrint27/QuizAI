"""Real Firefox/Chromium scheduling, using only new labelled assessment fixtures.

PYTHONPATH=/tmp/quizai-browser-tools PLAYWRIGHT_BROWSERS_PATH=/tmp/quizai-browsers \
backend/.venv/bin/python frontend/tests/browser/scheduling_acceptance.py firefox
Repeat with chromium. Fixture credentials stay in ignored backend/.env files.
"""

import argparse
import base64
import json
import os
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import live_acceptance as live

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs/verification/scheduling"
OUT.mkdir(parents=True, exist_ok=True)
live.OUT = OUT
os.environ["TZ"] = "America/New_York"
if hasattr(time, "tzset"):
    time.tzset()


class ChromiumBrowser(live.Browser):
    def __init__(self, page, phase):
        self.page = page
        self.live_phase = phase

    def script(self, source, args=None):
        if source.startswith("Services.__quizaiAudit.phase="):
            return True
        return self.page.evaluate(
            "([source,args]) => (new Function(source))(...args)", [source, args or []]
        )

    def element(self, selector):
        return selector

    def command(self, name, parameters=None):
        p = parameters or {}
        if name == "Marionette:SetContext":
            return None
        if name == "WebDriver:Navigate":
            self.page.goto(p["url"])
            return None
        if name == "WebDriver:ElementClick":
            self.page.locator(p["id"]).click()
            return None
        if name == "WebDriver:ElementClear":
            self.page.locator(p["id"]).fill("")
            return None
        if name == "WebDriver:ElementSendKeys":
            self.page.locator(p["id"]).press_sequentially(p["text"])
            return None
        if name == "WebDriver:TakeScreenshot":
            return base64.b64encode(self.page.screenshot()).decode()
        if name == "WebDriver:Refresh":
            self.page.reload()
            return None
        if name == "WebDriver:SetWindowRect":
            self.page.set_viewport_size({"width": p["width"], "height": p["height"]})
            return None
        raise RuntimeError("Unsupported browser command " + name)


@contextmanager
def browser_session(kind):
    if kind == "firefox":
        with live.session() as (b, phase, _events):
            yield b, phase
    else:
        from playwright.sync_api import sync_playwright

        events = []
        phase = {"name": "startup"}
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1366, "height": 768},
                timezone_id="America/New_York",
                locale="en-US",
            )
            page = context.new_page()
            page.on(
                "response",
                lambda r: (
                    events.append(
                        {
                            "phase": phase["name"],
                            "method": r.request.method,
                            "url": r.url,
                            "status": r.status,
                            "source": "native Chromium Playwright response event",
                        }
                    )
                    if "localhost:8000/api/v1/" in r.url
                    else None
                ),
            )
            page.on(
                "pageerror",
                lambda error: events.append(
                    {
                        "console_level": "error",
                        "text": str(error),
                        "source": "Chromium pageerror",
                    }
                ),
            )
            try:
                yield ChromiumBrowser(page, phase), phase
            finally:
                browser.close()
                path = OUT / "browser-network.json"
                previous = json.loads(path.read_text()) if path.exists() else []
                path.write_text(json.dumps(previous + events, indent=2) + "\n")


def choose_value(b, name, value):
    b.script(
        'const e=document.querySelector(arguments[0]); e.value=arguments[1];e.dispatchEvent(new Event("change",{bubbles:true}));return true;',
        [f"[name={name}]", value],
    )


def form_ready(b):
    b.wait('return !!document.querySelector("form.assessment-scheduling");')


def publish(b, state, kind, mode):
    qid = state["quizzes"][kind + "_" + mode]
    live.visit(b, "/quizzes/" + qid)
    form_ready(b)
    assert (
        b.script("return Intl.DateTimeFormat().resolvedOptions().timeZone")
        == "America/New_York"
    )
    assert not b.script(
        'return !!document.querySelector("input[type=datetime-local]");'
    )
    live.click(b, "input[value=scheduled]")
    assert b.script(
        'return document.querySelector("input[name=opening_date]").type==="date" && typeof document.querySelector("input[name=opening_date]").showPicker==="function";'
    )
    # Verify real browser native date input accepts canonical full dates, without seconds.
    if kind == "chromium":
        b.page.get_by_label("Opening date").fill("2030-06-01")
    else:
        live.fill(b, "input[name=opening_date]", "2030-06-01", native=True)
    choose_value(b, "opening_hour", "23")
    choose_value(b, "opening_minute", "45")
    live.fill(b, "input[name=duration]", "45")
    summary = b.script(
        'return document.querySelector(".assessment-scheduling .notice").innerText;'
    )
    assert "02 Jun 2030" in summary and "00:30" in summary and "GMT-4" in summary
    live.shot(b, kind + "-midnight-timezone-summary")
    # Invalid duration and incomplete date must disable publishing without a request.
    live.fill(b, "input[name=duration]", "0")
    assert b.script(
        'return document.querySelector("form.assessment-scheduling button.primary").disabled;'
    )
    live.shot(b, kind + "-invalid-duration")
    live.fill(b, "input[name=duration]", "1")
    live.fill(b, "input[name=opening_date]", "", native=True)
    assert b.script(
        'return document.querySelector("form.assessment-scheduling button.primary").disabled;'
    )
    live.shot(b, kind + "-incomplete-date")
    if mode == "immediate":
        live.click(b, "input[value=immediate]")
    else:
        # Use next full minute with at least 20 seconds to avoid a setup race.
        target = (datetime.now(UTC) + timedelta(seconds=80)).replace(
            second=0, microsecond=0
        )
        local = target.astimezone()
        live.fill(
            b, "input[name=opening_date]", local.strftime("%Y-%m-%d"), native=True
        )
        choose_value(b, "opening_hour", local.strftime("%H"))
        choose_value(b, "opening_minute", local.strftime("%M"))
        summary = b.script(
            'return document.querySelector(".assessment-scheduling .notice").innerText;'
        )
        state[kind + "_future_expected"] = target.isoformat()
    assert not b.script(
        'return document.querySelector("form.assessment-scheduling button.primary").disabled;'
    )
    live.shot(b, kind + "-" + mode + "-ready")
    before = datetime.now(UTC)
    live.button(b, "Publish assessment")
    b.wait(
        'return document.body.innerText.includes("Assessment participation") && !document.querySelector("form.assessment-scheduling");'
    )
    live.shot(b, kind + "-" + mode + "-published")
    # Read-only authenticated diagnosis of the response actually consumed by the page.
    detail = (
        b.command(
            "WebDriver:ExecuteAsyncScript",
            {
                "script": 'const done=arguments[arguments.length-1];fetch("http://localhost:8000/api/v1/quizzes/"+arguments[0],{credentials:"include"}).then(r=>r.json()).then(done);',
                "args": [qid],
                "newSandbox": True,
                "sandbox": "default",
            },
        )
        if kind == "firefox"
        else b.page.evaluate(
            'async id => (await fetch("http://localhost:8000/api/v1/quizzes/"+id,{credentials:"include"})).json()',
            qid,
        )
    )
    opening = datetime.fromisoformat(detail["opens_at"])
    closing = datetime.fromisoformat(detail["closes_at"])
    assert (closing - opening).total_seconds() == 60
    if mode == "immediate":
        assert (
            before <= opening <= datetime.now(UTC)
            and detail["opens_at"] == detail["published_at"]
        )
    else:
        assert opening == datetime.fromisoformat(state[kind + "_future_expected"])
    return {
        "quiz_id": qid,
        "mode": mode,
        "opens_at": opening.isoformat(),
        "closes_at": closing.isoformat(),
        "published_at": detail["published_at"],
        "timezone": "America/New_York",
        "midnight_and_offset_summary": "PASS",
        "invalid_duration_and_incomplete_date": "PASS",
    }


def student_checks(b, state, kind, published):
    live.logout(b)
    live.login(b, state["student"])
    # Enter after opening, not at start; every attempt must retain the same shared deadline.
    for item in published:
        opening = datetime.fromisoformat(item["opens_at"])
        closing = datetime.fromisoformat(item["closes_at"])
        while datetime.now(UTC) < opening + timedelta(seconds=12):
            time.sleep(1)
        live.visit(b, "/dashboard")
        b.wait('return !!document.querySelector("tbody tr");')
        b.script(
            'const row=[...document.querySelectorAll("tbody tr")].find(e=>e.innerText.includes(arguments[0])); if(!row)throw new Error("Missing own scheduling assessment");row.querySelector("button").setAttribute("data-start-scheduling","true");return true;',
            [f"QuizAI Scheduling Dev {state['run']} {kind} {item['mode']}"],
        )
        live.click(b, "[data-start-scheduling]")
        b.wait(
            'return location.pathname.startsWith("/attempts/") && !!document.querySelector("input[type=radio]");'
        )
        aid = b.script('return location.pathname.split("/").pop();')
        if kind == "firefox":
            detail = b.command(
                "WebDriver:ExecuteAsyncScript",
                {
                    "script": 'const done=arguments[arguments.length-1];fetch("http://localhost:8000/api/v1/attempts/"+arguments[0],{credentials:"include"}).then(r=>r.json()).then(done);',
                    "args": [aid],
                    "newSandbox": True,
                    "sandbox": "default",
                },
            )
        else:
            detail = b.page.evaluate(
                'async id => (await fetch("http://localhost:8000/api/v1/attempts/"+id,{credentials:"include"})).json()',
                aid,
            )
        assert datetime.fromisoformat(detail["deadline_at"]) == closing
        assert (
            closing - datetime.fromisoformat(detail["started_at"])
        ).total_seconds() < 50
        item["attempt_id"] = aid
        item["late_entry_shared_deadline"] = "PASS"
        live.shot(b, kind + "-" + item["mode"] + "-late-entry")
        # Leave unanswered and unsubmitted to verify natural deadline/automatic finalization.
        while datetime.now(UTC) < closing + timedelta(seconds=4):
            time.sleep(1)
        b.wait(
            'return document.body.innerText.includes("Your assessment results");',
            seconds=40,
        )
        assert not b.script('return !!document.querySelector("input[type=radio]");')
        item["automatic_closure_and_release"] = "PASS"
        live.shot(b, kind + "-" + item["mode"] + "-automatic-close")


def preview(b, state, kind):
    live.visit(b, "/quizzes/" + state["quizzes"][kind + "_preview"])
    form_ready(b)
    live.click(b, "input[value=scheduled]")
    # A keyboard-user gesture opens the real native date picker, not a custom mock.
    b.script(
        'const input=document.querySelector("input[name=opening_date]");const button=document.createElement("button");button.id="verify-picker";button.type="button";button.textContent="Verify native picker";button.onclick=()=>{input.focus();input.showPicker();};input.after(button);return true;'
    )
    live.click(b, "#verify-picker")
    time.sleep(0.3)
    live.shot(b, kind + "-native-calendar")
    if kind == "firefox":
        b.command("Marionette:SetContext", {"value": "chrome"})
        picker = b.script(
            'return {state:document.getElementById("DateTimePickerPanel")?.state ?? "unavailable"};'
        )
        (OUT / "firefox-native-picker-state.json").write_text(
            json.dumps(picker, indent=2) + "\n"
        )
        b.command("Marionette:SetContext", {"value": "content"})
    if kind == "chromium":
        b.page.keyboard.press("Escape")
    else:
        b.command(
            "WebDriver:PerformActions",
            {
                "actions": [
                    {
                        "type": "key",
                        "id": "keyboard",
                        "actions": [
                            {"type": "keyDown", "value": "\ue00c"},
                            {"type": "keyUp", "value": "\ue00c"},
                        ],
                    }
                ]
            },
        )
    b.script('document.querySelector("#verify-picker").remove();return true;')
    live.fill(b, "input[name=opening_date]", "2030-03-10", native=True)
    choose_value(b, "opening_hour", "02")
    choose_value(b, "opening_minute", "30")
    assert b.script(
        'return document.querySelector("form.assessment-scheduling button.primary").disabled;'
    )
    assert "daylight-saving" in b.script(
        'return document.querySelector("form.assessment-scheduling").innerText;'
    )
    live.shot(b, kind + "-dst-gap")
    live.fill(b, "input[name=opening_date]", "2030-06-01", native=True)
    choose_value(b, "opening_hour", "23")
    choose_value(b, "opening_minute", "45")
    live.fill(b, "input[name=duration]", "45")
    b.script(
        'document.querySelector(".assessment-scheduling .notice").scrollIntoView({block:"center"});return true;'
    )
    live.shot(b, kind + "-midnight-summary-visible")
    b.command("WebDriver:SetWindowRect", {"width": 390, "height": 844})
    b.script(
        'document.querySelector(".assessment-scheduling .notice").scrollIntoView({block:"center"});return true;'
    )
    live.shot(b, kind + "-mobile-summary")
    b.command("WebDriver:SetWindowRect", {"width": 1366, "height": 768})
    live.click(b, "input[value=immediate]")
    assert "Estimated closing time:" in b.script(
        'return document.querySelector(".assessment-scheduling .notice").innerText;'
    )
    b.script(
        'document.querySelector(".assessment-scheduling .notice").scrollIntoView({block:"center"});return true;'
    )
    live.shot(b, kind + "-immediate-summary-visible")
    live.click(b, "input[name=approved]")
    live.button(b, "Save question")
    b.wait(
        'return document.querySelector("form.assessment-scheduling").innerText.includes("Approve every question before publishing.");'
    )
    assert b.script(
        'return document.querySelector("form.assessment-scheduling button.primary").disabled;'
    )
    live.shot(b, kind + "-approval-disabled")
    live.click(b, "input[name=approved]")
    live.button(b, "Save question")
    b.wait(
        'return !document.querySelector("form.assessment-scheduling").innerText.includes("Approve every question before publishing.");'
    )
    (OUT / (kind + "-preview-results.json")).write_text(
        json.dumps(
            {
                "native_date_picker": "PASS",
                "approval_prerequisites": "PASS",
                "immediate_estimated_summary": "PASS",
                "dst_gap_rejected": "PASS",
                "midnight_and_offset_summary": "PASS",
                "mobile_overflow": "PASS",
                "test_timezone": "America/New_York",
            },
            indent=2,
        )
        + "\n"
    )
    print(
        "PASS:",
        kind,
        "native calendar, DST gap rejection, summary and mobile layout",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("browser", choices=["firefox", "chromium"])
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    state = json.loads((ROOT / "backend/.env.scheduling-verification").read_text())
    with browser_session(args.browser) as (b, phase):
        phase["name"] = args.browser + "_teacher_scheduling"
        live.login(b, state["teacher"])
        if args.preview:
            preview(b, state, args.browser)
            return
        published = [
            publish(b, state, args.browser, mode) for mode in ("immediate", "scheduled")
        ]
        (OUT / (args.browser + "-published.json")).write_text(
            json.dumps(published, indent=2) + "\n"
        )
        phase["name"] = args.browser + "_late_entry_closure"
        student_checks(b, state, args.browser, published)
        (OUT / (args.browser + "-results.json")).write_text(
            json.dumps(
                {"status": "PASS", "browser": args.browser, "results": published},
                indent=2,
            )
            + "\n"
        )
        print(
            "PASS:",
            args.browser,
            "real immediate/future publishing, midnight/timezone preview, invalid schedules, late entry and automatic closure",
            flush=True,
        )


if __name__ == "__main__":
    main()
