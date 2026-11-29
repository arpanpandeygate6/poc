# AI code review (POC): main...scn/12-docs-only

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Document local development setup (`42deebca43...273b9d0306`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

README adds a Development section with venv, editable install with a dev extra, and pytest. The repo tree has no packaging metadata, so the documented install step can't work as written.

## Actionable findings (1)

### 🟠 [F1] Documented `pip install -e .[dev]` cannot work: no pyproject.toml/setup.py in repo
`README.md:6` · severity **medium** · correctness · confidence medium

**Why:** The repository file list has no pyproject.toml, setup.py or setup.cfg, so an editable install fails and no `dev` extra exists. A new contributor following these steps would hit an error. Unquoted `.[dev]` also fails in zsh because of glob expansion.

**Recommendation:** Add packaging metadata that defines a `dev` extra with pytest, or change the instructions to `pip install pytest`. Quote the extra as `pip install -e '.[dev]'`. Also mention the Python 3.11+ requirement from CONTRIBUTING.md.

```
pip install -e .[dev]
```

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `e62fbaa1b280406e8c4d57cb2b53a5ae` · model: `sonnet` · CLI: `2.1.331 (Claude Code)`
- Chunks: 1/1 succeeded · duration 9.2s
- Cost: $0.0181 · tokens in/out 6/900 · cache read/write 16393/1862
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded
- Redactions applied before sending to the model: none
