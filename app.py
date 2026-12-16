"""Local web UI for the travel planner. Standard library only.

    python app.py            # then open http://127.0.0.1:8000
"""

import json
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agents import TEAM
from intake import DEFAULT_TRIP, brief, validate_trip
from session import TripSession
from settings import OUTPUT_DIR, SESSION_BUDGET_CENTS, make_client

ROOT = Path(__file__).resolve().parent
PRESETS = {p.stem: json.loads(p.read_text(encoding="utf-8"))
           for p in sorted((ROOT / "evals" / "trips").glob("*.json"))}
AGENT_NAMES = ["Travel Coordinator"] + [a["name"] for a in TEAM]


class Job:
    """One trip session and everything the page needs to show about it."""

    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.status = "idle"          # idle | running | done | error
        self.events, self.files, self.plan = [], [], None
        self.agents = {name: "waiting" for name in AGENT_NAMES}
        self.cost, self.error, self.session, self.pending = 0.0, "", None, None
        self.answer = threading.Event()
        self.allowed = False

    def emit(self, kind, text):
        with self.lock:
            self.events.append({"t": time.strftime("%H:%M:%S"), "kind": kind, "text": text})
            if kind == "started" and text in self.agents:
                self.agents[text] = "working"
            elif kind == "reply" and text in self.agents:
                self.agents[text] = "done"
            elif kind == "task" and text in self.agents:
                self.agents[text] = "working"

    def approve(self, call):
        self.pending = {"tool": call.name, "input": str(call.input)[:600]}
        self.answer.clear()
        self.answer.wait(timeout=300)
        allowed, self.pending = self.answer.is_set() and self.allowed, None
        return allowed

    def run(self, message, trip=None):
        try:
            if trip is not None:
                self.session = TripSession(make_client(), f"Trip from {trip['origin']}",
                                           self.approve, self.emit)
            self.agents["Travel Coordinator"] = "working"
            reason = self.session.run_turn(message)
            self.agents["Travel Coordinator"] = "done"
            for path in self.session.download():
                if path.name not in self.files:
                    self.files.append(path.name)
            plan = OUTPUT_DIR / self.session.id / "plan.json"
            if plan.exists():
                self.plan = json.loads(plan.read_text(encoding="utf-8"))
            self.cost = self.session.cost()
            if reason != "end_turn":
                self.error = f"The session stopped early: {reason}"
            self.status = "done"
        except BaseException as error:  # shown in the page rather than lost in a thread
            self.error, self.status = f"{type(error).__name__}: {error}", "error"

    def snapshot(self):
        with self.lock:
            return {
                "status": self.status, "events": self.events, "agents": self.agents,
                "files": self.files, "plan": self.plan, "cost": self.cost, "error": self.error,
                "budget": int(SESSION_BUDGET_CENTS) / 100, "pending": self.pending,
                "session": self.session.id if self.session else None,
            }


JOB = Job()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, kind="application/json", code=200, extra=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send((ROOT / "ui" / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/defaults":
            self.send({"default": DEFAULT_TRIP, "presets": PRESETS, "agents": AGENT_NAMES})
        elif path == "/api/state":
            self.send(JOB.snapshot())
        elif path.startswith("/files/") and JOB.session:
            name = Path(path[7:]).name
            file = OUTPUT_DIR / JOB.session.id / name
            if name in JOB.files and file.exists():
                self.send(file.read_bytes(), "application/octet-stream",
                          extra={"Content-Disposition": f'attachment; filename="{name}"'})
            else:
                self.send({"error": "not found"}, code=404)
        else:
            self.send({"error": "not found"}, code=404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self.send({"error": "Bad JSON."}, code=400)
        path = self.path
        if path == "/api/plan":
            if JOB.status == "running":
                return self.send({"error": "A plan is already running."}, code=409)
            try:
                trip = validate_trip(data)
            except ValueError as error:
                return self.send({"error": str(error)}, code=400)
            JOB.reset()
            JOB.status = "running"
            threading.Thread(target=JOB.run, args=(brief(trip), trip), daemon=True).start()
        elif path == "/api/change":
            text = str(data.get("text", "")).strip()
            if JOB.status != "done" or not JOB.session or not text:
                return self.send({"error": "Nothing to change yet."}, code=409)
            JOB.status, JOB.error = "running", ""
            JOB.agents = {name: "waiting" for name in AGENT_NAMES}
            JOB.emit("message", f"You: {text}")
            threading.Thread(target=JOB.run, args=(text,), daemon=True).start()
        elif path == "/api/approve":
            JOB.allowed = bool(data.get("allow"))
            JOB.answer.set()
        elif path == "/api/reset":
            if JOB.status == "running":
                return self.send({"error": "Wait for the run to finish."}, code=409)
            JOB.reset()
        else:
            return self.send({"error": "not found"}, code=404)
        self.send({"ok": True})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Travel planner UI at {url}  (Ctrl+C to stop)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
