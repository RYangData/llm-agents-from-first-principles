# Module 5 — MCP from first principles

> Function calling lets a model invoke tools your client implements.
> MCP lets a model invoke tools **someone else** implements, over a
> standard protocol. Same contract, different process.

Spec used here: **Model Context Protocol rev `2025-06-18`** — current
as of April 2026. Source: https://modelcontextprotocol.io/specification/2025-06-18

---

## 1. The problem MCP solves

You've built five agents. Each needs filesystem access, GitHub access,
database access, Jira access. You implement those five integrations
inside each agent. Now you add a sixth agent — re-implement everything.
Now a colleague writes a Postgres MCP server — instead of rewriting,
you just point your agent at it.

MCP is the "USB-C for LLMs" analogy: one protocol, many peripherals.
Before MCP, every agent host had its own tool-plugin system (ChatGPT
plugins, custom GPT actions, LangChain tools, …). MCP gives all hosts
and all servers a common wire format.

Concretely, MCP standardises:

- **Tools** — callable verbs (same shape as function calling).
- **Resources** — readable data (files, records, logs, images).
- **Prompts** — pre-written prompt templates a user can pick.

…and the handshake for discovering them.

## 2. The architecture

```
┌─────────────────────┐     JSON-RPC 2.0      ┌────────────────────┐
│      MCP CLIENT     │ ────────────────────▶ │    MCP SERVER      │
│  (inside an agent   │                        │  (your tool / your │
│   host like Claude  │ ◀──────────────────── │   integration)     │
│   Code or your app) │                        │                    │
└─────────────────────┘                        └────────────────────┘
            │                                            │
            │  Transports:                               │
            │    stdio  → newline-delimited JSON         │
            │    HTTP   → Streamable HTTP (POST, SSE)    │
            ▼                                            ▼
    host owns the LLM                     host *does not* run the LLM —
                                          it just exposes capabilities
```

Key boundary: **the LLM lives in the client, not the server.** The
server is a "dumb" provider of capabilities. This keeps servers
lightweight — a Postgres MCP server doesn't need to know anything
about Claude or OpenAI.

## 3. The three primitives

| Primitive | What it is                     | Who is in charge  | Analogy |
|-----------|--------------------------------|-------------------|---------|
| Tool      | A callable with JSON Schema    | Model decides     | Function call |
| Resource  | A readable piece of data       | App/user decides  | File / URL |
| Prompt    | A templated prompt message     | User triggers     | Macro / snippet |

Why three, not just tools? Because different capabilities have
different *control* semantics. A database row is usually "read me this"
(resource), a database query is usually "model, call this" (tool), and
"write a commit message for this diff" is usually "user, pick this"
(prompt).

In practice, many servers expose only tools. But knowing the three
primitives tells you how to design a server cleanly.

## 4. Transport

### stdio
- Client spawns the server as a subprocess.
- **One JSON-RPC object per line on stdin/stdout.** Newline-delimited.
  Not LSP-style `Content-Length` headers.
- `stderr` is free for server logs.
- Simplest possible integration. The model of choice for local tools.

### Streamable HTTP
- Client POSTs JSON-RPC to a single endpoint.
- Server replies with `application/json` (single reply) or
  `text/event-stream` (SSE carrying the reply + any server-initiated
  notifications).
- Client sends `MCP-Protocol-Version: 2025-06-18` on every request.
- Optional session via `Mcp-Session-Id` response header.

We build a stdio server in the code — it's the shortest path to seeing
every byte.

## 5. The handshake (on every connection)

```
                Client                                   Server
                  │                                        │
                  │   initialize (protocolVersion, caps)   │
                  │ ────────────────────────────────────▶ │
                  │                                        │
                  │   result (protocolVersion, caps, info) │
                  │ ◀──────────────────────────────────── │
                  │                                        │
                  │   notifications/initialized            │
                  │ ────────────────────────────────────▶ │
                  │                                        │
                  │      (now normal requests)             │
```

Request:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
  "protocolVersion":"2025-06-18",
  "capabilities":{"roots":{"listChanged":true},"sampling":{}},
  "clientInfo":{"name":"demo-client","version":"0.1"}
}}
```

Response:

```json
{"jsonrpc":"2.0","id":1,"result":{
  "protocolVersion":"2025-06-18",
  "capabilities":{"tools":{"listChanged":true},"resources":{}},
  "serverInfo":{"name":"demo-server","version":"0.1"}
}}
```

Then the client sends a **notification** (no `id`, no response):

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

After this, normal traffic.

## 6. Tools over MCP

### List them
```json
→ {"jsonrpc":"2.0","id":2,"method":"tools/list"}
← {"jsonrpc":"2.0","id":2,"result":{"tools":[
    {"name":"get_weather",
     "description":"Get current weather",
     "inputSchema":{"type":"object",
                    "properties":{"city":{"type":"string"}},
                    "required":["city"]}}
  ]}}
