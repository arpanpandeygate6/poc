#!/usr/bin/env bash
# GAI-510 head-to-head: the GAI-480 review engine, unchanged, with Groq vs Claude.
#
# Works on an EXPORTED COPY of the hub (git archive). The production clone is only read
# (git archive of a ref); nothing in it is checked out, changed, committed or pushed.
#
#   eval/h2h/run.sh claude            # Claude via ANTHROPIC_API_KEY (SDK) or the Claude Code login (CLI)
#   GROQ_API_KEY=... eval/h2h/run.sh groq
#
# Env: HUB (default ~/poolbrain-ai-hub), REF (default origin/code-review-agent-test),
#      H2H_RUNS (3), H2H_PLANTED_RUNS (1), H2H_QUOTE_RULE (1 = Claude quoting rule for the judge),
#      CLAUDE_BIN (claude CLI path when not on PATH), CLAUDE_MODEL.
set -euo pipefail
PROVIDER=${1:?usage: run.sh claude|groq}
HERE=$(cd "$(dirname "$0")" && pwd)
POC=$(cd "$HERE/../.." && pwd)
HUB=${HUB:-$HOME/poolbrain-ai-hub}
REF=${REF:-origin/code-review-agent-test}
WORK=$POC/eval/.work/hub-export
OUT=$POC/eval/results/h2h

if [ ! -f "$WORK/package.json" ]; then
  mkdir -p "$WORK"
  git -C "$HUB" archive "$REF" | tar -x -C "$WORK"
  (cd "$WORK" && npm ci --ignore-scripts --no-audit --no-fund && npm install --no-save --no-audit --no-fund --ignore-scripts @anthropic-ai/sdk)
fi
cp "$HERE/claude-client.ts" "$WORK/lib/h2h-claude-client.ts"
cp "$HERE/h2h.live.test.ts" "$WORK/lib/h2h.live.test.ts"
mkdir -p "$OUT"
STAMP=$(date +%Y%m%d-%H%M%S)
cd "$WORK"
H2H_PROVIDER=$PROVIDER H2H_OUT="$OUT/$PROVIDER-$STAMP.jsonl" npx vitest run lib/h2h.live.test.ts | tee "$OUT/$PROVIDER-$STAMP.log"
echo "results: $OUT/$PROVIDER-$STAMP.jsonl   summary: python3 $HERE/summarize.py $OUT/*.jsonl"
