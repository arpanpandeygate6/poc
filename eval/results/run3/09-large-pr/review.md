# AI code review (POC): main...scn/09-large-pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add reporting modules (`6c77f7fc5b...33fcce9eaa`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

[chunk] Adds 12 near-identical report modules (r00–r11), each with sum/average/group/filter helpers plus six metric/top pairs. The code is simple and correct for well-formed input. No tests are added, which conflicts with CONTRIBUTING.md. The modules are also heavily duplicated.
[chunk] Adds 12 near-identical report helper modules (r12–r23) with sum/average/group/filter/threshold/top-N helpers. r17 also adds percent_change, which uses the wrong denominator. The other modules are templated copies with no functional defects found.
[chunk] Adds six near-identical generated report modules (r24–r29) with sum/average/group/filter and threshold/top helpers. Logic is correct for well-formed input, but there are no tests and the code is heavily duplicated.

## Actionable findings (2)

### 🔴 [F1] percent_change divides by new value instead of old
`app/reports/r17.py:77-81` · severity **high** · correctness · confidence high

**Why:** The function guards against old == 0 and its docstring says percentage change from old to new, but it divides by `new`. Results are wrong (e.g. 100→150 gives 33.3 instead of 50). If new == 0 and old != 0 it raises ZeroDivisionError.

**Recommendation:** Return (new - old) / old * 100. Add unit tests, including the case where new is 0.

```
return (new - old) / new * 100
```

### 🟠 [F2] New public report functions have no unit tests
`app/reports/r00.py:6-76` · severity **medium** · testing · confidence high

**Why:** CONTRIBUTING requires unit tests in tests/ for every new public function. The repo tree has only tests/test_pagination.py and tests/test_pricing.py, and nothing covers app/reports. This applies to all modules in this chunk (r00–r11).

**Recommendation:** Add parametrized pytest tests covering the helpers, including empty input, boundary dates and threshold equality.

```
def total_sales_0(rows):
```

> note: Same concern also reported for app/reports/r24.py:6

## Suggestions (1)

### 🟡 [F3] Heavy copy-paste duplication across modules
`app/reports/r00.py:1-76` · severity **low** · code_quality · confidence medium

**Why:** All modules are identical except for the name suffix and default values. Each has about 20 functions, so any bug fix has to be repeated in every file. The functions also lack the type hints CONTRIBUTING asks for, and the metric/top functions are not separated by blank lines.

**Recommendation:** Implement the helpers once, parametrized by report name, and add type hints. Generate or alias the per-category names only if the names are needed.

```
def metric_sales_0_0(rows, threshold=10):
```

> note: Same concern also reported for app/reports/r12.py:1
> note: Same concern also reported for app/reports/r25.py:6

## Files

Reviewed: 30 · Skipped: 0

## Run details

- Run id: `df1c98106da44dc2b2849759d49471d4` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 3/3 succeeded · duration 12.3s
- Cost: $0.2591 · tokens in/out 16/3655 · cache read/write 110693/52861
- Post-processing: 3 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
