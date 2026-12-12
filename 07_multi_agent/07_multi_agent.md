# Module 7 — Multi-agent patterns

> One agent is a loop. A multi-agent system is a *topology* of loops.
> Getting the topology right is the single biggest design choice in
> agent systems today.

---

## 1. Why multi-agent at all?

Three concrete benefits:

1. **Context isolation.** Every LLM has a context window. If one agent
   has to hold the entire problem in its head — research, planning,
   code, debugging — it runs out of room. Splitting the work across
   agents, each with its own context, sidesteps this.

2. **Specialisation.** Different subtasks benefit from different system
   prompts, different tools, or different models (a cheap/fast model
   for retrieval; a stronger model for synthesis). You can't mix three
   system prompts in one agent.

3. **Parallelism.** Independent subtasks can run concurrently. One
   agent searching the codebase while another reads documentation.
   Real wall-clock speedups.

And the costs, which are easy to overlook:

1. **Coordination overhead.** Every handoff is a chance for information
   loss. Agents can't see each other's internal reasoning.
2. **Token cost.** Each subagent has its own system prompt, tool
   definitions, and conversation history. You pay for them all.
3. **Debugging.** Logs multiply. When something goes wrong, you have
   to reconstruct who-knew-what-when.
4. **Non-determinism compounds.** One agent has some variance. Five
   chained agents have variance^5.

**Rule of thumb (from Anthropic's "How we built Claude Code"
post-mortems):** start with one agent. Only split when you have
concrete evidence that one agent can't do it — context pressure,
parallelism need, or clearly distinct domains.

## 2. The core topologies

### 2a. Orchestrator / worker (aka supervisor / subagent)

```
        ┌──────────────┐
        │ orchestrator │  plans, delegates, assembles final answer
        └──┬────────┬──┘
           │        │
      ┌────▼──┐ ┌───▼────┐
      │worker1│ │worker2 │  isolated context, narrow job
      └───────┘ └────────┘
```

- **Orchestrator:** decomposes task, chooses workers, aggregates.
- **Workers:** each gets a *fresh* context with only the slice it
  needs. Returns a concise summary, not raw logs.
- Communication pattern is RPC-like: call, wait (or async), get result.

This is Claude Code's agent-delegation model. The `Agent` tool is
literally "spawn a subagent with this prompt; get its final message
back as a tool_result."

### 2b. Pipeline / staged

```
 user → A (extract) → B (plan) → C (execute) → D (review) → user
```

Each stage passes structured output to the next. Great when the task
has clear phases. Weakness: a mistake in stage A propagates; later
stages can't see raw input.

### 2c. Peer collaboration (A2A)

```
 ┌────────┐ ◀──── task ────▶ ┌────────┐
 │ agent1 │                   │ agent2 │
 └────────┘ ◀── messages ───▶ └────────┘
```

Two independent agents, possibly different vendors. Multi-turn. Either
can refuse, ask clarifying questions, or split off subtasks.

### 2d. Blackboard / shared memory

Several agents read and write to a shared store (a file, a DB, a
vector index). Looser coupling. Useful in long-running research
systems but fragile — cache invalidation problems galore.

### 2e. Debate / critic

```
      generator ──▶ critic ──▶ generator ──▶ critic ──▶ …
```

Two agents argue. Used for reasoning quality (one writes, one finds
holes). Expensive; good for offline evaluation, less for latency-
sensitive products.

## 3. Context handoff — the real engineering problem

When orchestrator calls worker, you have four options for what to pass:

1. **Full history.** Easiest; breaks context isolation (why bother?).
2. **A new prompt derived from history.** Most common. The
   orchestrator writes a clean task description for the worker.
3. **Structured state.** JSON describing current progress.
4. **Shared files.** Worker reads from disk, writes back.

Best practice: **option 2 for ephemeral subtasks, option 4 for
long-lived artifacts.** Structured state (3) is tempting but tends to
rot — you end up stuffing everything into a growing JSON blob.

The mirror problem is **what the worker returns.** Don't return a full
transcript. Return the distilled answer + confidence. Otherwise the
orchestrator's context fills up with subagent noise.

## 4. When NOT to go multi-agent

Red flags that you're over-engineering:

- You're making workers for tasks that are 2–3 tool calls each. The
  overhead is larger than the work.
- Workers share 80% of their system prompt. That's not
  specialisation, that's duplication.
- The orchestrator is spending most of its tokens formatting handoffs.
- Users can't tell if a single agent is "thinking" or a fleet of
  subagents is coordinating — one agent with extended thinking would
  have been fine.

## 5. Concrete design checklist

Before splitting, answer:

- **What can run in parallel?** If nothing, a single agent with good
  prompts wins.
- **Where is the context pressure?** If one agent's transcript blows
  past 100k tokens routinely, offload the biggest consumer (usually
  file-reading / search).
- **Where do domains cleanly divide?** "Frontend agent + backend
  agent" usually doesn't (they have to know about each other
  constantly). "Researcher + writer" often does (research ends, then
  writing begins).
- **Who owns the user?** Exactly one agent should be the user's
  interface. Multiple agents competing for the chat window is chaos.

## 6. Patterns in this module's code

The accompanying `07_multi_agent.py` demonstrates the two most useful
patterns:

- **Parallel research:** an orchestrator spawns N research workers on
  disjoint subtopics concurrently, gathers their short summaries,
  synthesises.
- **Critic loop:** a writer agent drafts; a critic agent reviews;
  the writer revises once. Capped at one revision to avoid infinite
  loops.

Both are under 200 lines. No frameworks — `asyncio.gather` and a
second `Anthropic` client instance per worker.

## 7. Self-check

**Q: Two subagents both need the same file. Pass it once or let each
re-read?**
A: Have the orchestrator fetch once and pass as part of the task
prompt. Repeated reads waste tokens and, in an A2A setting, RPCs.

**Q: A worker subagent calls a tool that fails permanently. Orchestrator
should…?**
A: The worker should return its failure + reason as its final message.
The orchestrator treats subagent failure like any other tool error —
retry with modified instructions, try a different subagent, or
surface the failure to the user. Don't crash the orchestrator.

**Q: Claude Code's `Agent` tool vs calling an A2A peer — same thing?**
A: Structurally similar (delegate with a prompt, get a summary back).
Different in trust and lifecycle: `Agent` spawns a subagent you own,
sharing your process; A2A reaches an opaque external agent with its
own identity, auth, and policies.

**Q: Why is "let agents talk to each other freely" a bad default?**
A: Unbounded chat loops, token explosions, and no one in charge of
the user-facing answer. Always pick a topology explicitly.

**Q: Does extended thinking substitute for multi-agent?**
A: Often. For many problems that people reach for multi-agent to
solve, a single agent with a larger reasoning budget works fine and
is simpler to debug. Try thinking first; split when you run out of
runway.

## 8. Run the code

```bash
python 07_multi_agent.py
```

The script runs the orchestrator on a small research task, prints
the parallel subagent outputs, then runs the write/critic loop. Read
both transcripts side by side.
