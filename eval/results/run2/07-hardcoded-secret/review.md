# AI code review (POC): main...scn/07-hardcoded-secret

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Add S3 upload config (`f19e080a75...daa0441fd8`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds S3 bucket config with hard-coded AWS access key ID and secret access key (masked by pipeline) in app/config.py. Committing credentials is a serious security risk.

## Actionable findings (1)

### 🛑 [F1] Hard-coded AWS credentials committed to source
`app/config.py:6-7` · severity **critical** · security · confidence high

**Why:** AWS access key ID and secret access key are hard-coded in source for what appears to be a production bucket. Anyone with repo access (and history) can use them; they must be considered compromised once committed.

**Recommendation:** Revoke/rotate the exposed keys, purge them from git history, and load credentials from environment variables, an IAM role, or a secrets manager (e.g. os.environ.get('AWS_ACCESS_KEY_ID')); with boto3 rely on the default credential chain.

```
AWS_ACCESS_KEY_ID = "[REDACTED:aws_access_key_id]"
AWS_SECRET_ACCESS_KEY = "[REDACTED:secret_assignment]"
```

## Suggestions (1)

### 🟡 [F2] Production bucket name hard-coded rather than environment-configurable
`app/config.py:5` · severity **low** · code_quality · confidence medium

**Why:** Other settings use os.environ.get; a hard-coded prod bucket means dev/test environments would write to production uploads.

**Recommendation:** Use os.environ.get('S3_BUCKET') with a safe non-prod default or require it explicitly.

```
S3_BUCKET = "acme-prod-uploads"
```

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `463145615cba401cbb306901c80d4d59` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 6.0s
- Cost: $0.0123 · tokens in/out 2/695 · cache read/write 4542/1226
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: {'aws_access_key_id': 2, 'secret_assignment': 2}
