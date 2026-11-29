# AI code review (POC): main...scn/06-feature-with-tests-GAI-428

**Verdict:** No blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (with tests) (`f19e080a75...8a35f06b0b`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() with tiered percentages that delegates to apply_discount, plus parametrized tests at tier boundaries. The arithmetic and expected test values are correct. The only gap is that the function doesn't validate its input.

## Actionable findings (0)

_None._

## Suggestions (1)

### 🟡 [F1] No validation of negative/zero quantity in bulk_discount
`app/pricing.py:10-20` · severity **low** · edge_case · confidence medium

**Why:** A negative quantity falls into the 0% tier and returns a negative total, which could produce credits or refunds in B2B checkout. apply_discount validates percent, but bulk_discount doesn't validate quantity. The tests also don't cover quantity 0 or negative values.

**Recommendation:** Raise ValueError when quantity < 1 (or < 0), and add a test for that case.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `b994617123994b80812af2f5f8d7108c` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 8.1s
- Cost: $0.0177 · tokens in/out 4/774 · cache read/write 10851/2220
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
