---
name: git-bisect
description: Finding the commit that introduced a regression using git bisect. Use when the user reports "this broke between version X and Y" or "find the bad commit".
---

# git bisect

## When to use
The user knows of a "good" commit (or tag) where behaviour was correct
and a "bad" commit (often HEAD) where it is broken, and wants to find
the first bad commit.

## Procedure
1. Confirm with the user: known-good ref, known-bad ref, and the
   reproducer (a command, a test, or manual steps).
2. Start: `git bisect start <bad> <good>`.
3. On each checkout, run the reproducer. Report `git bisect good` or
   `git bisect bad`.
4. When bisect names a commit, finish with `git bisect reset` and
   summarise the offending commit (hash, subject, author, diff size).

## Tip
If the reproducer is automatable, use `git bisect run <cmd>` and let
git drive. This is much faster than manual bisecting.
