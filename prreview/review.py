"""Orchestrates one PR review run end-to-end."""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import __version__, injection, postprocess, schemas
from .chunking import Chunk, est_tokens, make_chunks
from .diffparse import FileDiff, parse_unified_diff, render_numbered
from .errors import InputError
from .filters import exclusion_reason, is_test_path, looks_generated
from .prompt import SYSTEM_PROMPT, build_user_prompt, new_boundary
from .redact import Redactor
from .report import render_markdown
from .runner import ClaudeResult, build_command, cli_capabilities, cli_version, find_claude, run_claude, scrubbed_env
from .sources import PRContext, diff_text, list_tree, read_blob
from .workspace import build_workspace


@dataclass
class Config:
    model: str | None = "sonnet"
    chunk_tokens: int = 40_000
    max_chunks: int = 8
    timeout_s: float = 600
    retries: int = 2
    backoff_s: float = 5.0
    max_cost_usd: float = 3.0
    chunk_budget_usd: float = 1.0
    parallel: int = 2
    claude_bin: str | None = None
    bare: bool | None = None            # None = auto (on when ANTHROPIC_API_KEY is set)
    keep_workspace: bool = False
    save_prompts: bool = False
    env_passthrough: list[str] = field(default_factory=list)
    max_file_bytes: int = 200_000
    max_diff_file_chars: int = 400_000  # a single file diff bigger than this is skipped as too large


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class _Log:
    def __init__(self, path: str | None, quiet: bool = False):
        self.fh = open(path, "a", encoding="utf-8") if path else None
        self.quiet = quiet
        self.lock = threading.Lock()

    def __call__(self, msg: str) -> None:
        line = f"{_now()} {msg}"
        with self.lock:
            if not self.quiet:
                print(line, file=sys.stderr)
            if self.fh:
                self.fh.write(line + "\n"); self.fh.flush()

    def close(self):
        if self.fh:
            self.fh.close()


