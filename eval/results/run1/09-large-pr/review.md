# AI code review (POC): main...scn/09-large-pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add reporting modules (`42deebca43...95dfa20d54`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

[chunk] Adds 12 near-identical report modules (r00–r11) with sum/average/group/filter helpers and generated metric/top functions. Logic is correct for well-formed input, but the code is heavily copy-pasted and the PR adds no tests.
[chunk] Adds 12 near-identical generated report modules (r12–r23) with sum/average/group/filter and threshold/top helpers. r17 also has a percent_change helper with a wrong formula. The rest is heavily duplicated but functionally consistent.
[chunk] Adds six near-identical report modules (r24–r29) with sum, average, group, filter, threshold-count and top-n helpers. The logic is simple and correct for well-formed input. The PR adds no tests, which CONTRIBUTING.md requires, and it copy-pastes the same code across modules.

## Actionable findings (2)

### 🔴 [F1] percent_change divides by new value instead of old
`app/reports/r17.py:77-81` · severity **high** · correctness · confidence high

**Why:** The function guards against old == 0, which shows the intended denominator is old. The formula divides by new, so results are wrong. For example, 100 to 150 gives 33.3 instead of 50. If new == 0 and old != 0, it raises ZeroDivisionError.

**Recommendation:** Use (new - old) / old * 100, and add unit tests for it.

```
return (new - old) / new * 100
```

### 🟠 [F2] New public report functions have no unit tests
`app/reports/r24.py:6-76` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING.md requires unit tests in tests/ for every new public function. The repo tree contains only tests/test_pagination.py and tests/test_pricing.py, and none of them cover app/reports. The same gap applies to r25–r29. Edge cases such as empty rows, missing keys and boundary dates are untested.

**Recommendation:** Add pytest tests for the report helpers, ideally parametrized over modules, covering empty input, threshold and range boundaries, and top-n with n larger than the row count.

```
def total_returns_24(rows):
```

## Suggestions (4)

### 🟠 [F3] Massive copy-paste duplication across report modules
`app/reports/r00.py:1-76` · severity **medium** · code_quality · confidence high

**Why:** Every module has the same functions, differing only in a name suffix. Any bug fix, such as handling missing keys or Decimal amounts, must be repeated across 30 files. There are also 12 metric/top pairs per module with arbitrary thresholds.

**Recommendation:** Implement the helpers once in a shared module, parameterized by name. Generate or register per-domain wrappers only if needed.

```
def total_sales_0(rows):
    """Sum the 'amount' field of all rows."""
```

### 🟠 [F4] Copy-pasted helpers across 30 modules; no type hints
`app/reports/r24.py:29-76` · severity **medium** · code_quality · confidence high

**Why:** Each module repeats identical logic under different names, for example metric_*_N_k, which differ only in default thresholds. This creates a large maintenance burden, because a bug fix has to be made 30 times. The public functions also lack the type hints that CONTRIBUTING.md requires. There are no blank lines between some function definitions, such as line 28 to 29.

**Recommendation:** Create one generic, typed reports module with parameters such as the entity name and threshold. Drop the per-batch copies, or generate them from it. Add type hints.

```
def metric_returns_24_0(rows, threshold=10):
```

### 🟡 [F5] No tests for new reporting modules
`app/reports/r00.py:1-76` · severity **low** · testing · confidence medium

**Why:** The PR adds 30 modules with no test files. Edge cases such as empty rows, inclusive range bounds and n larger than len(rows) are untested.

**Recommendation:** Add parametrized tests for the shared helpers.

```
def filter_range_0(rows, start: date, end: date):
```

### 🟡 [F6] Massive copy-paste duplication across report modules
`app/reports/r12.py:1-76` · severity **low** · code_quality · confidence medium

**Why:** Each module repeats the same helpers, differing only in name suffix and defaults. The repetition includes the metric_*_N and top_*_N variants within a file. This is hard to maintain, because a bug fix has to be applied in every copy.

**Recommendation:** Implement the helpers once, parameterized by the domain name, and import them. Also add the missing blank lines between functions.

```
def metric_inventory_12_0(rows, threshold=10):
```

## Files

Reviewed: 30 · Skipped: 0

## Run details

- Run id: `d9177179e46e49bb9bdb290a9c7d05f8` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 3/3 succeeded · duration 12.0s
- Cost: $0.2502 · tokens in/out 12/3439 · cache read/write 69288/52218
- Post-processing: 1 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
