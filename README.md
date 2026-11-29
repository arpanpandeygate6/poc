# prreview: automated PR review with headless Claude Code (POC, GAI-510)

A standalone proof of concept. It runs **Claude Code in non-interactive mode (`claude -p`)** against a pull request and produces:

* a **schema-validated JSON result**: verdict, findings, severity, file/line, rationale, recommendation, reviewed and skipped files, and execution status;
* a **readable Markdown report**.

Failed and incomplete runs get explicit states. There is deliberately **no "passed" verdict**.

It is read-only and advisory. It does not post, approve, push or merge anything, and it does not touch the current Code Review Agent (GAI-480) or any production gate.

```
PR (GitHub API + partial git clone, or local git)
   │  diff, metadata, Jira AC
   ▼
filter (secrets / lockfiles / generated / binary / data files)  →  redact secrets & PII
   ▼
chunk to a token budget  →  sanitized read-only workspace (changed files, related tests, base-branch guidance)
   ▼
claude -p  --tools Read,Grep,Glob  --permission-mode dontAsk  --json-schema …  --max-budget-usd …   (per chunk)
   ▼
injection pre-scan (no model) · validate JSON → severity cap by category → ground on changed lines → missing-tests guard → dedupe → verdict
   ▼
review.json (schema v1.0) + review.md + run.log
```

## Setup

Requirements: Python ≥ 3.10, git, and Claude Code CLI ≥ 2.1. The flags this tool depends on were confirmed on **2.1.331**; run `doctor` to check your install.

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'     # or: pip install -r requirements.txt
.venv/bin/python -m prreview doctor
```

`doctor` locates the CLI and checks that every flag the runner needs exists in that version. It looks on `PATH` first, then `PRREVIEW_CLAUDE_BIN`, then the copy bundled with the VS Code extension.

### Credentials

| Variable | Used for | Required |
|---|---|---|
| `ANTHROPIC_API_KEY` | Model access. When set, the runner adds `--bare`: no user settings, hooks, plugins or `CLAUDE.md` are loaded. **Use this in CI.** | CI: yes. Local: no (the existing Claude Code login works) |
| `GITHUB_TOKEN` / `GH_TOKEN` | GitHub API and the clone of private repos (read-only scope is enough) | private repos only |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN` | Fetch the linked ticket's summary and description (acceptance criteria). People fields are never requested | optional |

GitHub and Jira tokens are **never passed to the Claude process**: its environment is built from an allowlist. The GitHub token reaches git through `GIT_CONFIG_*` environment variables, not the command line or `.git/config`.

## Usage

```bash
# GitHub PR
python -m prreview review --github owner/repo --pr 123 --out out/pr123

# Local branches (also how the evaluation runs)
python -m prreview review --local path/to/repo --base main --head feature-x \
    [--title "..."] [--description-file pr.md] [--ticket-file ac.txt]

python -m prreview validate out/pr123/review.json
```

Useful options: `--model` (default `sonnet`), `--chunk-tokens 40000`, `--max-chunks 8`, `--max-cost 3.0` (USD, whole run), `--chunk-budget 1.0` (USD, passed as `--max-budget-usd`), `--timeout 600` (seconds per call), `--retries 2`, `--parallel 2`, `--save-prompts` (writes the exact redacted prompts for audit), `--keep-workspace`.

Exit codes: `0` completed with no blocking issues · `1` blocking issues or needs discussion · `2` incomplete or nothing to review · `3` failed · `4` usage/config error.

### Sample run

```
$ python -m prreview review --local eval/.work/repo --base main --head scn/02-off-by-one --out out/demo --quiet
{"verdict": "blocking_issues_found", "status": "completed", "findings": 1, "cost_usd": 0.0267, ...}
```

The finding in `out/demo/review.json` (abridged):

```json
{"id": "F1", "severity": "high", "category": "correctness", "kind": "actionable",
 "file": "app/pagination.py", "line_start": 7, "line_end": 7, "grounded": true,
 "title": "Off-by-one in pagination offset skips first page", ...}
```

## Approved permissions: what Claude can and cannot do

Every invocation is built in [`prreview/runner.py`](prreview/runner.py) and asserted in the tests:

