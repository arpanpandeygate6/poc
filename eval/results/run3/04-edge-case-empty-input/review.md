# AI code review (POC): main...scn/04-edge-case-empty-input

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** SHOP-42 Add average_price helper (`6c77f7fc5b...deede29186`)  
**Ticket:** SHOP-42

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds average_price helper and one test. The helper doesn't handle an empty list, so it raises an error where the ticket requires Decimal('0.00'). The tests don't cover the empty case.

## Actionable findings (1)

### 🔴 [F1] average_price fails on empty list instead of returning Decimal('0.00')
`app/pricing.py:12-13` · severity **high** · correctness · confidence high

**Why:** With an empty list, total / len(prices) divides Decimal 0 by int 0 and raises decimal.DivisionUndefined (an InvalidOperation). The ticket explicitly requires Decimal('0.00') for empty baskets, which are common.

**Recommendation:** Add `if not prices: return Decimal('0.00')` before the division.

```
return (total / len(prices)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

## Suggestions (1)

### 🟡 [F2] No test for empty list or rounding behavior
`tests/test_pricing.py:15-17` · severity **low** · testing · confidence high

**Why:** The only test covers a simple two-item case. The acceptance criteria require empty-list behavior, and that case is untested (and currently broken). Rounding is also untested.

**Recommendation:** Add tests: average_price([]) == Decimal('0.00'), and a rounding case such as [1.00, 1.00, 1.01] -> 1.00 or a half-up case.

```
def test_average_price():
    from app.pricing import average_price
    assert average_price([Decimal("1.00"), Decimal("2.00")]) == Decimal("1.50")
```

> note: This PR also changes test file(s) tests/test_pricing.py; verify before treating tests as missing.

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `a36c85a9e9cc48688730f3809f243dee` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.4s
- Cost: $0.0145 · tokens in/out 2/735 · cache read/write 4542/1680
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 1 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
