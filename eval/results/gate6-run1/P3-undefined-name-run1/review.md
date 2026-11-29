# AI code review (POC): main...pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`c47c033093...b559cf660c`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds recreateInvoice/existingInvoiceId to the create_one_job_invoice calls and refreshes the job on INVOICE_ALREADY_EXIST. The one-time-job controller has a ReferenceError that breaks the recreate path. The technician route controller has smaller issues.

## Actionable findings (1)

### 🔴 [F1] Undefined variable `invoiceId` causes ReferenceError on recreate
`admin/scripts/controllers/one-time-job/oneTimeJobOverviewController.js:1483` · severity **high** · correctness · confidence high

**Why:** `invoiceId` is not declared in this controller. The invoice id is stored as `$scope.invoiceId` (lines 473-484). Clicking 'Yes, close and create another invoice' throws a ReferenceError before the request is sent. `isProcessing` has already been set to true and is not reset, so the button stays blocked.

**Recommendation:** Use `$scope.invoiceId` instead of `invoiceId`.

```
"existingInvoiceId": invoiceId
```

## Suggestions (1)

### 🟡 [F2] Error handler references undefined `response`; popup state is not reset
`admin/scripts/controllers/technician-route/technicianRouteController.js:3280-3282` · severity **low** · correctness · confidence medium

**Why:** The rejection callback takes `error` but uses `response.data.message`. This throws a ReferenceError when the request fails. The `INVOICE_ALREADY_EXIST` refresh also depends on `postData.routeId` matching a route item, and a mismatch silently skips the refresh. The error path also never closes the popup.

**Recommendation:** Use `error.data && error.data.message`. Verify that `postData.routeId` is populated.

```
$scope.toastMessage('routeError', response.data.message);
```

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `6283bb14917549ea8eeaa708042c0523` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 12.8s
- Cost: $0.0382 · tokens in/out 6/1268 · cache read/write 23166/5809
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
