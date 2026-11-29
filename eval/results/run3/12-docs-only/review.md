# AI code review (POC): main...scn/12-docs-only

**Verdict:** Changes suggested  
**Execution:** `completed` (all reviewable files reviewed)  
**PR:** Document local development setup (`6c77f7fc5b...167f85c047`)

> Advisory output of an automated proof of concept. It does not approve, block or merge anything;
> a human reviewer must confirm every finding.

## Summary

README gains a Development section with venv creation, `pip install -e .[dev]`, and pytest. The repository has no packaging metadata, so the install step cannot work as documented.

## Actionable findings (1)

### 🟠 [F1] Documented `pip install -e .[dev]` cannot work: no packaging metadata in repo
`README.md:6` · severity **medium** · correctness · confidence high

**Why:** The repo tree has no pyproject.toml, setup.py or setup.cfg, so an editable install fails and there is no `dev` extra. Following the instructions fails at this step. Unquoted `.[dev]` also breaks in zsh because of globbing.

**Recommendation:** Add pyproject.toml with a `dev` extra (pytest), or change the docs to `pip install pytest` and run `pytest` from the repo root. Quote the extra as `'.[dev]'` if kept.

```
pip install -e .[dev]
```

## Suggestions (0)

_None._

## Files

Reviewed: 1 · Skipped: 0

## Run details

- Run id: `4a7ba8c4952d4cfb99c3394a0b8fbcfb` · model: `sonnet` · CLI: `2.1.332 (Claude Code)`
- Chunks: 1/1 succeeded · duration 7.7s
- Cost: $0.0185 · tokens in/out 6/918 · cache read/write 16407/1910
- Post-processing: 0 duplicates merged, 0 ungrounded dropped, 0 downgraded, 0 severity-capped, 0 need confirmation
- Redactions applied before sending to the model: none
