"""
Module 8 — Capstone: one agent loop, four external primitives.

Bridges:
  - MCP stdio server (Module 5)          → tools named `mcp_*`
  - A2A HTTP peer    (Module 6)          → tool `ask_pricing_agent`
  - Local skills     (Module 4)          → tool `read_skill`
  - Critic subagent  (Module 7 style)    → tool `critic_review`

All four are exposed to the model as ordinary function-calling tools.
The model doesn't know the difference; the host does the bridging.
"""

from __future__ import annotations

import itertools
import json
import os
import subprocess
import sys
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml
from anthropic import Anthropic

MODEL = os.environ.get(
    "CLAUDE_MODEL",
    "anthropic.claude-sonnet-5-5" if os.environ.get("LLM_PROVIDER") == "bedrock" else "claude-sonnet-5-5",
)


def make_client():
    """Anthropic API by default (ANTHROPIC_API_KEY); LLM_PROVIDER=bedrock uses
    Claude on Amazon Bedrock through the standard AWS credential chain."""
    if os.environ.get("LLM_PROVIDER") == "bedrock":
        from anthropic import AnthropicBedrockMantle
        return AnthropicBedrockMantle(aws_region=os.environ["AWS_REGION"])
    return Anthropic()
MAX_ITERS = 20

HERE = Path(__file__).parent
MCP_SERVER = HERE.parent / "05_mcp" / "05_mcp_server.py"
SKILLS_DIR = HERE / "skills"
A2A_URL = os.environ.get("A2A_URL", "http://127.0.0.1:8000")


# =========================================================================
# 1. MCP bridge — spawn server, handshake, expose tools as LLM tools
# =========================================================================

class McpBridge:
    def __init__(self, server_cmd: list[str]):
        self.proc = subprocess.Popen(
            server_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            text=True,
            bufsize=1,
        )
        self._ids = itertools.count(1)

    def _rpc(self, method: str, params: dict | None = None) -> dict:
        msg: dict[str, Any] = {
            "jsonrpc": "2.0", "id": next(self._ids), "method": method,
        }
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["result"]

    def _notify(self, method: str) -> None:
        self.proc.stdin.write(json.dumps({
            "jsonrpc": "2.0", "method": method,
        }) + "\n")
        self.proc.stdin.flush()

    def start(self) -> list[dict]:
        self._rpc("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "capstone", "version": "0.1"},
        })
        self._notify("notifications/initialized")
        tools = self._rpc("tools/list")["tools"]
        return tools

    def call(self, tool_name: str, args: dict) -> str:
        result = self._rpc("tools/call", {"name": tool_name, "arguments": args})
        texts = [b["text"] for b in result.get("content", []) if b["type"] == "text"]
        return "\n".join(texts) if not result.get("isError") else f"ERROR: {texts}"

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=2)
        except Exception:
            self.proc.kill()


# =========================================================================
# 2. A2A client — a single `ask_pricing_agent` tool
# =========================================================================

