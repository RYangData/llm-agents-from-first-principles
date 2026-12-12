# 4.6 — Reference

> The lookup-table version of the sub-modules above.

The full checklists, frontmatter reference and resource list are in the
"Resources and references" chapter of Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf).
What follows is my condensed version.

---

## A. Checklist

**Plan**
- [ ] A few concrete requests the skill must serve, written down
- [ ] The tools it needs, built in or MCP
- [ ] Which shape it is (output creation, workflow, tool companion)

**Write**
- [ ] Folder name and `name` field match, lower-case and hyphenated
- [ ] File is called exactly `SKILL.md`
- [ ] Frontmatter between `---` lines, valid YAML, no angle brackets
- [ ] `description` says what the skill does *and* when to use it
- [ ] Steps are specific, with expected results and failure handling
- [ ] At least one worked example
- [ ] Long material lives in `references/`, linked by path

**Test**
- [ ] Fires on obvious requests and on paraphrases
- [ ] Stays quiet on unrelated requests
- [ ] Normal path and at least one failure path produce the right result
- [ ] Measurably better than no skill

**Maintain**
- [ ] Watched in real use for missed or unwanted triggers
- [ ] Description and steps revised from what was seen
- [ ] `metadata.version` bumped and changelog updated

## B. Frontmatter at a glance

```yaml
---
name: release-hotfix                 # required
description: Cuts a patch release from the latest tag, runs the tests and
  tags the result. Use when the user asks for a hotfix or patch release.
                                     # required; under 1,024 characters
license: MIT                         # optional
allowed-tools: "Bash(git:*) Bash(make:*)"   # optional: limit tool use
compatibility: "Needs a shell with git"     # optional, short
metadata:                            # optional: any keys you like
  version: 1.0.0
  author: you
---
```

Not allowed: angle brackets anywhere in the frontmatter, names starting
with reserved prefixes such as `claude` or `anthropic`, and anything
that relies on YAML executing code (it is parsed safely).

## C. Where to find real examples

Anthropic publishes example skills in the
[`anthropics/skills`](https://github.com/anthropics/skills) repository,
including document-creation skills and `skill-creator`, the skill for
writing skills. Read a few before writing your own.

## D. Further reading

- The guide linked at the top of this page
- The Agent Skills documentation on Anthropic's docs site
- The Messages API reference, for attaching skills to a request
- The [MCP specification](https://modelcontextprotocol.io/specification/2025-06-18),
  for the protocol skills often sit on top of (module 5)

## E. One-page model

```
SKILL = a folder: SKILL.md (required) + optional resources

  1. frontmatter (name, description)     always visible to the model
  2. SKILL.md body (the procedure)       loaded when the skill is chosen
  3. references/, scripts/, assets/      loaded only when the body asks

A tool or MCP server gives the model the ability to act.
A skill tells it how and when to use that ability for one job.
```
