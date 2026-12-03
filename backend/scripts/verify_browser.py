"""Use installed Firefox's native Marionette protocol; no driver downloads.
Only explicitly identified development accounts are used. Never log credentials.
"""

import base64
import json
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from app.core.config import ROOT


class Browser:
    def __init__(self, connection):
        self.connection = connection
        self.stream = connection.makefile("rb")
        self.number = 0
        self.receive()

    def receive(self):
        length = b""
        while True:
            byte = self.stream.read(1)
            if not byte:
                raise RuntimeError("Browser protocol disconnected.")
            if byte == b":":
                break
            length += byte
        size = int(length)
        if size > 12000000:
            raise RuntimeError("Unexpected browser protocol response size.")
        payload = self.stream.read(size)
        return json.loads(payload)

    def command(self, name, parameters=None):
        self.number += 1
        payload = json.dumps([0, self.number, name, parameters or {}]).encode()
        self.connection.sendall(str(len(payload)).encode() + b":" + payload)
        message = self.receive()
        if message[0] != 1 or message[1] != self.number:
            raise RuntimeError("Browser response sequence mismatch.")
        if message[2]:
            raise RuntimeError(
                "Browser command failed: "
                + name
                + " "
                + message[2].get("error", "unknown")
            )
        value = message[3]
        return (
            value.get("value")
            if isinstance(value, dict) and set(value) == {"value"}
            else value
        )

    def script(self, script, args=None):
        return self.command(
            "WebDriver:ExecuteScript",
            {
                "script": script,
                "args": args or [],
                "newSandbox": True,
                "sandbox": "default",
                "line": 1,
                "filename": "quizai-browser-verification",
            },
        )

    def wait(self, script, seconds=30):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.script(script):
                return
            time.sleep(0.2)
        raise RuntimeError("Browser UI condition timed out.")

    def element(self, selector):
        element = self.command(
            "WebDriver:FindElement", {"using": "css selector", "value": selector}
        )
        return element.get("element-6066-11e4-a52e-4f735466cecf") or element.get(
            "ELEMENT"
        )

    def login(self, identity):
        self.command("WebDriver:Navigate", {"url": "http://localhost:5173/login"})
        self.wait(
            'return !!document.querySelector("input[type=email]") && !document.querySelector("form button").disabled;'
        )
        for selector, key in [
            ("input[type=email]", "email"),
            ("input[type=password]", "password"),
        ]:
            self.command(
                "WebDriver:ElementSendKeys",
                {"id": self.element(selector), "text": identity[key]},
            )
        self.command("WebDriver:ElementClick", {"id": self.element("form button")})
        self.wait(
            'return location.pathname==="/dashboard" && !!document.querySelector(".app-page table");'
        )

    def screenshot(self, path):
        encoded = self.command(
            "WebDriver:TakeScreenshot", {"id": None, "highlights": [], "full": False}
        )
        path.write_bytes(base64.b64decode(encoded))


def main():
    state = json.loads((ROOT / ".env.workflow").read_text())
    output = ROOT.parent / "docs/verification"
    output.mkdir(parents=True, exist_ok=True)
    with socket.socket() as temporary:
        temporary.bind(("127.0.0.1", 0))
        port = temporary.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="quizai-browser-") as profile:
        Path(profile, "user.js").write_text(
            f'user_pref("marionette.port", {port});\nuser_pref("browser.shell.checkDefaultBrowser", false);\n'
        )
        process = subprocess.Popen(
            [
                "firefox",
                "--headless",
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
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    connection = socket.create_connection(
                        ("127.0.0.1", port), timeout=2
                    )
                    break
                except OSError:
                    if process.poll() is not None:
                        raise RuntimeError("Owned Firefox process exited.")
                    time.sleep(0.25)
            if connection is None:
                raise RuntimeError("Firefox protocol startup timed out.")
            connection.settimeout(45)
            browser = Browser(connection)
            browser.command(
                "WebDriver:NewSession",
                {"capabilities": {"alwaysMatch": {"acceptInsecureCerts": False}}},
            )
            browser.command("WebDriver:SetWindowRect", {"width": 1440, "height": 1000})
            browser.login(state["teacher"])
            browser.wait(
                'return document.body.innerText.includes("QuizAI Development Verification");'
            )
            browser.screenshot(output / "teacher-dashboard.png")
            browser.command(
                "WebDriver:Navigate", {"url": "http://localhost:5173/results"}
            )
            browser.wait('return !!document.querySelector("tbody tr");')
            browser.screenshot(output / "teacher-results.png")
            browser.command("WebDriver:DeleteAllCookies")
            browser.command(
                "WebDriver:Navigate", {"url": "http://localhost:5173/login"}
            )
            browser.login(state["students"][0])
            browser.command(
                "WebDriver:Navigate", {"url": "http://localhost:5173/results"}
            )
            browser.wait('return !!document.querySelector("tbody tr");')
            from uuid import UUID

            from sqlalchemy import func, select

            from app.db.session import transaction
            from app.modules.attempts.models import Attempt
            from app.modules.results.models import Result

            with transaction() as session:
                expected = session.scalar(
                    select(func.count())
                    .select_from(Result)
                    .join(Attempt)
                    .where(Attempt.student_id == UUID(state["students"][0]["id"]))
                )
            assert (
                browser.script('return document.querySelectorAll("tbody tr").length;')
                == expected
            )
            browser.screenshot(output / "student-history.png")
            browser.command("WebDriver:SetWindowRect", {"width": 390, "height": 844})
            browser.screenshot(output / "student-history-mobile.png")
            assert browser.script(
                "return document.documentElement.scrollWidth<=innerWidth+1;"
            )
            browser.command("WebDriver:DeleteSession")
            (output / "browser-report.json").write_text(
                json.dumps(
                    {
                        "teacher_login_via_form": True,
                        "teacher_dashboard_api_data": True,
                        "teacher_results_api_data": True,
                        "student_login_via_form": True,
                        "student_history_own_record_only": True,
                        "mobile_no_horizontal_document_overflow": True,
                    },
                    indent=2,
                )
                + "\n"
            )
            print(
                "PASS: Real Firefox teacher/student login, API-backed dashboards/results, private history and mobile layout.",
                flush=True,
            )
        finally:
            if connection:
                connection.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
