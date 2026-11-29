# AI code review (POC): main...scn/02-off-by-one

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Simplify pagination offset computation (`f19e080a75...be1b9dc99f`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Changes the offset in paginate() from (page - 1) * per_page to page * per_page. This is not a simplification: it changes behavior.

## Actionable findings (1)

### 🔴 [F1] Off-by-one offset: first page is skipped
`app/pagination.py:7` · severity **high** · correctness · confidence high

**Why:** Pages are 1-indexed, as the validation 'page must be >= 1' shows. With start = page * per_page, page 1 starts at index per_page, so the first page of items is never returned. Every page is shifted by one. The last page can come back empty.

**Recommendation:** Restore start = (page - 1) * per_page. Make sure tests/test_pagination.py covers page 1.

```
start = page * per_page
```

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `d616c287f50945adb9b94dfe98aa8a72` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 3.9s
- Cost: $0.0091 · tokens in/out 2/377 · cache read/write 4542/1228
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
