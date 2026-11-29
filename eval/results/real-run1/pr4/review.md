# AI code review (POC): 9ed8f97b46545ceef8cd6f3117ee71fa566ef319^1...9ed8f97b46545ceef8cd6f3117ee71fa566ef319^2

**Verdict:** Blocking issues found  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Temporary personal Jira read-only token until the bot account exists (`601b40b537...965eb646b0`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

Adds hard-coded fallback Jira email and API token (masked by the pipeline) as defaults in getJiraConfig when settings and env vars are absent. This is a temporary personal credential committed to source.

## Actionable findings (1)

### 🔴 [F1] Hard-coded personal Jira API token committed as fallback default
`lib/platform-settings.ts:129-132` · severity **high** · security · confidence high

**Why:** A personal Atlassian API token and email are embedded in source as fallbacks. Anyone with repo access (or build artifacts/logs) can use it, it persists in git history even if removed later, and it silently masks missing configuration by authenticating as a personal user. The comment says it expires 2026-11-30, which is tomorrow, so the fallback will soon break anyway.

**Recommendation:** Remove the hard-coded values and revoke/rotate the token now. Provide it through JIRA_EMAIL/JIRA_API_TOKEN environment variables or the secrets manager until the bot account exists.

```
process.env.JIRA_API_TOKEN || '[REDACTED:atlassian_token]'
```

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `9e7d06869d704991af4388075431fe1f` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 4.4s
- Cost: $0.0119 · tokens in/out 2/508 · cache read/write 4542/1581
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: {'atlassian_token': 2, 'email': 2, 'secret_assignment': 3}
