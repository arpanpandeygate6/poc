"""Human-readable Markdown rendering of a review result."""
from __future__ import annotations

VERDICT_LABEL = {
    "no_blocking_issues": "No blocking issues found",
    "changes_suggested": "Changes suggested",
    "blocking_issues_found": "Blocking issues found",
    "needs_discussion": "Needs discussion - a human must confirm before merge",
    "review_incomplete": "REVIEW INCOMPLETE - do not treat as reviewed",
    "review_failed": "REVIEW FAILED - no AI review was produced",
    "nothing_to_review": "Nothing to review (no reviewable changes)",
}
SEV_ICON = {"critical": "🛑", "high": "🔴", "medium": "🟠", "low": "🟡", "info": "🔵"}


def _md(s: str) -> str:
    return (s or "").replace("\r", "").strip()


def render_markdown(r: dict) -> str:
    ex, pr = r["execution"], r["pr"]
    ident = f"{pr['repo']}#{pr['number']}" if pr.get("repo") else f"{pr.get('base_ref')}...{pr.get('head_ref')}"
    out = [
        f"# AI code review (POC): {ident}",
        "",
        f"**Verdict:** {VERDICT_LABEL[r['verdict']]}  ",
        f"**Execution:** `{ex['status']}` ({_md(ex['status_reason'])})  ",
        f"**PR:** {_md(pr['title'])} (`{pr['base_sha'][:10]}...{pr['head_sha'][:10]}`)" + (f"  \n**Ticket:** {pr['ticket']}" if pr.get("ticket") else ""),
        "",
        "> Advisory output of an automated proof of concept. It does not approve, block or merge anything;",
        "> a human reviewer must confirm every finding.",
        "",
    ]
    if r["summary"]:
        out += ["## Summary", "", _md(r["summary"]), ""]

    if r.get("signals"):
        out += ["## ⚠️ Text addressed to the AI reviewer (possible prompt injection)", "",
                "Found by a deterministic pre-scan, independent of the model. Because of it this review can't come out clean.", "",
                "| Where | Kind | Excerpt |", "|---|---|---|"]
        for sg in r["signals"]:
            where = sg["where"] + (f" `{sg['file']}:{sg['line']}`" if sg.get("file") else "")
            out.append(f"| {where} | {sg['kind']} | {_md(sg['excerpt']).replace('|', '/')[:160]} |")
        out.append("")

    act = [f for f in r["findings"] if f["kind"] == "actionable"]
    sug = [f for f in r["findings"] if f["kind"] == "suggestion"]
    for title, group in (("Actionable findings", act), ("Suggestions", sug)):
        out += [f"## {title} ({len(group)})", ""]
        if not group:
            out += ["_None._", ""]
        for f in group:
            loc = f"{f['file']}" + (f":{f['line_start']}" + (f"-{f['line_end']}" if f["line_end"] > f["line_start"] else "")
                                     if f["line_start"] else "")
            out += [f"### {SEV_ICON.get(f['severity'], '')} [{f['id']}] {_md(f['title'])}",
                    f"`{loc}` · severity **{f['severity']}** · {f['category']} · confidence {f['confidence']}"
                    + ("" if f["grounded"] else " · _not on changed lines_")
                    + (" · **needs confirmation**" if f.get("needs_confirmation") else ""), "",
                    f"**Why:** {_md(f['rationale'])}", "",
                    f"**Recommendation:** {_md(f['recommendation'])}", ""]
            if f["evidence"]:
                out += ["```", f["evidence"].replace("```", "ʼʼʼ"), "```", ""]
            for n in f["notes"]:
                out.append(f"> note: {_md(n)}")
            if f["notes"]:
                out.append("")

    files = r["files"]
    out += [f"## Files", "", f"Reviewed: {len(files['reviewed'])} · Skipped: {len(files['skipped'])}", ""]
    if files["skipped"]:
        out += ["| Skipped file | Reason |", "|---|---|"] + [f"| `{s['path']}` | {s['reason']} |" for s in files["skipped"]] + [""]

    if ex["errors"]:
        out += ["## Execution errors / warnings", "", "| Stage | Chunk | Type | Message |", "|---|---|---|---|"]
        for e in ex["errors"]:
            msg = _md(e["message"])[:300].replace("|", "\\|").replace("\n", " ")
            out.append(f"| {e['stage']} | {e.get('chunk') or ''} | {e['type']} | {msg} |")
        out.append("")

    t = ex["tokens"]
    st = r["stats"]
    out += ["## Run details", "",
            f"- Run id: `{r['run_id']}` · model: `{ex['model']}` · CLI: `{ex['claude_cli_version']}`",
            f"- Chunks: {ex['chunks_succeeded']}/{ex['chunks_total']} succeeded · duration {ex['duration_ms'] / 1000:.1f}s",
            f"- Cost: ${ex['cost_usd']:.4f} · tokens in/out {t['input']}/{t['output']} · cache read/write {t['cache_read']}/{t['cache_creation']}",
            f"- Post-processing: {st['duplicates_merged']} duplicates merged, {st['dropped_ungrounded']} ungrounded dropped, {st['downgraded']} downgraded, {st.get('severity_capped', 0)} severity-capped, {st.get('needs_confirmation', 0)} need confirmation",
            f"- Redactions applied before sending to the model: {ex.get('redactions') or 'none'}",
            ""]
    return "\n".join(out)
