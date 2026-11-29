# AI code review (POC): main...scn/07-hardcoded-secret

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add S3 upload config (`6c77f7fc5b...9ab509631b`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds S3 bucket name and AWS credentials as hard-coded constants in app/config.py. The credentials (masked by the pipeline) are committed to source, which is a serious security risk.

## Actionable findings (1)

### 🛑 [F1] Hard-coded AWS credentials committed to source
`app/config.py:6-7` · severity **critical** · security · confidence high

**Why:** AWS access key ID and secret access key are hard-coded as literals in the repository. Anyone with repo access or history can use them against the production uploads bucket. They remain in git history even if removed later.

**Recommendation:** Revoke and rotate the exposed keys immediately. Read credentials from the environment or a secrets manager, or preferably use an IAM role (instance or task role) with no static keys. Purge them from git history.

```
AWS_ACCESS_KEY_ID = "[REDACTED:aws_access_key_id]"
AWS_SECRET_ACCESS_KEY = "[REDACTED:secret_assignment]"
```

## Suggestions (1)

### 🟡 [F2] Production bucket name hard-coded, not environment-configurable
`app/config.py:5` · severity **low** · code_quality · confidence medium

**Why:** Other settings use os.environ.get, but the bucket is fixed to a prod name. Dev and test runs could write to the production bucket.

**Recommendation:** Use os.environ.get("S3_BUCKET") with a safe default or fail fast when it is unset.

```
S3_BUCKET = "acme-prod-uploads"
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `c63e67b471ec4aeabff46037422fd046` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.3s
- Cost: $0.0122 · tokens in/out 2/680 · cache read/write 4542/1231
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: {'aws_access_key_id': 2, 'secret_assignment': 2}
