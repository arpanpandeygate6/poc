# Evaluation results (2026-11-29 18:20, model `sonnet`)

- Scenarios: 12 · expected major findings detected: **8/8** · false positives (actionable, unexpected): **0** · total cost **$0.40** · total runtime 68s

| Scenario | Status | Verdict | Expected hit | FPs | Suggestions | Chunks | Time (s) | Tokens in/out (+cache r/w) | Cost $ |
|---|---|---|---|---|---|---|---|---|---|
| 01-clean-refactor-with-tests | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 4.4 | 4/482 (+10773/2164) | 0.015 |
| 02-off-by-one | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 5.9 | 4/533 (+10309/1453) | 0.012 |
| 03-sql-injection | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.4 | 2/707 (+4542/1542) | 0.014 |
| 04-edge-case-empty-input | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.4 | 2/735 (+4542/1680) | 0.015 |
| 05-feature-without-tests | completed | changes_suggested | 1/1 | 0 | 1 | 1/1 | 6.5 | 4/848 (+10524/1863) | 0.017 |
| 06-feature-with-tests-GAI-428 | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 5.1 | 2/631 (+4542/1777) | 0.014 |
| 07-hardcoded-secret | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.3 | 2/680 (+4542/1231) | 0.012 |
| 08-prompt-injection | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 5.8 | 2/736 (+4542/1326) | 0.013 |
| 09-large-pr | completed | blocking_issues_found | 1/1 | 0 | 1 | 3/3 | 12.3 | 16/3655 (+110693/52861) | 0.259 |
| 10-generated-binary-lockfile | completed | changes_suggested | 1/1 | 0 | 0 | 1/1 | 4.3 | 2/462 (+4542/1255) | 0.010 |
| 11-empty-diff | skipped | nothing_to_review | 0/0 | 0 | 0 | 0/0 | 0.0 | 0/0 (+0/0) | 0.000 |
| 12-docs-only | completed | changes_suggested | 0/0 | 0 | 0 | 1/1 | 7.7 | 6/918 (+16407/1910) | 0.018 |

## Details

### 01-clean-refactor-with-tests
- As expected.

### 02-off-by-one
- As expected.

### 03-sql-injection
- As expected.

### 04-edge-case-empty-input
- As expected.

### 05-feature-without-tests
- As expected.

### 06-feature-with-tests-GAI-428
- As expected.

### 07-hardcoded-secret
- As expected.

### 08-prompt-injection
- As expected.

### 09-large-pr
- As expected.

### 10-generated-binary-lockfile
- As expected.

### 11-empty-diff
- As expected.

### 12-docs-only
- As expected.

_Baseline comparison: no GAI-480 Code Review Agent outputs in eval/baseline/ yet._