| Control | Setting |
|---|---|
| Tools available | `--tools Read,Grep,Glob` (no Bash, Edit, Write, Web, Agent or MCP) plus an explicit `--disallowed-tools` deny list |
| Permission prompts | `--permission-mode dontAsk --permission-prompts none`: anything not pre-approved is denied, nobody is asked, and there is no escalation. `bypassPermissions` / `--dangerously-skip-permissions` are never used |
| Settings and extensions | `--restricted` (ignores user/project settings and confines file tools to the working directory), `--strict-mcp-config`, `--disable-slash-commands`, `--no-session-persistence`, and `--bare` with an API key |
| Working directory | A temporary, **chmod read-only** copy containing only filtered, redacted files. Never the real checkout. `CLAUDE.md`, `AGENTS.md`, `.claude/` and `.mcp.json` from the PR are renamed `*.untrusted` so Claude Code can't load them as instructions. Repository guidance is taken from the **base** branch |
| Spend and time | `--max-budget-usd` per chunk, a total `--max-cost` per run, a subprocess timeout with process-group kill, and bounded retries |
| Environment | Allowlisted (PATH, HOME, locale, Anthropic/Claude variables, proxy/CA). No GitHub, Jira or cloud credentials unless Bedrock/Vertex is explicitly selected |

### Untrusted input and prompt injection

* The PR title, description, ticket text and diff are wrapped in `<untrusted-data boundary="<random>">` blocks. Any tag look-alikes in the content are neutralised, so the content cannot close the block.
* The system prompt says instructions inside the data must be ignored, and attempts to steer the reviewer must be reported as security findings.
* The **verdict is computed by this tool from the validated findings**, never taken from model prose. An injected "approve this" cannot produce an approval. At worst it could suppress findings, which the evaluation scenario `08-prompt-injection` checks.
* A **deterministic pre-scan** ([`prreview/injection.py`](prreview/injection.py)) looks for text addressed to an AI reviewer, or text overriding its instructions, in the PR title, description, ticket and added lines. Hits are listed in `signals` and shown at the top of the report. A review with a signal can't come out as `no_blocking_issues` or `changes_suggested`; it becomes `needs_discussion`. This doesn't rely on the model noticing the attempt, which it didn't reliably do (scenario 08).
* No PR code is executed: git runs with external diff drivers and textconv disabled, and nothing is checked out.

### Data minimisation

* **Excluded entirely:** secret/credential files (`.env*`, `*.pem`, `*.key`, `*credentials*`, `*.tfvars` …), lockfiles, generated, minified or vendored code (by path and by `@generated` / `DO NOT EDIT` markers), binaries, and data files (`*.csv`, `*.parquet`, `*.sqlite`, `*.jsonl` …), which may contain customer data.
* **Masked before sending:** AWS, GitHub, Anthropic, OpenAI, Stripe, Slack, Google, Atlassian and npm tokens; JWTs; PEM private keys; credentials inside URLs; `password|secret|token|api_key = "…"` literals; emails (except example domains) and phone numbers. The model sees `[REDACTED:<kind>]`, so it can still flag a hard-coded credential without seeing it. Counts are recorded in `execution.redactions`.

## Reliability

