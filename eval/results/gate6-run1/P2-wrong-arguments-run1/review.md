# AI code review (POC): main...pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`e905939151...62c1b5e995`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Passes recreateInvoice through the UI for one-time job invoice creation and handles INVOICE_ALREADY_EXIST. The technician route controller has a clear argument bug in closeJob that breaks the "create another invoice" flow.

## Actionable findings (1)

### 🔴 [F1] closeJob calls createOneJobInvoice with wrong arguments (postData dropped)
`admin/scripts/controllers/technician-route/technicianRouteController.js:3304` · severity **high** · correctness · confidence high

**Why:** createOneJobInvoice(postData, recreateInvoice) now receives the boolean as postData. postData.oneOfJobId is then undefined, so jobId is missing from the request. recreateInvoice defaults to false, so the recreate flag is never sent. This breaks every 'close with invoice' path, including the non-recreate one.

**Recommendation:** Call $scope.createOneJobInvoice(postData, recreateInvoice).

```
$scope.createOneJobInvoice(recreateInvoice)
```

## Suggestions (1)

### 🟡 [F2] Error callback references undefined `response`
`admin/scripts/controllers/technician-route/technicianRouteController.js:3282` · severity **low** · correctness · confidence high

**Why:** In the error handler, `response` is not defined (the parameter is `error`). This throws a ReferenceError instead of showing the toast.

**Recommendation:** Use error.data && error.data.message, or a fallback message.

```
$scope.toastMessage('routeError', response.data.message);
```

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `8373acdf7a2a4df48a2c6a3910d1bb82` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 6.7s
- Cost: $0.0262 · tokens in/out 2/922 · cache read/write 4542/4122
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
