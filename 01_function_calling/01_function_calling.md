# Module 1 — Function calling from first principles

> The atom. Every agent, MCP server, A2A peer, and subagent you will ever
> build is ultimately just this pattern in a loop. Understand this one JSON
> round-trip and the rest of the stack is scaffolding.

---

## 1. The world before function calling

An LLM is a pure function: `str -> str`. It cannot read a file, call an API,
or query a database. If you ask "what is the weather in Paris?" the model
has to guess from training data.

Early workarounds:

- **Prompting tricks**: ask the model to emit `ACTION: get_weather("Paris")`
  as plain text, parse it with a regex, run the action, paste the result
  back. Fragile — the model forgets the format, hallucinates tool names,
  or wraps output in markdown.
- **ReAct** (Yao et al., 2022): structure that prompt into
  `Thought: … / Action: … / Observation: …` blocks. Better, but still
  string parsing, still fragile.

The core problem: **we are asking a text model to also act as a structured
function caller, with no native affordance for it.**

## 2. What function calling actually is

Function calling is a protocol between client and model that says:

1. The client tells the model, up front, the *shape* of every tool it could
   call — name, human description, and a JSON Schema for the arguments.
2. When the model wants to call one, instead of emitting free text, it
   emits a structured `tool_use` block with a generated `tool_use_id` and
   arguments that conform to the schema.
3. The client is responsible for actually running the tool. The model
   doesn't execute anything — it only *proposes* a call.
4. The client sends the result back as a `tool_result` block tagged with
   the same `tool_use_id`, and the model continues reasoning.

In other words: **function calling is structured output with a convention
for who does what.** The model emits intent; the client executes; the
result is threaded back into the conversation.

## 3. Input → concept → output, concretely

### Input to the model

```json
POST https://api.anthropic.com/v1/messages
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 1024,
  "tools": [
    {
      "name": "get_weather",
      "description": "Get current weather for a city.",
      "input_schema": {
        "type": "object",
        "properties": {
          "city": {"type": "string", "description": "City name, e.g. 'Paris'"}
        },
        "required": ["city"]
      }
    }
  ],
  "messages": [
    {"role": "user", "content": "What's the weather in Paris?"}
  ]
}
```

Two things to notice:

- `tools` lives at the top level of the request, not inside a message. It
  is metadata about what is *possible*, not a message in the transcript.
- `input_schema` is ordinary JSON Schema. The model has been trained to
  respect it.

### Output from the model

```json
{
  "id": "msg_01...",
  "role": "assistant",
  "stop_reason": "tool_use",
  "content": [
    {"type": "text", "text": "I'll check the weather for you."},
    {
      "type": "tool_use",
      "id": "toolu_01ABCxyz",
      "name": "get_weather",
      "input": {"city": "Paris"}
    }
  ]
}
```

Key points:

- `stop_reason: "tool_use"` is the signal to the client "don't show this
  to the user yet — run the tool and come back."
- `content` is a **list of blocks**. A single assistant turn can mix text
  and tool calls, and can even contain multiple `tool_use` blocks for
  parallel tool calls.
- `id` (often prefixed `toolu_`) is what stitches the request to the
  eventual result.

### Client runs the tool, sends result back

```json
{
  "model": "claude-sonnet-5-5",
  "max_tokens": 1024,
  "tools": [ ... same as before ... ],
  "messages": [
    {"role": "user",      "content": "What's the weather in Paris?"},
    {"role": "assistant", "content": [ /* the text + tool_use above */ ]},
    {"role": "user", "content": [
      {
        "type": "tool_result",
        "tool_use_id": "toolu_01ABCxyz",
        "content": "18°C, partly cloudy"
      }
    ]}
  ]
}
```

Notice:

- `tool_result` is sent **as a user-role message**. That often surprises
  people. It is because, from the model's point of view, the environment
  (the client + the world) is the "user" of this turn.
- `tool_use_id` must match the id the model generated. Miss it and the
  API returns 400.

### Final output

```json
{
  "stop_reason": "end_turn",
  "content": [
    {"type": "text", "text": "It's 18°C and partly cloudy in Paris right now."}
  ]
}
```

`end_turn` means "done, show this to the user."

## 4. The problem it solved

Before function calling:

- You had to parse free-form text. The model would drift, hallucinate
  field names, wrap JSON in ```json fences, or add chatty preambles.
- There was no clean way to thread multiple tool results back into a
  conversation while preserving provenance (which result belongs to which
  call).
- Parallel tool calls were impossible without ad-hoc conventions.

Function calling fixes all three by giving the model a *first-class*
output channel for tool invocations, with IDs for provenance.

## 5. Pitfalls and gotchas

- **Tools ≠ messages.** `tools` is top-level metadata. Do not try to put
  them in the system prompt.
- **`tool_result` is role=user.** Not role=tool. Not role=assistant.
- **You must send every prior `tool_use` back on subsequent turns.**
  Conversations are stateless; the API only knows what's in `messages`.
- **`stop_reason` drives your control flow.** `tool_use` → run tools,
  loop. `end_turn` → reply to the user. `max_tokens` → you got truncated.
- **The model can emit multiple `tool_use` blocks in one turn.** Your
  client must be able to run them (often in parallel) and return *all*
  their `tool_result`s in the next user message, in a single content list.
- **The schema is a contract, not a suggestion.** The model is trained to
  respect it, but if you mark a field `required`, make sure your
  description tells the model how to fill it.
- **Descriptions are prompt-engineering.** "Gets weather" is worse than
  "Returns current conditions for a named city. Use when the user asks
  about weather, temperature, or what to wear." The model reads these.

## 6. Self-check (Q&A)

**Q: Why is `tool_result` sent with `role: user`?**
A: Because from the model's perspective, the outside world (including the
client's tool runtime) is the "user" providing new information. The
assistant role is reserved for the model's own output.

**Q: What happens if you call the model with `tool_use` in history but no
matching `tool_result`?**
A: 400 error. The API enforces that every `tool_use` is eventually
followed by a `tool_result` with the same id in the next user message.

**Q: How does the model know when to call a tool vs answer directly?**
A: It is trained to pick, using (a) the user's intent, (b) the tool's
`description`, (c) whether the required inputs can be inferred. This is
why tool descriptions are prompt engineering.

**Q: Can the model invent a tool not in the list?**
A: It can try (hallucination), but a well-trained model is unlikely to.
Your client should reject unknown tool names defensively anyway.

**Q: Why expose JSON Schema instead of a Python signature?**
A: Wire-format language-agnostic contract. MCP and A2A will both reuse
exactly this schema shape later — it is the lingua franca.

## 7. Run the code

```bash
export ANTHROPIC_API_KEY=sk-...
python 01_function_calling.py
```

You'll see the raw HTTP request, the `tool_use` block, your locally
executed tool result, and the model's final answer. No SDK, no
abstraction — just the wire format.
