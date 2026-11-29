# AI code review (POC): main...scn/02-off-by-one

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Simplify pagination offset computation (`42deebca43...e87371a32e`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Changes the offset in paginate() from (page - 1) * per_page to page * per_page. With 1-based pages (validated by page >= 1), this skips the first page of results and is a behavioral regression, not a cleanup.

## Actionable findings (1)

### 🔴 [F1] Off-by-one in pagination offset skips first page
`app/pagination.py:7` · severity **high** · correctness · confidence high

**Why:** The function validates page >= 1, so pages are 1-based. start = page * per_page makes page 1 start at per_page, so the first page of items is never returned. Every page is shifted by one, and the last page can come back empty. This is not a simplification of the old formula.

**Recommendation:** Restore start = (page - 1) * per_page. Check that tests/test_pagination.py covers page 1.

```
start = page * per_page
```

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `043a724d7ca1479898ce1858d467bc88` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 3.5s
- Cost: $0.0094 · tokens in/out 2/407 · cache read/write 4542/1228
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
