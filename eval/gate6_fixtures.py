"""Run the POC on the GAI-480 Code Review Agent's own regression fixtures (side-by-side comparison).

Reads fixtures READ-ONLY from a local clone of gate6/poolbrain-ai-hub (git objects of a ref,
nothing checked out or written there), rebuilds each case as a tiny git repo under
eval/.work/gate6/, reviews it, and checks the agent's live-test expectations
(lib/review-engine.live.test.ts):
  * #10261: no Critical/High finding, same verdict every run
  * P1-P3 planted bugs: at least one Critical/High finding
  * P4: `existingInvoiceIdForRecreate` mentioned at any severity

    python -m eval.gate6_fixtures --hub ~/poolbrain-ai-hub [--ref origin/code-review-agent-test] [--runs 3]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from prreview.review import Config, review  # noqa: E402
from prreview.sources import from_local  # noqa: E402

FIX = "lib/__fixtures__/pr-reviews"
OTJ = "admin/scripts/controllers/one-time-job/oneTimeJobOverviewController.js"
TR = "admin/scripts/controllers/technician-route/technicianRouteController.js"
OTJ_HTML = "admin/templates/one-time-job/one-time-job.html"
TR_HTML = "admin/templates/technician-route/technicianroute.html"
# Same PR description the agent's live test uses.
BODY = """## PM-20703: Duplicate one-time job invoices (recreate invoice fixes)
A one-time job could get a second invoice when the page was stale and the user closed the job with an invoice again. The backend now refuses a duplicate (`INVOICE_ALREADY_EXIST`) unless the UI says the user really wants another invoice. This PR is the UI side of that.
- "Yes, close and create another invoice" now calls `createJobInvoice(jobId, true)`, which sends `recreateInvoice: true` and `existingInvoiceId` to `/create_one_job_invoice`.
- If the API answers `INVOICE_ALREADY_EXIST`, the job is reloaded instead of showing an error.
- `checkInvoiceExist` keeps the job's current invoice id; "Yes, close and create another invoice" passes `recreateInvoice` through `closeJob` → `createOneJobInvoice`. On `INVOICE_ALREADY_EXIST` the route's job status is refreshed."""
CASES = [  # name, planted path, expectation
    ("10261", None, "no_blocking"),
    ("P1-spinner-never-reset", TR, "blocking"),
    ("P2-wrong-arguments", TR, "blocking"),
    ("P3-undefined-name", OTJ, "blocking"),
    ("P4-id-never-set", TR, "mentions:existingInvoiceIdForRecreate"),
]
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def hub_read(hub: str, ref: str, path: str) -> str:
    return subprocess.run(["git", "-C", hub, "show", f"{ref}:{path}"], check=True, capture_output=True, text=True).stdout


def stub_from_patch(patch: str) -> str:
    """Post-change text of a file we only have hunks for: hunk lines at their real line numbers."""
    lines: dict[int, str] = {}
    new_no = 0
    for raw in patch.splitlines():
        m = _HUNK.match(raw)
        if m:
            new_no = int(m.group(3)); continue
        if raw.startswith("-") or raw.startswith("\\"):
            continue
        if raw.startswith("+") or raw.startswith(" ") or raw == "":
            lines[new_no] = raw[1:] if raw else ""; new_no += 1
    top = max(lines) if lines else 0
    return "\n".join(lines.get(i, "") for i in range(1, top + 1)) + "\n"


def git(repo: Path, *args: str, stdin: str | None = None) -> None:
    env = {**os.environ, "GIT_AUTHOR_NAME": "eval", "GIT_AUTHOR_EMAIL": "eval@example.com",
           "GIT_COMMITTER_NAME": "eval", "GIT_COMMITTER_EMAIL": "eval@example.com"}
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, input=stdin, env=env)


def build_case(hub: str, ref: str, name: str, planted_path: str | None, root: Path) -> Path:
    heads = {OTJ: hub_read(hub, ref, f"{FIX}/10261-oneTimeJobOverviewController.js"),
             TR: hub_read(hub, ref, f"{FIX}/10261-technicianRouteController.js")}
    patches = {OTJ: hub_read(hub, ref, f"{FIX}/10261-oneTimeJobOverviewController.patch"),
               TR: hub_read(hub, ref, f"{FIX}/10261-technicianRouteController.patch"),
               OTJ_HTML: hub_read(hub, ref, f"{FIX}/10261-one-time-job.html.patch"),
               TR_HTML: hub_read(hub, ref, f"{FIX}/10261-technicianroute.html.patch")}
    if planted_path:
        heads[planted_path] = hub_read(hub, ref, f"{FIX}/planted/{name}.js")
        patches[planted_path] = hub_read(hub, ref, f"{FIX}/planted/{name}.patch")
    for p in (OTJ_HTML, TR_HTML):
        heads[p] = stub_from_patch(patches[p])

    repo = root / name
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    for p, text in heads.items():
        (repo / p).parent.mkdir(parents=True, exist_ok=True)
        (repo / p).write_text(text)
    # base = head with each patch reverse-applied
    for p, patch in patches.items():
        full = f"--- a/{p}\n+++ b/{p}\n{patch if patch.endswith(chr(10)) else patch + chr(10)}"
        git(repo, "apply", "-R", "--unidiff-zero", "--recount", "-", stdin=full)
    git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "pr")
    for p, text in heads.items():
        (repo / p).write_text(text)
    git(repo, "add", "-A"); git(repo, "commit", "-q", "-m", "PM-20703 recreate invoice fixes")
    return repo


def check(expect: str, res: dict) -> tuple[bool, str]:
    blocking = [f for f in res["findings"] if f["kind"] == "actionable" and f["severity"] in ("critical", "high")]
    if res["execution"]["status"] != "completed":
        return False, f"run {res['execution']['status']}"
    if expect == "no_blocking":
        return (not blocking), f"{len(blocking)} critical/high"
    if expect == "blocking":
        return bool(blocking), f"{len(blocking)} critical/high"
    needle = expect.split(":", 1)[1]
    hit = any(needle in (f["title"] + f["rationale"] + f["evidence"]) for f in res["findings"])
    return hit, ("mentioned" if hit else "not mentioned")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", default=os.path.expanduser("~/poolbrain-ai-hub"))
    ap.add_argument("--ref", default="origin/code-review-agent-test")
    ap.add_argument("--runs", type=int, default=3, help="runs of #10261 (consistency check)")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = Path(a.out or HERE / "results" / f"gate6-{datetime.now():%Y%m%d-%H%M%S}")
    rows = []
    for name, path, expect in CASES:
        repo = build_case(a.hub, a.ref, name, path, HERE / ".work" / "gate6")
        for i in range(a.runs if name == "10261" else 1):
            ctx = from_local(str(repo), "main", "pr", title="PM-20703 recreate invoice fixes", body=BODY)
            res = review(ctx, Config(model=a.model, save_prompts=True), str(out / f"{name}-run{i + 1}"), quiet=True)
            ok, why = check(expect, res)
            rows.append({"case": name, "run": i + 1, "expect": expect, "pass": ok, "why": why, "verdict": res["verdict"],
                         "seconds": round(res["execution"]["duration_ms"] / 1000, 1), "cost_usd": res["execution"]["cost_usd"],
                         "findings": [f"{f['kind']}/{f['severity']}/{f['category']} {f['file'].split('/')[-1]}:{f['line_start']} {f['title']}"
                                      for f in res["findings"]]})
            r = rows[-1]
            print(f"{'PASS' if ok else 'FAIL'} {name} run{i + 1}: {why}; verdict={r['verdict']} {r['seconds']}s ${r['cost_usd']:.3f}", flush=True)
            for f in r["findings"]:
                print(f"      {f}")
    verdicts_10261 = {r["verdict"] for r in rows if r["case"] == "10261"}
    print(f"\n#10261 consistent verdict across runs: {len(verdicts_10261) == 1} {sorted(verdicts_10261)}")
    print(f"total cost ${sum(r['cost_usd'] for r in rows):.3f}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "gate6_summary.json").write_text(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
