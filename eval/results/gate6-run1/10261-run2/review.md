# AI code review (POC): main...pr

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`ed19422328...fec3a9528f`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds a recreateInvoice flag and existingInvoiceId to the create_one_job_invoice calls in the one-time job and technician route flows. Also adds INVOICE_ALREADY_EXIST handling that refreshes the job. The changes are small and mostly coherent. One error-path bug (a pre-existing line that this PR touches) and a minor stale-state risk remain.

## Actionable findings (1)

### 🟠 [F1] Error callback references undefined `response`, and INVOICE_ALREADY_EXIST is only handled in the success callback
`admin/scripts/controllers/technician-route/technicianRouteController.js:3280-3283` · severity **medium** · correctness · confidence medium

**Why:** The error callback takes `error` but uses `response.data.message`. This throws a ReferenceError, so the toast never shows and the failure is swallowed. If the API reports INVOICE_ALREADY_EXIST through a non-2xx HTTP status, the new refresh branch never runs. The new branch also doesn't check for a success status.

**Recommendation:** Use `error.data && error.data.message` in the error callback. Handle INVOICE_ALREADY_EXIST in both callbacks, or in a shared helper.

```
}, function(error){ $scope.creatingJobInvoice = false; $scope.toastMessage('routeError', response.data.message);
```

## Suggestions (1)

### 🟡 [F2] existingInvoiceIdForRecreate is stored on a shared scope and can be stale or undefined
`admin/scripts/controllers/technician-route/technicianRouteController.js:3260-3272` · severity **low** · edge_case · confidence low

**Why:** The invoice id is held in a controller-wide scope variable and set only in checkInvoiceExist. It is never cleared. If the popup is opened by another path, or for another job, a stale or undefined id could be sent as existingInvoiceId. Passing the id through the popup's job info would be safer.

**Recommendation:** Store the invoice id on the selected job info object (or clear it on popup close) and read it from there.

```
"existingInvoiceId": $scope.existingInvoiceIdForRecreate
```

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `10388dff2d8d40b798024354b3606065` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 12.5s
- Cost: $0.0370 · tokens in/out 4/1462 · cache read/write 13205/5259
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
