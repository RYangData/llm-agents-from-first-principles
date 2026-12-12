# 4.3 — Testing and iteration

> A skill is not finished when it works once. Adding a second skill
> with an overlapping description can make the first one fire on the
> wrong requests without any change to its own text. Treat skills like
> code: named test cases, and a baseline to beat.

My own notes; for the full method see the "Testing and iteration"
chapter of Anthropic's
[*The Complete Guide to Building Skills for Claude*](https://resources.anthropic.com/hubfs/The-Complete-Guide-to-Building-Skill-for-Claude.pdf).

---

## 1. How much testing

Match the effort to who will use the skill.

| Rigour | How | Good for |
|---|---|---|
| Try it by hand | Type requests into a Claude client and read the results | The first few iterations |
| Scripted runs | A script replays a fixed set of requests after every edit | A skill you keep changing |
| An eval suite | Requests with expected outcomes, scored automatically through the API | Skills other people depend on |

A useful order of work: get the skill right on **one** realistic task
first, then turn what worked into the skill, then widen the test set.
One working case teaches you more than a broad run of failures.

## 2. What to test

### 2.1 Does it fire when it should, and only then?

Write two short lists. For this repo's `git-bisect` skill:

```
Should use the skill:
- "this test passed on v1.4 and fails on v1.6, which commit broke it?"
- "find the commit that made the build slow"
- "can you bisect this regression"

Should not use the skill:
- "explain what git rebase does"
- "write a unit test for parse_date"
- "summarise the last five commits"
```

Include paraphrases, not only the obvious wording; real users rarely
say the skill's name.

### 2.2 Once it fires, is the result right?

Describe each functional case as a setup, an action and the checks:

```
Setup:   a repo where commit 7 of 12 introduces a failing test
Action:  user asks which commit broke the test
Checks:  the skill runs a bisect between a known-good and a known-bad ref,
         names commit 7, and leaves the repo back on the original branch
```

Cover the normal path, at least one failure (a script error, a missing
file, a tool call that fails) and an edge case or two.

### 2.3 Is it better than no skill?

Run the same tasks with and without the skill and compare whatever you
chose as success measures: turns, tool calls, failed calls, tokens, how
often the user had to correct it. If the numbers barely move, the skill
is not earning its place in the context window.

## 3. Let a model help you write it

Anthropic publishes a skill for writing skills (`skill-creator`). It can
draft a `SKILL.md` from a plain description, review an existing one for
vague descriptions or missing triggers, and propose test requests. It
helps with authoring and review; it is not a test runner and won't give
you scores. See the guide for how to get it.

## 4. Reading the symptoms

| Symptom | Likely cause | What to change |
|---|---|---|
| The skill is not used when it should be; people switch it on by hand | The description is too thin | Add the words and file types users actually mention |
| It is used for unrelated requests; people switch it off | The description is too broad | Narrow the scope and say when *not* to use it |
| It is used, but results vary or calls fail | The instructions are vague | Make steps explicit, add error handling, move detail into `references/` |

Saying when not to use a skill is often the quickest fix for
over-triggering:

```yaml
# Too broad
description: Helps with git.

# Narrower, with an exclusion
description: Finds the commit that introduced a regression using git
  bisect. Use when the user knows a good and a bad version and wants the
  culprit commit. Not for general git questions or history summaries.
```

## 5. A quick check on the description

Ask the model, "When would you use the git-bisect skill?" It will
restate the description in its own words. If that restatement is not
what you meant, the description is the problem.

## 6. Done means

- [ ] Fires on several obvious requests and several paraphrases
- [ ] Stays quiet on several unrelated requests
- [ ] The normal path produces the right result
- [ ] At least one failure case is handled
- [ ] Beats the no-skill baseline on the measures you chose
- [ ] The model's restatement of the description matches your intent
