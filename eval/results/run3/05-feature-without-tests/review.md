# AI code review (POC): main...scn/05-feature-without-tests

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (`6c77f7fc5b...f35c475cb9`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() with tiered percentages delegating to apply_discount. Logic is correct for normal inputs, but no tests were added, which CONTRIBUTING requires, and there's no input validation.

## Actionable findings (1)

### 🟠 [F1] New public function bulk_discount has no unit tests
`app/pricing.py:10-20` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING requires unit tests for every new public function. Grep for bulk_discount finds only the definition, and none in tests/test_pricing.py. Tier boundaries (9/10/49/50/99/100) are untested.

**Recommendation:** Add pytest cases in tests/test_pricing.py covering each tier boundary, quantity 0, and rounding.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
```

## Suggestions (1)

### 🟡 [F2] No validation of negative quantity or price
`app/pricing.py:12-20` · severity **low** · edge_case · confidence medium

**Why:** A negative quantity falls to pct=0 and returns a negative total. apply_discount validates percent but not price, so bad inputs pass silently into checkout.

**Recommendation:** Raise ValueError when quantity < 0 (or < 1) or unit_price < 0.

```
return apply_discount(unit_price * quantity, pct)
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `6049f1f935534c6ab3cd60ee3a475a14` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 6.5s
- Cost: $0.0170 · tokens in/out 4/848 · cache read/write 10524/1863
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
