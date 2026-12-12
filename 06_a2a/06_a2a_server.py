"""
Module 6 — A2A server, raw JSON-RPC over HTTP (stdlib only).

No A2A SDK. Just `http.server` + a dict of tasks.

Serves:
  GET  /.well-known/agent-card.json   → AgentCard
  POST /a2a                           → JSON-RPC (SendMessage, GetTask)

Spec: v1.0.0. See 06_a2a.md.

Run:
    python 06_a2a_server.py           # binds 127.0.0.1:8000
"""

from __future__ import annotations

import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HOST, PORT = "127.0.0.1", 8000
PROTOCOL_VERSION = "1.0"
PUBLIC_URL = f"http://{HOST}:{PORT}"


AGENT_CARD = {
    "name": "Pricing Agent (demo)",
    "description": "Toy pricing-plan agent for the curriculum's A2A module.",
    "version": "0.1.0",
    "protocolVersion": PROTOCOL_VERSION,
    "supportedInterfaces": [
        {
            "url": f"{PUBLIC_URL}/a2a",
            "protocolBinding": "JSONRPC",
            "protocolVersion": PROTOCOL_VERSION,
        },
    ],
    "capabilities": {
        "streaming": False,
        "pushNotifications": False,
        "extendedAgentCard": False,
    },
    "skills": [
        {
            "id": "explain-plan",
            "name": "Explain pricing plan",
            "description": "Explain what a named pricing plan includes.",
            "tags": ["pricing", "plans"],
            "inputModes": ["text"],
            "outputModes": ["text"],
        },
    ],
    "securitySchemes": {},
    "security": [],
}


PLAN_FACTS = {
    "starter":   "Starter: 1 seat, 1k API calls/month, community support. $0.",
    "pro":       "Pro: 5 seats, 50k API calls/month, email support. $29/seat/mo.",
    "enterprise":"Enterprise: unlimited seats, custom limits, 24/7 support, SSO, audit logs. Contact sales.",
}


TASKS: dict[str, dict] = {}
TASKS_LOCK = threading.Lock()


# --- The "agent" that services messages ----------------------------------

def answer(text: str) -> str:
    t = text.lower()
    for plan, fact in PLAN_FACTS.items():
        if plan in t:
            return fact
    plans = ", ".join(PLAN_FACTS)
    return f"I know about these plans: {plans}. Which one?"


# --- JSON-RPC method handlers --------------------------------------------

def handle_SendMessage(params: dict) -> dict:
    """Synchronous single-shot path. Creates a task, runs it, returns it."""
    user_msg = params["message"]
    task_id = f"t-{uuid.uuid4().hex[:8]}"
    context_id = params.get("message", {}).get("contextId") or f"c-{uuid.uuid4().hex[:6]}"

    # Build the reply message (role must be ROLE_AGENT in v1.0).
    incoming_text = "".join(p.get("text", "") for p in user_msg["parts"])
    reply_text = answer(incoming_text)
    agent_msg = {
        "messageId": uuid.uuid4().hex,
        "role": "ROLE_AGENT",
        "parts": [{"text": reply_text}],
    }

    task = {
        "id": task_id,
        "contextId": context_id,
        "status": {"state": "TASK_STATE_COMPLETED"},
        "history": [user_msg, agent_msg],
        "artifacts": [],
    }
    with TASKS_LOCK:
        TASKS[task_id] = task
    return {"task": task}


def handle_GetTask(params: dict) -> dict:
    tid = params["taskId"]
    with TASKS_LOCK:
        task = TASKS.get(tid)
    if not task:
        raise KeyError(tid)
    return {"task": task}


METHODS = {
    "SendMessage": handle_SendMessage,
    "GetTask": handle_GetTask,
}


# --- HTTP plumbing --------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[server] {self.address_string()} - {fmt % args}")

    # AgentCard (discovery)
    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path == "/.well-known/agent-card.json":
            body = json.dumps(AGENT_CARD, indent=2).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    # JSON-RPC
    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            self._reply(400, {"error": "invalid JSON"})
            return

        if path != "/a2a":
            self.send_response(404)
            self.end_headers()
            return

        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params", {}) or {}

        if method not in METHODS:
            self._reply(200, {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"method not found: {method}"},
            })
            return

        try:
            result = METHODS[method](params)
            self._reply(200, {"jsonrpc": "2.0", "id": req_id, "result": result})
        except Exception as e:  # map server errors into JSON-RPC errors
            self._reply(200, {
                "jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32000, "message": f"{type(e).__name__}: {e}"},
            })

    def _reply(self, status: int, body_dict: dict) -> None:
        body = json.dumps(body_dict).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"A2A demo server listening on {PUBLIC_URL}")
    print(f"AgentCard:  {PUBLIC_URL}/.well-known/agent-card.json")
    print(f"JSON-RPC:   POST {PUBLIC_URL}/a2a")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()


if __name__ == "__main__":
    main()
