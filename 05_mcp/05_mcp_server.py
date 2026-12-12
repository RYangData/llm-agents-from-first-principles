"""
Module 5 — MCP server, raw JSON-RPC over stdio.

No SDK. One JSON object per line on stdin/stdout. Logs to stderr.

Implements:
  initialize
  notifications/initialized   (no response)
  tools/list
  tools/call                  (one tool: add)
  resources/list
  resources/read              (one resource: a README blob)

Spec rev: 2025-06-18. See 05_mcp.md for context.
"""

from __future__ import annotations

import json
import sys

PROTOCOL_VERSION = "2025-06-18"

README = """# Demo MCP Server

A minimal server used by the curriculum to illustrate MCP.
Exposes one tool (`add`) and one resource (this README).
"""


# --- JSON-RPC helpers ----------------------------------------------------

def send(msg: dict) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def log(*args) -> None:
    print("[server]", *args, file=sys.stderr, flush=True)


def result(req_id, result_obj) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result_obj}


def error(req_id, code, message) -> dict:
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


# --- Capability implementations -------------------------------------------

TOOLS = [
    {
        "name": "add",
        "description": "Add two integers and return their sum.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "a": {"type": "integer"},
                "b": {"type": "integer"},
            },
            "required": ["a", "b"],
        },
    },
]

RESOURCES = [
    {
        "uri": "demo://readme",
        "name": "readme",
        "description": "Demo server README.",
        "mimeType": "text/markdown",
    },
]


def call_tool(name: str, args: dict) -> dict:
    if name == "add":
        total = int(args["a"]) + int(args["b"])
        return {
            "content": [{"type": "text", "text": f"{total}"}],
            "isError": False,
        }
    return {
        "content": [{"type": "text", "text": f"unknown tool: {name}"}],
        "isError": True,
    }


def read_resource(uri: str) -> dict:
    if uri == "demo://readme":
        return {"contents": [{
            "uri": uri,
            "mimeType": "text/markdown",
            "text": README,
        }]}
    # Spec error: -32002 = "Resource not found"
    raise ValueError(f"no such resource: {uri}")


# --- Main loop ------------------------------------------------------------

def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    req_id = msg.get("id")  # None for notifications
    params = msg.get("params", {}) or {}
    log(f"← {method} id={req_id}")

    if method == "initialize":
        return result(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": {"name": "demo-server", "version": "0.1.0"},
            "instructions": "A minimal demo MCP server for the curriculum.",
        })

    if method == "notifications/initialized":
        log("client finished initialising")
        return None  # notifications get no response

    if method == "tools/list":
        return result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        return result(req_id, call_tool(params["name"], params.get("arguments", {})))

    if method == "resources/list":
        return result(req_id, {"resources": RESOURCES})

    if method == "resources/read":
        try:
            return result(req_id, read_resource(params["uri"]))
        except ValueError as e:
            return error(req_id, -32002, str(e))

    return error(req_id, -32601, f"method not found: {method}")


def main() -> None:
    log(f"demo-server starting (protocol {PROTOCOL_VERSION})")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            log(f"parse error: {e} on line: {line!r}")
            continue
        reply = handle(msg)
        if reply is not None:
            log(f"→ id={reply.get('id')}")
            send(reply)


if __name__ == "__main__":
    main()
