# AI code review (POC): main...pr

**Verdict:** No blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`ed19422328...fec3a9528f`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Passes recreateInvoice/existingInvoiceId to /create_one_job_invoice from both the one-time job page and the technician route, and refreshes on INVOICE_ALREADY_EXIST. The logic is mostly sound. The error handler in the route controller has a pre-existing bug, and the new refresh path is fragile.

## Actionable findings (0)

_None._

## Suggestions (1)

### 🟡 [F1] Error callback references undefined 'response'; refresh uses possibly missing routeId/array
`admin/scripts/controllers/technician-route/technicianRouteController.js:3272-3282` · severity **low** · correctness · confidence medium

**Why:** The error callback uses `response.data.message`, but only `error` is in scope, so a failed request throws a ReferenceError and shows no toast. The new INVOICE_ALREADY_EXIST branch also relies on `postData.routeId`. closeJob deletes `routeId` from its payload copy, not from postData, but a missing routeId would silently skip the refresh. `$rootScope.routes.flat()` also assumes routes is an array of arrays. The message check is likewise only reached when the API returns a success-style response.

**Recommendation:** Use `error.data && error.data.message` in the error callback. Guard `$rootScope.routes` before calling `.flat()`.

```
$scope.toastMessage('routeError', response.data.message);
```

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `0128ce1a22ad4584a8fbdb119a148c6f` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 9.0s
- Cost: $0.0343 · tokens in/out 4/1140 · cache read/write 13195/5390
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
