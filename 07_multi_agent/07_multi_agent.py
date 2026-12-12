"""
Module 7 — Multi-agent patterns, minimal Python.

Two demos in one file:

  demo_parallel_research()   orchestrator + N parallel research workers
  demo_critic_loop()         writer / critic one-round refinement

Both are pure orchestration on top of the Module 2 agent loop.
"""

from __future__ import annotations

import os

import asyncio
from dataclasses import dataclass

from anthropic import AsyncAnthropic

MODEL = os.environ.get(
    "CLAUDE_MODEL",
    "anthropic.claude-sonnet-5-5" if os.environ.get("LLM_PROVIDER") == "bedrock" else "claude-sonnet-5-5",
)


def make_client():
    """Anthropic API by default (ANTHROPIC_API_KEY); LLM_PROVIDER=bedrock uses
    Claude on Amazon Bedrock through the standard AWS credential chain."""
    if os.environ.get("LLM_PROVIDER") == "bedrock":
        from anthropic import AsyncAnthropicBedrockMantle
        return AsyncAnthropicBedrockMantle(aws_region=os.environ["AWS_REGION"])
    return AsyncAnthropic()


# --- A tiny agent harness (async, one-shot, no tools) --------------------

async def ask(client: AsyncAnthropic, *, system: str, user: str,
              max_tokens: int = 4096) -> str:
    """Single call, returns assistant text. No tool use in this demo."""
    resp = await client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# =========================================================================
# Demo 1: orchestrator + parallel research subagents
# =========================================================================

RESEARCHER_SYSTEM = """You are a research subagent.
You have been given exactly one narrow subtopic and a parent question.
Your job:
  1. Think briefly about the subtopic.
  2. Return a 4-6 sentence factual summary.
Do NOT preamble. Do NOT ask questions. Return only the summary.
"""

ORCHESTRATOR_SYSTEM = """You are a research orchestrator.
You have access to parallel research subagents; each subagent receives
ONE narrow subtopic and returns a short summary.

Your job:
  1. Decompose the user's question into 3 disjoint subtopics.
  2. (The runtime will dispatch them in parallel.)
  3. Receive the subagent summaries and synthesise ONE answer under
     150 words.
"""


@dataclass
class ResearchTask:
    subtopic: str


async def plan_subtopics(client: AsyncAnthropic, question: str) -> list[str]:
    """Ask the orchestrator for exactly 3 subtopics, one per line."""
    raw = await ask(
        client,
        system=(
            "You decompose research questions into exactly 3 disjoint, narrow "
            "subtopics. Return exactly 3 lines, each a single short phrase, "
            "no numbering, no prose around them."
        ),
        user=question,
        max_tokens=4096,
    )
    lines = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()]
    return lines[:3]


async def run_researcher(client: AsyncAnthropic, question: str,
                         subtopic: str) -> str:
    user = f"Parent question: {question}\n\nYour subtopic: {subtopic}"
    return await ask(client, system=RESEARCHER_SYSTEM, user=user)


async def synthesise(client: AsyncAnthropic, question: str,
                     summaries: list[tuple[str, str]]) -> str:
    bundled = "\n\n".join(f"## {t}\n{s}" for t, s in summaries)
    return await ask(
        client,
        system=ORCHESTRATOR_SYSTEM,
        user=(
            f"User question: {question}\n\n"
            f"Subagent summaries:\n{bundled}\n\n"
            "Now write the synthesised answer."
        ),
        max_tokens=4096,
    )


async def demo_parallel_research(question: str) -> None:
    print(f"\n=========== PARALLEL RESEARCH: {question!r} ===========")
    client = make_client()

    subtopics = await plan_subtopics(client, question)
    print(f"\n[orchestrator] subtopics: {subtopics}")

    # Fan out concurrently.
    summaries_raw = await asyncio.gather(*(
        run_researcher(client, question, s) for s in subtopics
    ))
    for t, s in zip(subtopics, summaries_raw):
        print(f"\n[researcher: {t}]\n{s}")

    final = await synthesise(client, question, list(zip(subtopics, summaries_raw)))
    print("\n[orchestrator final answer]")
    print(final)


# =========================================================================
# Demo 2: writer + critic one-round refinement
# =========================================================================

WRITER_SYSTEM = """You are a technical writer.
Produce the requested piece of writing. No meta-commentary."""

CRITIC_SYSTEM = """You are a sharp but constructive critic.
Given a piece of writing and its intended purpose, point out the
SINGLE most important weakness in 1-3 sentences and propose a fix.
Do not rewrite the piece; just critique."""


async def demo_critic_loop(prompt: str) -> None:
    print(f"\n=========== WRITER/CRITIC: {prompt!r} ===========")
    client = make_client()

    draft = await ask(client, system=WRITER_SYSTEM, user=prompt, max_tokens=4096)
    print("\n[writer draft]\n" + draft)

    critique = await ask(
        client,
        system=CRITIC_SYSTEM,
        user=f"Purpose: {prompt}\n\nDraft:\n{draft}",
        max_tokens=4096,
    )
    print("\n[critic]\n" + critique)

    revised = await ask(
        client,
        system=WRITER_SYSTEM,
        user=(
            f"Original prompt: {prompt}\n\n"
            f"Your previous draft:\n{draft}\n\n"
            f"Critique to address:\n{critique}\n\n"
            "Revise the piece ONCE, addressing the critique. Output the "
            "revised piece only."
        ),
        max_tokens=4096,
    )
    print("\n[writer revised]\n" + revised)


# =========================================================================

async def main() -> None:
    await demo_parallel_research(
        "What were the main drivers of transformer scaling from 2018 to 2024?"
    )
    await demo_critic_loop(
        "Write a 120-word executive summary explaining what MCP is to a "
        "non-technical product manager."
    )


if __name__ == "__main__":
    asyncio.run(main())
