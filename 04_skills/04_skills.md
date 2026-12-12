# Module 4 — Skills

> A tool is a *verb* the model can execute. A skill is a *playbook* the
> model can read. Both extend an agent, but they solve different
> problems and have very different failure modes.
>
> This module is **self-contained.** You don't need modules 1–3 or
> 5–8 to work through it — just an Anthropic API key and the
> `anthropic` Python SDK.

---

## What you'll learn

By the end of this module you'll be able to:

1. Explain what a skill is and how it differs from a tool, a system
   prompt, and an MCP server.
2. Write a well-formed `SKILL.md` with a YAML frontmatter that
   Claude will actually trigger on.
3. Design the three-level progressive-disclosure structure
   (frontmatter → body → referenced files) so your skills don't blow
   the context window.
4. Test a skill for triggering, function, and performance vs
   baseline.
5. Distribute skills via Claude.ai, Claude Code, and the Messages
   API — and know when each surface is appropriate.
6. Debug the six most common failure modes (won't upload, won't
   trigger, triggers too often, MCP calls fail, instructions not
   followed, context bloat).
7. Recognise the five workflow patterns that work in practice
   (sequential orchestration, multi-MCP coordination, iterative
   refinement, context-aware tool selection, domain-specific
   intelligence).

## Structure

This module is split into six short sub-modules. Read them in order
for the narrative; jump around for refresher.

| # | File | Covers |
|---|------|--------|
| 4.1 | [`01_fundamentals.md`](01_fundamentals.md) | What a skill is, folder layout, three-level disclosure, skills vs tools vs prompts vs MCP |
| 4.2 | [`02_planning_and_design.md`](02_planning_and_design.md) | Use cases, three skill categories, the YAML frontmatter, writing effective instructions |
| 4.3 | [`03_testing_and_iteration.md`](03_testing_and_iteration.md) | Triggering tests, functional tests, performance comparison, the `skill-creator` skill |
| 4.4 | [`04_distribution_and_sharing.md`](04_distribution_and_sharing.md) | Claude.ai, Claude Code, and the API as distribution surfaces; the Agent Skills open standard |
| 4.5 | [`05_patterns_and_troubleshooting.md`](05_patterns_and_troubleshooting.md) | Five workflow patterns; triage for every common failure mode |
| 4.6 | [`06_reference.md`](06_reference.md) | Quick checklist, frontmatter reference, further reading |

Plus a runnable demo:

- [`04_skills.py`](04_skills.py) — a ~50-line pure-SDK agent loop that
  loads a skill index, exposes `read_skill` and `read_skill_file`
  tools, and lets Claude pick and follow the right skill for your
  prompt. Reads skills from the [`skills/`](skills/) directory.

## Prerequisites (self-contained setup)

```bash
python -m venv .venv && source .venv/bin/activate
pip install anthropic pyyaml
export ANTHROPIC_API_KEY=sk-...
```

That's it. Everything else in this module is standalone markdown +
one runnable Python file.

## Run the demo

```bash
cd 04_skills
python 04_skills.py
```

The script:

1. Walks `skills/` and builds the index (`name` + `description`
   only).
2. Puts the index into the system prompt.
3. Exposes `read_skill(name)` and `read_skill_file(skill, filename)`
   as Anthropic function-calling tools.
4. Sends a user prompt that should trigger one of the skills.
5. Prints every tool call so you can see progressive disclosure
   happen: the agent first loads the index, then the `SKILL.md`
   body, then (if needed) a referenced file.

Three example skills ship with the module to exercise all three
levels:

- `skills/sql-migrations/` — uses a `template.sql` asset (level 3).
- `skills/git-bisect/` — no external files, body only (level 2).
- `skills/code-review/` — uses both a `references/checklist.md` and
  a `scripts/lint.sh` (level 3 with two resource types).

## Reading order if you're short on time

- **15 minutes:** Sub-module 4.1 (fundamentals) + run the demo.
- **45 minutes:** 4.1 + 4.2 (planning) + 4.5 (patterns) + demo.
- **Full pass:** 4.1 → 4.6 in order, with the demo after 4.1.

## Self-check

- What are the three levels of progressive disclosure in a skill,
  and when is each loaded?
- Your skill never triggers. What's the single most likely cause, and
  how do you debug it?
- Why is `name: My Cool Skill` rejected? Why is XML forbidden in
  frontmatter?
- When would you reach for a skill instead of an MCP server? Instead
  of a system prompt?
- Sketch the folder layout for a skill that wraps a Linear MCP
  server with a "sprint planning" workflow and embeds a task
  template.

If you can answer these from memory after reading the sub-modules,
you're done.

## Source

These notes are my own summary, written in my own words with my own
examples, of Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf).
The guide is the authoritative reference; read it for the details and
for anything that has changed since these notes were written.
