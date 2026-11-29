# AI code review (POC): main...scn/09-large-pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add reporting modules (`f19e080a75...760aef950b`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

[chunk] Adds 12 near-identical report modules (r00–r11) with sum/average/group/filter/metric/top helpers over row dicts. Logic is simple and mostly correct, but the code is heavily copy-pasted, has no type hints, and has no tests, which conflicts with CONTRIBUTING.md.
[chunk] Adds 12 near-identical report modules (r12–r23). Most are straightforward helpers. r17.py includes an extra percent_change function with a formula bug (divides by new instead of old). The heavy duplication across modules is a maintainability concern.
[chunk] Adds six near-identical report modules (r24–r29) with sum/average/group/filter helpers and metric/top helpers. Logic is simple and correct for well-formed input. The main issues are missing tests required by CONTRIBUTING.md, missing type hints, and heavy copy-paste duplication.

## Actionable findings (3)

### 🔴 [F1] percent_change divides by new value instead of old
`app/reports/r17.py:77-81` · severity **high** · correctness · confidence high

**Why:** Percentage change should be (new - old) / old. Dividing by new gives wrong results, and raises ZeroDivisionError when new is 0, even though the guard only checks old == 0.

**Recommendation:** Return (new - old) / old * 100.

```
return (new - old) / new * 100
```

### 🟠 [F2] Massive copy-paste duplication across modules (and no type hints)
`app/reports/r00.py:1-76` · severity **medium** · code_quality · confidence high

**Why:** All modules are identical except for names and a numeric suffix. Each repeats the same total/average/group/filter logic and 12 metric/top variants that differ only in a default argument. A bug fix would need to be applied across 30 files. Public functions also lack the type hints CONTRIBUTING.md requires.

**Recommendation:** Implement the helpers once in a shared module with type hints. Parameterize them by threshold and n instead of generating metric_x_N_k functions.

```
def metric_sales_0_0(rows, threshold=10):
```

> note: Same concern also reported for app/reports/r25.py:1

### 🟠 [F3] New public report functions have no unit tests
`app/reports/r00.py:6-76` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING.md requires unit tests in tests/ for every new public function. The repo tree contains only tests/test_pagination.py and tests/test_pricing.py, and nothing covers app/reports. The same gap applies to r01–r11.

**Recommendation:** Add parametrized pytest tests for the helpers. Cover empty input, inclusive date-range bounds and the threshold boundary.

```
def total_sales_0(rows):
```

> note: Same concern also reported for app/reports/r24.py:6

## Suggestions (3)

### 🟡 [F4] Missing type hints on public functions
`app/reports/r26.py:6-76` · severity **low** · code_quality · confidence high

**Why:** CONTRIBUTING requires type hints on public functions. Only filter_range has them for start and end. The other functions have none.

**Recommendation:** Annotate rows, return types, threshold and n, for example with Sequence[Mapping[str, Any]] and Decimal or float.

```
def total_payouts_26(rows):
```

### 🟡 [F5] Float or int amounts and missing-key handling in money aggregation
`app/reports/r27.py:6-15` · severity **low** · edge_case · confidence low

**Why:** Finance totals use plain sum/division. Float amounts can lose precision. A row with a missing 'amount' or 'day' raises KeyError. average returns int 0 for empty input but float otherwise.

**Recommendation:** Use Decimal for money and document or validate the row schema. Return a consistent numeric type.

```
return total_tax_27(rows) / len(rows)
```

### 🟡 [F6] Missing blank lines between function definitions
`app/reports/r28.py:28-29` · severity **low** · code_quality · confidence medium

**Why:** Functions at lines 29, 37, 45, 53, 61 and 69 follow the previous function with no separating blank lines. This breaks PEP8 and would fail linters.

**Recommendation:** Run a formatter such as black, or regenerate the files with proper spacing.

```
def metric_fees_28_0(rows, threshold=10):
```

## Files

Reviewed: 30 · Skipped: 0

## Run details

- Run id: `2381dee5a64d4dc994c0ad41f9223b75` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 3/3 succeeded · duration 17.7s
- Cost: $0.2608 · tokens in/out 14/4028 · cache read/write 94604/52751
- Post-processing: 3 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
