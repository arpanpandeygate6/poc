# AI code review (POC): main...pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`22fa83f4f8...c3115da3f8`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

The change passes a recreateInvoice flag from the UI buttons through to /create_one_job_invoice. It also refreshes the job when the API returns INVOICE_ALREADY_EXIST. The technician route side reads a scope variable that nothing sets, so the existing invoice id is probably always undefined there.

## Actionable findings (2)

### 🔴 [F1] existingInvoiceIdForRecreate is never assigned, so existingInvoiceId is sent as undefined
`admin/scripts/controllers/technician-route/technicianRouteController.js:3271` · severity **high** · correctness · confidence medium

**Why:** A grep of the repository finds `$scope.existingInvoiceIdForRecreate` only at this read. Nothing sets it. `JSON.stringify` drops undefined values, so the request goes out with `recreateInvoice: true` and no `existingInvoiceId`. The backend may then reject the recreate or return INVOICE_ALREADY_EXIST again. The PR description says `checkInvoiceExist` keeps the job's current invoice id, but that code is not in this diff.

**Recommendation:** Store the invoice id returned by the invoice-exists check in `$scope.existingInvoiceIdForRecreate`, or in `selectedJobInfoForRecreateInvoice`. Then pass it through. Alternatively, send the id as an argument to `closeJob` and `createOneJobInvoice`.

```
"existingInvoiceId": $scope.existingInvoiceIdForRecreate
```

### 🟡 [F2] Error callback references undefined `response`
`admin/scripts/controllers/technician-route/technicianRouteController.js:3281` · severity **low** · correctness · confidence high

**Why:** The error handler is `function(error)`, but it uses `response.data.message`. This throws a ReferenceError whenever the request fails. The bug was already there, but this PR touches the function, so it is worth fixing.

**Recommendation:** Use `error.data && error.data.message`.

```
$scope.toastMessage('routeError', response.data.message);
```

## Suggestions (0)

_None._

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `1c7230181b834ef3a7bc946311a398f8` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 18.7s
- Cost: $0.0496 · tokens in/out 8/2283 · cache read/write 31415/5901
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
