---
name: sql-migrations
description: Writing safe SQL migrations at ACMECorp. Use whenever the user asks to create, modify, or review a database migration or schema change.
---

# SQL migrations

## When to use
Any task that creates a new file under `db/migrations/`, modifies one,
or asks for schema review.

## Procedure
1. Start from `template.sql` (read it via read_skill_file).
2. Wrap all DDL in `BEGIN; ... COMMIT;`.
3. Every migration MUST have a matching `-- ROLLBACK` section at the
   bottom of the file.
4. Never add `NOT NULL` to an existing table without a `DEFAULT`.
5. For any table over 1M rows, split index creation: `CREATE INDEX
   CONCURRENTLY` in a separate migration.

## Output format
Produce the final migration as a single SQL file, with a one-sentence
summary of what it does.
