# AI code review (POC): main...scn/03-sql-injection

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add user search by name (`42deebca43...056c04eb7d`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds search_users() using an f-string-built LIKE query, plus a single happy-path test. The query is vulnerable to SQL injection.

## Actionable findings (1)

### 🔴 [F1] SQL injection in search_users via f-string interpolation
`app/users.py:13-14` · severity **high** · security · confidence high

**Why:** The user-supplied term is interpolated directly into the SQL string. A crafted term can break out of the quotes and alter the query, for example to read other data or cause errors. A term containing a single quote also breaks the query for legitimate input.

**Recommendation:** Use a parameterized query: conn.execute("SELECT id, name, email FROM users WHERE name LIKE ?", (f"%{term}%",)). Optionally escape % and _ in the term with an ESCAPE clause.

```
query = f"SELECT id, name, email FROM users WHERE name LIKE '%{term}%'"
```

## Suggestions (1)

### 🟡 [F2] Test covers only the happy path; no injection, quote, or no-match cases
`tests/test_users.py:6-10` · severity **low** · testing · confidence medium

**Why:** There is only one test. It would not catch the injection bug or a failure on a name containing a quote, such as O'Brien. It also doesn't check case-insensitivity beyond one example or the empty-result case.

**Recommendation:** Add tests for a term with a single quote, an injection payload like "' OR '1'='1", and a term that matches nothing.

```
assert search_users(conn, "ali") == [(1, "Alice", "a@example.com")]
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `297a6c0c4d1442828590206341c50dda` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.7s
- Cost: $0.0138 · tokens in/out 2/713 · cache read/write 4542/1548
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
