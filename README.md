# LLM agents from first principles

A self-study curriculum that rebuilds LLM-agent fundamentals from the wire
format up: eight small, runnable modules, each a Markdown explainer plus one
standalone Python file (or a client/server pair for the protocol modules). No
agent framework anywhere: you see the raw `tool_use` round trip, write the agent
loop yourself, load skills from disk, and speak MCP and A2A as hand-written
JSON-RPC, before putting it all together in one agent.

## Modules

| # | Folder | Covers | Main file | Needs a model key? |
|---|---|---|---|---|
| 1 | [`01_function_calling/`](01_function_calling/) | The raw Messages API `tool_use` → `tool_result` round trip over plain HTTP | `01_function_calling.py` | yes |
| 2 | [`02_agent_loop/`](02_agent_loop/) | A tool registry and the `while stop_reason == "tool_use"` loop, with the SDK | `02_agent_loop.py` | yes |
| 3 | [`03_prompting/`](03_prompting/) | System prompts, tool descriptions and reasoning prompts, as a bad-vs-good comparison run | `03_prompting.py` | yes |
| 4 | [`04_skills/`](04_skills/) | File-based skills and progressive disclosure, with three example skills and a loader | `04_skills.py`, `skills/*/SKILL.md` | yes |
| 5 | [`05_mcp/`](05_mcp/) | The MCP wire format (spec `2025-06-18`) over stdio | `05_mcp_client.py` + `05_mcp_server.py` | no |
| 6 | [`06_a2a/`](06_a2a/) | The A2A wire format over HTTP: Agent Card, `SendMessage`, `GetTask` | `06_a2a_server.py` + `06_a2a_client.py` | no |
| 7 | [`07_multi_agent/`](07_multi_agent/) | Orchestrator and workers with async fan-out, plus a critic pass | `07_multi_agent.py` | yes |
| 8 | [`08_capstone/`](08_capstone/) | All of it in one agent: a skill, an MCP server and an A2A peer behind one tool interface | `capstone.py` | yes |

Each explainer ends with a short self-check. Read in order for the story, or
start at `08_capstone/08_capstone.md` and work backwards.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...          # see .env.example for the other settings
```

Model access is set by environment variables:

- `ANTHROPIC_API_KEY`: the default path, used by every module that calls a model.
- `CLAUDE_MODEL`: model override; default `claude-sonnet-5-5`.
- `LLM_PROVIDER=bedrock` (with `AWS_REGION`, and `AWS_PROFILE` or any other
  standard AWS credentials): calls Claude on Amazon Bedrock instead. Works for the
  SDK modules (2–4, 7, 8). Module 1 stays on the Anthropic API, because its point
  is the raw HTTP request.

## Running the capstone

```bash
python 06_a2a/06_a2a_server.py        # terminal 1: a local A2A peer on 127.0.0.1:8000
python 08_capstone/capstone.py        # terminal 2
```

It prints every hop: skill load, MCP handshake, tool calls, the A2A round trip,
the critic subagent and the final answer.

## Design choices

- **Standard library first.** The only dependencies are the official `anthropic`
  SDK (from module 2) and `pyyaml` for the skill loader.
- **Protocols in the open.** Module 1 is raw HTTP; modules 5 and 6 build
  JSON-RPC messages by hand, so every byte is visible.
- **Modules stand alone.** Each file runs on its own; there is no shared package.

## What has been run

- Modules 5 and 6 run offline, with no key; both completed their round trips here.
- Every Python file compiles.
- The model-calling modules now use a configurable model (default
  `claude-sonnet-5-5`, previously pinned to `claude-sonnet-4-6`) with a larger
  `max_tokens` to leave room for thinking. They have not been run against a live
  model in this version.

## Sources

- Module 4's notes are my own summary of Anthropic's
  [*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf),
  which is the authoritative reference.
- MCP: https://modelcontextprotocol.io/specification/2025-06-18
- A2A: https://a2a-protocol.org/latest/specification/
- Anthropic Messages API: https://docs.anthropic.com/en/api/messages

## Licence

MIT, see [LICENSE](LICENSE).
