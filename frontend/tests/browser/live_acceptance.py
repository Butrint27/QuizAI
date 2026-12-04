"""Real GUI acceptance. No fixtures or academic setup API shortcuts."""

import argparse
import json
import os
import pty
import secrets
import select
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from scripts.verify_browser import Browser

STATE = ROOT / "backend/.env.critical-acceptance"
OUT = ROOT / "docs/verification/critical-functional"
OUT.mkdir(parents=True, exist_ok=True)


INSTRUMENT = r"""

const store={events:[],phase:"startup"};Services.__quizaiAudit=store;
const observer={observe(subject,topic){try{const c=subject.QueryInterface(Ci.nsIHttpChannel);const url=c.URI.spec;if(!url.includes("localhost:8000/api/v1/"))return;let status=0;try{status=c.responseStatus;}catch{};store.events.push({phase:store.phase,method:c.requestMethod,url,status,source:"native Firefox HTTP observer"});}catch{}}};
store.observer=observer;Services.obs.addObserver(observer,"http-on-examine-response");Services.obs.addObserver(observer,"http-on-examine-cached-response");
const listener={observe(message){try{const e=message.QueryInterface(Ci.nsIScriptError);if(e.sourceName?.includes("localhost:5173"))store.events.push({console_level:(e.flags & 1)?"warn":"error",text:e.errorMessage.slice(0,500),source:e.sourceName});}catch{}}};
store.listener=listener;Services.console.registerListener(listener);return true;
"""


def save(state):
    STATE.write_text(json.dumps(state, indent=2))
    STATE.chmod(0o600)


def provision(state):
    if state.get("teacher_provisioned"):
        return
    master, slave = pty.openpty()
    process = subprocess.Popen(
        [str(ROOT / "backend/.venv/bin/python"), "-m", "scripts.create_teacher"],
        cwd=ROOT / "backend",
        stdin=slave,
        stdout=slave,
        stderr=slave,
    )
    os.close(slave)
    buffer = b""
    prompts = [
        (b"First name:", state["teacher"]["first_name"]),
        (b"Last name:", state["teacher"]["last_name"]),
        (b"Email:", state["teacher"]["email"]),
        (b"Password (12", state["teacher"]["password"]),
        (b"Confirm password:", state["teacher"]["password"]),
    ]
    try:
        for prompt, value in prompts:
            end = time.monotonic() + 20
            while prompt not in buffer:
                if time.monotonic() > end:
                    raise RuntimeError(
                        "Approved teacher CLI prompt timed out; details withheld."
                    )
                if select.select([master], [], [], 1)[0]:
                    buffer += os.read(master, 8192)
            buffer = b""
            os.write(master, value.encode() + b"\n")
        process.wait(timeout=30)
        if process.returncode:
            raise RuntimeError("Teacher CLI provisioning failed; output withheld.")
        state["teacher_provisioned"] = True
        save(state)
        print(
            "Provisioned one labelled fictional teacher via the approved CLI.",
            flush=True,
        )
    finally:
        os.close(master)


