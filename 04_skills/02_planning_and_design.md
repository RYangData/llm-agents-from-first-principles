# 4.2 — Planning and design

> Most skills that fail, fail before a line of the body is written.
> A wrong description means the skill is never picked; a loose scope
> means it is picked at the wrong moment. Settle both first.

These notes are my own summary. The authoritative source is Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf);
read its "Planning and design" chapter for the full treatment and its
worked examples.

---

## 1. Begin with what people will ask for

Write down a few (two or three is plenty) concrete requests the skill
must handle before you think about steps. For each one, note the words
a user would actually type, the steps that follow, and what "done"
looks like. Using this repo's own `sql-migrations` skill as the example:

```
Request:  "add a nullable email column to users"
Trigger:  user asks for a schema change, a migration, or a new column/index
Steps:    1. read the current schema
          2. write the change and its -- ROLLBACK section from template.sql
          3. check the rollback really reverses the change
Done:     a migration file whose change and rollback both apply cleanly
```

Then answer four questions:

1. What outcome does the user want (not which feature do they need)?
2. Which steps does getting there take?
3. Which tools does it need, built in or via MCP?
4. What know-how should the skill carry that the model would not
   otherwise apply?

No answer to (3) suggests you are missing a tool, not a skill. No answer
to (4) suggests the skill adds nothing the model can't already do.

## 2. Three shapes of skill

It helps to know which kind you are writing, because the structure
follows from it.

| Shape | What it is for | What the body usually contains |
|---|---|---|
| **Output creation** | Producing documents, code or designs to a consistent standard | A style guide, an output template, a checklist to run before finishing. Often needs no external tools. |
| **Workflow** | A multi-step process that should run the same way every time | Ordered steps with a check between them, templates, a review step at the end. |
| **Tool companion** | Making a raw tool or MCP server useful for a specific job | Which calls to make in which order, the domain context a user would otherwise have to supply, what to do when a call fails. |

In this repo, `code-review` and `git-bisect` are workflow skills, and
`sql-migrations` is an output-creation skill with a template.

## 3. Frontmatter: what decides whether the skill is used

The model sees only the frontmatter when deciding whether a skill is
relevant. Everything else loads later. So the frontmatter carries most
of the risk.

```yaml
---
name: sql-migrations
description: Writes reversible SQL schema migrations (a change plus its
  rollback) from a template. Use when the user asks to add or change a column, table or
  index, or says "migration".
---
```

**`name`** (required): lower-case words joined by hyphens, matching the
folder name. No spaces, underscores or capitals, and it may not begin
with a reserved vendor prefix such as `claude` or `anthropic`.

**`description`** (required): this is the trigger. It should say both
*what the skill does* and *when to use it*, ideally with the phrases or
file types a user would mention. Keep it under 1,024 characters and do
not put angle brackets in it: the frontmatter ends up in the system
prompt, and tag-like text there is a prompt-injection risk.

Weak descriptions fail in recognisable ways:

| Problem | Example | Why it fails |
|---|---|---|
| Vague | "Helps with databases." | Matches everything, so it is either never chosen or chosen wrongly. |
| No trigger | "Generates reversible schema changes." | Says what, not when. |
| Implementation-speak | "Wraps the DDL emitter with a rollback generator." | No user would say any of these words. |

**Optional fields** the guide lists: `license`, `allowed-tools` (limit
which tools the skill may use), `compatibility` (a short note on what
the skill needs), and a free-form `metadata` map for things like author,
version and tags. Check the guide for the current list before relying
on any of them.

## 4. The body: a playbook, not an essay

After the frontmatter comes ordinary Markdown. A shape that works:

1. **Steps**, in order, each saying what to do and what success looks
   like (the exact command, the expected output).
2. **One or two worked examples**: a realistic request and what the
   skill does with it.
3. **Known failures**: the error a user will see, why it happens, how
   to recover.

Writing habits that pay off:

- **Say exactly what to run.** "Run `scripts/lint.sh <file>` and fix
  every warning it prints" beats "make sure the code is clean".
- **Plan for failure.** If a tool call or script can fail in a known
  way, say what the error looks like and what to do next.
- **Point at bundled files by path.** "Before reviewing, read
  `references/checklist.md`" tells the model when to load it.
- **Keep the body short.** Move long reference material into
  `references/` and link to it. The guide suggests keeping `SKILL.md`
  under about 5,000 words.

## 5. Decide how you'll know it works

Before calling a skill finished, write down what you will measure. Rough
targets, not hard thresholds:

- **Triggering:** of 10–20 requests that *should* use the skill, nearly
  all do; of a similar number that should not, nearly none do.
- **Efficiency:** the same task takes fewer turns or tool calls with the
  skill than without it.
- **Reliability:** the workflow finishes without the user stepping in,
  and gives the same kind of result across separate sessions.

## 6. Questions to ask first

- Is this really a **tool** (an action that needs code) rather than a
  **skill** (a procedure that needs instructions)?
- Would two lines in a system prompt do the job? Then do that instead.
- Can one sentence describe when it should trigger? If not, it is
  probably two skills.
- Can you name the few requests it exists to serve?
