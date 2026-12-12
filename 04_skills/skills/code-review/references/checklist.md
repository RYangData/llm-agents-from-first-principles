# ACMECorp code-review checklist

A skill-bundled reference. Loaded only when the `code-review` skill
tells the model to consult it.

## Correctness
- Does the change do what the PR description says it does?
- Are edge cases handled (empty input, nulls, large input)?
- Are error paths exercised, not just the happy path?

## Readability
- Are names descriptive (not `tmp`, `data`, `x`)?
- Is the function under ~50 lines? If not, is the length justified?
- Does the code tell a story top-to-bottom, or does it jump around?

## Tests
- Is there at least one test per new branch of logic?
- Do tests fail if you revert the production change?
- Are tests hermetic (no network, no real DB, no wall-clock time)?

## Security
- Any user input reaching SQL, shell, or eval paths?
- Any secrets in the diff (API keys, tokens, passwords)?
- Any new dependencies — are they pinned? audited?

## Performance (soft checks)
- Any N+1 queries introduced?
- Any unbounded loops or recursive calls on user input?
- Any new allocations inside a hot loop?

## Style
- Follows existing file conventions (no mixed tabs/spaces, imports
  grouped, etc.)?
- Comments explain *why*, not *what*?
