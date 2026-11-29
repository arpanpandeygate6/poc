"""Invoke Claude Code headlessly (``claude -p``) with a locked-down, read-only configuration."""
from __future__ import annotations

import fnmatch
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import time
from dataclasses import dataclass, field
from typing import Callable

READ_ONLY_TOOLS = "Read,Grep,Glob"
DENIED_TOOLS = "Bash,Edit,Write,MultiEdit,NotebookEdit,WebFetch,WebSearch,Agent,Task,Skill"
# Flags this tool depends on; `prreview doctor` checks they exist in the installed CLI.
REQUIRED_FLAGS = ["--print", "--output-format", "--json-schema", "--tools", "--allowed-tools", "--disallowed-tools",
                  "--permission-mode", "--max-budget-usd", "--no-session-persistence", "--system-prompt",
                  "--strict-mcp-config"]
OPTIONAL_FLAGS = ["--permission-prompts", "--restricted", "--disable-slash-commands", "--bare"]

# Environment passed to the CLI: allowlist only. GitHub/Jira tokens etc. never reach the model process.
ENV_ALLOWLIST = ["PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_*", "TMPDIR", "TERM", "SHELL",
                 "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_MODEL",
                 "ANTHROPIC_DEFAULT_*", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
                 "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
                 "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"]
CLOUD_ENV = ["AWS_*", "GOOGLE_APPLICATION_CREDENTIALS", "CLOUD_ML_REGION", "ANTHROPIC_VERTEX_PROJECT_ID", "AZURE_*"]

RETRYABLE = {"rate_limited", "overloaded", "api_error", "malformed_output", "schema_invalid", "timeout", "cli_error"}

_RATE = re.compile(r"rate.?limit|\b429\b|too many requests", re.I)
_OVERLOAD = re.compile(r"overloaded|\b529\b|\b50[0234]\b|server error|ECONNRESET|ETIMEDOUT|socket hang up", re.I)
_USAGE = re.compile(r"is not a valid|unknown option|error: option|invalid choice|unexpected argument", re.I)
_AUTH = re.compile(r"invalid api key|authentication|not logged in|please run /login|unauthorized|\b401\b|\b403\b", re.I)


@dataclass
class ClaudeResult:
    ok: bool
    output: dict | None = None
    error_type: str | None = None
    error_message: str | None = None
    cost_usd: float = 0.0
    usage: dict = field(default_factory=dict)
    duration_ms: int = 0
    num_turns: int = 0
    attempts: int = 0
    permission_denials: list = field(default_factory=list)
    session_id: str | None = None


def find_claude(explicit: str | None = None) -> str | None:
    for cand in [explicit, os.environ.get("PRREVIEW_CLAUDE_BIN"), shutil.which("claude")]:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    # Fallback: CLI bundled with the VS Code extension (newest first)
    found = sorted(glob.glob(os.path.expanduser("~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")),
                   reverse=True)
    return found[0] if found else None


