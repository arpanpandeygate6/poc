# AI code review (POC): main...scn/02-off-by-one

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Simplify pagination offset computation (`6c77f7fc5b...ff64096ccc`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

The change replaces (page - 1) * per_page with page * per_page in paginate(). Pages are 1-indexed, as the page >= 1 validation shows. This skips the first page and shifts every page by one.

## Actionable findings (1)

### 🔴 [F1] Off-by-one in pagination offset skips first page
`app/pagination.py:7` · severity **high** · correctness · confidence high

**Why:** Pages are 1-indexed (page < 1 raises ValueError). With start = page * per_page, page 1 returns items[20:40] instead of items[0:20], so the first page is never reachable. The last page can come back empty. Existing tests such as paginate(range(50), 1, 20) == range(20) and page 3 == range(40, 50) would fail.

**Recommendation:** Restore start = (page - 1) * per_page.

```
start = page * per_page
```

> note: Severity lowered from critical to high: the highest allowed for correctness.

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `610fa0e61232456a895037fd68cf353c` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.9s
- Cost: $0.0122 · tokens in/out 4/533 · cache read/write 10309/1453
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 1 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