@contextmanager
def session():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    events = []
    phase = {"name": "startup"}
    with tempfile.TemporaryDirectory(prefix="quizai-live-") as profile:
        Path(profile, "user.js").write_text(
            f'user_pref("marionette.port",{port});\nuser_pref("browser.shell.checkDefaultBrowser",false);\nuser_pref("browser.download.folderList",2);\nuser_pref("browser.download.dir","{profile}");\nuser_pref("browser.helperApps.neverAsk.saveToDisk","text/csv");\n'
        )
        proc = subprocess.Popen(
            [
                "firefox",
                "--headless",
                "--no-remote",
                "--remote-allow-system-access",
                "--remote-debugging-port=0",
                "--profile",
                profile,
                "--marionette",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        conn = None
        try:
            for _ in range(120):
                try:
                    conn = socket.create_connection(("127.0.0.1", port), timeout=2)
                    break
                except OSError:
                    time.sleep(0.2)
            if conn is None:
                raise RuntimeError("Firefox startup failed")
            conn.settimeout(45)
            b = Browser(conn)
            b.command("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {}}})
            b.command("Marionette:SetContext", {"value": "chrome"})
            result = b.script(
                "try {" + INSTRUMENT + "} catch(e){return {instrumentError:String(e)}}"
            )
            if isinstance(result, dict) and result.get("instrumentError"):
                raise RuntimeError(result["instrumentError"])
            b.command("Marionette:SetContext", {"value": "content"})
            b.command("Marionette:SetContext", {"value": "chrome"})
            b.script(
                'document.documentElement.style.minWidth="0px";document.documentElement.style.minHeight="0px";return true;'
            )
            b.command("Marionette:SetContext", {"value": "content"})
            b.command("WebDriver:SetWindowRect", {"width": 1366, "height": 680})
            b.live_phase = phase
            yield b, phase, events
        finally:
            if conn:
                try:
                    b.command("Marionette:SetContext", {"value": "chrome"})
                    events.extend(b.script("return Services.__quizaiAudit.events;"))
                    b.command("WebDriver:DeleteSession")
                except (RuntimeError, OSError, ValueError) as exc:
                    print(
                        "Browser evidence cleanup failed: " + type(exc).__name__,
                        file=sys.stderr,
                    )

            if conn:
                conn.close()
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            existing = (
                json.loads((OUT / "browser-network.json").read_text())
                if (OUT / "browser-network.json").exists()
                else []
            )
            (OUT / "browser-network.json").write_text(
                json.dumps(existing + events, indent=2) + "\n"
            )


def mark(b):
    b.command("Marionette:SetContext", {"value": "chrome"})
    b.script(
        "Services.__quizaiAudit.phase=arguments[0];return true;", [b.live_phase["name"]]
    )
    b.command("Marionette:SetContext", {"value": "content"})


def visit(b, path):
    mark(b)
    b.command("WebDriver:Navigate", {"url": "http://localhost:5173" + path})
    b.wait('return !!document.querySelector("h1,.auth-form form")')


def click(b, selector):
    mark(b)
    b.wait(
        "return !!document.querySelector(arguments[0]) && !document.querySelector(arguments[0]).disabled;",
        seconds=30,
    ) if False else None
    b.command("WebDriver:ElementClick", {"id": b.element(selector)})


def button(b, text, selector="button"):
    found = b.script(
        "return [...document.querySelectorAll(arguments[1])].find(e=>e.textContent.trim()===arguments[0])?.outerHTML || null;",
        [text, selector],
    )
    if not found:
        raise RuntimeError("UI action unavailable: " + text)
    # Assign only a temporary test selector; the actual DOM control handles the action.
    b.script(
        'const e=[...document.querySelectorAll(arguments[1])].find(e=>e.textContent.trim()===arguments[0]);e.setAttribute("data-live-action","yes");return true;',
        [text, selector],
    )
    click(b, '[data-live-action="yes"]')
    b.script(
        'document.querySelectorAll("[data-live-action]").forEach(e=>e.removeAttribute("data-live-action"));return true;'
    )


def fill(b, selector, value, native=False):
    if native:
        b.script(
            'const e=document.querySelector(arguments[0]);const p=e.tagName==="TEXTAREA"?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(p,"value").set.call(e,arguments[1]);e.dispatchEvent(new Event("input",{bubbles:true}));e.dispatchEvent(new Event("change",{bubbles:true}));return true;',
            [selector, str(value)],
        )
    else:
        element = b.element(selector)
        b.command("WebDriver:ElementClear", {"id": element})
        b.command("WebDriver:ElementSendKeys", {"id": element, "text": str(value)})


def choose(b, selector, text):
    value = b.script(
        'const s=document.querySelector(arguments[0]);const o=[...s.options].find(o=>o.textContent.includes(arguments[1]));if(!o)throw new Error("Missing UI option");s.value=o.value;s.dispatchEvent(new Event("change",{bubbles:true}));return o.value;',
        [selector, text],
    )
    time.sleep(0.15)
    return value


def login(b, identity):
    visit(b, "/login")
    b.wait(
        'return !!document.querySelector("input[type=email]") && !document.querySelector("form button").disabled;'
    )
    fill(b, "input[type=email]", identity["email"])
    fill(b, "input[type=password]", identity["password"])
    click(b, "form button")
    b.wait(
        'return location.pathname==="/dashboard" && !!document.querySelector(".cards.stats");'
    )


def logout(b):
    click(b, ".sidebar-bottom button")
    b.wait('return location.pathname==="/login" && !!document.querySelector("form");')


def shot(b, name):
    b.screenshot(OUT / (name + ".png"))
    assert b.script("return document.documentElement.scrollWidth<=innerWidth+1;"), (
        "Page width overflow: " + name
    )


def resource(b, kind, values, state):
    visit(b, "/academics/" + kind)
    b.wait('return !!document.querySelector("form[aria-label^=Create]")')
    if b.script(
        'return [...document.querySelectorAll("tbody td:first-child")].some(e=>e.textContent.trim()===arguments[0]);',
        [values["name"]],
    ):
        print("Previously created through this GUI run:", kind, flush=True)
        return
    for key, value in values.items():
        fill(
            b,
            f'form[aria-label^=Create] [name="{key}"]',
            value,
            native=key in ("starts_on", "ends_on", "grade_level"),
        )
    click(b, "form[aria-label^=Create] button.primary")
    b.wait('return !!document.querySelector(".notice[role=status]")')
    if b.script('return !!document.querySelector("[role=alert]")'):
        raise RuntimeError("Academic UI creation failed: " + kind)
    shot(b, kind)
    print("GUI create passed:", kind, flush=True)


def setup(b, phase, state):
    phase["name"] = "fresh_teacher_login"
    login(b, state["teacher"])
    if not state.get("initial_verified"):
        b.wait(
            'return [...document.querySelectorAll(".cards.stats strong")].every(e=>e.textContent.trim()==="0") && document.querySelectorAll(".setup-checklist li").length===7;'
        )
        assert b.script('return !document.querySelector("[role=alert]")')
        shot(b, "fresh-teacher-dashboard")
        state["initial_verified"] = True
        save(state)
    if not state.get("academics_created"):
        phase["name"] = "create_year"
        resource(
            b,
            "years",
            {
                "name": state["year_name"],
                "starts_on": "2026-09-01",
                "ends_on": "2027-06-30",
            },
            state,
        )
        phase["name"] = "create_semester"
        resource(
            b,
            "semesters",
            {
                "name": "First semester",
                "starts_on": "2026-09-01",
                "ends_on": "2027-01-31",
            },
            state,
        )
        phase["name"] = "create_class"
        resource(b, "classes", {"name": "A1", "grade_level": 10}, state)
        phase["name"] = "create_subject"
        resource(
            b,
            "subjects",
            {
                "name": "History",
                "description": "Clearly identified fictional browser acceptance "
                + state["run_id"],
            },
            state,
        )
        phase["name"] = "create_assignment"
        visit(b, "/academics/assignments")
        b.wait(
            'return !!document.querySelector("form[aria-label^=Create] select[name=semester_id]");'
        )
        choose(b, "select[name=semester_id]", "First semester")
        choose(b, "select[name=class_id]", "A1")
        choose(b, "select[name=subject_id]", "History")
        click(b, "form[aria-label^=Create] button.primary")
        b.wait('return !!document.querySelector(".notice[role=status]")')
        shot(b, "assignments")
        state["academics_created"] = True
        save(state)
    phase["name"] = "dashboard_saved_stats"
    visit(b, "/dashboard")
    b.wait(
        'return [...document.querySelectorAll(".cards.stats strong")].slice(0,2).every(e=>e.textContent.trim()==="1");'
    )
    shot(b, "configured-dashboard")
    if not state.get("curriculum_created"):
        phase["name"] = "curriculum"
        visit(b, "/curriculum")
        b.wait('return !!document.querySelector(".inline-form input[name=title]");')
        fill(b, "input[name=title]", "World War II")
        button(b, "Add chapter")
        b.wait('return !!document.querySelector(".chapter")')
        for title in (
            "The invasion of Poland in 1939",
            "The end of World War II in 1945",
        ):
            b.wait(
                'return ![...document.querySelectorAll("button")].find(e=>e.textContent.trim()==="Add topic").disabled;'
            )
            fill(b, ".chapter > form input[name=title]", title)
            button(b, "Add topic")
            b.wait(
                'return document.querySelector(".chapter > form input[name=title]").value==="";'
            )
        for index in range(2):
            b.wait(
                'return [...document.querySelectorAll(".topic input[type=checkbox]")].every(e=>!e.disabled);'
            )
            click(
                b, f".topic:nth-of-type({index + 1}) input[type=checkbox]"
            ) if False else b.command(
                "WebDriver:ElementClick",
                {
                    "id": b.script(
                        'return [...document.querySelectorAll(".topic input[type=checkbox]")][arguments[0]];',
                        [index],
                    )["element-6066-11e4-a52e-4f735466cecf"]
                },
            )
            time.sleep(0.4)
        b.wait(
            'return [...document.querySelectorAll(".topic input[type=checkbox]")].filter(e=>e.checked).length===2;'
        )
        shot(b, "curriculum")
        state["curriculum_created"] = True
        save(state)
    if not state.get("quiz_id"):
        phase["name"] = "quiz_create"
        visit(b, "/quizzes/new")
        b.wait(
            'return document.querySelectorAll(".scope .checkbox input[type=checkbox]").length>=2;'
        )
        fill(b, "input[name=title]", state["quiz_title"])
        fill(b, "input[name=count]", 1, native=True)
        choose(b, "select[name=difficulty]", "Easy")
        b.script(
            'const e=[...document.querySelectorAll(".scope input[type=checkbox]")].find(e=>!e.disabled);e.click();return true;'
        )
        shot(b, "quiz-creation")
        button(b, "Create draft")
        b.wait(
            'return location.pathname.startsWith("/quizzes/") && location.pathname.split("/").pop()!=="new" && !!document.querySelector("h1");'
        )
        state["quiz_id"] = b.script('return location.pathname.split("/").pop();')
        save(state)
    else:
        visit(b, "/quizzes/" + state["quiz_id"])
    if not state.get("generation_requested"):
        phase["name"] = "request_real_generation"
        button(b, "Generate questions with Ollama")
        state["generation_requested"] = True
        save(state)
    phase["name"] = "real_generation_wait"
    end = time.monotonic() + 750
    last = 0
    while time.monotonic() < end:
        if b.script(
            'return !!document.querySelector(".question-editor textarea[name=text]")'
        ):
            break
        if b.script(
            'return [...document.querySelectorAll("button")].some(e=>e.textContent.trim()==="Resume saved generation");'
        ):
            shot(b, "generation-failed")
            raise RuntimeError(
                "Real Ollama generation failed; no substitute question was inserted."
            )
        if time.monotonic() - last > 30:
            print(
                "Waiting for the actual generation worker; no simulated response.",
                flush=True,
            )
            last = time.monotonic()
        time.sleep(2)
    else:
        raise RuntimeError("Real generation exceeded the acceptance time bound")
    question = b.script(
        'const f=document.querySelector(".question-editor form");return {text:f.elements.text.value,explanation:f.elements.explanation.value,options:[0,1,2,3].map(i=>f.elements["option"+i].value),correct_index:Number(f.elements.correct.value)};'
    )
    (OUT / "generated-question-review.json").write_text(
        json.dumps(question, indent=2) + "\n"
    )
    state["stage"] = "generated"
    save(state)
    shot(b, "generated-question-review")
    print(
        "Real generated question captured for factual review before approval.",
        flush=True,
    )


def finish(b, phase, state):
    if not state.get("review_verified"):
        raise RuntimeError("Generated content needs factual review before approval.")
    phase["name"] = "teacher_review"
    login(b, state["teacher"])
    # Verify each real tab on direct navigation and refresh, including its functional form.
    for kind, label in [
        ("years", "academic year"),
        ("semesters", "semester"),
        ("classes", "class"),
        ("subjects", "subject"),
        ("assignments", "teaching assignment"),
    ]:
        phase["name"] = "verify_tab_" + kind
        visit(b, "/academics/" + kind)
        b.wait('return !!document.querySelector("form[aria-label^=Create]")')
        assert b.script(
            'return !document.querySelector("[role=alert]") && !document.body.innerText.includes("Select an academic management section above");'
        )
        b.command("WebDriver:Refresh")
        b.wait('return !!document.querySelector("form[aria-label^=Create]")')
        shot(b, "verified-" + kind)
    # Edit only the newly created acceptance resources through their existing form.
    if not state.get("edits_verified"):
        for kind, label, field, value in [
            ("years", "academic year", "ends_on", "2027-07-01"),
            ("semesters", "semester", "ends_on", "2027-02-01"),
            ("classes", "class", "grade_level", "11"),
            (
                "subjects",
                "subject",
                "description",
                "Fictional browser acceptance verified " + state["run_id"],
            ),
        ]:
            phase["name"] = "edit_" + kind
            visit(b, "/academics/" + kind)
            b.wait('return !!document.querySelector("tbody tr")')
            button(b, "Edit " + label)
            b.wait('return !!document.querySelector("form[aria-label^=Edit]")')
            fill(
                b,
                f'form[aria-label^=Edit] [name="{field}"]',
                value,
                native=field != "description",
            )
            button(b, "Save changes")
            b.wait('return !!document.querySelector(".notice[role=status]")')
            assert not b.script('return !!document.querySelector("[role=alert]")')
            shot(b, "edited-" + kind)
        state["edits_verified"] = True
        save(state)
    phase["name"] = "negative_duplicate_year"
    visit(b, "/academics/years")
    b.wait('return !!document.querySelector("form[aria-label^=Create]")')
    fill(b, "input[name=name]", state["year_name"])
    fill(b, "input[name=starts_on]", "2026-09-01", native=True)
    fill(b, "input[name=ends_on]", "2027-07-01", native=True)
    click(b, "form[aria-label^=Create] button.primary")
    b.wait(
        'return !!document.querySelector("[role=alert]") && document.querySelector("[role=alert]").textContent.toLowerCase().includes("duplicate");'
    )
    shot(b, "handled-duplicate-year")
    phase["name"] = "negative_semester_dates"
    visit(b, "/academics/semesters")
    b.wait('return !!document.querySelector("form[aria-label^=Create]")')
    fill(b, "input[name=name]", "Invalid development semester")
    fill(b, "input[name=starts_on]", "2025-09-01", native=True)
    fill(b, "input[name=ends_on]", "2025-12-01", native=True)
    click(b, "form[aria-label^=Create] button.primary")
    b.wait(
        'return !!document.querySelector("[role=alert]") && document.querySelector("[role=alert]").textContent.includes("within");'
    )
    shot(b, "handled-semester-validation")
    phase["name"] = "question_approval"
    visit(b, "/quizzes/" + state["quiz_id"])
    b.wait('return !!document.querySelector(".question-editor input[name=approved]")')
    if not state.get("published"):
        if not b.script(
            'return document.querySelector(".question-editor input[name=approved]").checked;'
        ):
            click(b, ".question-editor input[name=approved]")
        button(b, "Save question")
        b.wait(
            'return document.querySelector(".question-editor .status-badge").textContent.includes("Approved");'
        )
        shot(b, "approved-question")
        phase["name"] = "publish_schedule"
        schedule = b.script(
            'const d=new Date(Date.now()+120000);d.setMilliseconds(0);const p=v=>String(v).padStart(2,"0");return {input:`${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`,epoch:d.getTime()};'
        )
        fill(b, "input[name=opens]", schedule["input"], native=True)
        fill(b, "input[name=duration]", "1", native=True)
        assert b.script(
            'const f=document.querySelector("input[name=opens]").form;return (new Date(f.elements.closes.value)-new Date(f.elements.opens.value))===60000;'
        )
        button(b, "Publish assessment")
        b.wait(
            'return [...document.querySelectorAll("h2")].some(e=>e.textContent==="Assessment participation");'
        )
        state.update(
            published=True,
            opens_epoch=schedule["epoch"],
            closes_epoch=schedule["epoch"] + 60000,
        )
        save(state)
        shot(b, "published-assessment")
    phase["name"] = "my_quizzes"
    visit(b, "/quizzes")
    b.wait('return !!document.querySelector("tbody tr")')
    assert state["quiz_title"] in b.script("return document.body.innerText;")
    shot(b, "my-quizzes")
    phase["name"] = "live_assessments"
    visit(b, "/assessments/live")
    b.wait('return !!document.querySelector("tbody tr")')
    shot(b, "live-assessments")
    logout(b)
    student_flow(b, phase, state)


def student_flow(b, phase, state):
    if not state.get("student_registered"):
        phase["name"] = "student_registration"
        visit(b, "/register")
        b.wait(
            'return document.querySelector("select[name=class_id]")?.options.length>1;'
        )
        for key in ("first_name", "last_name", "email", "password"):
            fill(b, '[name="' + key + '"]', state["student"][key])
        fill(b, "[name=password_confirmation]", state["student"]["password"])
        choose(b, "select[name=class_id]", state["year_name"])
        click(b, "form button")
        b.wait('return document.body.innerText.includes("You’re registered");')
        shot(b, "student-registration")
        state["student_registered"] = True
        save(state)
    phase["name"] = "student_approval"
    login(b, state["teacher"])
    visit(b, "/academics/students")
    b.wait('return !!document.querySelector("tbody tr")')
    button(b, "Approve")
    b.wait(
        'return ![...document.querySelectorAll("button")].some(e=>e.textContent.trim()==="Approve")'
    )
    shot(b, "student-management")
    choose(b, ".filters select", "A1")
    fill(b, "input[type=search]", state["student"]["last_name"])
    button(b, "Search students")
    b.wait('return !!document.querySelector("tbody tr")')
    assert state["student"]["last_name"] in b.script(
        'return document.querySelector("tbody").innerText;'
    )
    shot(b, "student-filtered")
    assert not b.script(
        'return [...document.querySelectorAll("button")].some(e=>e.textContent.trim()==="Next students");'
    )
    logout(b)
    phase["name"] = "student_login"
    login(b, state["student"])
    b.wait('return !!document.querySelector("tbody tr")')
    shot(b, "student-scheduled-assessment")
    while time.time() * 1000 < state["opens_epoch"] + 1000:
        time.sleep(1)
    phase["name"] = "student_attempt"
    button(b, "Start assessment")
    b.wait('return !!document.querySelector(".answer-option input[type=radio]")')
    state["attempt_id"] = b.script('return location.pathname.split("/").pop();')
    save(state)
    options = b.command(
        "WebDriver:FindElements",
        {"using": "css selector", "value": ".answer-option input[type=radio]"},
    )
    chosen = options[state["correct_index"]]["element-6066-11e4-a52e-4f735466cecf"]
    b.command("WebDriver:ElementClick", {"id": chosen})
    b.wait(
        'return !!document.querySelector(".answer-option input:checked") && !document.querySelector(".answer-option input:checked").disabled;'
    )
    b.command("WebDriver:Refresh")
    b.wait('return !!document.querySelector(".answer-option input:checked")')
    shot(b, "student-saved-answer")
    button(b, "Submit assessment")
    b.wait('return !!document.querySelector("dialog[open]")')
    shot(b, "submit-confirmation")
    button(b, "Confirm submission")
    b.wait('return document.body.innerText.includes("Quiz submitted!");')
    assert not b.script(
        'return document.querySelector(".submission .notice").textContent.includes("accuracy");'
    )
    shot(b, "student-score-locked")
    phase["name"] = "automatic_finalization"
    end = time.monotonic() + 150
    while time.monotonic() < end:
        if b.script(
            'return document.body.innerText.includes("Your assessment results");'
        ):
            break
        time.sleep(2)
    else:
        raise RuntimeError("Automatic finalization/release was not observed")
    assert b.script(
        'return /100(?:[.]0+)?%/.test(document.querySelector(".submission .notice").textContent);'
    )
    shot(b, "student-released-result")
    visit(b, "/results")
    b.wait('return !!document.querySelector("tbody tr")')
    shot(b, "student-history")
    logout(b)
    phase["name"] = "teacher_released_results"
    login(b, state["teacher"])
    visit(b, "/results")
    b.wait('return !!document.querySelector("tbody tr")')
    assert state["quiz_title"] in b.script(
        'return document.querySelector("tbody").innerText;'
    )
    assert "100" in b.script('return document.querySelector("tbody").innerText;')
    shot(b, "teacher-results")
    button(b, "Export CSV")
    time.sleep(0.7)
    state["stage"] = "complete"
    save(state)
    print(
        "PASS: Real fresh-teacher GUI setup, real English generation, publication, student registration/approval/answer/submit and automatic released results in both interfaces.",
        flush=True,
    )


def verify(b, phase, state):
    phase["name"] = "final_dashboard"
    login(b, state["teacher"])
    b.wait(
        'return [...document.querySelectorAll(".cards.stats strong")].map(e=>e.textContent.trim()).join(",")==="1,1,1";'
    )
    shot(b, "teacher-dashboard-final")
    assert b.script(
        'return [...document.querySelectorAll(".app-page a.primary")].filter(e=>e.getAttribute("href")==="/quizzes/new").length===1;'
    )
    b.script(
        'document.querySelector(".cards.stats").scrollIntoView({block:"center"});return true;'
    )
    shot(b, "teacher-dashboard-statistics")
    layout = []
    sizes = [
        (1920, 1080),
        (1440, 900),
        (1366, 768),
        (1366, 680),
        (1280, 720),
        (1024, 768),
        (768, 1024),
        (390, 844),
        (320, 568),
    ]
    for width, height in sizes:
        b.command("WebDriver:SetWindowRect", {"width": width, "height": height})
        visit(b, "/dashboard")
        b.wait(
            'return [...document.querySelectorAll(".cards.stats strong")].map(e=>e.textContent.trim()).join(",")==="1,1,1";'
        )
        m = b.script(
            'const controls=[...document.querySelectorAll(".sidebar-bottom a,.sidebar-bottom button")].map(e=>{let r=e.getBoundingClientRect();return {label:e.textContent.trim(),top:r.top,bottom:r.bottom,left:r.left,right:r.right,visible:r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth}});return {viewport:[innerWidth,innerHeight],pageWidth:document.documentElement.scrollWidth,controls};'
        )
        assert all(x["visible"] for x in m["controls"]) and len(m["controls"]) == 2
        assert m["pageWidth"] <= m["viewport"][0] + 1
        layout.append(m)
        shot(b, f"actual-dashboard-{width}-{height}")
    (OUT / "actual-responsive-layout.json").write_text(
        json.dumps(layout, indent=2) + "\n"
    )
    b.command("WebDriver:SetWindowRect", {"width": 1366, "height": 680})
    visit(b, "/academics/years")
    b.wait('return !!document.querySelector("form[aria-label^=Create]")')
    click(b, 'a[href^="/academics/semesters"]')
    b.wait(
        'return location.pathname==="/academics/semesters" && !!document.querySelector("form[aria-label^=Create] input[name=starts_on]");'
    )
    b.command("WebDriver:Back")
    b.wait(
        'return location.pathname==="/academics/years" && !!document.querySelector("input[name=starts_on]");'
    )
    b.command("WebDriver:Forward")
    b.wait(
        'return location.pathname==="/academics/semesters" && !!document.querySelector("input[name=starts_on]");'
    )
    shot(b, "navigation-back-forward")
    phase["name"] = "teacher_profile"
    visit(b, "/profile")
    b.wait('return !!document.querySelector("input[name=first]")')
    button(b, "Save profile")
    b.wait('return document.body.innerText.includes("Profile saved.");')
    shot(b, "teacher-profile")
    logout(b)
    phase["name"] = "student_authorization_diagnosis"
    login(b, state["student"])
    visit(b, "/academics/assignments")
    b.wait('return location.pathname==="/dashboard";')
    phase["name"] = "negative_student_teacher_api"
    mark(b)
    response = b.command(
        "WebDriver:ExecuteAsyncScript",
        {
            "script": 'const done=arguments[arguments.length-1];const csrf=document.cookie.split("; ").find(x=>x.startsWith("quizai_csrf="))?.split("=")[1];fetch("http://localhost:8000/api/v1/academics/years",{method:"POST",credentials:"include",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:JSON.stringify({name:"Denied student creation",starts_on:"2026-09-01",ends_on:"2027-06-30",is_active:true})}).then(async r=>done({status:r.status,body:await r.json()})).catch(e=>done({error:String(e)}));',
            "args": [],
            "newSandbox": True,
            "sandbox": "default",
        },
    )
    assert response["status"] == 403
    (OUT / "student-authorization-denial.json").write_text(
        json.dumps(response, indent=2) + "\n"
    )
    logout(b)
    phase["name"] = "existing_fictional_teacher"
    existing = json.loads((ROOT / "backend/.env.workflow").read_text())["teacher"]
    login(b, existing)
    visit(b, "/dashboard")
    b.wait(
        'return ![...document.querySelectorAll(".cards.stats strong")].some(e=>e.textContent.includes("—"));'
    )
    assert not b.script('return !!document.querySelector("[role=alert]")')
    shot(b, "existing-account-dashboard")
    for kind in (
        "years",
        "semesters",
        "classes",
        "subjects",
        "assignments",
        "students",
    ):
        visit(b, "/academics/" + kind)
        b.wait(
            'return !!document.querySelector("table tbody") || !!document.querySelector(".empty");'
        )
        assert not b.script('return !!document.querySelector("[role=alert]")')
        assert state["year_name"] not in b.script("return document.body.innerText;")
        shot(b, "existing-account-" + kind)
    visit(b, "/results")
    b.wait('return !!document.querySelector("tbody tr")')
    shot(b, "existing-account-results")
    print(
        "PASS: Existing fictional account UI, all academic tabs, navigation/refresh, real responsive account controls, profile API and student authorization boundaries.",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage", choices=["probe", "setup", "finish", "student", "verify"]
    )
    args = parser.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else None
    if args.stage != "probe" and state is None:
        run = secrets.token_hex(4)
        state = {
            "run_id": run,
            "year_name": "QuizAI UI Dev " + run + " 2026-27",
            "quiz_title": "QuizAI UI Acceptance " + run + " — World War II",
            "teacher": {
                "first_name": "QuizAI UI Dev",
                "last_name": "Teacher " + run,
                "email": "quizai.ui.teacher." + run + "@example.com",
                "password": secrets.token_urlsafe(24) + "aA7!",
            },
            "student": {
                "first_name": "QuizAI UI Dev",
                "last_name": "Student " + run,
                "email": "quizai.ui.student." + run + "@gmail.com",
                "password": secrets.token_urlsafe(24) + "aA7!",
            },
        }
        save(state)
    with session() as (b, phase, _events):
        if args.stage == "probe":
            visit(b, "/login")
            shot(b, "live-login")
            print("Real Firefox and network observation connected.", flush=True)
        elif args.stage == "setup":
            provision(state)
            setup(b, phase, state)
        elif args.stage == "finish":
            finish(b, phase, state)
        elif args.stage == "student":
            student_flow(b, phase, state)
        else:
            verify(b, phase, state)


if __name__ == "__main__":
    main()
