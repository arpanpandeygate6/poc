# AI code review (POC): 03177ae40fa01e9b1842982e56b5581793eae55b^1...03177ae40fa01e9b1842982e56b5581793eae55b^2

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Retry a rate-limited PR review once automatically (`bb799367fb...8988bc5c95`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds one automatic retry for AI rate-limited PR reviews, using an in-memory setTimeout. The retry is dropped if a newer trigger arrives, and the failure comment now says when the retry will happen. The logic is mostly sound and tests cover the main paths. The risks are the retry's durability and a few small state edge cases.

## Actionable findings (1)

### 🟠 [F1] In-memory timer of up to 1h may never fire in serverless or restarted processes, yet the comment promises a retry
`lib/review-queue.ts:78-88` · severity **medium** · edge_case · confidence medium

**Why:** The retry relies on setTimeout of up to an hour in a Next.js route handler. On serverless hosts or after a restart or deploy, the process can be frozen or killed and the timer is lost. The PR comment still says "I'll retry automatically", so the PR could stay unreviewed with no further notice. The timer also keeps the process alive.

**Recommendation:** Use a durable scheduler or job queue, or lower the promise's strength ("may retry"). At minimum, document the assumption of a long-lived Node server, and consider timer.unref().

```
setTimeout(() => {
    if (triggers.get(payload.prUrl) !== triggerCount) {
```

## Suggestions (0)

_None._

## Files

Reviewed: 3 · Skipped: 0

## Run details

- Run id: `4c67544c09154e8a978cec217608e779` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 10.7s
- Cost: $0.0376 · tokens in/out 2/1246 · cache read/write 4542/6158
- Post-processing: 1 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
