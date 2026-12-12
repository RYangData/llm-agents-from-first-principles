# 4.4 — Distribution and sharing

> A skill that works on your machine still has to reach other people.
> There are three routes (a Claude app, Claude Code, the API), and the
> format itself is published as an open standard so one skill can move
> between them.

My own notes. Product details here change quickly; check the
"Distribution and sharing" chapter of Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf)
and the current Claude documentation before relying on any of them.

---

## 1. Routes

| Who | How it gets the skill |
|---|---|
| One person | Download or clone the folder, then upload it (zipped if the app asks) in the Claude app's skills settings, or drop it into Claude Code's `skills/` directory. |
| An organisation | Admins can roll skills out across a workspace, so updates reach everyone from one place. |
| An application | The API: skills are managed through a skills endpoint and attached to a Messages request through its `container` parameter, together with the code execution tool that gives them somewhere to run. |

The format is published as **Agent Skills**, an open standard. As with
MCP, the idea is that a skill written once is not tied to one product.
If a skill depends on one platform's features, say so in the
`compatibility` frontmatter field.

Rough rule for choosing: people using a skill directly, or you testing
it, use the apps or Claude Code; programs, pipelines and anything at
scale use the API.

## 2. Publishing a skill

1. **Put it in a public repository** with a README at the repository
   root (not inside the skill folder) that explains what it does and
   how to install it, with an example.
2. **If it accompanies an MCP server,** link to it from the server's
   documentation and say what the pair does that the server alone
   doesn't.
3. **Give install steps a stranger can follow:** where to get the
   folder, where to upload or copy it, what to switch on (including any
   MCP connection it needs), and one request to try afterwards.

## 3. Describing it to people

The frontmatter description is written for the model. The README is
written for humans, and it should lead with the result, not the
mechanics:

- **Result first:** "Finds the commit that broke your build in a few
  minutes, without you driving git bisect by hand."
- **Mechanics first (weaker):** "A folder with YAML frontmatter and
  Markdown instructions that runs git bisect."

For a skill that sits on top of an MCP server, the useful framing is
that the server gives the model *access* and the skill gives it the
*procedure*: how your team actually uses that access.

## 4. Versions

The standard has no formal versioning yet. A workable habit: keep a
`version` under `metadata` in the frontmatter, bump it when the workflow
changes in a way users will notice, and keep a short changelog in the
repository README. Feed real failures back into the next version.

## 5. Safety rules that affect distribution

Frontmatter is placed in the model's system prompt, so the format
restricts it:

- no angle brackets (tag-like text could inject instructions);
- names may not start with reserved vendor prefixes such as `claude`
  or `anthropic`;
- the YAML is parsed safely, so it cannot execute anything.

Ordinary YAML values and your own metadata fields are fine, and the
description may run to 1,024 characters.

Scripts inside a skill's `scripts/` folder are just files. Whatever runs
them (a Claude app, the code execution tool, your own host) is
responsible for sandboxing them; the skill format does not.

## 6. Self-check

**Why keep the README outside the skill folder?**
The loader looks for `SKILL.md`; a README beside it is not used by the
model and invites people to edit the wrong file. Human documentation
belongs at the repository root.

**If the format is an open standard, why does the API need the code
execution tool?**
The standard describes the *files*. Code execution is the *runtime*
that lets a skill run its scripts and write files. The apps include a
runtime; through the API you add it to the request yourself.
