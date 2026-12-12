"""
Module 5 — MCP client, raw JSON-RPC over stdio.

Spawns 05_mcp_server.py as a subprocess, talks to it line-by-line,
prints every message. No `mcp` SDK — the goal is to see the bytes.

Run:
    python 05_mcp_client.py
"""

from __future__ import annotations

import itertools
import json
import subprocess
import sys
from pathlib import Path

PROTOCOL_VERSION = "2025-06-18"
SERVER_PATH = Path(__file__).parent / "05_mcp_server.py"


class McpStdioClient:
    def __init__(self, server_cmd: list[str]):
        self.proc = subprocess.Popen(
            server_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,  # let server logs pass through for visibility
            text=True,
            bufsize=1,  # line-buffered
        )
        self._ids = itertools.count(1)

    # --- wire ------------------------------------------------------------

    def _send(self, msg: dict) -> None:
        line = json.dumps(msg)
        print(f"\n→ {line}")
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def _recv(self) -> dict:
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("server closed stdout")
        msg = json.loads(line)
        print(f"← {line.strip()}")
        return msg

    def request(self, method: str, params: dict | None = None) -> dict:
        msg = {"jsonrpc": "2.0", "id": next(self._ids), "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        reply = self._recv()
        if "error" in reply:
            raise RuntimeError(f"RPC error: {reply['error']}")
        return reply["result"]

    def notify(self, method: str, params: dict | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)  # no response expected

    # --- lifecycle -------------------------------------------------------

    def initialize(self) -> dict:
        return self.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "demo-client", "version": "0.1.0"},
        })

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait(timeout=2)


# --- Demo script ----------------------------------------------------------

def main() -> None:
    client = McpStdioClient([sys.executable, str(SERVER_PATH)])
    try:
        print("\n===== handshake =====")
        init = client.initialize()
        print("\nserver announced:", json.dumps(init, indent=2))
        client.notify("notifications/initialized")

        print("\n===== tools/list =====")
        tools = client.request("tools/list")
        print(json.dumps(tools, indent=2))

        print("\n===== tools/call add(2,40) =====")
        called = client.request("tools/call", {
            "name": "add",
            "arguments": {"a": 2, "b": 40},
        })
        print(json.dumps(called, indent=2))

        print("\n===== resources/list =====")
        resources = client.request("resources/list")
        print(json.dumps(resources, indent=2))

        print("\n===== resources/read demo://readme =====")
        read = client.request("resources/read", {"uri": "demo://readme"})
        print(json.dumps(read, indent=2))

    finally:
        client.close()


if __name__ == "__main__":
    main()
