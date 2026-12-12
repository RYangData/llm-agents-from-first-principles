"""
Module 4 — Skills with progressive disclosure.

Demonstrates the two-phase pattern:
  1. Index phase: system prompt lists every skill's (name, description).
  2. Activation phase: agent calls read_skill(name) to pull the body.

Skills live as plain files under ./skills/. No framework.
"""

from __future__ import annotations

import os

import json
from pathlib import Path
from typing import Any

import yaml  # pip install pyyaml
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
MAX_ITERS = 10
SKILLS_DIR = Path(__file__).parent / "skills"


# --- Skill discovery ------------------------------------------------------

def load_skill_index() -> list[dict]:
    """Return [{name, description, path}] for every skill on disk."""
    index = []
    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        text = skill_md.read_text()
        # Split frontmatter
        _, fm, body = text.split("---", 2)
        meta = yaml.safe_load(fm)
        index.append({
            "name": meta["name"],
            "description": meta["description"],
            "body": body.strip(),
            "dir": skill_dir,
        })
    return index


# --- Tools: read_skill + read_skill_file ---------------------------------

SKILLS = load_skill_index()
BY_NAME = {s["name"]: s for s in SKILLS}


def tool_read_skill(args: dict) -> str:
    name = args["name"]
    if name not in BY_NAME:
        return f"ERROR: no such skill {name!r}. Available: {list(BY_NAME)}"
    return BY_NAME[name]["body"]


def tool_read_skill_file(args: dict) -> str:
    skill = BY_NAME.get(args["skill"])
    if not skill:
        return f"ERROR: no such skill {args['skill']!r}"
    path = skill["dir"] / args["filename"]
    if not path.is_file():
        return f"ERROR: no such file in skill: {args['filename']!r}"
    return path.read_text()


TOOLS = [
    {
        "name": "read_skill",
        "description": (
            "Load the full procedure for one of the available skills. "
            "Call this BEFORE starting work whenever a skill matches the "
            "user's task. The returned body may reference files you can "
            "then load with read_skill_file."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "read_skill_file",
        "description": (
            "Load a resource file (template, reference, script) that a "
            "loaded skill refers to."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "skill": {"type": "string"},
                "filename": {"type": "string"},
            },
            "required": ["skill", "filename"],
        },
    },
]

HANDLERS = {
    "read_skill": tool_read_skill,
    "read_skill_file": tool_read_skill_file,
}


# --- System prompt: the skill INDEX only, not the bodies -----------------

def build_system_prompt() -> str:
    index_lines = [
        f"- {s['name']}: {s['description']}" for s in SKILLS
    ]
    return f"""You are a senior engineering assistant.

<available_skills>
Each skill is a playbook you can load on demand. Read a skill whenever
its description matches the user's task. DO NOT guess procedures —
load the relevant skill and follow it.

{chr(10).join(index_lines)}
</available_skills>

<procedure>
1. Identify which skill (if any) is relevant to the user's task.
2. Call read_skill to load its body.
3. Follow the procedure exactly, using read_skill_file when the skill
   tells you to consult a template or reference.
4. Produce the deliverable requested by the skill's "Output format".
</procedure>
"""


# --- Agent loop -----------------------------------------------------------

def run(user_prompt: str) -> None:
    client = make_client()
    messages = [{"role": "user", "content": user_prompt}]
    system = build_system_prompt()
    print("=== SYSTEM PROMPT ===")
    print(system)

    for step in range(MAX_ITERS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system,
            tools=TOOLS,
            messages=messages,
        )
        blocks = [b.model_dump() for b in resp.content]
        messages.append({"role": "assistant", "content": blocks})

        for b in blocks:
            if b["type"] == "text" and b["text"].strip():
                print(f"\n[assistant] {b['text']}")
            elif b["type"] == "tool_use":
                print(f"\n[tool_use] {b['name']}({json.dumps(b['input'])})")

        if resp.stop_reason == "end_turn":
            return
        if resp.stop_reason != "tool_use":
            raise RuntimeError(resp.stop_reason)

        results = []
        for b in blocks:
            if b["type"] == "tool_use":
                out = HANDLERS[b["name"]](b["input"])
                print(f"[tool_result for {b['name']}] ({len(out)} chars)")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": b["id"],
                    "content": out,
                })
        messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    run(
        "Please draft a migration that adds a nullable `deleted_at` "
        "TIMESTAMP column to the `users` table."
    )
