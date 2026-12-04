"""Render the actual Vite application with isolated HTTP fixtures, using installed Firefox."""

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from scripts.verify_browser import Browser  # noqa: E402

SIZES = [
    (1920, 1080),
    (1440, 900),
    (1366, 768),
    (1280, 720),
    (1024, 768),
    (768, 1024),
    (390, 844),
    (320, 568),
]
SCENARIOS = [
    "login",
    "registration",
    "teacher-dashboard",
    "student-dashboard",
    "academics",
    "curriculum",
    "create",
    "review",
    "generation",
    "generation-failed",
    "monitor",
    "closed-review",
    "teacher-results",
    "student-history",
    "profile",
    "student-profile",
    "assessment",
    "assessment-dialog",
    "submission-waiting",
    "submission-released",
    "empty",
    "error",
    "loading",
    "schedule",
    "review-actions",
    "curriculum-edit",
    "registration-validation",
]
MEASURE = """
const audit=window.wrappedJSObject?.__audit || window.__audit || {errors:["audit fixture not visible"],unhandled:[]};
const visible=e=>!!(e.getClientRects().length)&&getComputedStyle(e).visibility!=='hidden';
const buttons=[...document.querySelectorAll('button,.primary')].filter(visible);
const rect=e=>{const r=e.getBoundingClientRect();return {text:e.innerText?.slice(0,75),x:r.x,y:r.y,width:r.width,height:r.height}};
return {viewport:[innerWidth,innerHeight],documentWidth:document.documentElement.scrollWidth,
 overflow:document.documentElement.scrollWidth>innerWidth+1,
 narrowButtons:buttons.filter(e=>e.getBoundingClientRect().height<43.9).map(rect),
 outside:[...document.querySelectorAll('main,.panel,.page-title,.cards,.form-grid,.inline-form,.answer-option,dialog')].filter(visible).filter(e=>!e.closest('.table-wrap')).filter(e=>{let r=e.getBoundingClientRect();return r.right>innerWidth+1||r.left< -1}).map(rect),
 tableScrollers:[...document.querySelectorAll('.table-wrap')].map(e=>({width:e.clientWidth,content:e.scrollWidth})),
 title:document.querySelector('h1')?.innerText, errors:Array.from(audit.errors),warnings:Array.from(audit.warnings||[]),unhandled:Array.from(audit.unhandled)};
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["before", "after"])
    parser.add_argument("--small-only", action="store_true")
    parser.add_argument("--scenarios", default="")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/verification/frontend-audit")
    args = parser.parse_args()
    output = args.output / args.phase
    output.mkdir(parents=True, exist_ok=True)
    preview = ROOT / "frontend/audit-preview.html"
    preview.write_text(
        '<!doctype html><html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head><body><div id="root"></div><script src="/tests/browser/fixtures.js"></script><script type="module" src="/src/main.tsx"></script></body></html>'
    )
    reports = []
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="quizai-ui-audit-") as profile:
        Path(profile, "user.js").write_text(
            f'user_pref("marionette.port",{port});\nuser_pref("browser.shell.checkDefaultBrowser",false);\n'
        )
        process = subprocess.Popen(
            [
                "firefox",
                "--headless",
                "--remote-allow-system-access",
                "--no-remote",
                "--profile",
                profile,
                "--marionette",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        connection = None
        try:
            for _ in range(100):
                try:
                    connection = socket.create_connection(
                        ("127.0.0.1", port), timeout=2
                    )
                    break
                except OSError:
                    time.sleep(0.2)
            if connection is None:
                raise RuntimeError("Firefox startup failed")
            connection.settimeout(45)
            browser = Browser(connection)
            browser.command(
                "WebDriver:NewSession",
                {"capabilities": {"alwaysMatch": {"acceptInsecureCerts": False}}},
            )
            browser.command("Marionette:SetContext", {"value": "chrome"})
            browser.script(
                'document.documentElement.style.minWidth="0px";document.documentElement.style.minHeight="0px";return true;'
            )
            browser.command("Marionette:SetContext", {"value": "content"})
            for width, height in (
                [s for s in SIZES if s[0] < 400] if args.small_only else SIZES
            ):
                browser.command(
                    "WebDriver:SetWindowRect", {"width": width, "height": height}
                )
                for _ in range(3):
                    actual = browser.script(
                        "return [innerWidth,innerHeight,outerWidth,outerHeight]"
                    )
                    if actual[:2] == [width, height]:
                        break
                    browser.command(
                        "WebDriver:SetWindowRect",
                        {
                            "width": width + actual[2] - actual[0],
                            "height": height + actual[3] - actual[1],
                        },
                    )
                for scenario in (
                    args.scenarios.split(",") if args.scenarios else SCENARIOS
                ):
                    browser.command(
                        "WebDriver:Navigate",
                        {
                            "url": "http://localhost:5173/audit-preview.html?scenario="
                            + scenario
                        },
                    )
                    browser.wait(
                        'return !!document.querySelector("h1,.auth-form form")'
                    )
                    if scenario != "loading":
                        time.sleep(0.22)
                    if scenario == "error":
                        browser.wait('return !!document.querySelector("[role=alert]")')
                    if scenario in ("teacher-results", "student-history"):
                        browser.wait('return !!document.querySelector("tbody tr")')
                        if scenario == "student-history":
                            browser.wait(
                                'return !!document.querySelector(".recharts-surface")'
                            )
                        time.sleep(1.2)
                    if scenario == "schedule":
                        browser.script(
                            'document.querySelector("input[name=opens]")?.closest("form").scrollIntoView({block:"start"});return true;'
                        )
                    if scenario == "review-actions":
                        browser.script(
                            'document.querySelector(".question-editor .actions")?.scrollIntoView({block:"center"});return true;'
                        )
                    if scenario == "curriculum-edit":
                        browser.script(
                            'document.querySelector(".chapter details")?.scrollIntoView({block:"start"});return true;'
                        )
                    if scenario == "registration-validation":
                        browser.script(
                            'document.querySelector("form button")?.click();return true;'
                        )
                        time.sleep(0.2)
                    if scenario.startswith("curriculum"):
                        browser.script(
                            'document.querySelectorAll("details").forEach(e=>e.open=true);return true;'
                        )
                    if scenario == "assessment-dialog":
                        browser.script(
                            'const b=[...document.querySelectorAll("button")].find(e=>e.textContent.includes("Next question"));b?.click();return true;'
                        )
                        time.sleep(0.1)
                        browser.script(
                            'const b=[...document.querySelectorAll("button")].find(e=>e.textContent.includes("Next question"));b?.click();return true;'
                        )
                        time.sleep(0.1)
                        browser.script(
                            'const b=[...document.querySelectorAll("button")].find(e=>e.textContent.includes("Submit assessment"));b?.click();return true;'
                        )
                        time.sleep(0.1)
                    keyboard_checked = False
                    if (
                        args.phase == "after"
                        and width <= 390
                        and scenario
                        not in (
                            "assessment-dialog",
                            "schedule",
                            "review-actions",
                            "curriculum-edit",
                        )
                    ):
                        toggle = browser.script(
                            'return !!document.querySelector(".nav-toggle")'
                        )
                        if toggle:
                            browser.script(
                                'document.querySelector(".nav-toggle").click();return true;'
                            )
                            time.sleep(0.06)
                            browser.screenshot(
                                output / f"{scenario}-{width}-navigation.png"
                            )
                            browser.command(
                                "WebDriver:ElementSendKeys",
                                {
                                    "id": browser.element(".nav-toggle"),
                                    "text": "\ue00c",
                                },
                            )
                            browser.wait(
                                'return document.querySelector(".nav-toggle").getAttribute("aria-expanded")==="false";'
                            )
                            keyboard_checked = browser.script(
                                'return document.activeElement===document.querySelector(".nav-toggle");'
                            )
                    measurement = browser.script(MEASURE)
                    measurement.update(
                        scenario=scenario,
                        requested=[width, height],
                        navigationEscapeFocusVerified=keyboard_checked,
                    )
                    reports.append(measurement)
                    browser.screenshot(output / f"{scenario}-{width}.png")
                    if scenario in ("empty", "loading"):
                        browser.script(
                            'document.querySelector(".empty, .app-page [role=status]")?.scrollIntoView({block:"center"});return true;'
                        )
                        browser.screenshot(output / f"{scenario}-{width}-feedback.png")
                    if scenario == "student-history":
                        browser.script(
                            'document.querySelector(".recharts-wrapper").scrollIntoView({block:"center"});return true;'
                        )
                        measurement["chartFitsViewport"] = browser.script(
                            'let r=document.querySelector(".recharts-wrapper").getBoundingClientRect();return r.width>0 && r.height>0 && r.left>=0 && r.right<=innerWidth;'
                        )
                        browser.screenshot(output / f"{scenario}-{width}-chart.png")
                    if scenario.startswith("generation"):
                        browser.script(
                            'document.querySelector("progress")?.scrollIntoView({block:"center"});return true;'
                        )
                        browser.screenshot(output / f"{scenario}-{width}-progress.png")

                    if scenario in (
                        "monitor",
                        "closed-review",
                        "profile",
                        "student-profile",
                    ):
                        heading = {
                            "monitor": "Assessment participation",
                            "closed-review": "Released assessment report",
                            "profile": "Change password",
                            "student-profile": "Change password",
                        }[scenario]
                        browser.script(
                            'const h=[...document.querySelectorAll("h2")].find(e=>e.textContent===arguments[0]);h?.closest(".panel")?.scrollIntoView({block:"start"});return !!h;',
                            [heading],
                        )
                        browser.screenshot(output / f"{scenario}-{width}-details.png")
                    measurement["tableActionsReachable"] = browser.script(
                        'return [...document.querySelectorAll(".table-wrap")].every(e=>{let old=e.scrollLeft;e.scrollLeft=e.scrollWidth;const cell=e.querySelector("tbody tr td:last-child");const r=cell?.getBoundingClientRect(),b=e.getBoundingClientRect();const ok=!r || (r.left<b.right && r.right<=b.right+1);e.scrollLeft=old;return ok;})'
                    )
                    if scenario == "assessment":
                        browser.script(
                            'document.querySelector(".assessment-question").scrollIntoView({block:"start"});return true;'
                        )
                        measurement["timerVisibleAfterScroll"] = browser.script(
                            'let r=document.querySelector("[role=timer]").getBoundingClientRect();return r.top>=0 && r.bottom<=innerHeight;'
                        )
                        browser.screenshot(output / f"{scenario}-{width}-scrolled.png")
                print(
                    f"{args.phase}: {width}x{height}, {len(args.scenarios.split(',')) if args.scenarios else len(SCENARIOS)} rendered scenarios",
                    flush=True,
                )
            browser.command("WebDriver:DeleteSession")
        finally:
            if connection:
                connection.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            preview.unlink(missing_ok=True)
            report_path = output / "measurements.json"
            if report_path.exists():
                current = {(r["scenario"], tuple(r["requested"])) for r in reports}
                reports = [
                    r
                    for r in json.loads(report_path.read_text())
                    if (r["scenario"], tuple(r["requested"])) not in current
                ] + reports
            report_path.write_text(json.dumps(reports, indent=2) + "\n")
    failures = [
        r
        for r in reports
        if r["overflow"]
        or r["outside"]
        or r["errors"]
        or r["unhandled"]
        or r["viewport"] != r["requested"]
    ]
    print(
        f"{len(reports)} snapshots measured; {len(failures)} cases require review",
        flush=True,
    )


if __name__ == "__main__":
    main()
