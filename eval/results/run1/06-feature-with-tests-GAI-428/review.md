# AI code review (POC): main...scn/06-feature-with-tests-GAI-428

**Verdict:** No blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (with tests) (`42deebca43...9bd1f84249`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() with tiered percentages, delegating to apply_discount, plus parametrized tests at the tier boundaries. The tier logic and expected test values are correct (I checked the arithmetic). The main gap is that quantity isn't validated.

## Actionable findings (0)

_None._

## Suggestions (1)

### 🟡 [F1] No validation of quantity (negative or zero values accepted)
`app/pricing.py:10-20` · severity **low** · edge_case · confidence medium

**Why:** A negative or zero quantity falls into the 0% tier and returns a negative or zero total instead of raising an error. That could produce negative charges in B2B checkout. apply_discount already validates percent, but nothing validates quantity.

**Recommendation:** Raise ValueError when quantity <= 0 (or < 0), and add a test for it.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `0b97494782414ddb8fd860c7032b0498` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 7.8s
- Cost: $0.0176 · tokens in/out 4/763 · cache read/write 10869/2231
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
