"""
Module 1 — Function calling from first principles.

No SDK. Raw HTTPS. The point is to show what flies across the wire.

Flow:
  1. Send user question + tool definitions.
  2. Model returns stop_reason='tool_use' with a tool_use block.
  3. We run the tool locally.
  4. Send the tool_result back.
  5. Model returns stop_reason='end_turn' with the final answer.
"""

import json
import os
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")  # raw HTTP: Anthropic API only


# --- Step 0: define a tool ------------------------------------------------

TOOLS = [
    {
        "name": "get_weather",
        "description": (
            "Returns current weather for a named city. "
            "Use when the user asks about weather, temperature, or what to wear."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name, e.g. 'Paris' or 'Tokyo'.",
                },
            },
            "required": ["city"],
        },
    },
]


def run_tool(name: str, args: dict) -> str:
    """The *client-side* tool implementation. The model never runs this."""
    if name == "get_weather":
        # Pretend we called a weather API. In real life this would be a request.
        return f"{args['city']}: 18°C, partly cloudy, wind 6 km/h W."
    raise ValueError(f"unknown tool: {name}")


# --- Step 1: raw HTTP call ------------------------------------------------

def call_api(messages: list[dict]) -> dict:
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 4096,
        "tools": TOOLS,
        "messages": messages,
    }).encode()

    req = urllib.request.Request(
        API_URL,
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def pretty(label: str, obj) -> None:
    print(f"\n=== {label} ===")
    print(json.dumps(obj, indent=2))


# --- Step 2: the two-turn dance -------------------------------------------

def main() -> None:
    messages = [
        {"role": "user", "content": "What's the weather in Paris? Should I take a jacket?"},
    ]
    pretty("REQUEST 1 — messages", messages)

    first = call_api(messages)
    pretty("RESPONSE 1 — raw", first)

    # Expected: stop_reason == "tool_use", content contains a tool_use block.
    assert first["stop_reason"] == "tool_use", first["stop_reason"]

    # Echo the assistant turn back into history verbatim. The API is stateless;
    # we must send every prior block on the next call.
    messages.append({"role": "assistant", "content": first["content"]})

    # Run every tool_use block the model emitted, in order.
    tool_results = []
    for block in first["content"]:
        if block["type"] == "tool_use":
            output = run_tool(block["name"], block["input"])
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block["id"],
                "content": output,
            })

    # tool_results go back as a SINGLE user message with a list of blocks.
    messages.append({"role": "user", "content": tool_results})
    pretty("REQUEST 2 — messages", messages)

    second = call_api(messages)
    pretty("RESPONSE 2 — raw", second)

    assert second["stop_reason"] == "end_turn", second["stop_reason"]

    final_text = "".join(
        b["text"] for b in second["content"] if b["type"] == "text"
    )
    print("\n=== FINAL ANSWER ===")
    print(final_text)


if __name__ == "__main__":
    main()
