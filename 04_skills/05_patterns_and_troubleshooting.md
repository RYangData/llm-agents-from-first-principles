# 4.5 — Patterns and troubleshooting

> Shapes that skill bodies tend to take, and a triage list for when a
> skill misbehaves.

My own notes and examples. The "Patterns and troubleshooting" chapter of
Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf)
has its own set of worked patterns and the exact upload error messages.

---

## 1. Two starting points

- **From the problem:** the user describes an outcome ("find the
  commit that broke this") and the skill decides which tools to call.
- **From the tool:** the user already has a tool or MCP server
  connected, and the skill teaches the model the right way to use it
  for your purposes.

Knowing which one you are writing makes the patterns below easier to
pick from.

## 2. Five body patterns

### Ordered steps

For a process that must happen in sequence, where a later step needs
something an earlier step produced. Number the steps, say what each one
hands to the next, check before moving on, and say how to undo a
half-finished run.

```markdown
## Release a hotfix
1. Create branch `hotfix/<ticket>` from the latest release tag.
2. Apply the fix and run `make test`. Stop here if anything fails.
3. Bump the patch version in `VERSION` and tag the commit.
4. If step 3 fails, delete the tag and the branch before reporting.
```

### Several tools in phases

For work that crosses services. Split it into phases, one service each,
and say exactly which value travels from one phase to the next.

```markdown
## Publish a dataset
Phase 1 (storage tool): upload the file, keep the returned URL.
Phase 2 (catalogue tool): create the catalogue entry with that URL.
Phase 3 (chat tool): post the entry link to the data channel.
If any phase fails, report which one and do not run the later phases.
```

### Draft, check, revise

For output that improves with a second pass. Give the model an explicit
check (ideally a script) and a stopping rule, so it does not loop
forever.

```markdown
1. Write the report draft to `draft.md`.
2. Run `scripts/check_report.py draft.md`; it lists missing sections.
3. Fix what it lists and run it again, at most three times.
4. If issues remain after three passes, stop and list them for the user.
```

### Choose the tool from the situation

When the same goal needs different tools depending on the input, write
the decision rule down and ask the model to say which branch it took.

```markdown
- Diff under 200 lines: review inline in the reply.
- Larger diff: run `scripts/lint.sh` first and review only flagged files.
- Generated or vendored files: skip them and say so.
```

### Carry the expertise

Where the value is knowledge the model would not apply unprompted:
rules to check *before* acting, what to do if a check fails, and what to
record afterwards. The `sql-migrations` skill in this repo is an
example: it insists that every migration has a matching `-- ROLLBACK`
section.

## 3. When something goes wrong

### The skill will not upload or load

- The file must be called exactly `SKILL.md` (case matters).
- The frontmatter must sit between two `---` lines and be valid YAML.
  An unclosed quote is a common cause.
- The `name` must be lower-case and hyphenated: `release-hotfix`, not
  `Release Hotfix`.

### It is never used

The description is usually the cause. Is it too generic? Does it contain
the words a user would actually type, and any relevant file types? Ask
the model when it would use the skill and compare its answer with what
you intended (see 4.3).

### It is used too often

Narrow the description: name the specific job, and say what it is *not*
for, pointing at the right alternative if there is one.

### It is used, but its tool calls fail

1. Check the tool or MCP server is connected and its credentials are
   valid.
2. Call the tool directly, without the skill. If that fails too, the
   problem is the tool, not the skill.
3. Check the tool names in the skill match the server's exactly; they
   are case-sensitive.

### It is used, but the instructions are ignored

- **Too long:** trim, use lists, move detail into `references/`.
- **Important rules buried:** put them first, under a clear heading.
- **Vague wording:** replace "validate the input properly" with the
  specific checks, for example "the migration has a ROLLBACK section,
  and it drops exactly what the change creates".
- **Corners being cut:** a reminder to be thorough can help, and the
  guide notes it tends to work better in the user's request than in the
  skill.
- **For checks that must not be skipped,** bundle a script that performs
  them. Code runs the same way every time; prose is interpreted.

### Everything gets slow

Too much text is being loaded: a very long `SKILL.md`, references
inlined instead of linked, or a large number of skills switched on at
once. Keep the body short, link to references, and switch off skills
you don't need. The guide suggests reviewing your set if you have
several dozen enabled.
