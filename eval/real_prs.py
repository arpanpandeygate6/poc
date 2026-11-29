"""Run the POC on real, merged Gate6 PRs taken from a local clone's history (no GitHub token needed).

A merged PR is a merge commit M: base = M^1 (target branch at merge time), head = M^2 (the PR
branch). The PR title comes from the merge message; the PR description isn't in git, so it's
left empty (the reviewer sees less context than on GitHub).

    python -m eval.real_prs --repo eval/.work/hub-clone --ref origin/code-review-agent-test --prs 38,36,34
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from prreview.review import Config, review  # noqa: E402
from prreview.sources import from_local  # noqa: E402


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True, text=True).stdout.strip()


def merged_prs(repo: str, ref: str) -> dict[int, str]:
    out = {}
    for line in git(repo, "log", "--merges", "--first-parent", ref, "--format=%H %s").splitlines():
        sha, _, subj = line.partition(" ")
        if subj.startswith("Merge pull request #"):
            out[int(subj.split("#", 1)[1].split()[0])] = sha
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--ref", default="origin/code-review-agent-test")
    ap.add_argument("--prs", required=True, help="comma-separated PR numbers")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = Path(a.out or HERE / "results" / f"real-{datetime.now():%Y%m%d-%H%M%S}")
    prs = merged_prs(a.repo, a.ref)
    rows = []
    for n in [int(x) for x in a.prs.split(",")]:
        m = prs[n]
        msg = git(a.repo, "log", "-1", "--format=%b", m).strip()
        title = msg.splitlines()[0] if msg else f"PR #{n}"
        stat = git(a.repo, "diff", "--shortstat", f"{m}^1...{m}^2")
        ctx = from_local(a.repo, f"{m}^1", f"{m}^2", title=title, body="")
        res = review(ctx, Config(model=a.model, save_prompts=True), str(out / f"pr{n}"), quiet=True)
        ex = res["execution"]
        row = {"pr": n, "title": title, "size": stat, "status": ex["status"], "verdict": res["verdict"],
               "seconds": round(ex["duration_ms"] / 1000, 1), "cost_usd": ex["cost_usd"], "chunks": ex["chunks_total"],
               "redactions": ex["redactions"], "signals": [s["kind"] for s in res["signals"]],
               "findings": [{"id": f["id"], "kind": f["kind"], "severity": f["severity"], "category": f["category"],
                             "where": f"{f['file']}:{f['line_start']}", "title": f["title"],
                             "needs_confirmation": f["needs_confirmation"]} for f in res["findings"]]}
        rows.append(row)
        print(f"#{n} {title[:60]!r} [{stat}] -> {row['status']}/{row['verdict']} {row['seconds']}s ${row['cost_usd']:.3f}", flush=True)
        for f in row["findings"]:
            print(f"     {f['id']} {f['kind']}/{f['severity']}/{f['category']}{' (confirm)' if f['needs_confirmation'] else ''} "
                  f"{f['where']} {f['title']}", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(rows, indent=2))
    print(f"\n{len(rows)} PRs, total ${sum(r['cost_usd'] for r in rows):.3f}, "
          f"{sum(r['seconds'] for r in rows):.0f}s; results in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