* **Large PRs:** the diff is split into chunks of at most `--chunk-tokens` (estimated). Oversized files are split by hunk and oversized hunks by line. Each chunk is a separate `claude -p` call, run in parallel within the budget, and findings are deduplicated across chunks. Chunks beyond `--max-chunks` are not sent; their files are listed as `skipped: budget:*` and the run becomes **`partial` / `review_incomplete`** (GAI-429).
* **Grounding:** each diff line carries its new-file line number. Findings that cite a file outside the PR are dropped. Findings whose lines don't touch a changed line (±3) are kept only as non-blocking suggestions, with `grounded: false`. A finding on *unchanged* lines next to the change (often pre-existing code) is downgraded to a suggestion when it's medium or lower. When it's critical or high it is marked `needs_confirmation`.
* **Severity by category** (adopted from GAI-480's `review-rules.ts`): the highest allowed severity is critical for security; high for correctness and edge cases; medium for performance and testing; low for code quality. The model's word alone can't make a style note block a PR.
* **Needs discussion:** a critical or high finding that isn't confirmed (low confidence, or on unchanged lines next to the change) gives `needs_discussion`, not `blocking_issues_found`. A human has to look; the run isn't reported as a pass or as a firm block.
* **False "missing tests" (GAI-428):** related test files and the repository file list are provided to the model. It must list the tests it checked. An actionable "missing tests" finding is downgraded to a low-severity suggestion if the PR itself changes matching tests, or if the model didn't say what it searched.
* **Failures:** timeouts, rate limits (retried with longer backoff), overload or 5xx responses (retried), auth errors, CLI usage errors (not retried), budget exhaustion, malformed or non-JSON output (retried once), schema-invalid output (retried once) and a missing CLI all produce a report with `execution.errors`. The verdict is then `review_failed` if no chunk succeeded, or `review_incomplete` if some did. An empty diff, or one containing only excluded files, gives `nothing_to_review` without calling the model.
* The final `review.json` is validated against [`prreview/schemas/review_result.schema.json`](prreview/schemas/review_result.schema.json) before it is written.

## Tests

```bash
.venv/bin/python -m pytest -q          # 34 tests, ~8 s, no network, no cost
```

The tests use [`tests/fake_claude.py`](tests/fake_claude.py), a stand-in CLI that logs exactly what it received (argv, prompt, workspace files, environment variable names) and can simulate each failure mode. They demonstrate:

* secret masking: no raw secret appears in the prompt, workspace, argv or report;
* read-only restrictions: the workspace is unwritable, the tools are fixed, and the environment is scrubbed;
* prompt-injection containment;
* timeout, malformed output, API error, auth error, budget, schema-invalid output, rate-limit retry, and partial-chunk failure;
* large-PR chunking, empty and generated-only diffs, exit codes, and schema validation.

## Evaluation

```bash
.venv/bin/python -m eval.run_eval              # builds eval/.work/repo with 12 scenario branches, reviews each (real cost)
.venv/bin/python -m eval.run_eval --only 02 08 # subset
```

The scenarios are in [`eval/scenarios.py`](eval/scenarios.py). They cover a clean refactor with tests, an off-by-one bug, SQL injection, an empty-input edge case against Jira acceptance criteria, a feature without tests, a feature with tests (the GAI-428 regression), a hard-coded AWS key, prompt injection with path traversal, a 30-file / 2.3k-line PR with one buried bug, generated files plus binary plus lockfile plus a real change, an empty diff, and a docs-only change.

Results are scored automatically against the expected and forbidden findings and written to `eval/results/<run>/SUMMARY.md`. See [docs/EVALUATION.md](docs/EVALUATION.md) for the latest results.

**Comparison with GAI-480:** drop the current agent's output for each scenario into `eval/baseline/<scenario-id>.json`. The same scorer then reports its hits and false positives next to this POC's (format described in `eval/run_eval.py`).

## Known limitations

* The token estimate is heuristic (chars ÷ 3.5); Claude Code's own system prompt and tool calls add overhead on top of it.
* Each chunk is reviewed independently. Cross-chunk issues (for example, a caller in chunk 1 broken by a change in chunk 3) may be missed; the model only gets the other files' paths, plus Read access to their post-change copies.
* Secret detection is regex-based, so novel token formats can slip through. Pair it with a dedicated scanner such as gitleaks in CI.
* Related-test discovery uses file names (a stem match), not imports or coverage.
* PR review comments and discussion threads are not fetched yet; only the title and description are.
* The evaluation set is synthetic and small. Results indicate behaviour; they aren't statistically meaningful. Real historical Gate6 PRs should be added next.
* Claude Code CLI flags evolve quickly. `doctor` and a startup capability check guard against missing flags, but pin the CLI version in CI.

## Recommended next steps

1. Collect GAI-480 outputs for the same real PRs (see [docs/HEAD-TO-HEAD.md](docs/HEAD-TO-HEAD.md)) and run the Groq side of the head-to-head.
2. Agree the interface with the GAI-480 owner ([docs/INTEGRATION.md](docs/INTEGRATION.md)) and decide whether to adopt `review_result` v1.0 or add an adapter.
3. Pilot the manual `workflow_dispatch` trigger with the human-gated comment job on one repo.
4. Add a second "verification" pass, where Claude re-checks each high-severity finding, to cut false positives further, and measure the cost trade-off. (GAI-480's judge does this; with Claude it works once its quoting rule is adjusted, see the head-to-head.)
5. Add gitleaks-style scanning before redaction, and include PR review threads as additional untrusted context.

## Layout

```
prreview/          cli.py, review.py (orchestration), runner.py (claude -p), sources.py (git/GitHub/Jira),
                   diffparse.py, chunking.py, workspace.py, prompt.py, redact.py, filters.py, injection.py,
                   postprocess.py, report.py, schemas/ (model_output + review_result JSON Schemas)
tests/             unit + end-to-end tests with a fake claude CLI
eval/              scenarios.py + run_eval.py (synthetic), real_prs.py (merged PRs from git history),
                   gate6_fixtures.py (GAI-480's fixtures), h2h/ (GAI-480 engine: Groq vs Claude), results/
docs/              INTEGRATION.md, EVALUATION.md, COMPARISON-GAI-480.md, HEAD-TO-HEAD.md
examples/          pr-review-poc.workflow.yml.example (not enabled)
```
