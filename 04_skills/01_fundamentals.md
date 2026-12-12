# 4.1 — Fundamentals

> A **skill** is a folder of instructions that teaches the model how to
> handle a specific task. The folder is loaded on demand, not every
> turn. That's the whole idea.

---

## 1. Anatomy of a skill folder

```
your-skill-name/
├── SKILL.md              # required: the playbook (Markdown + YAML frontmatter)
├── scripts/              # optional: executable helpers (Python, Bash, …)
│   └── validate.py
├── references/           # optional: long-form docs loaded on demand
│   └── api-patterns.md
└── assets/               # optional: templates, fonts, icons used in output
    └── report-template.md
```

Four rules that the Anthropic guide is explicit about:

- The file must be named exactly `SKILL.md` (case-sensitive).
- The folder name must be `kebab-case` (no spaces, no underscores, no
  capitals).
- Don't put a `README.md` *inside* the skill folder — it'd confuse
  discovery. A repo-level README (one directory up) is fine.
- Skill names starting with `claude` or `anthropic` are reserved.

## 2. The three-level progressive disclosure system

This is the key mental model. A skill has three levels, each loaded
later and more lazily than the last:

| Level | What | When loaded | Typical size |
|-------|------|-------------|--------------|
| 1. YAML frontmatter | `name` + `description` | Always, at agent start | ~100 tokens |
| 2. SKILL.md body    | The procedure           | When Claude decides the skill is relevant | ~1–5k tokens |
| 3. Linked files     | `references/*`, `scripts/*`, `assets/*` | Only when the body tells the model to read them | arbitrary |

Why it matters: if you stuff 100 skills × 2k tokens of playbook into
the system prompt, you burn 200k tokens every turn. With progressive
disclosure, you pay ~10k tokens for the index and only load the
one skill you actually need.

This is the same idea as file-based imports in a programming language:
`package.json` lists what's available; you only `import` the module
you need.

## 3. Skills vs tools vs system prompts

| Thing          | What it is               | When the model pays tokens | Best for |
|----------------|--------------------------|----------------------------|----------|
| System prompt  | Static text, always sent | Every turn                 | Identity + rules that *always* apply |
| Tool           | (name, desc, schema, handler) | Every turn (metadata)  | Things the model must *do* |
| Skill          | Markdown playbook in a file | Only when activated     | Procedures, domain know-how, templates |

Mental model:

- **Tool** = "here's a hammer."
- **Skill** = "here's our carpentry manual — read chapter 3 when
  you're framing a wall."
- **System prompt** = "you are a carpenter."

## 4. Skills vs MCP — the kitchen analogy

Anthropic's [skills guide](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf) uses this analogy, paraphrased here:

- **MCP** provides the *kitchen*: access to tools, ingredients, and
  equipment (e.g. a Linear MCP server exposes `create_issue`,
  `list_projects`).
- **Skills** provide the *recipes*: step-by-step instructions that
  tell the model how to use those tools effectively for a specific
  outcome (e.g. "planning a sprint at ACMECorp").

An MCP server without skills is a kitchen with no recipes — users can
connect it but don't know what to do with it. A skill without the
tools it expects is a recipe with no stove. Both together: a
workflow that works.

## 5. Composability and portability

Two properties the guide emphasises, both falling out of the
file-based design:

- **Composable.** Claude can load multiple skills simultaneously.
  Write your skills assuming they'll sit alongside others — no
  globals, no assumptions of being the only capability available.
- **Portable.** The same folder format works across Claude.ai, Claude
  Code, the Agent SDK, and the Messages API (via the `container.skills`
  parameter). Anthropic has published this as the **Agent Skills open
  standard** so other platforms can adopt it.

## 6. How skills are actually delivered to the model

There is no magic API primitive. **Skills are a convention on top of
function calling.** Concretely:

- The agent host reads every `SKILL.md` frontmatter at startup and
  puts the `(name, description)` index into the system prompt.
- The host exposes a `read_skill` (or equivalent) tool.
- When the model decides a skill is relevant, it calls `read_skill`
  and the body comes back as a tool result — now in context.
- The body can reference files; the model loads those with another
  tool call (e.g. `read_skill_file` or a generic filesystem tool).

You could implement this yourself in ~50 lines of Python. Module 4's
`04_skills.py` does exactly that.

## 7. Self-check

**Q: If skills are just files + a convention, what's the point of the
Agent Skills standard?**
A: Interop. The standard fixes the folder layout, frontmatter fields,
and security rules so the same skill directory works identically in
Claude.ai, Claude Code, and SDK-based agents — instead of every tool
reinventing the format.

**Q: When does a skill's `SKILL.md` body actually enter context?**
A: Only when the model (or host) decides the skill is relevant and
calls `read_skill(name)`. Before that, only the frontmatter index is
loaded.

**Q: I have a 2-line "always wrap SQL in a transaction" rule. Skill
or system prompt?**
A: System prompt. Skills are for procedures big enough to be wasteful
in the always-loaded preamble *and* specific enough not to apply to
every task. A 2-line rule is neither.

**Q: What's the difference between `scripts/`, `references/`, and
`assets/`?**
A: Convention, not enforcement. `scripts/` holds executable code the
skill tells the model to run; `references/` holds long-form docs;
`assets/` holds templates and static files used in the output. All
three are Level 3 — loaded only when the body references them.
