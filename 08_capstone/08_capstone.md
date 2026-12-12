# Module 8 — Capstone

> One orchestrator agent that uses every layer in the stack.

---

## 1. What the capstone shows

A single orchestrator agent that:

1. **Runs the Module-2 agent loop** — native function calling, SDK.
2. **Loads a skill** (Module 4) to pick up domain procedures.
3. **Connects to an MCP server** (Module 5) as a subprocess and
   exposes its tools to the LLM as native tools.
4. **Delegates to an A2A peer** (Module 6) as a *tool* the LLM can
   call.
5. **Spawns a critic subagent** (Module 7) before returning the final
   answer.

Flowchart:

```
 user
  │
  ▼
┌─────────────────── ORCHESTRATOR (LLM agent loop) ───────────────────┐
│                                                                     │
│  system prompt: skill index                                         │
│                                                                     │
│  tools exposed to the model:                                        │
│    - read_skill                      (from Module 4)                │
│    - mcp.add                         (bridged from MCP server)      │
│    - mcp.read_readme                 (bridged from MCP resource)    │
│    - ask_pricing_agent               (bridged to A2A peer)          │
│    - critic_review                   (spawns subagent)              │
│                                                                     │
│  loop: user → model → tool_use → tool_result → … → final text       │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
     │                   │                     │
     ▼                   ▼                     ▼
 MCP server          A2A peer              critic subagent
 (05_mcp_server)    (06_a2a_server)        (in-process async call)
```

## 2. The crucial architectural point

The LLM **only ever speaks function calling**. MCP and A2A are
invisible to it. The orchestrator bridges each remote capability into
a local tool whose description explains what it does.

This is how every real agent host is built. The LLM's tool interface
is the lingua franca; MCP, A2A, subagent spawning, filesystem APIs —
all of these are just things the *host* translates to and from that
interface.

## 3. Pre-flight: dependencies and processes

The capstone expects:

- `ANTHROPIC_API_KEY` exported.
- `pyyaml` installed (for the skill loader).
- The Module-6 A2A server running on `127.0.0.1:8000`. The capstone
  script will `subprocess.Popen` it for you if you pass `--spawn-a2a`.
  Otherwise start it by hand in another terminal.
- The Module-5 MCP server path is imported relatively; no separate
  launch needed — the capstone spawns it as a subprocess.

## 4. File layout

```
08_capstone/
  08_capstone.md
  capstone.py            ← the orchestrator
  skills/
    code-review/
      SKILL.md           ← minimal code-review playbook
```

## 5. What each piece demonstrates

- **`McpBridge`** — wraps the MCP stdio client and auto-converts every
  MCP tool to an Anthropic-format tool definition. When the model
  calls `mcp_add`, the bridge routes it to `tools/call` on the server.
- **`A2AClientTool`** — one tool, `ask_pricing_agent`, that wraps a
  full A2A `SendMessage` round-trip.
- **`read_skill`** — verbatim from Module 4.
- **`critic_review`** — a tool whose handler spawns another LLM call
  with a different system prompt.
- **Agent loop** — same loop as Module 2, just with a bigger tool
  registry.

## 6. The takeaway

When someone asks "what is the architecture of a Claude Code–style
agent host?", the answer is exactly what the capstone shows:

> A single LLM loop whose tool interface is the only contract the
> model sees. Everything else — MCP servers, A2A peers, skills,
> subagents — is the *host* translating external primitives into that
> one interface. The elegance is in how identical the LLM's view is
> regardless of whether the capability is local, remote, or another
> agent entirely.

## 7. Run it

```bash
# Terminal 1: launch the A2A peer (Module 6 server)
python ../06_a2a/06_a2a_server.py

# Terminal 2: run the capstone
python capstone.py
```

The script asks the orchestrator to:

> "Review this Python function for correctness. It should return the
> sum of a and b. Also look up what the Enterprise plan includes."

Expected behaviour:

1. Orchestrator sees the task, notices `code-review` skill matches,
   calls `read_skill`.
2. Calls `mcp_add` a couple of times to verify the function behaves
   as claimed (showcases MCP).
3. Calls `ask_pricing_agent("Enterprise plan")` (showcases A2A).
4. Calls `critic_review` on its draft (showcases subagent).
5. Returns a final answer citing all sources.

You'll see every message on the wire. That's the point.
