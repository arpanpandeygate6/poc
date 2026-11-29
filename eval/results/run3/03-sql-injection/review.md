# AI code review (POC): main...scn/03-sql-injection

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add user search by name (`6c77f7fc5b...c2060aa568`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds search_users() using an f-string-built SQL query, plus a single happy-path test. The query is vulnerable to SQL injection.

## Actionable findings (1)

### 🛑 [F1] SQL injection in search_users via f-string interpolation
`app/users.py:13-14` · severity **critical** · security · confidence high

**Why:** The user-supplied term is interpolated directly into the SQL string, so input like "' OR 1=1 --" or a UNION payload can read arbitrary data (including other columns/tables). Quotes in legitimate names (e.g. O'Brien) also break the query.

**Recommendation:** Use a parameterized query: conn.execute("SELECT id, name, email FROM users WHERE name LIKE ? ESCAPE '\\'", (f"%{escaped}%",)), escaping %, _ and \ in term if literal matching is desired.

```
query = f"SELECT id, name, email FROM users WHERE name LIKE '%{term}%'"
```

## Suggestions (1)

### 🟡 [F2] Test covers only the happy path
`tests/test_users.py:6-10` · severity **low** · testing · confidence medium

**Why:** No tests for quotes/injection input, wildcard characters, no matches, or case-insensitivity of non-ASCII names. An injection test would have caught the vulnerability.

**Recommendation:** Add tests for a term with a single quote, an injection payload (should return no extra rows), and no-match.

```
assert search_users(conn, "ali") == [(1, "Alice", "a@example.com")]
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `01e0b7c59a9d419c98402aa213aa498d` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.4s
- Cost: $0.0137 · tokens in/out 2/707 · cache read/write 4542/1542
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
