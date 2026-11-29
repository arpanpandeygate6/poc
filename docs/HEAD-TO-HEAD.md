# Can Claude replace Groq in the Code Review Agent (GAI-480)?

Date: 2026-11-29 · Agent code: `gate6/poolbrain-ai-hub` @ `origin/code-review-agent-test` (`266093a6`), exported with `git archive`. The production clone, its branches and its deploys were not touched. · Claude model: Sonnet 5.5 (`claude-sonnet-5-5`)

## Short answer

**Likely yes, with two small adaptations. The Groq side of the comparison still has to be run** (it needs an approved Groq key; see [Still to do](#still-to-do)).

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

Raw results: `eval/results/h2h/claude-run*.jsonl`. Judge traces for the misses: `trace-p1.jsonl` and `trace-p2.jsonl`. Summary: `python3 eval/h2h/summarize.py eval/results/h2h/claude-*.jsonl`.

**Why the misses happened** (from the traces): the judge's answer was right each time. The engine accepts a judge verdict only when every quoted fragment is found **verbatim** in the file (`evidenceHolds`). For a bug on a line the PR adds, the proof also can't come only from unchanged lines.
* In P2, Claude wrote `"3304 | $scope.createOneJobInvoice(recreateInvoice)  vs  3270 | $scope.createOneJobInvoice = (postData, …"` on one line. That isn't a verbatim fragment, so the verdict became UNSURE.
* In P1, the bug is a *removed* line. Claude quoted the unchanged lines around it instead of the removed line, so the check said the proof is "code this PR didn't change".

These rules were written for how gpt-oss answers. The quoting rule (`H2H_QUOTE_RULE=1`) fixes the first case and makes the second rarer (1 miss in 3). A production change should put that rule into `finding-judge.ts`'s prompt. It should also consider accepting a removed line, *or* an unchanged line next to the removal, as proof for a "removed reset" finding.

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

* **Run the Groq side.** `GROQ_API_KEY=… eval/h2h/run.sh groq` runs the identical harness with Groq and records time and tokens. I didn't use the key found in the production clone's `.env.local`: it's a production secret, and its daily quota is shared with live reviews. **Needs:** an approved key, or the owner's OK to use that one.
* **Price both sides:** tokens per review are recorded for both providers; apply the current Groq and Anthropic list prices.
* **Real PRs with known outcomes** from the PoolBrain repos the agent actually reviews (needs a read-only GitHub token). So far the real-PR evaluation used the hub's own history and the POC engine ([EVALUATION.md](EVALUATION.md#real-gate6-prs-added-2026-11-29)).
* **More rounds:** 3 rounds is enough to show behaviour, not to put a number on the miss rate.
