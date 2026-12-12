---
name: code-review
description: Reviewing a short Python function for correctness. Use when the user asks you to check, verify, or review a small piece of Python code.
---

# Code review

## When to use
User provides a short Python function and asks whether it behaves
correctly, or asks for a review.

## Procedure
1. Read the function carefully.
2. If an arithmetic / addition tool is available (e.g. an MCP `add`
   tool), use it to VERIFY the function's output on at least one
   non-trivial input, rather than trusting the code visually.
3. If the task mentions a domain concept you don't know (e.g. a
   product plan), ask the relevant peer agent if available.
4. Produce a review with: correctness verdict, evidence (what you
   verified), and one suggested improvement.
5. Before returning to the user, get a critic_review pass on your
   draft and incorporate its feedback.

## Output format
A short review under 120 words, ending with "Verdict: PASS" or
"Verdict: FAIL".
