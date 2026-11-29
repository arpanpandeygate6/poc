# Integration proposal (GAI-510 → GAI-480)

Status: **proposal only.** Nothing here is enabled, and no production merge or review gate is changed by this POC.

## 1. How a run could be triggered

| Option | Trigger | Pros | Cons |
|---|---|---|---|
| A. Manual (recommended first) | `workflow_dispatch` with a PR number, or a local CLI run | Zero risk; good for side-by-side comparison with GAI-480 | Needs a person to start it |
| B. Label | Maintainer adds the `ai-review` label (`pull_request: labeled`) | Opt-in per PR; controls cost | Fork PRs get no secrets on `pull_request` (acceptable: skip them) |
| C. Automatic | `pull_request: opened / synchronize / ready_for_review` (skipping drafts) | Full coverage | Cost on every push; turn on only after evaluation sign-off |

Rules for any option:

* **Never use `pull_request_target` combined with checking out PR code.** The runner doesn't need a checkout: it reads the PR through git objects and never executes PR code.
* Use a dedicated, spend-limited `ANTHROPIC_API_KEY` stored as a repository/org secret. The runner switches to `--bare`, so no user settings or `CLAUDE.md` files are loaded.
* Set `--max-cost` per run and use a `concurrency` group per PR, so a new push cancels the stale review.
* Report the result as a **neutral** Check Run or job summary. It must never be a required status check.

A ready-to-adapt workflow is in [`examples/pr-review-poc.workflow.yml.example`](../examples/pr-review-poc.workflow.yml.example).

## 2. Where a human-reviewed comment could be posted

1. **Job summary + artifact (default):** `review.md` and `review.json` are uploaded. Nothing is visible on the PR.
2. **Human-gated PR comment:** a second job runs in a protected GitHub Environment (`ai-review-post`), so a reviewer must click *Approve* before a single PR comment is posted. It posts only when `execution.status == "completed"`. Incomplete or failed runs are never posted as if they were a review.
3. **Later:** inline review comments using `findings[].file/line_start`, posted as `COMMENT` reviews only (never `APPROVE` or `REQUEST_CHANGES`). Only `grounded: true` findings would be posted inline.

## 3. Interface for the existing Code Review Agent (GAI-480)

The contract is `prreview/schemas/review_result.schema.json` (`schema_version: "1.0"`). The agent should:

* call `prreview review ... --out DIR` (or import `prreview.review.review()`), then
* validate `DIR/review.json` against the schema (`prreview validate`) before reading it, and
* branch on `execution.status` first, then on `verdict`:

| `execution.status` | `verdict` | Meaning for the agent |
|---|---|---|
| completed | `no_blocking_issues` / `changes_suggested` / `blocking_issues_found` | Full review; findings can be shown |
| completed | `needs_discussion` | A serious finding needs a human to confirm it (`needs_confirmation: true`), or the PR contains text aimed at the AI reviewer (`signals`). Never auto-approve |
| partial | `review_incomplete` | Some files or chunks were not reviewed (see `files.skipped`, `execution.errors`). Never show as passed |
| failed | `review_failed` | No review. Fall back to the current agent or a human |
| skipped | `nothing_to_review` | Empty diff, or only excluded files (lockfiles, generated code, binaries) |

Each finding has the fields `id`, `severity`, `category`, `kind` (actionable or suggestion), `file`, `line_start`, `line_end`, `title`, `rationale`, `recommendation`, `confidence`, `evidence`, `grounded`, `needs_confirmation`, `chunks` and `notes`. The top-level `signals` lists prompt-injection pre-scan hits.

Process exit codes: 0 = completed, no blocking issues; 1 = blocking issues or needs discussion; 2 = incomplete or nothing to review; 3 = failed; 4 = usage error.

### Open questions for the GAI-480 owner (Pratham Bagora)

1. Does the agent prefer to shell out to the CLI, or import the Python function?
2. Does it already have a findings format? If so, write a mapping, or add an adapter that emits it.
3. How does it currently fetch Jira acceptance criteria? Should both tools share one fetcher and token?
4. Which model and cost ceiling per PR are acceptable? Where should run telemetry go (runtime, tokens, cost)?
5. How should duplicates be handled if both reviewers run during a transition period?
