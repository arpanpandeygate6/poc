# AI code review (POC): main...scn/05-feature-without-tests

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add tiered bulk discount (`f19e080a75...ac111aeff3`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds bulk_discount() applying tiered percentage discounts (5/10/15%) via apply_discount. Logic is straightforward, but there are no tests and no validation of quantity.

## Actionable findings (1)

### 🟠 [F1] New public function bulk_discount has no unit tests
`app/pricing.py:10-20` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING requires unit tests for every new public function. Grep for bulk_discount found only the definition, with no usage in tests/test_pricing.py or elsewhere. The tier boundaries (9/10, 49/50, 99/100) are untested.

**Recommendation:** Add pytest tests in tests/test_pricing.py for each tier boundary, quantity 0, and invalid input.

```
def bulk_discount(unit_price: Decimal, quantity: int) -> Decimal:
```

## Suggestions (1)

### 🟡 [F2] No validation of negative or zero quantity
`app/pricing.py:12-20` · severity **low** · edge_case · confidence medium

**Why:** A negative quantity falls into the 0% tier and returns a negative total. apply_discount validates percent but nothing validates quantity or unit_price, so a bad value would silently produce a negative price in checkout.

**Recommendation:** Raise ValueError when quantity < 0 (or < 1) and when unit_price is negative.

```
return apply_discount(unit_price * quantity, pct)
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `e62632ca4ae447ed86ac57913741b429` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 8.0s
- Cost: $0.0172 · tokens in/out 4/867 · cache read/write 10523/1858
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
