"""Verify actual terminal Ctrl+C/restart behavior; leave both server ports free.

Run from any directory: backend/.venv/bin/python backend/scripts/verify_terminal_shutdown.py
Requires existing app dependencies/configuration. Starts normal API lifespan tasks; does not create academic records. Due sessions finalize normally.
"""

import errno
import json
import os
import pty
import select
import signal
import socket
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def listening(port):
    for family, address in (
        (socket.AF_INET, ("127.0.0.1", port)),
        (socket.AF_INET6, ("::1", port)),
    ):
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            if sock.connect_ex(address) == 0:
                return True
    return False


def children(parent):
    links = {}
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            lines = (path / "status").read_text().splitlines()
            ppid = int(
                next(line.split()[1] for line in lines if line.startswith("PPid:"))
            )
            links.setdefault(ppid, []).append(int(path.name))
        except (OSError, StopIteration, ValueError):
            continue
    found = []
    queue = [parent]
    while queue:
        direct = links.get(queue.pop(), [])
        found.extend(direct)
        queue.extend(direct)
    return found


def alive(pid):
    try:
        return (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[
            1
        ].split()[0] != "Z"
    except OSError:
        return False


def run(name, command, cwd, port, cycle):
    assert not listening(port), (
        f"Port {port} already occupied; no other process will be stopped."
    )
    pid, terminal = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe(command[0], command, os.environ)
    exited = False
    tracked = []
    try:
        deadline = time.monotonic() + 30
        while not listening(port):
            if os.waitpid(pid, os.WNOHANG)[0]:
                exited = True
                raise RuntimeError(name + " exited before listening")
            if time.monotonic() > deadline:
                raise RuntimeError(name + " did not start")
            if select.select([terminal], [], [], 0.1)[0]:
                try:
                    os.read(terminal, 65536)
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
        tracked = children(pid)
        os.write(
            terminal, b"\x03"
        )  # Actual terminal Ctrl+C, not a synthetic shutdown API.
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if not exited:
                stopped, _status = os.waitpid(pid, os.WNOHANG)
                exited = stopped == pid
            if (
                exited
                and not listening(port)
                and not any(alive(child) for child in tracked)
            ):
                result = {
                    "server": name,
                    "cycle": cycle,
                    "port": port,
                    "ctrl_c": "PASS",
                    "process_exited": True,
                    "port_free": True,
                    "remaining_child_pids": [],
                }
                print(json.dumps(result), flush=True)
                return result
            if select.select([terminal], [], [], 0.1)[0]:
                try:
                    os.read(terminal, 65536)
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
            else:
                time.sleep(0.05)
        raise RuntimeError(
            name + " left its process, children or port active after Ctrl+C"
        )
    finally:
        if not exited or any(alive(child) for child in tracked):
            # Cleanup is limited to this test's own newly created process group.
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if not exited:
            os.waitpid(pid, 0)
        os.close(terminal)


def main():
    if listening(8000) or listening(5173):
        raise RuntimeError(
            "Stop existing API/Vite instances first; this check never kills other sessions."
        )
    results = []
    for cycle in (1, 2):
        results.append(
            run(
                "backend",
                [
                    str(ROOT / "backend/.venv/bin/python"),
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8000",
                ],
                ROOT / "backend",
                8000,
                cycle,
            )
        )
        results.append(
            run("frontend", ["npm", "run", "dev"], ROOT / "frontend", 5173, cycle)
        )
    assert not listening(8000) and not listening(5173)
    target = ROOT / "docs/verification/terminal-shutdown.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(
            {"status": "PASS", "results": results, "servers_left_running": False},
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
