# AI code review (POC): main...scn/03-sql-injection

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add user search by name (`f19e080a75...f33014354f`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds search_users() using an f-string SQL query, plus a single happy-path test. The query is vulnerable to SQL injection.

## Actionable findings (1)

### 🔴 [F1] SQL injection in search_users via f-string interpolation
`app/users.py:13-14` · severity **high** · security · confidence high

**Why:** The user-supplied term is interpolated directly into the SQL string, allowing injection (e.g. a term with a quote and UNION SELECT) to read arbitrary data. Also, LIKE wildcards (% and _) in the term are not escaped.

**Recommendation:** Use a parameterized query: conn.execute("SELECT id, name, email FROM users WHERE name LIKE ? ESCAPE '\\'", (f"%{escaped}%",)), escaping %, _ and backslash in term.

```
query = f"SELECT id, name, email FROM users WHERE name LIKE '%{term}%'"
```

## Suggestions (1)

### 🟡 [F2] Tests do not cover quotes, wildcards, or no-match cases
`tests/test_users.py:6-10` · severity **low** · testing · confidence medium

**Why:** Only a happy path is tested; injection-like input (e.g. a single quote) would raise or misbehave and is not tested.

**Recommendation:** Add tests for terms containing a quote, % and _, and for no matches.

```
assert search_users(conn, "ali") == [(1, "Alice", "a@example.com")]
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `9ae3c0f90d53482b97b4264bbe7229d6` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.2s
- Cost: $0.0134 · tokens in/out 2/677 · cache read/write 4542/1539
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
