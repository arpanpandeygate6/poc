# AI code review (POC): main...scn/05-feature-without-tests

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (`42deebca43...6c81ef597c`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() with tiered percentages that delegates to apply_discount. Logic is correct for valid input. No tests were added, and negative quantities are not validated.

## Actionable findings (1)

### 🟠 [F1] New public function bulk_discount has no unit tests
`app/pricing.py:10-20` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING requires unit tests for every new public function. A grep for bulk_discount finds only the definition, and none in tests/test_pricing.py. The tier boundaries (9/10/49/50/99/100) are untested.

**Recommendation:** Add pytest tests in tests/test_pricing.py covering each tier boundary, quantity 0, and invalid quantity.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
```

## Suggestions (1)

### 🟡 [F2] No validation of negative quantity or price
`app/pricing.py:12-20` · severity **low** · edge_case · confidence medium

**Why:** A negative quantity falls into the 0% tier and returns a negative total silently. This could produce credits or refunds in checkout.

**Recommendation:** Raise ValueError if quantity < 0 (or < 1) or unit_price < 0.

```
return apply_discount(unit_price * quantity, pct)
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `17cb5bdc5a724ce5b434be603999f465` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 6.9s
- Cost: $0.0198 · tokens in/out 4/932 · cache read/write 10522/2366
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
