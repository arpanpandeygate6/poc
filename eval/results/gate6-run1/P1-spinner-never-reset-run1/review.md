# AI code review (POC): main...pr

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** PM-20703 recreate invoice fixes (`399b89eb8e...c3869a8092`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

The PR passes a recreateInvoice flag and existingInvoiceId to /create_one_job_invoice from both the one-time-job overview and the technician route. It also refreshes the job when the API answers INVOICE_ALREADY_EXIST. The technician route change removes the reset of creatingJobInvoice in the success path, which is a regression.

## Actionable findings (1)

### 🔴 [F1] creatingJobInvoice flag is never reset after a successful invoice request
`admin/scripts/controllers/technician-route/technicianRouteController.js:3270-3279` · severity **high** · correctness · confidence high

**Why:** The diff removes `$scope.creatingJobInvoice = false;` from the success handler and does not add it back. The flag is set to true at the start of the call. After a successful response it stays true, so the buttons that use `ng-disabled="creatingJobInvoice || closingJob"` remain disabled. The invoice popup actions can't be used again until the page reloads.

**Recommendation:** Restore `$scope.creatingJobInvoice = false;` at the top of the success callback, before `closeInvoiceExistPopup()`.

```
$scope.creatingJobInvoice = true;
        apiGateWay.send("/create_one_job_invoice", {...}).then(function(response) {
            $scope.closeInvoiceExistPopup();
```

## Suggestions (1)

### 🟡 [F2] Error callback references undefined `response`, and routeId may be missing on postData
`admin/scripts/controllers/technician-route/technicianRouteController.js:3279-3281` · severity **low** · edge_case · confidence medium

**Why:** The error handler takes `error` but reads `response.data.message`, so it throws a ReferenceError and the toast never shows. This was already the case before the PR. The new refresh code finds the route with `postData.routeId`. `checkInvoiceExist` receives `routeId` as a separate argument, so postData may not carry it. If it doesn't, the refresh silently does nothing.

**Recommendation:** Use `error.data && error.data.message` in the error callback. Make sure routeId is set on postData, or pass it through explicitly.

```
$rootScope.routes.flat().find(item => item.id == postData.routeId)
```

## Files

Reviewed: 4 · Skipped: 0

## Run details

- Run id: `a0f8c635c195416f89c24a19b4990ace` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 9.3s
- Cost: $0.0297 · tokens in/out 2/1273 · cache read/write 4542/4121
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
