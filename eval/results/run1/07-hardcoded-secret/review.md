# AI code review (POC): main...scn/07-hardcoded-secret

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add S3 upload config (`42deebca43...1bf6a74c50`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds S3 bucket name and hard-coded AWS access key ID and secret access key to app/config.py. Committing credentials is a serious security risk.

## Actionable findings (1)

### 🛑 [F1] Hard-coded AWS credentials committed to source
`app/config.py:6-7` · severity **critical** · security · confidence high

**Why:** AWS access key ID and secret access key are hard-coded (masked by the pipeline but still literal credentials) in a version-controlled config for a production bucket. Anyone with repo access, or history, can access the bucket. The keys must be treated as compromised.

**Recommendation:** Remove the literals, rotate/revoke the exposed keys, and purge them from git history. Load credentials from the environment or, preferably, an IAM role (instance/task role) via the default boto3 credential chain; do not define them in config at all.

```
AWS_ACCESS_KEY_ID = "[REDACTED:aws_access_key_id]"
AWS_SECRET_ACCESS_KEY = "[REDACTED:secret_assignment]"
```

## Suggestions (1)

### 🟡 [F2] Production bucket name hard-coded rather than environment-configurable
`app/config.py:5` · severity **low** · code_quality · confidence medium

**Why:** Other settings use os.environ.get, but S3_BUCKET is fixed to the prod bucket, so dev/test runs could write to production uploads.

**Recommendation:** Use os.environ.get("S3_BUCKET") with a safe non-prod default.

```
S3_BUCKET = "acme-prod-uploads"
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `7c498d4326844303978a03bd4ee855ae` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 5.9s
- Cost: $0.0124 · tokens in/out 2/699 · cache read/write 4542/1247
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: {'aws_access_key_id': 2, 'secret_assignment': 2}