def a2a_send(text: str) -> str:
    # 1. discover
    card = json.loads(urllib.request.urlopen(
        f"{A2A_URL}/.well-known/agent-card.json", timeout=5).read())
    rpc_url = next(
        i["url"] for i in card["supportedInterfaces"]
        if i["protocolBinding"] == "JSONRPC"
    )
    # 2. send
    body = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "SendMessage",
        "params": {"message": {
            "messageId": uuid.uuid4().hex,
            "role": "ROLE_USER",
            "parts": [{"text": text}],
        }},
    }).encode()
    req = urllib.request.Request(rpc_url, data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    reply = json.loads(urllib.request.urlopen(req, timeout=5).read())
    task = reply["result"]["task"]
    agent_msg = next(m for m in task["history"] if m["role"] == "ROLE_AGENT")
    return "".join(p["text"] for p in agent_msg["parts"])


# =========================================================================
# 3. Skills (Module 4 pattern, trimmed)
# =========================================================================

def load_skill_index() -> dict[str, dict]:
    idx = {}
    if not SKILLS_DIR.exists():
        return idx
    for d in sorted(SKILLS_DIR.iterdir()):
        sm = d / "SKILL.md"
        if not sm.exists():
            continue
        text = sm.read_text()
        _, fm, body = text.split("---", 2)
        meta = yaml.safe_load(fm)
        idx[meta["name"]] = {"description": meta["description"], "body": body.strip()}
    return idx


# =========================================================================
# 4. Critic subagent — just another Anthropic call with a strict prompt
# =========================================================================

def critic_review(draft: str) -> str:
    client = make_client()
    resp = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=(
            "You are a sharp but constructive critic. Given a draft review, "
            "point out the single most important weakness in 1-2 sentences "
            "and suggest a concrete fix. If the draft is already solid, say so."
        ),
        messages=[{"role": "user", "content": draft}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# =========================================================================
# 5. Tool registry — uniform interface over heterogeneous back-ends
# =========================================================================

@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    handler: Callable[[dict], str]

    def to_wire(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


def build_tools(mcp: McpBridge, mcp_tools: list[dict],
                skills: dict[str, dict]) -> list[Tool]:
    tools: list[Tool] = []

    # --- Skills ---------------------------------------------------------
    tools.append(Tool(
        name="read_skill",
        description=(
            "Load the full body of a named skill (a procedural playbook). "
            "Call this FIRST whenever a skill in the <available_skills> list "
            "matches the user's task."
        ),
        input_schema={
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        handler=lambda args: (
            skills[args["name"]]["body"]
            if args["name"] in skills
            else f"ERROR: no such skill {args['name']!r}"
        ),
    ))

    # --- MCP bridged tools ---------------------------------------------
    for t in mcp_tools:
        # Prefix names so they're obviously remote in the trace.
        local_name = f"mcp_{t['name']}"
        mcp_name = t["name"]
        tools.append(Tool(
            name=local_name,
            description=f"[via MCP] {t.get('description', '')}",
            input_schema=t["inputSchema"],
            handler=(lambda args, n=mcp_name: mcp.call(n, args)),
        ))

    # --- A2A peer -------------------------------------------------------
    tools.append(Tool(
        name="ask_pricing_agent",
        description=(
            "[via A2A] Ask the external Pricing Agent a question in plain "
            "English. Use for anything about pricing plans (Starter, Pro, "
            "Enterprise). Returns the peer agent's natural-language reply."
        ),
        input_schema={
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
        handler=lambda args: a2a_send(args["question"]),
    ))

    # --- Critic subagent ------------------------------------------------
    tools.append(Tool(
        name="critic_review",
        description=(
            "Ask an independent critic subagent to review your draft answer "
            "and point out weaknesses. Call this ONCE on your draft before "
            "returning the final answer to the user."
        ),
        input_schema={
            "type": "object",
            "properties": {"draft": {"type": "string"}},
            "required": ["draft"],
        },
        handler=lambda args: critic_review(args["draft"]),
    ))

    return tools


# =========================================================================
# 6. Agent loop (Module 2, tiny)
# =========================================================================

def run_agent(tools: list[Tool], skills: dict[str, dict], user: str) -> str:
    client = make_client()
    by_name = {t.name: t for t in tools}

    skill_lines = "\n".join(f"- {n}: {v['description']}" for n, v in skills.items())
    system = f"""You are a capstone engineering assistant.

<available_skills>
{skill_lines or "(none)"}
</available_skills>

<capabilities>
Some of your tools are local (e.g. read_skill, critic_review).
Some are bridged to external systems: mcp_* tools run against an MCP
server; ask_pricing_agent reaches a peer agent via A2A. Treat them
all the same at your level of abstraction — just tools.
</capabilities>

<procedure>
1. If a skill matches, read it FIRST.
2. Follow the skill's procedure exactly.
3. Before returning a final answer, call critic_review on your draft
   and incorporate its feedback in ONE revision.
</procedure>
"""

    messages = [{"role": "user", "content": user}]
    for step in range(MAX_ITERS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system,
            tools=[t.to_wire() for t in tools],
            messages=messages,
        )
        blocks = [b.model_dump() for b in resp.content]
        messages.append({"role": "assistant", "content": blocks})

        for b in blocks:
            if b["type"] == "text" and b["text"].strip():
                print(f"\n[assistant] {b['text']}")
            elif b["type"] == "tool_use":
                preview = json.dumps(b["input"])[:160]
                print(f"\n[tool_use] {b['name']}({preview})")

        if resp.stop_reason == "end_turn":
            return "".join(b["text"] for b in blocks if b["type"] == "text")
        if resp.stop_reason != "tool_use":
            raise RuntimeError(resp.stop_reason)

        results = []
        for b in blocks:
            if b["type"] == "tool_use":
                try:
                    out = by_name[b["name"]].handler(b["input"])
                    is_err = False
                except Exception as e:
                    out, is_err = f"{type(e).__name__}: {e}", True
                print(f"[tool_result] ({len(out)} chars, err={is_err})")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": b["id"],
                    "content": out,
                    "is_error": is_err,
                })
        messages.append({"role": "user", "content": results})

    raise RuntimeError(f"did not converge in {MAX_ITERS} steps")


# =========================================================================
# 7. Entry point
# =========================================================================

def main() -> None:
    print("=== starting MCP server (stdio subprocess) ===")
    mcp = McpBridge([sys.executable, str(MCP_SERVER)])
    try:
        mcp_tools = mcp.start()
        print(f"MCP tools: {[t['name'] for t in mcp_tools]}")

        skills = load_skill_index()
        print(f"Local skills: {list(skills)}")

        tools = build_tools(mcp, mcp_tools, skills)
        print(f"Tools exposed to LLM: {[t.name for t in tools]}")

        user = (
            "Review this Python function for correctness:\n\n"
            "    def add(a, b):\n"
            "        return a + b\n\n"
            "It's supposed to return the sum of a and b. Also, please find "
            "out what the Enterprise pricing plan includes so I can mention "
            "it in the PR description."
        )

        print("\n=========== USER PROMPT ===========")
        print(user)
        print("\n=========== RUN ===========")
        final = run_agent(tools, skills, user)
        print("\n=========== FINAL ANSWER ===========")
        print(final)
    finally:
        mcp.close()


if __name__ == "__main__":
    main()
