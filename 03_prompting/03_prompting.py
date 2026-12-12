"""
Module 3 — Prompting for agents.

Same tools, same question, two prompt configurations. Run it and
watch the difference in tool choice and final output quality.
"""

from __future__ import annotations

import os

import json
from dataclasses import dataclass
from typing import Callable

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
MAX_ITERS = 8


# --- Two overlapping tools; the model must pick the right one ------------

# Scenario: we have a "search_docs" tool (for internal docs) and a
# "web_search" tool (for the public web). A BAD description makes them
# look interchangeable. A GOOD description makes the distinction sharp.

BAD_TOOLS = [
    {
        "name": "search_docs",
        "description": "Search docs.",
        "input_schema": {
            "type": "object",
            "properties": {"q": {"type": "string"}},
            "required": ["q"],
        },
    },
    {
        "name": "web_search",
        "description": "Search the web.",
        "input_schema": {
            "type": "object",
            "properties": {"q": {"type": "string"}},
            "required": ["q"],
        },
    },
]

GOOD_TOOLS = [
    {
        "name": "search_docs",
        "description": (
            "Search ACMECorp's INTERNAL engineering documentation: runbooks, "
            "architecture docs, on-call guides. Use this FIRST for any question "
            "about our internal systems, services, or processes. Do NOT use "
            "for public technical information (e.g. language syntax, public "
            "APIs, third-party libraries)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "q": {
                    "type": "string",
                    "description": (
                        "Keywords or a natural-language query. Prefer specific "
                        "service names if you know them."
                    ),
                }
            },
            "required": ["q"],
        },
    },
    {
        "name": "web_search",
        "description": (
            "Search the PUBLIC internet. Use for general programming questions, "
            "third-party library docs, or anything that is NOT internal to "
            "ACMECorp. Do NOT use for internal runbooks or architecture — "
            "prefer search_docs for those."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "q": {
                    "type": "string",
                    "description": "A web search query.",
                }
            },
            "required": ["q"],
        },
    },
]


def run_tool(name: str, args: dict) -> str:
    """Deterministic fake results so the two runs are comparable."""
    if name == "search_docs":
        return (
            "[internal] runbook:payments-oncall — When the payments service "
            "returns 5xx, check the `payments-api` deployment in us-east-1. "
            "Common cause: stale DB connection pool. Restart via `kubectl "
            "rollout restart deploy/payments-api -n payments`."
        )
    if name == "web_search":
        return (
            "[web] Stack Overflow: 'How to restart a Kubernetes deployment' — "
            "use `kubectl rollout restart`. Generic advice, not ACMECorp-specific."
        )
    return f"ERROR: unknown tool {name}"


# --- Prompts --------------------------------------------------------------

BAD_SYSTEM = "You are a helpful assistant."

GOOD_SYSTEM = """<role>
You are ACMECorp's on-call engineering assistant.
</role>

<capabilities>
You can search our internal engineering docs and the public web.
</capabilities>

<procedure>
1. For questions about ACMECorp systems, services, or operations,
   ALWAYS call search_docs FIRST. Our internal docs are authoritative.
2. Only fall back to web_search if search_docs yields nothing
   relevant, or the question is clearly not ACMECorp-specific.
3. When you answer, cite which tool you used.
</procedure>

<output_format>
Final answer: one short paragraph with the action to take, followed by
a one-line `Source:` citation.
</output_format>
"""


# --- Agent loop (same as module 2, trimmed) -------------------------------

def run(label: str, system: str, tools: list[dict], user: str) -> None:
    print(f"\n\n========== {label} ==========")
    client = make_client()
    messages = [{"role": "user", "content": user}]

    for step in range(MAX_ITERS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system,
            tools=tools,
            messages=messages,
        )
        blocks = [b.model_dump() for b in resp.content]
        messages.append({"role": "assistant", "content": blocks})

        for b in blocks:
            if b["type"] == "text" and b["text"].strip():
                print(f"[assistant text] {b['text'][:240]}")
            elif b["type"] == "tool_use":
                print(f"[tool_use] {b['name']}({json.dumps(b['input'])})")

        if resp.stop_reason == "end_turn":
            return
        if resp.stop_reason != "tool_use":
            print(f"[unexpected stop_reason] {resp.stop_reason}")
            return

        results = []
        for b in blocks:
            if b["type"] == "tool_use":
                out = run_tool(b["name"], b["input"])
                print(f"[tool_result] {out[:120]}...")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": b["id"],
                    "content": out,
                })
        messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    question = (
        "The payments service is returning 5xx errors. What should I do?"
    )
    run("BAD prompt + BAD tool descriptions", BAD_SYSTEM, BAD_TOOLS, question)
    run("GOOD prompt + GOOD tool descriptions", GOOD_SYSTEM, GOOD_TOOLS, question)
