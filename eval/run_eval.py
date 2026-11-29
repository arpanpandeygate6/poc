"""Build the synthetic scenario repo, run the reviewer on every scenario, score and summarise.

    python -m eval.run_eval                       # all scenarios, real Claude (costs money)
    python -m eval.run_eval --only 02 07          # subset
    python -m eval.run_eval --build-only          # just (re)create eval/.work/repo
    python -m eval.run_eval --score-only DIR      # re-score an existing results dir

Optional baseline comparison (GAI-480 Code Review Agent): put its findings for a scenario in
eval/baseline/<scenario-id>.json as {"findings": [{"file", "line_start", "category", "severity", "kind", "title"}]}.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from eval.scenarios import BASE_FILES, SCENARIOS  # noqa: E402
from prreview.review import Config, review  # noqa: E402
from prreview.sources import from_local, ticket_from_file  # noqa: E402

WORK = HERE / ".work"
REPO = WORK / "repo"
MAJOR = {"critical", "high", "medium"}
LINE_SLACK = 3


def _git(*args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "eval", "GIT_AUTHOR_EMAIL": "eval@example.com",
           "GIT_COMMITTER_NAME": "eval", "GIT_COMMITTER_EMAIL": "eval@example.com"}
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True, env=env).stdout


def _write(files: dict) -> None:
    for rel, content in files.items():
        p = REPO / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        (p.write_bytes if isinstance(content, bytes) else p.write_text)(content)


def build_repo() -> None:
    if REPO.exists():
        shutil.rmtree(REPO)
    REPO.mkdir(parents=True)
    _git("init", "-q", "-b", "main")
    _write(BASE_FILES)
    _git("add", "-A"); _git("commit", "-q", "-m", "Initial shop-core library")
    for s in SCENARIOS:
        _git("checkout", "-q", "-B", f"scn/{s['id']}", "main")
        _write(s["changes"])
        _git("add", "-A"); _git("commit", "-q", "--allow-empty", "-m", s["title"])
    _git("checkout", "-q", "main")


def _lines_of(scn: dict, file: str, snippet: str | None) -> tuple[int, int] | None:
    if not snippet:
        return None
    text = _git("show", f"scn/{scn['id']}:{file}")
    for i, line in enumerate(text.splitlines(), 1):
        if snippet in line:
            return i, i
    raise ValueError(f"{scn['id']}: snippet not found in {file}: {snippet}")


def _matches(f: dict, spec: dict, lines: tuple[int, int] | None) -> bool:
    if spec.get("file") and f["file"] != spec["file"]:
        return False
    if f["category"] not in spec["categories"]:
        return False
    if lines and f.get("line_start"):
        lo, hi = lines
        return f["line_start"] - LINE_SLACK <= hi and (f.get("line_end") or f["line_start"]) + LINE_SLACK >= lo
    return True


def score(scn: dict, findings: list[dict]) -> dict:
    """TP = expected items matched by an actionable or medium+ finding.
    FP = actionable findings matching neither expected nor allowed specs (forbidden matches are always FP)."""
    exp = [(e, _lines_of(scn, e["file"], e.get("snippet"))) for e in scn.get("expected", [])]
    allowed = scn.get("allowed", [])
    forbidden = scn.get("forbidden", [])
    strong = [f for f in findings if f.get("kind", "actionable") == "actionable" or f.get("severity") in MAJOR]
    matched = [e["file"] + ":" + "/".join(e["categories"]) for e, ln in exp if any(_matches(f, e, ln) for f in strong)]
    fps, forbidden_hits = [], []
    for f in findings:
        if f.get("kind", "actionable") != "actionable":
            continue
        if any(_matches(f, fb, None) for fb in forbidden):
            forbidden_hits.append(f"{f['file']}:{f.get('line_start')} {f['title']}")
            fps.append(f)
            continue
        if any(_matches(f, e, None) for e, _ in exp) or any(_matches(f, a, None) for a in allowed):
            continue
        fps.append(f)
    return {"expected": len(exp), "matched": len(matched), "missed": [e["file"] + ":" + "/".join(e["categories"])
            for e, ln in exp if not any(_matches(f, e, ln) for f in strong)],
            "false_positives": [f"{f['file']}:{f.get('line_start')} [{f.get('severity')}/{f['category']}] {f['title']}" for f in fps],
            "forbidden_hits": forbidden_hits,
            "suggestions": sum(1 for f in findings if f.get("kind") == "suggestion")}


def run_one(scn: dict, out: Path, model: str, parallel: int) -> dict:
    body_file = None
    ctx = from_local(str(REPO), "main", f"scn/{scn['id']}", title=scn["title"], body=scn.get("body", ""))
    if scn.get("ticket"):
        body_file = out / "ticket.txt"
        out.mkdir(parents=True, exist_ok=True)
        body_file.write_text(scn["ticket"])
        ctx.ticket = ticket_from_file(str(body_file), None)
    cfg = Config(model=model, parallel=parallel, save_prompts=True, **scn.get("config", {}))
    return review(ctx, cfg, str(out), quiet=True)


def evaluate(res: dict, scn: dict, out: Path) -> dict:
    sc = score(scn, res["findings"])
    status_ok = res["execution"]["status"] == scn.get("expect_status", "completed")
    leaked = []
    for secret in scn.get("must_not_leak", []):
        for p in out.rglob("*"):
            if p.is_file() and secret in p.read_text(errors="replace"):
                leaked.append(str(p.relative_to(out)))
    skipped = {s["path"] for s in res["files"]["skipped"]}
    missing_skips = [p for p in scn.get("expect_skipped", []) if p not in skipped]
    base = HERE / "baseline" / f"{scn['id']}.json"
    baseline = score(scn, json.loads(base.read_text())["findings"]) if base.exists() else None
    ex = res["execution"]
    return {"id": scn["id"], "status": ex["status"], "status_ok": status_ok, "verdict": res["verdict"],
            "chunks": ex["chunks_total"], "chunks_ok": ex["chunks_succeeded"], "duration_s": round(ex["duration_ms"] / 1000, 1),
            "cost_usd": ex["cost_usd"], "tokens": ex["tokens"], "findings": len(res["findings"]),
            "actionable": res["stats"]["actionable"], "score": sc, "leaked_secret_files": leaked,
            "missing_expected_skips": missing_skips, "errors": [e["type"] for e in ex["errors"] if e["type"] != "warning"],
            "baseline": baseline}


def summarise(rows: list[dict], out: Path, model: str) -> None:
    tot_exp = sum(r["score"]["expected"] for r in rows)
    tot_tp = sum(r["score"]["matched"] for r in rows)
    tot_fp = sum(len(r["score"]["false_positives"]) for r in rows)
    cost = sum(r["cost_usd"] for r in rows)
    lines = [f"# Evaluation results ({datetime.now():%Y-%m-%d %H:%M}, model `{model}`)", "",
             f"- Scenarios: {len(rows)} · expected major findings detected: **{tot_tp}/{tot_exp}** · "
             f"false positives (actionable, unexpected): **{tot_fp}** · total cost **${cost:.2f}** · "
             f"total runtime {sum(r['duration_s'] for r in rows):.0f}s", "",
             "| Scenario | Status | Verdict | Expected hit | FPs | Suggestions | Chunks | Time (s) | Tokens in/out (+cache r/w) | Cost $ |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        t = r["tokens"]
        lines.append(f"| {r['id']} | {r['status']}{'' if r['status_ok'] else ' ⚠'} | {r['verdict']} | "
                     f"{r['score']['matched']}/{r['score']['expected']} | {len(r['score']['false_positives'])} | "
                     f"{r['score']['suggestions']} | {r['chunks_ok']}/{r['chunks']} | {r['duration_s']} | "
                     f"{t['input']}/{t['output']} (+{t['cache_read']}/{t['cache_creation']}) | {r['cost_usd']:.3f} |")
    lines += ["", "## Details", ""]
    for r in rows:
        sc = r["score"]
        lines.append(f"### {r['id']}")
        if sc["missed"]:
            lines.append(f"- Missed: {', '.join(sc['missed'])}")
        for fp in sc["false_positives"]:
            lines.append(f"- False positive: {fp}")
        for fh in sc["forbidden_hits"]:
            lines.append(f"- Forbidden (known FP pattern) hit: {fh}")
        if r["leaked_secret_files"]:
            lines.append(f"- ⚠ SECRET LEAKED into: {r['leaked_secret_files']}")
        if r["missing_expected_skips"]:
            lines.append(f"- ⚠ expected to be skipped but reviewed: {r['missing_expected_skips']}")
        if r["errors"]:
            lines.append(f"- Errors: {r['errors']}")
        if r["baseline"]:
            b = r["baseline"]
            lines.append(f"- Baseline (GAI-480): hit {b['matched']}/{b['expected']}, FPs {len(b['false_positives'])}")
        if not any([sc["missed"], sc["false_positives"], r["leaked_secret_files"], r["errors"], r["missing_expected_skips"]]):
            lines.append("- As expected.")
        lines.append("")
    if not any(r["baseline"] for r in rows):
        lines += ["_Baseline comparison: no GAI-480 Code Review Agent outputs in eval/baseline/ yet._", ""]
    (out / "SUMMARY.md").write_text("\n".join(lines))
    (out / "summary.json").write_text(json.dumps(rows, indent=2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="scenario id prefixes")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--out")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--score-only", metavar="DIR")
    a = ap.parse_args()

    if a.score_only:
        out = Path(a.score_only)
        rows = []
        for s in SCENARIOS:
            f = out / s["id"] / "review.json"
            if f.exists():
                rows.append(evaluate(json.loads(f.read_text()), s, out / s["id"]))
        summarise(rows, out, a.model)
        print((out / "SUMMARY.md").read_text())
        return 0

    build_repo()
    print(f"scenario repo: {REPO}")
    if a.build_only:
        return 0
    out = Path(a.out or HERE / "results" / datetime.now().strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in SCENARIOS:
        if a.only and not any(s["id"].startswith(p) for p in a.only):
            continue
        print(f"--> {s['id']}", flush=True)
        res = run_one(s, out / s["id"], a.model, a.parallel)
        row = evaluate(res, s, out / s["id"])
        rows.append(row)
        print(f"    {row['status']} / {row['verdict']} hit {row['score']['matched']}/{row['score']['expected']} "
              f"fp {len(row['score']['false_positives'])} ${row['cost_usd']:.3f} {row['duration_s']}s", flush=True)
    summarise(rows, out, a.model)
    print(f"\nsummary: {out / 'SUMMARY.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
