"""
Module 6 — A2A client, raw HTTP (stdlib only).

Flow:
  1. Fetch AgentCard from /.well-known/agent-card.json
  2. Read the JSON-RPC endpoint URL out of it
  3. SendMessage("Explain the Enterprise plan.")
  4. Print the returned task (status + history)
  5. GetTask to confirm persistence

No A2A SDK — the point is to read and emit v1.0 JSON by hand.
"""

from __future__ import annotations

import itertools
import json
import urllib.request
import uuid

SERVER = "http://127.0.0.1:8000"
PROTOCOL_VERSION = "1.0"


def get_json(url: str) -> dict:
    print(f"\n→ GET {url}")
    with urllib.request.urlopen(url, timeout=5) as r:
        data = json.loads(r.read())
    print(f"← {json.dumps(data)[:200]}...")
    return data


def rpc(url: str, method: str, params: dict, req_id: int) -> dict:
    body = json.dumps({
        "jsonrpc": "2.0",
        "id": req_id,
        "method": method,
        "params": params,
    }).encode()
    print(f"\n→ POST {url}  method={method}")
    print(f"   body={body.decode()}")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        data = json.loads(r.read())
    print(f"← {json.dumps(data)[:300]}...")
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["result"]


def main() -> None:
    ids = itertools.count(1)

    # 1. Discovery
    card = get_json(f"{SERVER}/.well-known/agent-card.json")
    print("\n=== AGENT CARD ===")
    print(json.dumps(card, indent=2))

    # 2. Pick the JSON-RPC endpoint from supportedInterfaces
    iface = next(
        i for i in card["supportedInterfaces"] if i["protocolBinding"] == "JSONRPC"
    )
    rpc_url = iface["url"]

    # 3. Send a message
    msg = {
        "messageId": uuid.uuid4().hex,
        "role": "ROLE_USER",
        "parts": [{"text": "Explain the Enterprise plan."}],
    }
    task = rpc(rpc_url, "SendMessage", {"message": msg}, next(ids))["task"]

    print("\n=== TASK (from SendMessage) ===")
    print(json.dumps(task, indent=2))
    print(f"\nState: {task['status']['state']}")
    agent_reply = next(m for m in task["history"] if m["role"] == "ROLE_AGENT")
    print("\nAgent reply:")
    print("  " + "".join(p["text"] for p in agent_reply["parts"]))

    # 4. Ask the server to re-fetch the task by id (demonstrates state)
    fetched = rpc(rpc_url, "GetTask", {"taskId": task["id"]}, next(ids))["task"]
    assert fetched["id"] == task["id"]
    print(f"\n=== GetTask round-trip OK ({fetched['id']}) ===")


if __name__ == "__main__":
    main()