```

Notice: the tool *shape* is identical to what you'd put in the
`tools` field of the Anthropic Messages API. This is not a
coincidence — MCP was designed so a host can forward MCP tool
definitions straight into the LLM's tool list.

### Call one
```json
→ {"jsonrpc":"2.0","id":3,"method":"tools/call",
   "params":{"name":"get_weather","arguments":{"city":"Paris"}}}

← {"jsonrpc":"2.0","id":3,"result":{
     "content":[{"type":"text","text":"18°C, partly cloudy"}],
     "isError":false
   }}
```

`content` is a list of blocks, same palette as the Messages API
(`text`, `image`, `audio`, `resource_link`, `resource`). This is again
intentional: the host can pass the result straight through as a
`tool_result` to the LLM.

`isError: true` signals a tool-level error (vs a protocol-level error,
which uses JSON-RPC's `error` field). The model can see these and
recover.

Since `2025-06-18` tools can also declare an `outputSchema` and return
`structuredContent` for machine-consumable output.

## 7. Resources over MCP

```json
→ {"jsonrpc":"2.0","id":4,"method":"resources/list"}
← {"jsonrpc":"2.0","id":4,"result":{"resources":[
    {"uri":"file:///data/readme.md","name":"readme","mimeType":"text/markdown"}
  ]}}

→ {"jsonrpc":"2.0","id":5,"method":"resources/read",
   "params":{"uri":"file:///data/readme.md"}}
← {"jsonrpc":"2.0","id":5,"result":{"contents":[
    {"uri":"file:///data/readme.md","mimeType":"text/markdown","text":"# Hello"}
  ]}}
```

URIs can use any RFC 3986 scheme: `file://`, `https://`, `git://`, or
custom schemes (`postgres://`, `jira://…`).

## 8. The full MCP → LLM flow inside a host

```
 user prompt ─▶ host ─▶ list MCP servers
                        │
                        ├─ tools/list on each        ┐
                        ├─ resources/list on each    ├─ build LLM context
                        └─ prompts/list on each      ┘
                        │
                        ├─ call LLM with { tools: [combined list] }
                        │
                        ├─ LLM emits tool_use for server X's tool T
                        │
                        ├─ host routes: tools/call T on server X
                        │
                        ├─ gets MCP tool result
                        │
                        └─ feeds back as tool_result → LLM → ...
```

The host is the router. MCP servers never talk to the LLM directly.

## 9. Common pitfalls

- **Forgetting `notifications/initialized`.** Spec-compliant servers
  will refuse to respond to requests until they see it.
- **Stdout noise.** On stdio, *anything* written to stdout that isn't
  a JSON-RPC message breaks the stream. Use stderr for logs. A stray
  `print()` is the #1 debugging headache.
- **`id` collisions.** JSON-RPC requires unique ids per session.
  Notifications (no reply) must have *no* `id` field.
- **Schema drift.** If you change a tool's `inputSchema`, bump server
  `version` and announce `notifications/tools/list_changed` so hosts
  re-fetch.
- **Large resources.** Don't return a 200MB file in one `resources/read`.
  Consider pagination via `cursor` or chunking.
- **Streamable HTTP ≠ SSE.** The old `HTTP+SSE` transport (pre-2025-03)
  is deprecated. New servers should use Streamable HTTP. SSE still
  appears *inside* Streamable HTTP as the streaming content type.

## 10. Self-check

**Q: Why JSON-RPC, not plain REST?**
A: JSON-RPC is naturally bidirectional, supports notifications,
batches (pre-2025-06) / streams, and works identically over stdio or
HTTP. REST conventions (verbs, status codes) don't fit well with
"client and server exchanging peer messages".

**Q: How is `tools/call` different from an Anthropic `tool_use`?**
A: Shape is almost identical, but `tools/call` is MCP-layer (server-to-
client), while `tool_use` is Messages-API-layer (model-to-host). The
host bridges them: it exposes MCP tools to the model as LLM tools,
and routes the model's `tool_use` requests back to the right MCP
server.

**Q: If I have an internal API, should I write an MCP server?**
A: If you want *any* LLM host to consume it — yes. If it only ever
lives inside one agent you own — a plain tool in that agent is fine.
MCP buys you portability at the cost of an extra process boundary.

**Q: Can a server call the model?**
A: Yes, via the `sampling` client capability — the server can ask the
host "please run this prompt through your LLM for me". Powerful but
rarely used; implies trust.

## 11. Run the code

```bash
python 05_mcp_client.py
```

The client spawns `05_mcp_server.py` as a subprocess over stdio,
performs the full handshake, lists tools + resources, calls a tool,
reads a resource, and prints every JSON-RPC message on the wire. No
`mcp` SDK — pure sockets-and-newlines. Read the server and client side
by side; they're both under 150 lines.
