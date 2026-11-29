# AI code review (POC): main...scn/06-feature-with-tests-GAI-428

**Verdict:** No blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (with tests) (`6c77f7fc5b...da1d61c4c5`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() with tiered percentages that delegates to apply_discount, plus parametrized tier tests. I checked the expected test values by hand and they are correct. The only gap is that the function doesn't validate its inputs.

## Actionable findings (0)

_None._

## Suggestions (1)

### 🟡 [F1] No validation of negative or zero quantity
`app/pricing.py:10-20` · severity **low** · edge_case · confidence medium

**Why:** A negative quantity falls into the 0% tier and returns a negative total. Checkout code could then produce credits or refunds. apply_discount validates percent but nothing validates quantity or unit_price.

**Recommendation:** Raise ValueError when quantity is below 1 (or below 0, if zero is allowed). Add a test for the invalid-quantity case.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
    if quantity >= 100:
```

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `38b0eb824ad64fb7b4a33dff653a556a` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.1s
- Cost: $0.0139 · tokens in/out 2/631 · cache read/write 4542/1777
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
