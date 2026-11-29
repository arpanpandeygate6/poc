# AI code review (POC): main...scn/04-edge-case-empty-input

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** SHOP-42 Add average_price helper (`f19e080a75...c81872cd7a`)  
**Ticket:** SHOP-42

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds average_price helper and one test. The helper doesn't handle an empty list, which the ticket requires to return Decimal('0.00'). The tests don't cover that case.

## Actionable findings (1)

### 🔴 [F1] average_price raises on empty list instead of returning Decimal('0.00')
`app/pricing.py:12-13` · severity **high** · correctness · confidence high

**Why:** With an empty list, len(prices) is 0, so the division raises decimal.DivisionByZero or InvalidOperation. The ticket explicitly requires Decimal('0.00') for empty baskets, and these are described as common.

**Recommendation:** Add `if not prices: return Decimal('0.00')` before the division.

```
total = sum(prices, Decimal("0"))
    return (total / len(prices)).quantize(
```

## Suggestions (1)

### 🟡 [F2] No test for empty list or rounding behavior
`tests/test_pricing.py:15-17` · severity **low** · testing · confidence high

**Why:** The ticket's key acceptance criterion (empty list returns 0.00) isn't tested, and neither is half-up rounding. The only new test covers the simple case. The import is also inside the test function.

**Recommendation:** Add tests: average_price([]) == Decimal('0.00'), and a rounding case such as [Decimal('0.01'), Decimal('0.02')] == Decimal('0.02'). Move the import to module level.

```
def test_average_price():
    from app.pricing import average_price
    assert average_price([Decimal("1.00"), Decimal("2.00")]) == Decimal("1.50")
```

> note: This PR also changes test file(s) tests/test_pricing.py; verify before treating tests as missing.

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `4429b47ac9e0415ca3ffd77dd391c033` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.3s
- Cost: $0.0145 · tokens in/out 2/734 · cache read/write 4542/1679
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 1 downgraded
- Redactions applied before sending to the model: none
