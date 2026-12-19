"""Run one trip session: send a message, follow the events, fetch the files."""

import time

import anthropic

from settings import OUTPUT_DIR, SESSION_BUDGET_CENTS, load_ids

TOOL_USE = ("agent.tool_use", "agent.mcp_tool_use", "agent.custom_tool_use")


def terminal_emit(kind, text):
    if kind == "message":
        print(f"\n{text}\n", flush=True)
    else:
        label = {"tool": "[tool]     ", "started": "[started]  ", "task": "[task  ->] ", "reply": "[<- reply] ",
                 "error": "[error]    "}[kind]
        print(f"  {label}{text}", flush=True)


def describe_tool(event):
    """One readable line for a tool call, such as 'web_search: flights london barcelona'."""
    args = getattr(event, "input", None) or {}
    detail = ""
    if isinstance(args, dict):
        detail = next((str(args[k]) for k in ("query", "url", "command", "path", "file_path", "pattern")
                       if k in args), "")
    return f"{event.name}: {detail[:120]}" if detail else str(event.name)


class TripSession:
    def __init__(self, client, title, approve=lambda call: False, emit=None):
        """approve(call) decides tool calls the server pauses on. By default they are denied.

        emit(kind, text) receives progress: kind is started, task, reply, tool, message or error.
        By default it prints to the terminal.
        """
        self.emit = emit or terminal_emit
        ids = load_ids()
        if not ids.get("environment") or "coordinator" not in ids["agents"]:
            raise SystemExit("Run python create_agents.py first.")
        self.client = client
        self.approve = approve
        self.seen = set()
        self.closed = set()
        self.threads_started = []
        self.id = client.beta.sessions.create(
            agent=ids["agents"]["coordinator"],
            environment_id=ids["environment"],
            title=title,
            async_tools={"type": "enabled"},
            budget={"type": "limit",
                    "max_list_cost": {"amount": SESSION_BUDGET_CENTS, "currency": "USD"}},
        ).id

    def cost(self):
        """Cost so far in US dollars, at list price."""
        usage = self.client.beta.sessions.retrieve(self.id).usage
        return int(usage.list_cost.amount) / 100 if usage and usage.list_cost else 0.0

    def run_turn(self, text, timeout_minutes=30):
        """Send one message and follow events until the turn ends. Returns why it stopped."""
        events = self.client.beta.sessions.events
        self.seen.update(e.id for e in events.list(self.id, types=["session.status_idle"]))
        events.send(self.id, events=[{"type": "user.message",
                                      "content": [{"type": "text", "text": text}]}])
        deadline = time.monotonic() + timeout_minutes * 60
        while time.monotonic() < deadline:
            try:
                with events.stream(self.id) as stream:
                    # A stream carries only new events, so catch up from the history first.
                    history = [e for e in events.list(self.id) if e.processed_at]
                    self.closed.update(e.tool_use_id for e in history
                                       if e.type in ("agent.tool_result", "user.tool_confirmation"))
                    for source in (history, stream):
                        for event in source:
                            reason = self._handle(event)
                            if reason:
                                return reason
            except anthropic.APIError as error:
                if getattr(error, "status_code", None) in (400, 401, 403, 404):
                    raise
                self.emit("error", f"connection lost, reconnecting: {error}")
            time.sleep(1)
        return "timeout"

    def _handle(self, event):
        if event.id in self.seen:
            return None
        self.seen.add(event.id)
        kind = event.type
        if kind == "session.thread_created":
            self.threads_started.append(event.agent_name)
            self.emit("started", event.agent_name)
        elif kind == "agent.thread_message_sent":
            self.emit("task", event.to_agent_name)
        elif kind == "agent.thread_message_received":
            self.emit("reply", event.from_agent_name)
        elif kind == "agent.message":
            for block in event.content:
                if block.type == "text":
                    self.emit("message", block.text)
        elif kind in TOOL_USE and event.evaluated_permission != "ask":
            self.emit("tool", describe_tool(event))
        elif kind in TOOL_USE and event.evaluated_permission == "ask" and event.id not in self.closed:
            result = "allow" if self.approve(event) else "deny"
            self.client.beta.sessions.events.send(self.id, events=[{
                "type": "user.tool_confirmation", "tool_use_id": event.id, "result": result}])
        elif kind == "session.error":
            self.emit("error", event.error.message)
        elif kind == "session.status_idle" and event.stop_reason.type != "requires_action":
            if getattr(event, "stop_details", None):
                return event.stop_details.type
            return event.stop_reason.type
        elif kind == "session.status_terminated":
            return "terminated"
        return None

    def download(self, attempts=4):
        """Save the files the agents wrote to outputs/<session id>/."""
        for _ in range(attempts):
            files = [f for f in self.client.beta.files.list(
                scope_id=self.id, betas=["managed-agents-2026-04-01"]) if f.downloadable]
            if files:
                break
            time.sleep(2)  # files take a moment to be listed after the session goes idle
        folder = OUTPUT_DIR / self.id
        saved = []
        for f in files:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f.filename.replace("\\", "/").split("/")[-1]
            self.client.beta.files.download(f.id).write_to_file(path)
            saved.append(path)
        return saved
