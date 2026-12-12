# Module 2 — The agent loop

> One function call is not an agent. An agent is the **loop**: the model
> emits actions, the environment returns observations, the model updates
> its plan, over and over, until the task is done.

---

## 1. From single round-trip to loop

Module 1 showed one `tool_use` → `tool_result` → answer. But real tasks
need many:

> "Find the three most recent `.py` files in my project and summarise them."

To answer this, the model has to:

1. `list_files(".")`, see what's there.
2. `list_files("src/")`, recurse.
3. Sort by mtime (maybe mentally, maybe with another tool).
4. `read_file("a.py")`, `read_file("b.py")`, `read_file("c.py")`.
5. Synthesise.

That's at least five tool calls, mixed with reasoning. **The agent loop
is what runs this sequence without human intervention between steps.**

The canonical agent loop, in pseudocode:

```
messages = [user_prompt]
while True:
    response = model.run(messages, tools=TOOLS)
    messages.append(assistant_turn(response))
    if response.stop_reason == "end_turn":
        return final_text(response)
    if response.stop_reason == "tool_use":
        results = [run_tool(b) for b in response if b.type == "tool_use"]
        messages.append(user_turn(results))
        continue
    raise RuntimeError(f"unexpected stop_reason: {response.stop_reason}")
```

Three things to internalise:

- **The assistant's *entire* turn goes back into `messages` verbatim,
  including text blocks AND tool_use blocks.** Don't summarise, don't
  strip.
- **Tool results are batched** — every `tool_use` in a turn gets its
  matching `tool_result` in the next user message, in a single content
  list.
- **The only exit is `stop_reason == "end_turn"`.** Everything else
  either continues the loop or is an error.

## 2. A tool is a 4-tuple

A tool, as a data structure, is:

```
Tool = (name, description, input_schema, handler)
                \__ shown to model __/   \__ local Python __/
```

- The first three are **wire-format metadata**: they ride in the
  `tools` field of the request so the model can decide what to call.
- The handler is **purely client-side code**: a Python function that
  takes the `input` dict and returns a string (or a list of content
  blocks, for images etc.). The model never sees the handler.

Once you see tools as 4-tuples, MCP and A2A stop being mysterious. MCP
is "the handler lives in a separate process, reachable over JSON-RPC."
A2A is "the handler is itself a whole other agent." The contract the
model sees is identical.

## 3. Switching to the SDK

Module 1 used raw `urllib` to make the wire format unmistakable. From
here on we use the `anthropic` Python SDK, which:

- Handles retries, streaming, auth headers.
- Returns typed objects (`response.content` is a list of block objects
  with `.type`, `.text`, `.name`, `.input`, `.id`).
- Still gives you access to the raw dict via `.model_dump()`.

Install:

```bash
pip install anthropic
```

## 4. Input → concept → output

### Input
- A user prompt.
- A list of `Tool` 4-tuples.
- A system prompt (optional but recommended — see Module 3).

### Concept
- A stateless loop that owns `messages` and routes control between the
  model and the local tool registry.

### Output
- A final string (the text blocks of the last assistant turn), plus a
  full transcript for debugging/logging.

## 5. Design notes and pitfalls

- **Max iterations.** Always cap the loop (e.g. 25). A buggy tool that
  always errors could otherwise spin forever.
- **Errors as tool results, not exceptions.** If `run_tool` raises, catch
  it and return `tool_result` with `is_error=True` and the message.
  The model can often recover ("oh, the file doesn't exist, let me try
  a different path"). Crashing the loop short-circuits that.
- **Parallel tool calls.** The model may emit several `tool_use` blocks
  in one turn. Run them concurrently (asyncio / threadpool) when the
  handlers are I/O-bound. The *order* of `tool_result` blocks in the
  response doesn't strictly have to match — they are matched by
  `tool_use_id` — but matching order keeps things readable.
- **Streaming is orthogonal.** You can stream the model's output for UX,
  but the loop structure is the same; you just accumulate blocks as they
  arrive.
- **State lives in messages.** There is no server-side session. If you
  restart your process, the model has amnesia unless you persist and
  replay `messages`.

## 6. Self-check

**Q: Why can't we just put tool results in the system prompt?**
A: System prompt is set once at the start. Tool results arrive mid-loop
and must be addressable by `tool_use_id`. They're per-turn data, not
per-conversation data.

**Q: If a tool takes 30 seconds, does the model sit idle?**
A: Your *client* sits idle, yes (or does other work if async). The
"model" is stateless — it only runs when you call the API. So this is
purely a client-side scheduling question.

**Q: What stops an agent running forever?**
A: Nothing inherent. You add a max-iteration cap, a wall-clock budget,
or a token budget. It is the first question to ask of any agent loop.

**Q: Can the same tool be called twice in a row?**
A: Yes. The model will do it if it thinks it needs to. This is usually
fine; just make handlers idempotent or safe to repeat.

## 7. Run the code

```bash
export ANTHROPIC_API_KEY=sk-...
pip install anthropic
python 02_agent_loop.py
```

You'll see the agent list files, read a couple, and synthesise an
answer — all without you intervening.
