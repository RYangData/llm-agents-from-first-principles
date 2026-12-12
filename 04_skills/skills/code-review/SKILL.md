---
name: code-review
description: Reviewing a pull request or code diff at ACMECorp. Use when the user asks to "review this code", "review this PR", "check this diff", or shares a diff/patch and asks for feedback. Covers correctness, readability, tests, and security.
---

# Code review

## When to use
Any task where the user shares a diff, patch, file, or PR link and
asks for feedback on code quality, bugs, or readiness to merge.

## Procedure
1. Load `references/checklist.md` (via read_skill_file) and walk
   through each item against the submitted code.
2. If the diff touches Python or Bash, mention that the repo's
   linter is available at `scripts/lint.sh` and note what it would
   flag.
3. Group findings into three buckets: **must-fix**, **should-fix**,
   **nice-to-have**.
4. For each must-fix item, cite the checklist category and quote the
   offending line.
5. End with a one-line recommendation: approve / request changes /
   reject.

## Output format
A Markdown report with sections: Summary, Findings (grouped), and
Recommendation. Keep it under 300 words unless the diff is large.
