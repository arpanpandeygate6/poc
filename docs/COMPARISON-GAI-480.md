# GAI-510 POC vs the current Code Review Agent (GAI-480)

Compared on 2026-11-24 against `gate6/poolbrain-ai-hub` @ `origin/code-review-agent-test` (`e15148e5`). The repo was read only; nothing in it was changed. Sources: `lib/review-engine.ts`, `lib/review-rules.ts`, `lib/parse-review.ts`, `lib/batched-review.ts`, `lib/model-ladder.ts`, `lib/llm.ts`, `lib/classifier.ts`, `lib/auto-merge.ts`, `lib/review-queue.ts`, `app/api/webhook/github/route.ts`, `.github/workflows/codereview.yml` and `docs/review-verdict-design.md`.

## TL;DR

* **The GAI-480 engine is much more mature** at controlling false positives and variance. Its techniques: program checks, a temperature-0 judge with code lookups, severity capped by category, verdict by rule, a review memory, and team feedback (`/false`, mutes). The engine should be kept; the real question is **which model runs it**.
* **Groq → Claude inside the engine (2026-11-29):** the engine was run unchanged with Claude Sonnet 5.5. It met 5/7 live-test expectations as is, and 18/19 across 3 rounds once a quoting rule was added to the judge. #10261 got the same verdict in every run. See [HEAD-TO-HEAD.md](HEAD-TO-HEAD.md). On the same harness Groq `gpt-oss-120b` met 4/7: all planted bugs caught, but #10261 blocked with false High findings in 3/3 runs (2026-11-30).
* **Claude did well on GAI-480's own regression gate.** The POC met all 5 of the agent's live-test expectations (#10261 with no false Critical/High in 3 runs; planted bugs P1–P3 caught as High; P4 reported) for $0.24 in total. It did **not** produce the same verdict label in every run (see below).
* **The POC adds safety features the agent lacks:**
  * secret masking before code leaves the network;
  * untrusted-input handling against prompt injection;
  * a machine-readable schema with explicit `incomplete` / `failed` states.

  This matters more because **an APPROVE from the agent can trigger an automatic merge into UAT** with no human approval.

## Side-by-side

| | GAI-480 Code Review Agent | GAI-510 POC |
|---|---|---|
| Form | Next.js service (`codeaudit.gate6.ai`): GitHub webhook, PR comment, status check, Slack DM, dashboard, weekly repo audit, Release Gate, auto-merge | CLI that writes `review.json` + `review.md`. Posts nothing |
| Model | Groq `openai/gpt-oss-120b`, falling back to `gpt-oss-20b` on daily limits (OpenAI SDK) | Claude (Sonnet) via `claude -p` |
| Context | Built by code (`related-code.ts`): the enclosing function, callers, state readers. Sent in the prompt | Claude reads it itself with Read/Grep/Glob in a read-only sandbox: changed files, related tests, file list |
| Output format | Markdown parsed by regex (`## Issues`, `**High**`, `{category}` tags) | JSON enforced by `--json-schema`, then validated against a schema |
| Finding verification | Program checks (`verify-findings.ts`, ~100 KB) + a judge pass (temperature 0, code lookups). Unprovable → "please confirm" note | Grounding to changed lines, drop findings citing files outside the PR, missing-tests guard. **No judge pass** |
| Severity | Capped by a category table (`review-rules.ts`); the model can't raise it | Chosen by the model |
| Verdict | APPROVE / REQUEST CHANGES / NEEDS DISCUSSION. Medium never blocks | `no_blocking_issues` / `changes_suggested` / `blocking_issues_found` + `review_incomplete` / `review_failed` / `nothing_to_review` |
| Missing tests (GAI-428) | Test files are dropped from LLM input, and test findings are banned from the LLM; a separate deterministic "Missing tests" check covers it | Test files are given to the model as context; test findings are allowed but downgraded when unverified or contradicted by the PR |
| Large PRs (GAI-429) | Token-budget batching (32k request limit), 413 shrink, input halving on cut-off answers, and a weekly whole-repo audit | Token-budget chunks, hunk/line splitting, `max_chunks` → `partial` |
| Failures | Never silent: the failure is posted on the PR, rate limits are retried once, the job survives restarts, "Not double-checked" → NEEDS DISCUSSION | Explicit `status` + `errors[]`, typed retries, never a pass |
| Consistency | Fingerprint review memory ("same change → same review"), `ENGINE_VERSION` | None: each run is fresh |
| Jira | MCP-based requirements check (`requirements-check.ts`), separate from code findings | Optional ticket text in the prompt |
| Secrets sent to the model | `.env*` is kept out of LLM scope. **No masking found:** a hard-coded key in source is sent to Groq as-is (and may be flagged as `secret-in-code`) | Credential files excluded; tokens, keys, PEM blocks, URL credentials, emails and phones **masked before sending** |
| Prompt injection | **No handling found** (no untrusted-data wrapping or injection rules in the prompts) | Untrusted data wrapped with a random boundary; verdict computed by code; tested |
| Model permissions | API call only (no tools) | Read/Grep/Glob only, `dontAsk`, `--restricted`, read-only sandbox, scrubbed environment |
| Cost per PR | Groq (cheap); not measured here | $0.026–0.050 per fixture case below |

## Run on GAI-480's regression fixtures

`python -m eval.gate6_fixtures`. Fixtures are read from `lib/__fixtures__/pr-reviews/` and rebuilt as git repos, using the same PR description as `review-engine.live.test.ts`. The expectations are the live test's own.

| Case | GAI-480 expectation | POC result | Verdict | Time | Cost |
|---|---|---|---|---|---|
| #10261 run 1 | no Critical/High | ✅ 0 | no_blocking_issues | 8.5 s | $0.029 |
| #10261 run 2 | no Critical/High | ✅ 0 | **changes_suggested** | 12.5 s | $0.037 |
| #10261 run 3 | no Critical/High | ✅ 0 | no_blocking_issues | 9.0 s | $0.034 |
| P1 spinner never reset | Critical/High | ✅ High: `creatingJobInvoice` never reset | blocking | 9.3 s | $0.030 |
| P2 wrong arguments | Critical/High | ✅ High: `createOneJobInvoice` called without postData | blocking | 6.7 s | $0.026 |
| P3 undefined name | Critical/High | ✅ High: undefined `invoiceId` → ReferenceError | blocking | 12.8 s | $0.038 |
| P4 id never set | mentioned | ✅ reported (as High) | blocking | 18.7 s | $0.050 |

Observations:

* **Verdict variance on #10261.** All three runs found the same pre-existing defect: the error callback reads `response`, which is undefined in that scope. Run 2 rated it actionable/Medium, while runs 1 and 3 rated it a Low suggestion. Under the POC's rule that flips `no_blocking_issues` to `changes_suggested`. Under GAI-480's rule (Medium doesn't block), all three runs would be APPROVE. This is the problem the design doc's "Proposal 2: severity from a category table" addresses. The POC should adopt the category caps and the "Medium never blocks" rule.
* **P4 was reported as High.** GAI-480 deliberately expects only a mention, because in AngularJS a parent controller or template can set the value. Its judge would turn that into a "please confirm" note; the POC has no such pass.
* The undefined `response` finding sits on context lines next to the change (pre-existing code). GAI-480 has a PRE-EXISTING judge outcome for this case; the POC only checks proximity to changed lines.

## Risks found in GAI-480 (for Pratham, not changed)

1. **Auto-merge into UAT acts on the LLM's verdict.** `lib/auto-merge.ts` merges PRs into UAT with no human approval when all checks pass and the saved review says APPROVE. `AUTO_MERGE_UAT` is on by default. Without prompt-injection handling, a PR that talks the model out of its findings could auto-merge into UAT. UAT isn't production, and the protection there is GitHub branch rules on pre-prod and production. Still, untrusted-input wrapping and a deterministic injection pre-scan would be cheap hardening.
2. **Secrets in code are sent to a third-party model.** Hard-coded credentials in reviewed source files go to Groq unmasked. A masking pass like `prreview/redact.py` would cover this.
3. **Some file types are never reviewed.** `shouldSkip` drops all `.yml/.yaml` (including `.github/workflows/*`, where CI and secret-handling changes live), `migrations/` (possibly covered by the Database Review agent) and non-README Markdown. That's worth confirming as intentional.
4. **The free-text format is fragile**, as noted in the design doc's "left out" section, items 3–5: a prose answer without `## Issues` is read as "no issues", and a null in the judge's results crashes the review. Structured JSON output (the judge already uses `response_format: json_object`; check whether Groq's `json_schema` mode is available for gpt-oss) would remove that class of bug.
5. **Deploys.** A push to `code-review-agent-test` deploys to production after tests pass (`codereview.yml`). This is expected, but it means POC work must never be pushed there.

## Suggested path

* **Into the POC:**
  * ~~the severity-by-category table~~ (done, 2026-11-29);
  * ~~a NEEDS DISCUSSION state for unverifiable serious findings~~ (done: `needs_confirmation` / `needs_discussion`);
  * ~~a deterministic injection pre-scan~~ (done: `prreview/injection.py`);
  * an optional judge pass for Critical/High findings (still open).
* **Into GAI-480** (separate approval required):
  * POC's `redact.py` masking before Groq calls;
  * untrusted-data wrapping plus an injection pre-scan;
  * an optional JSON-schema output mode.
* **Pilot idea:** use Claude headless as a *second opinion* only on PRs where GAI-480 returns NEEDS DISCUSSION or "Not double-checked". This targets its weakest case without changing the gate.
* **Open questions for Pratham:** see [INTEGRATION.md](INTEGRATION.md). Also: would he run GAI-480 on the POC's 12 synthetic scenarios (`eval/.work/repo`, branches `scn/*`) to complete the reverse comparison?
