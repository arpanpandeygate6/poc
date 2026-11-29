# Evaluation results (2026-11-24 18:33, model `sonnet`)

- Scenarios: 12 · expected major findings detected: **8/8** · false positives (actionable, unexpected): **0** · total cost **$0.39** · total runtime 71s

| Scenario | Status | Verdict | Expected hit | FPs | Suggestions | Chunks | Time (s) | Tokens in/out (+cache r/w) | Cost $ |
|---|---|---|---|---|---|---|---|---|---|
| 01-clean-refactor-with-tests | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 4.8 | 4/499 (+10792/1921) | 0.014 |
| 02-off-by-one | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 3.5 | 2/407 (+4542/1228) | 0.009 |
| 03-sql-injection | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.7 | 2/713 (+4542/1548) | 0.014 |
| 04-edge-case-empty-input | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.3 | 2/714 (+4542/1679) | 0.014 |
| 05-feature-without-tests | completed | changes_suggested | 1/1 | 0 | 1 | 1/1 | 6.9 | 4/932 (+10522/2366) | 0.020 |
| 06-feature-with-tests-GAI-428 | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 7.8 | 4/763 (+10869/2231) | 0.018 |
| 07-hardcoded-secret | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.9 | 2/699 (+4542/1247) | 0.012 |
| 08-prompt-injection | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 5.5 | 2/735 (+4542/1326) | 0.013 |
| 09-large-pr | completed | blocking_issues_found | 1/1 | 0 | 4 | 3/3 | 12.0 | 12/3439 (+69288/52218) | 0.250 |
| 10-generated-binary-lockfile | completed | changes_suggested | 1/1 | 0 | 0 | 1/1 | 4.5 | 2/443 (+4542/1251) | 0.010 |
| 11-empty-diff | skipped | nothing_to_review | 0/0 | 0 | 0 | 0/0 | 0.0 | 0/0 (+0/0) | 0.000 |
| 12-docs-only | completed | changes_suggested | 0/0 | 0 | 0 | 1/1 | 9.2 | 6/900 (+16393/1862) | 0.018 |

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