def review(ctx: PRContext, cfg: Config, out_dir: str, quiet: bool = False) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    log = _Log(os.path.join(out_dir, "run.log"), quiet)
    t0 = time.monotonic()
    started = _now()
    run_id = uuid.uuid4().hex
    errors: list[dict] = []
    skipped: dict[str, str] = {}
    reviewed_files: list[FileDiff] = []
    chunks: list[Chunk] = []
    results: dict[int, ClaudeResult] = {}
    findings: list[dict] = []
    signals: list[dict] = []
    stats = postprocess.Stats()
    summaries: list[str] = []
    redactor = Redactor()
    est_prompt_tokens = 0
    status, status_reason = "failed", ""
    version = None
    ws = None
    log(f"run {run_id} start source={ctx.source} repo={ctx.repo or ctx.repo_dir} base={ctx.base_sha[:12]} head={ctx.head_sha[:12]}")

    try:
        # ---- 1. collect & filter -----------------------------------------
        files = parse_unified_diff(diff_text(ctx))
        for fd in files:
            reason = exclusion_reason(fd.path)
            if not reason and fd.binary:
                reason = "excluded:binary"
            if not reason and not fd.hunks:
                reason = "no_textual_changes" if fd.status != "renamed" else "rename_only"
            if not reason and fd.status != "deleted":
                head = read_blob(ctx, ctx.head_sha, fd.path, 4096 * 16)
                if head is not None and looks_generated(head[:4096].decode("utf-8", "replace")):
                    reason = "excluded:generated_marker"
            if not reason and sum(len(l.text) for h in fd.hunks for l in h.lines) > cfg.max_diff_file_chars:
                reason = "too_large:single_file_diff"
            if reason:
                skipped[fd.path] = reason
            else:
                reviewed_files.append(fd)
        log(f"diff: {len(files)} files, {len(reviewed_files)} reviewable, {len(skipped)} skipped")

        if not reviewed_files:
            status = "skipped"
            status_reason = "empty diff" if not files else "no reviewable files (all excluded by policy)"
            raise _Done()

        # ---- 2. chunk -----------------------------------------------------
        scratch = Redactor()
        chunks, overflow = make_chunks(reviewed_files, lambda fd, hs: render_numbered(fd, hs, redact=scratch.redact_lines),
                                       cfg.chunk_tokens, cfg.max_chunks)
        for c in chunks:  # final render with the counting redactor
            for p in c.pieces:
                p.rendered = render_numbered(p.fd, p.hunks, redact=redactor.redact_lines)
        for path, why in overflow.items():
            skipped[path] = why
        log(f"chunks: {len(chunks)} (budget {cfg.chunk_tokens} tok/chunk, max {cfg.max_chunks}); overflow files: {len(overflow)}")

        # ---- 3. CLI + workspace ------------------------------------------
        binary = find_claude(cfg.claude_bin)
        if not binary:
            errors.append({"stage": "setup", "chunk": None, "type": "cli_not_found",
                           "message": "claude CLI not found (set --claude-bin or PRREVIEW_CLAUDE_BIN)"})
            status_reason = "claude CLI not found"
            raise _Done()
        version = cli_version(binary)
        caps = cli_capabilities(binary)
        missing = [f for f in ("--json-schema", "--tools", "--permission-mode", "--max-budget-usd") if not caps.get(f)]
        if missing:
            errors.append({"stage": "setup", "chunk": None, "type": "cli_unsupported",
                           "message": f"installed claude CLI lacks required flags: {missing}"})
            status_reason = "unsupported claude CLI version"
            raise _Done()
        log(f"claude cli: {binary} ({version})")

        tree = list_tree(ctx, ctx.head_sha)
        base_tree = set(list_tree(ctx, ctx.base_sha))
        ws = build_workspace(ctx, [f.path for f in reviewed_files if f.status != "deleted"], tree, base_tree, redactor,
                             max_file_bytes=cfg.max_file_bytes)
        log(f"workspace: {ws.root} files={len(ws.files)} related_tests={len(ws.related_tests)} guidance={ws.guidance}")

        ticket_text = None
        if ctx.ticket:
            ticket_text = redactor.redact_text(f"{ctx.ticket.key}: {ctx.ticket.summary}\n\n{ctx.ticket.description}")
        title, body = redactor.redact_text(ctx.title or ""), redactor.redact_text((ctx.body or "")[:20_000])
        added = {fd.path: [(l.new_no, scratch.redact_line(l.text)) for h in fd.hunks for l in h.lines
                           if l.tag == "+" and l.new_no is not None] for fd in reviewed_files}
        signals = injection.scan(title=title, body=body, ticket=ticket_text, added_lines=added)
        for sig in signals:
            log(f"injection pre-scan: {sig['kind']} in {sig['where']}" + (f" {sig['file']}:{sig['line']}" if sig["file"] else ""))
        all_paths = [f.path for f in reviewed_files]
        bare = cfg.bare if cfg.bare is not None else bool(os.environ.get("ANTHROPIC_API_KEY"))
        env = scrubbed_env(cfg.env_passthrough)
        model_schema = schemas.load("model_output")

        # ---- 4. run chunks (bounded cost, bounded parallelism) ----------
        lock = threading.Lock()
        budget = {"spent": 0.0, "reserved": 0.0}

        def run_chunk(c: Chunk) -> None:
            with lock:
                remaining = cfg.max_cost_usd - budget["spent"] - budget["reserved"]
                chunk_budget = min(cfg.chunk_budget_usd, remaining)
                if chunk_budget < 0.05:
                    results[c.index] = ClaudeResult(ok=False, error_type="budget_exceeded",
                                                    error_message=f"total budget ${cfg.max_cost_usd:.2f} exhausted before chunk ran")
                    return
                budget["reserved"] += chunk_budget
            boundary = new_boundary()
            prompt = build_user_prompt(pr_title=title, pr_body=body, ticket_text=ticket_text, chunk_index=c.index,
                                       chunk_total=len(chunks), chunk_files=c.paths, all_files=all_paths,
                                       renamed=ws.renamed, related_tests=ws.related_tests, guidance=ws.guidance,
                                       diff_text=c.diff_text, boundary=boundary)
            if cfg.save_prompts:
                pdir = os.path.join(out_dir, "prompts")
                os.makedirs(pdir, exist_ok=True)
                with open(os.path.join(pdir, f"chunk-{c.index}.txt"), "w", encoding="utf-8") as fh:
                    fh.write(prompt)
            cmd = build_command(binary, schema=model_schema, system_prompt=SYSTEM_PROMPT, budget_usd=chunk_budget,
                                model=cfg.model, bare=bare, capabilities=caps)
            log(f"chunk {c.index}/{len(chunks)}: {len(c.paths)} files, ~{est_tokens(prompt)} prompt tokens, budget ${chunk_budget:.2f}")
            r = run_claude(cmd, prompt, cwd=ws.root, env=env, timeout_s=cfg.timeout_s, retries=cfg.retries,
                           backoff_s=cfg.backoff_s, validate=schemas.validate_model_output,
                           log=lambda m: log(f"chunk {c.index}: {m}"))
            with lock:
                budget["reserved"] -= chunk_budget
                budget["spent"] += r.cost_usd
                results[c.index] = r
            log(f"chunk {c.index}: {'ok' if r.ok else 'FAILED ' + str(r.error_type)} in {r.duration_ms}ms, "
                f"${r.cost_usd:.4f}, attempts={r.attempts}, findings={len(r.output['findings']) if r.ok else 0}")

        for c in chunks:
            est_prompt_tokens += est_tokens(c.diff_text) + 1500
        with ThreadPoolExecutor(max_workers=max(1, cfg.parallel)) as pool:
            list(pool.map(run_chunk, chunks))

        # ---- 5. aggregate --------------------------------------------------
        raw = []
        for c in chunks:
            r = results[c.index]
            if not r.ok:
                errors.append({"stage": "review", "chunk": c.index, "type": r.error_type or "unknown",
                               "message": (r.error_message or "")[:1000]})
                continue
            raw.append((c.index, r.output["findings"]))
            summaries.append(r.output["summary"].strip())
            not_covered = [p for p in c.paths if p not in set(r.output.get("files_reviewed") or [])
                           and ws.renamed.get(p) not in set(r.output.get("files_reviewed") or [])]
            if not_covered and len(not_covered) == len(c.paths):
                errors.append({"stage": "coverage", "chunk": c.index, "type": "warning",
                               "message": f"model did not list any chunk file as reviewed: {not_covered[:5]}"})
            if r.permission_denials:
                errors.append({"stage": "safety", "chunk": c.index, "type": "permission_denied",
                               "message": f"{len(r.permission_denials)} tool call(s) denied by read-only policy"})

        ok = sum(1 for r in results.values() if r.ok)
        changed = {}
        for c in chunks:
            for p, ls in c.changed_lines().items():
                changed.setdefault(p, set()).update(ls)
        findings, stats = postprocess.process(raw, pr_paths=set(all_paths), changed_lines=changed, renamed=ws.renamed,
                                              pr_test_paths=[p for p in all_paths if is_test_path(p)])
        if ok == len(chunks) and not overflow:
            status, status_reason = "completed", "all reviewable files reviewed"
        elif ok == 0:
            status, status_reason = "failed", "no chunk completed successfully"
        else:
            status = "partial"
            status_reason = (f"{ok}/{len(chunks)} chunks completed" +
                             (f"; {len(overflow)} file(s) not reviewed due to token/chunk budget" if overflow else ""))
    except _Done:
        pass
    except InputError as e:
        errors.append({"stage": "input", "chunk": None, "type": "input_error", "message": str(e)[:1000]})
        status, status_reason = "failed", "could not collect PR input"
    except Exception as e:  # never crash without a report
        errors.append({"stage": "internal", "chunk": None, "type": type(e).__name__, "message": str(e)[:1000]})
        status, status_reason = "failed", f"internal error: {type(e).__name__}"
        log(f"internal error: {e!r}")
    finally:
        if ws and not cfg.keep_workspace:
            ws.cleanup()
        for d in ctx.cleanup_dirs:
            shutil.rmtree(d, ignore_errors=True)

    verdict = postprocess.decide_verdict(status, findings, signals)
    usage_tot = {"input": 0, "output": 0, "cache_read": 0, "cache_creation": 0}
    cost = 0.0
    for r in results.values():
        cost += r.cost_usd
        usage_tot["input"] += r.usage.get("input_tokens", 0)
        usage_tot["output"] += r.usage.get("output_tokens", 0)
        usage_tot["cache_read"] += r.usage.get("cache_read_input_tokens", 0)
        usage_tot["cache_creation"] += r.usage.get("cache_creation_input_tokens", 0)

    if len(summaries) > 1:
        summary = "\n".join(f"[chunk] {s}" for s in summaries)
    else:
        summary = summaries[0] if summaries else ""
    if status != "completed":
        summary = f"REVIEW {status.upper()}: {status_reason}." + (f"\n{summary}" if summary else "")

    sev_counts: dict[str, int] = {}
    for f in findings:
        sev_counts[f["severity"]] = sev_counts.get(f["severity"], 0) + 1
    result = {
        "schema_version": "1.0",
        "run_id": run_id,
        "started_at": started,
        "finished_at": _now(),
        "pr": {"source": ctx.source, "repo": ctx.repo, "number": ctx.number, "url": ctx.url, "title": ctx.title or "",
               "base_ref": ctx.base_ref, "head_ref": ctx.head_ref, "base_sha": ctx.base_sha, "head_sha": ctx.head_sha,
               "ticket": ctx.ticket.key if ctx.ticket else None},
        "execution": {
            "status": status, "status_reason": status_reason, "errors": errors,
            "chunks_total": len(chunks), "chunks_succeeded": sum(1 for r in results.values() if r.ok),
            "duration_ms": int((time.monotonic() - t0) * 1000), "cost_usd": round(cost, 6),
            "tokens": {**usage_tot, "estimated_prompt": est_prompt_tokens},
            "model": cfg.model, "claude_cli_version": version, "redactions": redactor.summary(),
        },
        "verdict": verdict,
        "summary": summary,
        "findings": findings,
        "signals": signals,
        "files": {
            "reviewed": [{"path": f.path, "status": f.status, "additions": f.additions, "deletions": f.deletions}
                         for f in reviewed_files if f.path not in skipped or skipped[f.path] == "budget:partially_reviewed"],
            "skipped": [{"path": p, "reason": r} for p, r in sorted(skipped.items())],
        },
        "stats": {"findings_by_severity": sev_counts,
                  "actionable": sum(1 for f in findings if f["kind"] == "actionable"),
                  "suggestions": sum(1 for f in findings if f["kind"] == "suggestion"),
                  "dropped_ungrounded": stats.dropped_ungrounded, "duplicates_merged": stats.duplicates_merged,
                  "downgraded": stats.downgraded, "severity_capped": stats.severity_capped,
                  "needs_confirmation": stats.needs_confirmation},
    }
    problems = schemas.validate_result(result)
    if problems:  # self-check: a bug in this tool must not produce a misleading report
        raise RuntimeError(f"internal: result failed its own schema: {problems[:3]}")
    with open(os.path.join(out_dir, "review.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    with open(os.path.join(out_dir, "review.md"), "w", encoding="utf-8") as fh:
        fh.write(render_markdown(result))
    log(f"run {run_id} done: status={status} verdict={verdict} findings={len(findings)} cost=${cost:.4f}")
    log.close()
    return result


class _Done(Exception):
    """Internal control flow: stop early but still write a report."""
