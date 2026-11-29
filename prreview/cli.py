"""Command-line entry point.

    python -m prreview review --local REPO --base main --head feature [--out DIR]
    python -m prreview review --github owner/repo --pr 123 [--out DIR]
    python -m prreview doctor
    python -m prreview validate out/review.json

Exit codes: 0 completed (no blocking issues / suggestions only), 1 completed with blocking issues,
2 review incomplete or nothing to review, 3 review failed, 4 usage / configuration error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

from . import schemas
from .errors import InputError
from .review import Config, review
from .runner import REQUIRED_FLAGS, cli_capabilities, cli_version, find_claude
from .sources import detect_ticket_key, fetch_jira, from_github, from_local, ticket_from_file

EXIT = {"no_blocking_issues": 0, "changes_suggested": 0, "blocking_issues_found": 1, "needs_discussion": 1,
        "review_incomplete": 2, "nothing_to_review": 2, "review_failed": 3}


def _review_args(p: argparse.ArgumentParser) -> None:
    src = p.add_argument_group("PR source (choose one)")
    src.add_argument("--github", metavar="OWNER/REPO", help="GitHub repository")
    src.add_argument("--pr", type=int, help="pull request number (with --github)")
    src.add_argument("--local", metavar="PATH", help="local git repository")
    src.add_argument("--base", help="base ref (with --local)")
    src.add_argument("--head", help="head ref (with --local)")
    src.add_argument("--title", help="PR title (local mode; default: head commit subject)")
    src.add_argument("--description-file", help="file with the PR description (local mode)")
    t = p.add_argument_group("ticket context")
    t.add_argument("--ticket", help="Jira key (default: auto-detect from title/branch/description)")
    t.add_argument("--ticket-file", help="file with ticket text / acceptance criteria (offline)")
    t.add_argument("--no-ticket", action="store_true", help="do not look up Jira")
    r = p.add_argument_group("execution")
    r.add_argument("--model", default=os.environ.get("PRREVIEW_MODEL", "sonnet"))
    r.add_argument("--chunk-tokens", type=int, default=40_000, help="max estimated diff tokens per chunk")
    r.add_argument("--max-chunks", type=int, default=8, help="chunks beyond this are not reviewed (run becomes partial)")
    r.add_argument("--timeout", type=float, default=600, help="seconds per claude invocation")
    r.add_argument("--retries", type=int, default=2)
    r.add_argument("--max-cost", type=float, default=3.0, help="total USD budget for the run")
    r.add_argument("--chunk-budget", type=float, default=1.0, help="USD budget per chunk (--max-budget-usd)")
    r.add_argument("--parallel", type=int, default=2)
    r.add_argument("--claude-bin")
    r.add_argument("--bare", dest="bare", action="store_true", default=None, help="force --bare (needs ANTHROPIC_API_KEY)")
    r.add_argument("--no-bare", dest="bare", action="store_false")
    r.add_argument("--out", help="output directory (default: out/<timestamp>)")
    r.add_argument("--keep-workspace", action="store_true", help="keep the sanitized workspace for inspection")
    r.add_argument("--save-prompts", action="store_true", help="save the (redacted) prompts sent to the model")
    r.add_argument("--quiet", action="store_true")


def cmd_review(a: argparse.Namespace) -> int:
    try:
        if a.github:
            if not a.pr:
                raise InputError("--pr is required with --github")
            ctx = from_github(a.github, a.pr, token=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"),
                              api_url=os.environ.get("GITHUB_API_URL", "https://api.github.com"))
        elif a.local:
            if not (a.base and a.head):
                raise InputError("--base and --head are required with --local")
            body = open(a.description_file, encoding="utf-8").read() if a.description_file else ""
            ctx = from_local(a.local, a.base, a.head, title=a.title, body=body)
        else:
            raise InputError("specify --github OWNER/REPO --pr N, or --local PATH --base REF --head REF")
        if a.ticket_file:
            ctx.ticket = ticket_from_file(a.ticket_file, a.ticket)
        elif not a.no_ticket:
            key = a.ticket or detect_ticket_key(ctx.title, ctx.head_ref or "", ctx.body)
            if key:
                ctx.ticket = fetch_jira(key)
    except (InputError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 4

    out = a.out or os.path.join("out", datetime.now().strftime("%Y%m%d-%H%M%S"))
    cfg = Config(model=a.model, chunk_tokens=a.chunk_tokens, max_chunks=a.max_chunks, timeout_s=a.timeout,
                 retries=a.retries, max_cost_usd=a.max_cost, chunk_budget_usd=a.chunk_budget, parallel=a.parallel,
                 claude_bin=a.claude_bin, bare=a.bare, keep_workspace=a.keep_workspace, save_prompts=a.save_prompts,
                 env_passthrough=[p for p in os.environ.get("PRREVIEW_ENV_PASSTHROUGH", "").split(",") if p])
    result = review(ctx, cfg, out, quiet=a.quiet)
    print(json.dumps({"verdict": result["verdict"], "status": result["execution"]["status"],
                      "findings": len(result["findings"]), "cost_usd": result["execution"]["cost_usd"],
                      "report": os.path.join(out, "review.md"), "json": os.path.join(out, "review.json")}))
    return EXIT[result["verdict"]]


def cmd_doctor(a: argparse.Namespace) -> int:
    binary = find_claude(a.claude_bin)
    if not binary:
        print("claude CLI: NOT FOUND (install Claude Code or set PRREVIEW_CLAUDE_BIN)")
        return 4
    print(f"claude CLI: {binary}\nversion:    {cli_version(binary)}")
    caps = cli_capabilities(binary)
    ok = True
    for flag, present in caps.items():
        req = flag in REQUIRED_FLAGS
        ok &= present or not req
        print(f"  {'OK ' if present else ('MISSING' if req else 'absent (optional)')} {flag}")
    print("auth:       " + ("ANTHROPIC_API_KEY set (will use --bare)" if os.environ.get("ANTHROPIC_API_KEY")
                            else "no ANTHROPIC_API_KEY; relying on Claude Code login (OAuth)"))
    print("github:     " + ("token set" if (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")) else "no token (public repos only)"))
    print("jira:       " + ("configured" if all(os.environ.get(k) for k in ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")) else "not configured (optional)"))
    return 0 if ok else 4


def cmd_validate(a: argparse.Namespace) -> int:
    with open(a.file, encoding="utf-8") as fh:
        doc = json.load(fh)
    problems = schemas.validate_result(doc)
    for p in problems:
        print(p)
    print("valid" if not problems else f"{len(problems)} problem(s)")
    return 0 if not problems else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="prreview", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("review", help="review a pull request")
    _review_args(pr)
    pr.set_defaults(fn=cmd_review)
    pd = sub.add_parser("doctor", help="check the installed claude CLI and credentials")
    pd.add_argument("--claude-bin")
    pd.set_defaults(fn=cmd_doctor)
    pv = sub.add_parser("validate", help="validate a review.json against the result schema")
    pv.add_argument("file")
    pv.set_defaults(fn=cmd_validate)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
