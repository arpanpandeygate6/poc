# Can Claude replace Groq in the Code Review Agent (GAI-480)?

Date: 2026-11-29 · Agent code: `gate6/poolbrain-ai-hub` @ `origin/code-review-agent-test` (`266093a6`), exported with `git archive`. The production clone, its branches and its deploys were not touched. · Claude model: Sonnet 5.5 (`claude-sonnet-5-5`)

## Short answer

**Likely yes, with two small adaptations.** In the same harness, Groq and Claude both catch the planted bugs, but **only Claude avoids the false alarm** (see [Groq run](#groq-run-2026-11-30-free-tier-key)).

* **Groq (`gpt-oss-120b`), same harness: 4/7.**
  * **#10261 came out REQUEST CHANGES with 1–3 High findings in all 3 runs.** This is the false alarm the live test exists to catch.
  * P1–P4 were all caught.
  * The same unproven High ("`existingInvoiceId` may be undefined / never cleared") also appeared in the P1 and P2 reviews.
* **Claude with the quoting rule: 18/19.** #10261 got APPROVE 6 out of 6 times across rounds 1–2. P1 was missed once in 3 runs.
* **Speed:** a Groq review took 4–9 minutes on free-tier keys (8k tokens per minute) and 5–26 calls. A Claude review took under a minute with 4–5 calls.

* **Model swap only:** the agent's engine (find passes, program checks, judge, severity table, verdict rules) was run **unchanged**, with Claude in place of Groq. The engine reaches the model in one place (`client.chat.completions.create`), so swapping it needed only a Claude-backed client object ([`eval/h2h/claude-client.ts`](../eval/h2h/claude-client.ts)).
* **Out of the box, 5/7** of the engine's own live-test expectations were met. The two misses weren't wrong judgments. Claude's judge said **CONFIRMED / High** for both planted bugs, but quoted its proof in a way the engine's exact-quote check rejects (two quotes joined by "vs" on one line, or unchanged lines next to a removed line).
* **With a one-paragraph quoting rule for the judge, 18/19 expectations were met across 3 rounds.** #10261 got the same verdict (APPROVE) in all 3 runs, with no false Critical/High. Planted bugs P2, P3 and P4 were caught in every run, and P1 in 2 of 3.
* **Cost:** $0.03–0.07 per review on these cases, measured through the Claude Code CLI with prompt caching, which is about 4–5 model calls and 45–55k input tokens per review. Estimated at Sonnet 5.5 list price with no caching through the API: about $0.12 per review.

## What was run

`eval/h2h/run.sh claude`. Same cases, PR description and expectations as `lib/review-engine.live.test.ts`:

* #10261 ×3: must have no Critical/High finding and the same verdict every run (the PR once got two false Criticals);
* P1–P3 planted bugs: must be caught as Critical/High;
* P4: `existingInvoiceIdForRecreate` must be mentioned.

The Claude client implements `chat.completions.create` and returns the OpenAI response shape. It uses the Anthropic SDK (`@anthropic-ai/sdk`, `messages.create`) when `ANTHROPIC_API_KEY` is set. Without a key it uses the Claude Code CLI with no tools, an empty working directory and the engine's own system prompt. These runs used the CLI, because no API key was available. Accepted differences from Groq:
* temperature and seed are dropped, because current Claude models reject non-default sampling settings;
* `response_format: json_object` becomes an instruction;
* the engine's `gpt-oss` model names are ignored.

## Results

| Round | #10261 (×3) | P1 spinner never reset | P2 wrong arguments | P3 undefined name | P4 id never set | Met | Cost |
|---|---|---|---|---|---|---|---|
| 1: as is | ✅✅✅ APPROVE ×3 | ❌ judged UNSURE → Low | ❌ judged UNSURE → Low | ✅ | ✅ | 5/7 | $0.73 |
| 2: + quoting rule | ✅✅✅ APPROVE ×3 | ✅ | ✅ | ✅ | ✅ | 7/7 | $0.35 |
| 3: + quoting rule, planted ×2 | – | ❌ ✅ | ✅ ✅ | ✅ ✅ | ✅ ✅ | 7/8 | $0.44 |

| **Groq** `gpt-oss-120b`, as in production | ❌❌❌ REQUEST CHANGES ×3 (2, 3 and 1 High) | ✅ (+4 other High) | ✅ (+1 false High) | ✅ | ✅ | 4/7 | free keys |

Raw results: `eval/results/h2h/claude-run*.jsonl`, `groq-20261130-105806.jsonl` (#10261) and `groq-planted-120b.jsonl` (P1–P4). Judge traces for the misses: `trace-p1.jsonl` and `trace-p2.jsonl`. Summary: `python3 eval/h2h/summarize.py eval/results/h2h/claude-*.jsonl`.

**Why the misses happened** (from the traces): the judge's answer was right each time. The engine accepts a judge verdict only when every quoted fragment is found **verbatim** in the file (`evidenceHolds`). For a bug on a line the PR adds, the proof also can't come only from unchanged lines.
* In P2, Claude wrote `"3304 | $scope.createOneJobInvoice(recreateInvoice)  vs  3270 | $scope.createOneJobInvoice = (postData, …"` on one line. That isn't a verbatim fragment, so the verdict became UNSURE.
* In P1, the bug is a *removed* line. Claude quoted the unchanged lines around it instead of the removed line, so the check said the proof is "code this PR didn't change".

These rules were written for how gpt-oss answers. The quoting rule (`H2H_QUOTE_RULE=1`) fixes the first case and makes the second rarer (1 miss in 3). A production change should put that rule into `finding-judge.ts`'s prompt. It should also consider accepting a removed line, *or* an unchanged line next to the removal, as proof for a "removed reset" finding.

## Groq run (2026-11-30, free-tier key)

The runs used keys the user supplied for this test, all free tier (8,000 tokens per minute and 200,000 tokens per day for `gpt-oss-120b`). #10261 ran through `eval/h2h/run.sh groq` on one key. The planted bugs ran on three further keys in parallel (`H2H_ONLY=<case>`), so that none of them fell back to `gpt-oss-20b`. Engine, cases and expectations were identical to the Claude runs, with no quoting rule (that rule is Claude-only). Every result below is from `gpt-oss-120b`.

| Case | Verdict | Time | Calls | Tokens in / out |
|---|---|---|---|---|
| #10261 run 1 | ❌ REQUEST CHANGES, 2 High | 337 s | 10 | 48k / 11k |
| #10261 run 2 | ❌ REQUEST CHANGES, 3 High | 644 s | 26 | 96k / 20k |
| #10261 run 3 | ❌ REQUEST CHANGES, 1 High | 497 s | 25 | 92k / 20k |
| P1 spinner never reset | ✅ REQUEST CHANGES, 5 High (the bug, plus `response` undefined, plus the `existingInvoiceId` Highs) | 511 s | 16 | 69k / 16k |
| P2 wrong arguments | ✅ REQUEST CHANGES, 2 High (the bug, plus "`existingInvoiceIdForRecreate` never cleared") | 429 s | 15 | 64k / 14k |
| P3 undefined name | ✅ REQUEST CHANGES, 2 High (the bug, twice) | 223 s | 5 | 31k / 5k |
| P4 id never set | ✅ APPROVE, with a Medium naming `existingInvoiceIdForRecreate` | 463 s | 20 | 76k / 17k |

A first attempt at P1 and P2 ran out of the daily allowance and fell back to `gpt-oss-20b`. There P1 was missed and P2 was caught but not double-checked. That attempt is superseded by the 120b runs above and kept in `groq-20261130-105806.jsonl`.

What this shows:
* **Recall is similar; precision is not.** Groq caught all four planted bugs, the same as Claude. But it raised the **same unproven High on 5 of 7 reviews**, #10261 ×3, P1 and P2: "`existingInvoiceId` / `existingInvoiceIdForRecreate` may be undefined or is never cleared". That High made #10261 REQUEST CHANGES every time. Claude gave APPROVE on the same input 6 times out of 6, and raised no such High on the planted cases.
* **Groq is consistent, but consistently wrong on #10261:** the same verdict 3/3. The agent's consistency measures (temperature 0, seed, judge) keep the answer stable. They don't stop the false positive.
* **The removed-line check is the weak point for both models.** Groq's 20b P1 attempt and one of Claude's P1 runs were downgraded the same way: "its proof is code this PR didn't change".
* **Rate limits shape the review.** The engine splits work to fit Groq's per-request limit (its own comments mention a 12k-token cap). A Groq review was 5–26 calls and took 4–11 minutes on these keys; a Claude review was 4–5 calls and took under a minute. A paid Groq tier would be faster, but the 120b verdicts would most likely be the same.
* **Sample size:** Groq ran each planted bug once; Claude ran each 3 times. Enough to show the pattern, not to put a number on the error rates.

## What a production swap would change (separate approval needed)

1. **`lib/llm.ts`:** return a Claude client (Anthropic SDK) behind the same `chat.completions.create` interface, or switch the call sites in `llm-reply.ts` and `release-chat.ts` to `messages.create`. Store the key in Common Settings like the Groq key.
2. **`finding-judge.ts`:** add the quoting rule to the judge prompt and re-run the live test.
3. **Remove or relax Groq-only scaffolding:**
   * `model-ladder.ts` (daily-limit fallback to gpt-oss-20b);
   * the 32k request cap and 413 shrinking in `batched-review.ts`;
   * `reasoning_effort` retries in `llm-reply.ts`;
   * temperature/seed (rejected by Claude).

   Claude has a 1M-token context and higher rate limits. Keep the empty/cut-off answer checks.
4. **Consistency:** the agent relies on temperature 0 plus a seed. On Claude, consistency comes from the review memory (same change → same review), the severity table and the judge, and those held: #10261 got APPROVE 6 times out of 6 across rounds 1–2.
5. **Data handling:** the code then goes to Anthropic instead of Groq. Approve that the same way, and add secret masking (`prreview/redact.py`) before any model call in either case.

## Still to do

* **Confirm production's model.** Production takes the model and API URL from Common Settings first (`getGroqConfig` in `lib/platform-settings.ts`); the code default is `openai/gpt-oss-120b` on Groq. `docs/DEPLOYMENT.md` mentions "Cerebras `gpt-oss-120b`". Pratham can confirm from Developer/AI → Groq, or from the `model` saved with a recent review. If it isn't Groq `gpt-oss-120b`, re-run the Groq side with that setup.
* **Groq side:** done for all cases on `gpt-oss-120b` ([Groq run](#groq-run-2026-11-30-free-tier-key)). The key in the production clone's `.env.local` is dead (401).
* **Price both sides:** tokens per review are recorded for both providers; apply the current Groq and Anthropic list prices.
* **Real PRs with known outcomes** from the PoolBrain repos the agent actually reviews (needs a read-only GitHub token). So far the real-PR evaluation used the hub's own history and the POC engine ([EVALUATION.md](EVALUATION.md#real-gate6-prs-added-2026-11-29)).
* **More rounds:** 3 rounds is enough to show behaviour, not to put a number on the miss rate.
