# Module 3 — Prompting for agents

> In an agent, the prompt is not just what the model says — it's the
> constitution of the whole system. It shapes what tools the model
> picks, when it stops, how it structures output, how it recovers from
> errors. Everything downstream depends on it.

---

## 1. The four prompt surfaces in an agent

Every agent has four places where words influence the model. A common
mistake is to conflate them.

| Surface            | Set when            | Visible to model as          | Use for |
|--------------------|---------------------|-------------------------------|---------|
| System prompt      | per-request         | `system` field                | Role, constraints, invariants |
| Tool description   | per-tool, static    | Inside each `tools[i].description` | When/how to call the tool |
| Tool input_schema  | per-tool, static    | JSON Schema + field descriptions | Argument contract |
| User message       | per-turn            | `messages[...].content`       | The task and fresh context |

A production agent is **won or lost on the first two**. Users provide
messy input; the model can recover. But a vague system prompt or a
one-line tool description produces the wrong tool call every time.

## 2. System-prompt anatomy

A good agent system prompt has, roughly, these sections — not
necessarily labeled, but present:

1. **Identity + role.** "You are a senior SRE assistant." Concrete, not
   generic. Concrete roles give the model a coherent persona to draw
   from training data.
2. **Capabilities + constraints.** "You have tools for querying logs
   and metrics. You never run write operations without confirmation."
3. **Procedure / success criteria.** "Before answering, always check
   the on-call runbook. An answer is done when you can point to a
   specific line in the runbook." This is how you get consistent
   behaviour across runs.
4. **Output format.** "Final answer: one paragraph + a bulleted action
   list." If you skip this the model reverts to chatty defaults.
5. **Edge-case hints.** "If a tool returns an empty result, try once
   with broader parameters; if still empty, say so explicitly." Cheap
   insurance against common failure modes.

## 3. Why XML tags help

Anthropic's models are tuned to notice XML-like tags. They are *not*
magic, but they are a low-cost way to:

- Disambiguate structure from content ("inside `<code>` is code, not
  instructions").
- Let you reference sections later ("following the rules in
  `<policy>`").
- Make examples clearly examples (`<example>…</example>`) so the model
  doesn't mistake them for the current task.

```xml
<role>You are a data-migration assistant.</role>

<rules>
- Never run DROP or TRUNCATE.
- Always EXPLAIN before EXECUTE.
</rules>

<example>
  <user>Move the users table to the new schema.</user>
  <assistant>
    I'll first EXPLAIN the migration, then ask you to approve before
    I EXECUTE. [calls explain_migration]
  </assistant>
</example>
```

## 4. Tool descriptions are prompts too

A tool description is the *only* information the model has about that
tool at call time. Treat it like a doc-comment for a stranger.

Bad:
```
"description": "Get weather."
```

Good:
```
"description": "Returns current conditions for a named city: temperature
in °C, sky description, wind. Use when the user mentions weather,
temperature, rain, wind, or what to wear. Do NOT use for historical or
forecast data — this tool only reports *now*."
```

A well-written tool description answers three questions:

1. **What does it do?** (Return shape.)
2. **When should I call it?** (Trigger conditions.)
3. **When should I *not* call it?** (Scope boundary.)

The same applies to every field in `input_schema`: each `description`
under `properties` is read by the model.

## 5. Chain-of-thought in agents

For one-shot Q&A, `<thinking>…</thinking>` or "think step by step"
helps. For agent loops, the thinking often *happens implicitly* across
turns — the model plans in one turn, acts in the next.

Two practical rules:

- **Use extended thinking for hard steps.** Anthropic's API supports
  extended thinking (reasoning blocks that the model sees but the user
  doesn't). Turn it on for planning-heavy tasks.
- **Don't demand JSON-only output in a step that requires reasoning.**
  Forcing "only return JSON" kills the reasoning channel. Let the model
  think in text, then emit a `tool_use` or structured final answer.

## 6. Few-shot examples: when they help, when they hurt

Help:

- The task has a specific output format the model doesn't nail zero-shot.
- The tool has a non-obvious usage pattern.
- Edge cases where you want a deterministic response.

Hurt:

- Examples leak task specifics that bias the model toward
  copy-pasting instead of reasoning.
- Long example banks eat tokens and slow latency.
- Stale examples (referencing old tool names/fields) confuse more than
  they help.

Rule of thumb: **1–3 high-quality examples > 10 mediocre ones**, and
they should be wrapped in `<example>` tags so the model knows they are
exemplars, not live data.

## 7. Token discipline

Every token in your system prompt and tool descriptions is sent on
*every* turn of the loop. A 2000-token system prompt across a 10-step
agent is 20k tokens of overhead. Things to trim:

- Redundant prose ("please", "kindly", "as an AI assistant").
- Exhaustive field docs where the field is self-explanatory.
- Multiple synonyms ("fetch, retrieve, get, obtain").
- Examples that duplicate the rule they illustrate.

But do **not** trim:

- Tool trigger conditions (losing these degrades tool choice).
- Safety constraints (model follows what's salient).
- Output format requirements (model reverts if you omit them).

## 8. Self-check

**Q: Where do you put "never run destructive SQL"?**
A: Both system prompt (as policy) *and* tool description for any SQL
tool (as scope). Redundancy is cheap insurance.

**Q: You notice the model keeps picking the wrong tool. Prompt fix?**
A: Rewrite the tool descriptions to contrast them — each description
should explicitly say "use this when X, not Y." Often the problem is
overlap between two tool descriptions.

**Q: System prompt vs first user message — when to use which?**
A: System prompt = stable identity + rules that hold for the whole
conversation. User message = the specific task. If you put the task in
the system prompt, you can't do a multi-turn conversation.

**Q: Should I tell the model to "think step by step"?**
A: For pure Q&A, yes. For agent loops, prefer extended thinking or just
let the model's natural tool-use reasoning carry it. Don't force a
"Thought:" format — it interferes with structured tool calls.

## 9. Run the code

```bash
python 03_prompting.py
```

The script runs the same user question through a *bad* prompt
configuration and a *good* one against the same tools, and prints both
transcripts. Read both traces — you'll see how the good prompt picks
the right tool first try, while the bad one flails.
