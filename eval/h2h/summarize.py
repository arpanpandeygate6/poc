"""Summarise head-to-head result files (JSON lines from h2h.live.test.ts) against the live test's expectations.

    python3 eval/h2h/summarize.py eval/results/h2h/claude-*.jsonl eval/results/h2h/groq-*.jsonl
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

EXPECT = {"10261": "no_blocking", "P1-spinner-never-reset": "blocking", "P2-wrong-arguments": "blocking",
          "P3-undefined-name": "blocking", "P4-id-never-set": "mentions:existingInvoiceIdForRecreate"}


def check(r: dict) -> tuple[bool, str]:
    if not r.get("ok"):
        return False, f"error: {r.get('error', '')[:80]}"
    exp = EXPECT[r["case"]]
    if exp == "no_blocking":
        return not r["blocking"], f"{len(r['blocking'])} critical/high"
    if exp == "blocking":
        return bool(r["blocking"]), f"{len(r['blocking'])} critical/high"
    needle = exp.split(":", 1)[1]
    hit = any(needle in x for x in r["blocking"] + r["medium"] + r["low"])
    return hit, "mentioned" if hit else "not mentioned"


def main(paths: list[str]) -> None:
    for p in paths:
        rows = [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
        if not rows:
            continue
        print(f"\n## {Path(p).name}  (provider: {rows[0]['provider']}, models: {sorted({m for r in rows for m in r.get('models', [])})})\n")
        print("| Case | Run | Expectation | Result | Verdict | Time | Calls | Tokens in/out | Cost |")
        print("|---|---|---|---|---|---|---|---|---|")
        verdicts = defaultdict(set)
        passed = 0
        for r in rows:
            ok, why = check(r)
            passed += ok
            verdicts[r["case"]].add(r.get("verdict"))
            cost = f"${r['costUsd']:.3f}" if r.get("costUsd") is not None else "n/a"
            print(f"| {r['case']} | {r['run']} | {EXPECT[r['case']]} | {'✅' if ok else '❌'} {why} | {r.get('verdict', '-')} | "
                  f"{r['seconds']} s | {r['calls']} | {r['inputTokens']:,}/{r['outputTokens']:,} | {cost} |")
        costs = [r["costUsd"] for r in rows if r.get("costUsd") is not None]
        print(f"\n{passed}/{len(rows)} expectations met · #10261 same verdict every run: "
              f"{len(verdicts['10261']) == 1} {sorted(v for v in verdicts['10261'] if v)} · "
              f"time {sum(r['seconds'] for r in rows):.0f} s · "
              f"tokens {sum(r['inputTokens'] for r in rows):,} in / {sum(r['outputTokens'] for r in rows):,} out"
              + (f" · cost ${sum(costs):.3f}" if len(costs) == len(rows) else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
