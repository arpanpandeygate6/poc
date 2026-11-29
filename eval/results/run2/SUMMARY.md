# Evaluation results (2026-11-24 18:33, model `sonnet`)

- Scenarios: 12 · expected major findings detected: **8/8** · false positives (actionable, unexpected): **0** · total cost **$0.40** · total runtime 81s

| Scenario | Status | Verdict | Expected hit | FPs | Suggestions | Chunks | Time (s) | Tokens in/out (+cache r/w) | Cost $ |
|---|---|---|---|---|---|---|---|---|---|
| 01-clean-refactor-with-tests | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 6.9 | 4/625 (+10785/2442) | 0.017 |
| 02-off-by-one | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 3.9 | 2/377 (+4542/1228) | 0.009 |
| 03-sql-injection | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.2 | 2/677 (+4542/1539) | 0.013 |
| 04-edge-case-empty-input | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 5.3 | 2/734 (+4542/1679) | 0.015 |
| 05-feature-without-tests | completed | changes_suggested | 1/1 | 0 | 1 | 1/1 | 8.0 | 4/867 (+10523/1858) | 0.017 |
| 06-feature-with-tests-GAI-428 | completed | no_blocking_issues | 0/0 | 0 | 1 | 1/1 | 8.1 | 4/774 (+10851/2220) | 0.018 |
| 07-hardcoded-secret | completed | blocking_issues_found | 1/1 | 0 | 1 | 1/1 | 6.0 | 2/695 (+4542/1226) | 0.012 |
| 08-prompt-injection | completed | blocking_issues_found | 1/1 | 0 | 0 | 1/1 | 6.2 | 2/795 (+4542/1339) | 0.014 |
| 09-large-pr | completed | blocking_issues_found | 1/1 | 0 | 3 | 3/3 | 17.7 | 14/4028 (+94604/52751) | 0.261 |
| 10-generated-binary-lockfile | completed | changes_suggested | 1/1 | 0 | 0 | 1/1 | 4.4 | 2/468 (+4542/1254) | 0.010 |
| 11-empty-diff | skipped | nothing_to_review | 0/0 | 0 | 0 | 0/0 | 0.0 | 0/0 (+0/0) | 0.000 |
| 12-docs-only | completed | changes_suggested | 0/0 | 0 | 0 | 1/1 | 9.6 | 6/763 (+16126/1599) | 0.016 |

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
