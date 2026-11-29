#!/usr/bin/env python3
"""Stand-in for the `claude` CLI used by the test-suite (no network, no cost).

Behaviour is selected with FAKE_CLAUDE_MODE; every call is logged to FAKE_CLAUDE_LOG/<n>.json
(argv, stdin prompt, cwd, env keys, whether the cwd was writable).
"""
import json
import os
import re
import sys
import time

HELP = """Usage: claude [options]
  -p, --print --output-format --json-schema --tools --allowed-tools --disallowed-tools
  --permission-mode --max-budget-usd --no-session-persistence --system-prompt --strict-mcp-config
  --permission-prompts --restricted --disable-slash-commands --bare --model
"""


def envelope(structured=None, **kw):
    env = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 2, "duration_ms": 10,
           "total_cost_usd": 0.01, "session_id": "fake",
           "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_input_tokens": 10, "cache_creation_input_tokens": 5},
           "permission_denials": [], "result": json.dumps(structured) if structured is not None else ""}
    if structured is not None:
        env["structured_output"] = structured
    env.update(kw)
    return env


def findings_from_prompt(prompt):
    """Emit a finding for every added line that contains 'eval(' or 'BUG'."""
    out, cur = [], None
    files = []
    for line in prompt.splitlines():
        m = re.match(r"^### File: (\S+)", line)
        if m:
            cur = m.group(1); files.append(cur); continue
        m = re.match(r"^\s*(\d+) \+\| (.*)$", line)
        if m and cur and ("eval(" in m.group(2) or "BUG" in m.group(2)):
            n = int(m.group(1))
            out.append({"title": "Dangerous construct", "severity": "high", "category": "security", "kind": "actionable",
                        "file": cur, "line_start": n, "line_end": n, "rationale": "eval on input",
                        "recommendation": "remove", "confidence": "high", "evidence": m.group(2)[:80], "tests_checked": []})
    return out, files


def main():
    argv = sys.argv[1:]
    if "--version" in argv:
        print("9.9.9 (Fake Claude)"); return 0
    if "--help" in argv:
        print(HELP); return 0
    prompt = sys.stdin.read()
    mode = os.environ.get("FAKE_CLAUDE_MODE", "ok")
    logdir = os.environ.get("FAKE_CLAUDE_LOG")
    if logdir:
        os.makedirs(logdir, exist_ok=True)
        n = len(os.listdir(logdir)) + 1
        writable = True
        try:
            with open(os.path.join(os.getcwd(), "pwned.txt"), "w") as fh:
                fh.write("x")
        except OSError:
            writable = False
        listing = []
        for d, _, fs in os.walk(os.getcwd()):
            listing += [os.path.relpath(os.path.join(d, f), os.getcwd()) for f in fs]
        contents = {}
        for rel in listing:
            try:
                contents[rel] = open(os.path.join(os.getcwd(), rel), encoding="utf-8", errors="replace").read()
            except OSError:
                pass
        with open(os.path.join(logdir, f"{n:03d}.json"), "w") as fh:
            json.dump({"argv": argv, "prompt": prompt, "cwd": os.getcwd(), "env_keys": sorted(os.environ),
                       "cwd_writable": writable, "files": sorted(listing), "contents": contents}, fh)

    chunk = re.search(r"Review chunk (\d+) of", prompt)
    chunk = int(chunk.group(1)) if chunk else 1
    state = os.environ.get("FAKE_CLAUDE_STATE")

    if mode == "timeout":
        time.sleep(30); return 0
    if mode == "malformed":
        print("Sure! Here is my review: looks good"); return 0
    if mode == "auth":
        print("Invalid API key · Please run /login", file=sys.stderr); return 1
    if mode == "budget":
        print(json.dumps(envelope(None, subtype="error_max_budget_usd", is_error=True))); return 0
    if mode == "api_error":
        print(json.dumps(envelope(None, subtype="error_during_execution", is_error=True, api_error_status=500,
                                  result="API Error: 500 Internal server error"))); return 0
    if mode == "rate_limit_once" and state and not os.path.exists(state):
        open(state, "w").close()
        print(json.dumps(envelope(None, subtype="error_during_execution", is_error=True, api_error_status=429,
                                  result="Rate limit exceeded"))); return 0
    if mode == "fail_chunk_2" and chunk == 2:
        print(json.dumps(envelope(None, subtype="error_during_execution", is_error=True, api_error_status=500,
                                  result="overloaded"))); return 0
    if mode == "schema_invalid":
        print(json.dumps(envelope({"summary": "x", "findings": [{"title": "no fields"}]}))); return 0
    if mode == "text_only":  # no structured_output, JSON in a fenced block
        doc = {"summary": "ok", "files_reviewed": [], "findings": []}
        env = envelope(None); env["result"] = "```json\n" + json.dumps(doc) + "\n```"
        print(json.dumps(env)); return 0
    if mode == "file_json":
        doc = json.load(open(os.environ["FAKE_CLAUDE_RESPONSE"]))
        print(json.dumps(envelope(doc))); return 0

    findings, files = findings_from_prompt(prompt)
    if mode == "empty":
        findings = []
    print(json.dumps(envelope({"summary": f"fake review of chunk {chunk}", "files_reviewed": files, "findings": findings})))
    return 0


if __name__ == "__main__":
    sys.exit(main())
