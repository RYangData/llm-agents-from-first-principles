"""
Module 2 — The agent loop.

A tool registry + a while loop. That's the whole agent.

We give the model three filesystem tools and ask it an open-ended
question. Watch the trace — it decides when to call what, without
any branching logic on our side.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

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
MAX_ITERS = 15


# --- Tool registry --------------------------------------------------------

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


def _list_files(args: dict) -> str:
    root = Path(args.get("path", ".")).resolve()
    if not root.exists():
        return f"ERROR: path does not exist: {root}"
    entries = []
    for p in sorted(root.iterdir()):
        kind = "dir" if p.is_dir() else "file"
        entries.append(f"{kind}\t{p.name}")
    return "\n".join(entries) or "(empty)"


def _read_file(args: dict) -> str:
    p = Path(args["path"]).resolve()
    if not p.is_file():
        return f"ERROR: not a file: {p}"
    # Keep the demo safe/cheap.
    return p.read_text(errors="replace")[:4000]


def _word_count(args: dict) -> str:
    return str(len(args["text"].split()))


TOOLS: list[Tool] = [
    Tool(
        name="list_files",
        description="List files and directories at a given path. Defaults to '.'.",
        input_schema={
            "type": "object",
            "properties": {"path": {"type": "string"}},
        },
        handler=_list_files,
    ),
    Tool(
        name="read_file",
        description="Read the contents of a text file at the given path.",
        input_schema={
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
        handler=_read_file,
    ),
    Tool(
        name="word_count",
        description="Return the number of whitespace-separated words in `text`.",
        input_schema={
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
        handler=_word_count,
    ),
]

TOOL_BY_NAME = {t.name: t for t in TOOLS}


# --- Loop -----------------------------------------------------------------

def run_agent(user_prompt: str, system: str | None = None) -> str:
    client = make_client()
    messages: list[dict] = [{"role": "user", "content": user_prompt}]

    for step in range(MAX_ITERS):
        print(f"\n--- step {step} → calling model ---")
        resp = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system or "",
            tools=[t.to_wire() for t in TOOLS],
            messages=messages,
        )
        print(f"stop_reason={resp.stop_reason}")

        # Echo the assistant turn back verbatim. model_dump() gives us
        # plain dicts that are already in the wire format.
        assistant_blocks = [b.model_dump() for b in resp.content]
        messages.append({"role": "assistant", "content": assistant_blocks})

        if resp.stop_reason == "end_turn":
            return "".join(b["text"] for b in assistant_blocks if b["type"] == "text")

        if resp.stop_reason != "tool_use":
            raise RuntimeError(f"unexpected stop_reason: {resp.stop_reason}")

        tool_results = []
        for block in assistant_blocks:
            if block["type"] != "tool_use":
                continue
            name, args, tid = block["name"], block["input"], block["id"]
            print(f"  → tool_use: {name}({json.dumps(args)[:120]})")
            try:
                output = TOOL_BY_NAME[name].handler(args)
                is_error = False
            except Exception as e:  # return errors as tool_result, don't crash
                output, is_error = f"{type(e).__name__}: {e}", True
            print(f"    ← result ({len(output)} chars, is_error={is_error})")
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tid,
                "content": output,
                "is_error": is_error,
            })

        messages.append({"role": "user", "content": tool_results})

    raise RuntimeError(f"agent did not converge in {MAX_ITERS} steps")


# --- Demo -----------------------------------------------------------------

if __name__ == "__main__":
    os.chdir(Path(__file__).parent.parent)  # walk from the curriculum root
    answer = run_agent(
        user_prompt=(
            "Look in the current directory. List what's there, then open the "
            "README of module 1 if it exists, count its words, and tell me "
            "briefly what module 1 is about."
        ),
        system=(
            "You are a careful code explorer. Use the filesystem tools to "
            "ground every claim in the actual files. Prefer reading a file "
            "over guessing. Keep final answers under 80 words."
        ),
    )
    print("\n=== FINAL ANSWER ===")
    print(answer)
