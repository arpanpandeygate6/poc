# AI code review (POC): main...scn/04-edge-case-empty-input

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** SHOP-42 Add average_price helper (`42deebca43...be4409ccaa`)  
**Ticket:** SHOP-42

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds average_price helper and one test. The helper does not handle empty lists, which the ticket explicitly requires to return Decimal('0.00'); it would raise an error instead. Tests do not cover the empty case.

## Actionable findings (1)

### 🔴 [F1] average_price fails on empty list instead of returning Decimal('0.00')
`app/pricing.py:10-13` · severity **high** · correctness · confidence high

**Why:** For an empty list, total / len(prices) divides Decimal by zero and raises decimal.DivisionByZero/InvalidOperation. The acceptance criteria require Decimal('0.00') for empty baskets, which the ticket calls common.

**Recommendation:** Add `if not prices: return Decimal("0.00")` before the division.

```
return (total / len(prices)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
```

## Suggestions (1)

### 🟡 [F2] No test for empty list or rounding behavior of average_price
`tests/test_pricing.py:15-17` · severity **low** · testing · confidence high

**Why:** The only test covers a simple case. The empty-basket requirement and ROUND_HALF_UP rounding are untested, which would have caught the empty-list bug.

**Recommendation:** Add tests for average_price([]) == Decimal('0.00') and a case that needs rounding (e.g. [1.00, 1.00, 1.01]).

```
assert average_price([Decimal("1.00"), Decimal("2.00")]) == Decimal("1.50")
```

> note: This PR also changes test file(s) tests/test_pricing.py; verify before treating tests as missing.

## Files

Reviewed: 2 · Skipped: 0

## Run details

- Run id: `8a90bdafeb1f4183be58c290df1207d8` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.3s
- Cost: $0.0143 · tokens in/out 2/714 · cache read/write 4542/1679
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 1 downgraded
- Redactions applied before sending to the model: none