def cli_version(binary: str) -> str | None:
    try:
        out = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
        return out or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def cli_capabilities(binary: str) -> dict[str, bool]:
    try:
        help_text = subprocess.run([binary, "--help"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        help_text = ""
    return {f: (f in help_text) for f in REQUIRED_FLAGS + OPTIONAL_FLAGS}


def scrubbed_env(extra_passthrough: list[str] | None = None) -> dict[str, str]:
    allow = list(ENV_ALLOWLIST) + list(extra_passthrough or [])
    if any(os.environ.get(k) for k in ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")):
        allow += CLOUD_ENV
    env = {k: v for k, v in os.environ.items() if any(fnmatch.fnmatchcase(k, pat) for pat in allow)}
    env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    env["DISABLE_AUTOUPDATER"] = "1"
    return env


def cli_schema(schema: dict) -> dict:
    """The CLI's validator rejects meta keys like $schema/$id; send only the structural schema."""
    return {k: v for k, v in schema.items() if not k.startswith("$") and k != "title"}


def build_command(binary: str, *, schema: dict, system_prompt: str, budget_usd: float, model: str | None,
                  bare: bool, capabilities: dict[str, bool] | None = None) -> list[str]:
    caps = capabilities or {}
    cmd = [binary, "-p", "--output-format", "json",
           "--json-schema", json.dumps(cli_schema(schema), separators=(",", ":")),
           "--system-prompt", system_prompt,
           "--tools", READ_ONLY_TOOLS,
           "--allowed-tools", READ_ONLY_TOOLS,
           "--disallowed-tools", DENIED_TOOLS,
           "--permission-mode", "dontAsk",
           "--strict-mcp-config",
           "--no-session-persistence",
           "--max-budget-usd", f"{max(budget_usd, 0.01):.2f}"]
    if caps.get("--permission-prompts", True):
        cmd += ["--permission-prompts", "none"]
    if caps.get("--restricted", True):
        cmd.append("--restricted")
    if caps.get("--disable-slash-commands", True):
        cmd.append("--disable-slash-commands")
    if bare and caps.get("--bare", True):
        cmd.append("--bare")
    if model:
        cmd += ["--model", model]
    return cmd


def _kill(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=5)
    except (ProcessLookupError, subprocess.TimeoutExpired, PermissionError):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def _parse_envelope(stdout: str) -> dict | None:
    s = stdout.strip()
    if not s:
        return None
    try:
        v = json.loads(s)
        return v if isinstance(v, dict) else None
    except json.JSONDecodeError:
        pass
    for line in reversed(s.splitlines()):  # tolerate log noise before the JSON line
        line = line.strip()
        if line.startswith("{"):
            try:
                v = json.loads(line)
                if isinstance(v, dict) and v.get("type") == "result":
                    return v
            except json.JSONDecodeError:
                continue
    return None


def _extract_structured(env: dict) -> dict | None:
    so = env.get("structured_output")
    if isinstance(so, dict):
        return so
    text = env.get("result")
    if not isinstance(text, str):
        return None
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    candidate = m.group(1) if m else text.strip()
    try:
        v = json.loads(candidate)
        return v if isinstance(v, dict) else None
    except json.JSONDecodeError:
        return None


def _classify(text: str, api_status=None) -> str:
    if _USAGE.search(text or ""):
        return "cli_usage_error"   # bad flags/schema: retrying cannot help
    if api_status in (429,) or _RATE.search(text or ""):
        return "rate_limited"
    if (isinstance(api_status, int) and api_status >= 500) or _OVERLOAD.search(text or ""):
        return "overloaded"
    if api_status in (401, 403) or _AUTH.search(text or ""):
        return "auth_error"
    return "api_error"


def run_claude(cmd: list[str], prompt: str, *, cwd: str, env: dict[str, str], timeout_s: float, retries: int = 2,
               backoff_s: float = 5.0, validate: Callable[[dict], list[str]] | None = None,
               log: Callable[[str], None] = lambda m: None) -> ClaudeResult:
    res = ClaudeResult(ok=False)
    for attempt in range(1, retries + 2):
        res.attempts = attempt
        started = time.monotonic()
        err_type = err_msg = None
        try:
            proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, start_new_session=True)
        except OSError as e:
            res.error_type, res.error_message = "cli_not_found", str(e)
            return res
        try:
            stdout, stderr = proc.communicate(prompt, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _kill(proc)
            stdout, stderr = "", ""
            err_type, err_msg = "timeout", f"claude did not finish within {timeout_s:.0f}s"
        res.duration_ms += int((time.monotonic() - started) * 1000)

        if err_type is None:
            env_json = _parse_envelope(stdout)
            if env_json is None:
                blob = (stderr or "") + (stdout or "")
                if proc.returncode != 0:
                    err_type = _classify(blob) if blob.strip() else "cli_error"
                    err_msg = f"exit {proc.returncode}: {blob.strip()[-500:]}"
                else:
                    err_type, err_msg = "malformed_output", f"stdout was not a JSON result envelope: {stdout[:200]!r}"
            else:
                res.cost_usd += float(env_json.get("total_cost_usd") or 0)
                u = env_json.get("usage") or {}
                for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
                    res.usage[k] = res.usage.get(k, 0) + int(u.get(k) or 0)
                res.num_turns += int(env_json.get("num_turns") or 0)
                res.permission_denials += env_json.get("permission_denials") or []
                res.session_id = env_json.get("session_id")
                subtype = env_json.get("subtype")
                if env_json.get("is_error") or subtype != "success":
                    if subtype == "error_max_budget_usd":
                        err_type, err_msg = "budget_exceeded", "per-chunk --max-budget-usd reached"
                    elif subtype == "error_max_turns":
                        err_type, err_msg = "max_turns", "max turns reached"
                    elif subtype == "error_max_structured_output_retries":
                        err_type, err_msg = "schema_invalid", "CLI could not produce schema-valid output"
                    else:
                        text = str(env_json.get("result") or "") + " " + (stderr or "")
                        err_type = _classify(text, env_json.get("api_error_status"))
                        err_msg = f"{subtype or 'error'}: {text.strip()[:400]}"
                else:
                    out = _extract_structured(env_json)
                    if out is None:
                        err_type, err_msg = "malformed_output", "no structured_output / JSON in result"
                    else:
                        problems = validate(out) if validate else []
                        if problems:
                            err_type, err_msg = "schema_invalid", "; ".join(problems[:5])
                        else:
                            res.ok, res.output, res.error_type, res.error_message = True, out, None, None
                            return res

        res.error_type, res.error_message = err_type, err_msg
        log(f"attempt {attempt} failed: {err_type}: {err_msg}")
        if err_type not in RETRYABLE or attempt > retries:
            break
        if err_type in ("malformed_output", "schema_invalid", "timeout") and attempt >= 2:
            break  # retry these once only
        sleep = backoff_s * (2 ** (attempt - 1)) * (3 if err_type == "rate_limited" else 1)
        time.sleep(sleep)
    return res
