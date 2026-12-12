[![CI](https://github.com/RYangData/llm-agents-from-first-principles/actions/workflows/ci.yml/badge.svg)](https://github.com/RYangData/llm-agents-from-first-principles/actions/workflows/ci.yml)

# LLM agents from first principles

A self-study curriculum that rebuilds LLM-agent fundamentals from the wire
format up, with no agent framework. Eight small modules, each a Markdown
explainer plus standalone Python: the raw `tool_use` round trip over HTTP, a
hand-written agent loop, file-based skills, MCP and A2A spoken as hand-built
JSON-RPC, an orchestrator with parallel workers, and a capstone that puts all of
it behind one tool interface.

## Quickstart (no API key needed)

Modules 5 and 6 use only the standard library and run fully offline:

```bash
git clone https://github.com/RYangData/llm-agents-from-first-principles.git
cd llm-agents-from-first-principles

python3 05_mcp/05_mcp_client.py          # spawns the MCP server, prints every JSON-RPC line

python3 06_a2a/06_a2a_server.py &        # A2A peer on 127.0.0.1:8000 (loopback only)
sleep 1
python3 06_a2a/06_a2a_client.py          # Agent Card -> SendMessage -> GetTask
kill %1
```

Output, trimmed from a real run:

```text
→ {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "add", "arguments": {"a": 2, "b": 40}}}
← {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "42"}], "isError": false}}
...
→ POST http://127.0.0.1:8000/a2a  method=SendMessage
State: TASK_STATE_COMPLETED
=== GetTask round-trip OK (t-aa39920e) ===
```

## Architecture

The capstone (`08_capstone/capstone.py`) wires every earlier module into one host.

```mermaid
flowchart LR
    U["user prompt"]:::human --> H["capstone.py host<br/>run_agent"]:::code
    H <-- "messages.create<br/>tools as JSON schema" --> LLM["Claude<br/>default claude-sonnet-5-5"]:::agent
    H -- "read_skill" --> SK[("08_capstone/skills/*/SKILL.md<br/>names and descriptions<br/>listed in the system prompt")]:::store
    H -- "mcp_add" --> MB["McpBridge<br/>JSON-RPC over stdio"]:::code
    MB --> MS["05_mcp_server.py<br/>subprocess"]:::code
    H -- "ask_pricing_agent" --> AC["a2a_send<br/>Agent Card, SendMessage"]:::code
    AC -- "HTTP 127.0.0.1:8000" --> AS["06_a2a_server.py<br/>fixed lookup table"]:::code
    H -- "critic_review" --> CR["critic subagent<br/>second messages.create"]:::agent
    H --> F["final answer"]:::human

    classDef code fill:#e6f4f1,stroke:#0f766e,color:#15171c;
    classDef agent fill:#fdf1e3,stroke:#b45309,color:#15171c;
    classDef store fill:#eef1f5,stroke:#475569,color:#15171c;
    classDef human fill:#e8eefc,stroke:#1d4ed8,color:#15171c;
```

The model only ever sees function calls; the host turns each one into a skill
read, an MCP `tools/call` to a stdio subprocess, an A2A `SendMessage` over
loopback HTTP, or a second model call for the critic. Skills use progressive
disclosure: only names and descriptions go into the system prompt, and the full
`SKILL.md` body arrives when the model calls `read_skill`. The A2A peer answers
from a fixed lookup table, so the only model calls are the agent and the critic.

## Workflow: the agent loop

`run_agent` in `08_capstone/capstone.py`; module 2 runs the same loop with
`MAX_ITERS = 15`.

```mermaid
flowchart TD
    S["start: MCP handshake,<br/>tools/list, build_tools"]:::code --> C["messages.create<br/>system + tools + messages"]:::agent
    C --> R{"stop_reason?"}:::code
    R -- "end_turn" --> F["return text blocks<br/>as final answer"]:::human
    R -- "other, e.g. max_tokens" --> X["raise RuntimeError"]:::code
    R -- "tool_use" --> T["for each tool_use block:<br/>by_name[name].handler(input)"]:::code
    T --> K{"tool name?"}:::code
    K -- "mcp_*" --> M["McpBridge.call<br/>tools/call over stdio"]:::code
    K -- "ask_pricing_agent" --> A["a2a_send<br/>card, then SendMessage"]:::code
    K -- "read_skill" --> SK["SKILL.md body,<br/>or 'ERROR: no such skill'"]:::store
    K -- "critic_review" --> CR["critic subagent call"]:::agent
    K -- "not registered: KeyError" --> ER
    M --> E{"handler raised?"}:::code
    A --> E
    SK --> E
    CR --> E
    E -- "no" --> OK["tool_result, is_error false"]:::code
    E -- "yes: JSON-RPC error,<br/>HTTP or parse failure" --> ER["tool_result, is_error true<br/>ExceptionType: message"]:::code
    OK --> AP["append all results<br/>as one user turn"]:::code
    ER --> AP
    AP --> N{"step < MAX_ITERS = 20?"}:::code
    N -- "yes" --> C
    N -- "no" --> NC["raise RuntimeError:<br/>did not converge in 20 steps"]:::code

    classDef code fill:#e6f4f1,stroke:#0f766e,color:#15171c;
    classDef agent fill:#fdf1e3,stroke:#b45309,color:#15171c;
    classDef store fill:#eef1f5,stroke:#475569,color:#15171c;
    classDef human fill:#e8eefc,stroke:#1d4ed8,color:#15171c;
```

A tool failure does not end the run: any exception from a handler becomes a
`tool_result` with `is_error: true`, and the model sees the error text on its
next turn. Soft failures are returned as ordinary text instead: an unknown
skill name, or an MCP result with `isError: true`, comes back as an `ERROR: ...`
string with `is_error: false`. The loop stops only on `end_turn`, on any other
stop reason such as `max_tokens` (raised, not retried), or after 20 model calls.

## Modules

| # | Folder | What it builds | Runs offline? |
|---|---|---|---|
| 1 | [`01_function_calling/`](01_function_calling/) | The Messages API `tool_use` → `tool_result` round trip over plain HTTP, no SDK | no, needs `ANTHROPIC_API_KEY` |
| 2 | [`02_agent_loop/`](02_agent_loop/) | A tool registry and the `while stop_reason == "tool_use"` loop, with the SDK | no |
| 3 | [`03_prompting/`](03_prompting/) | System prompts, tool descriptions and reasoning prompts, run as bad-vs-good pairs | no |
| 4 | [`04_skills/`](04_skills/) | File-based skills with progressive disclosure: three example skills and a loader | no |
| 5 | [`05_mcp/`](05_mcp/) | An MCP client and server (spec `2025-06-18`) over stdio: handshake, tools, resources | yes |
| 6 | [`06_a2a/`](06_a2a/) | An A2A server and client over HTTP: Agent Card, `SendMessage`, `GetTask` | yes |
| 7 | [`07_multi_agent/`](07_multi_agent/) | An orchestrator with async fan-out to workers, then a critic pass | no |
| 8 | [`08_capstone/`](08_capstone/) | One agent using a skill, an MCP server, an A2A peer and a critic subagent | no |

Each explainer ends with a short self-check. Read in order for the story, or
start at [`08_capstone/08_capstone.md`](08_capstone/08_capstone.md) and work
backwards.

## Running the model-backed modules

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # anthropic SDK and pyyaml
export ANTHROPIC_API_KEY=...             # see .env.example

python 02_agent_loop/02_agent_loop.py
python 06_a2a/06_a2a_server.py &         # the capstone expects the A2A peer to be running
python 08_capstone/capstone.py
```

Configuration is by environment variable only:

- `ANTHROPIC_API_KEY`: the default provider, used by every module that calls a model.
- `CLAUDE_MODEL`: model override; default `claude-sonnet-5-5`.
- `LLM_PROVIDER=bedrock` with `AWS_REGION` (and `AWS_PROFILE` or any standard AWS
  credentials): calls Claude on Amazon Bedrock instead. Applies to the SDK
  modules (2–4, 7, 8). Module 1 stays on the Anthropic API because its point is
  the raw HTTP request.

## Key decisions

- **No frameworks and no protocol SDKs.** Module 1 is raw HTTP; modules 5 and 6
  build every JSON-RPC message by hand and print it. The `mcp` and A2A SDKs were
  left out on purpose, because they would hide the exact messages these modules
  exist to show. The only dependencies are the `anthropic` SDK (from module 2)
  and `pyyaml` for the skill loader.
- **Remote capabilities become plain tools.** The capstone does not teach the
  model MCP or A2A. The host wraps each MCP tool, the A2A peer and the critic
  subagent as an ordinary function the model can call, so the model's interface
  stays one thing: function calling.
- **Every module stands alone.** There is no shared package, so any file can be
  read and run on its own. The cost is a small `make_client()` repeated in the
  five SDK modules.

## Testing

[CI](.github/workflows/ci.yml) runs on every push and pull request to `main`,
with no secrets and no network beyond loopback:

1. `pip install -r requirements.txt`.
2. `python -m compileall` over all eight module folders.
3. Imports every module file: dependencies resolve and nothing calls a model at
   import time.
4. Runs the module 5 MCP demo and checks that `tools/call add(2, 40)` returns `42`.
5. Starts the module 6 A2A server on `127.0.0.1:8000`, runs the client, checks
   the `GetTask` round trip, then stops the server.

The same steps pass from a fresh clone in a clean environment on Python 3.12.

## Status

Modules 1–4, 7 and 8 have not been run against a live model in this version.
They now use a configurable model (default `claude-sonnet-5-5`) with
`max_tokens` raised to 4096 so adaptive thinking has room. CI shows they compile
and import; their model output has not been checked. The Bedrock path has not
been exercised.

## Limits and next steps

- The MCP and A2A code covers the happy path of each spec: no streaming, push
  notifications, auth or task cancellation. The capstone bridges MCP tools, not
  MCP resources.
- The A2A peer answers from a fixed lookup table, not a model, so module 6
  exercises the protocol rather than agent behaviour.
- Next: a recorded-response test of the agent loop so modules 2 and 8 can run in
  CI without a key, and a check of module 6 against the current A2A spec.

## Sources

- Module 4's notes are my own summary of Anthropic's
  [*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf),
  which is the authoritative reference.
- MCP: https://modelcontextprotocol.io/specification/2025-06-18
- A2A: https://a2a-protocol.org/latest/specification/
- Anthropic Messages API: https://docs.anthropic.com/en/api/messages

## Licence

MIT, see [LICENSE](LICENSE).
