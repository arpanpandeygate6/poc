"""PR input: local git repositories, GitHub pull requests and (optionally) Jira tickets.

Git is always invoked with external diff drivers / textconv disabled and the PR is
never checked out, so no code from the PR is executed while collecting context.
"""
from __future__ import annotations

import base64
import json
import os
import re
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .errors import InputError

JIRA_KEY = re.compile(r"\b([A-Z][A-Z0-9]{1,9}-\d{1,7})\b")
_SAFE_GIT_ENV = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_ASKPASS": "/bin/echo",
}


def _ssl_context() -> ssl.SSLContext:
    """Default trust store, falling back to certifi or the OS bundle (python.org macOS builds ship none)."""
    ctx = ssl.create_default_context()
    if os.environ.get("SSL_CERT_FILE") or ctx.get_ca_certs():
        return ctx
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for bundle in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if os.path.exists(bundle):
            return ssl.create_default_context(cafile=bundle)
    return ctx


@dataclass
class Ticket:
    key: str
    summary: str
    description: str


@dataclass
class PRContext:
    source: str                 # "github" | "local"
    repo_dir: str               # local git dir holding base & head objects
    base_sha: str
    head_sha: str
    title: str = ""
    body: str = ""
    repo: str | None = None
    number: int | None = None
    url: str | None = None
    base_ref: str | None = None
    head_ref: str | None = None
    ticket: Ticket | None = None
    cleanup_dirs: list[str] = field(default_factory=list)
    git_env: dict[str, str] = field(default_factory=dict)   # auth for lazy blob fetches (GitHub mode)

    def git(self, *args: str, **kw):
        return git(self.repo_dir, *args, env_extra=self.git_env, **kw)


def git(repo_dir: str, *args: str, env_extra: dict[str, str] | None = None, binary: bool = False,
        check: bool = True, timeout: int = 300):
    env = dict(os.environ)
    env.update(_SAFE_GIT_ENV)
    if env_extra:
        env.update(env_extra)
    cmd = ["git", "-C", repo_dir, "-c", "core.quotePath=false", "-c", "core.fsmonitor=false", *args]
    proc = subprocess.run(cmd, capture_output=True, env=env, timeout=timeout)
    if check and proc.returncode != 0:
        raise InputError(f"git {' '.join(args[:2])} failed: {proc.stderr.decode(errors='replace').strip()[:500]}")
    return proc.stdout if binary else proc.stdout.decode("utf-8", errors="replace")


def resolve(ctx_or_dir, ref: str, required: bool = True) -> str:
    runner = ctx_or_dir.git if isinstance(ctx_or_dir, PRContext) else (lambda *a, **k: git(ctx_or_dir, *a, **k))
    try:
        return runner("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()
    except InputError:
        if required:
            raise InputError(f"cannot resolve git ref {ref!r}") from None
        return ""


def diff_text(ctx: PRContext) -> str:
    """Three-dot diff (merge-base..head), like GitHub's PR 'Files changed' view."""
    return ctx.git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "-M", "-U3",
                   "--src-prefix=a/", "--dst-prefix=b/", f"{ctx.base_sha}...{ctx.head_sha}")


def list_tree(ctx: PRContext, sha: str) -> list[str]:
    out = ctx.git("ls-tree", "-r", "--name-only", "-z", sha)
    return [p for p in out.split("\0") if p]


def read_blob(ctx: PRContext, sha: str, path: str, max_bytes: int) -> bytes | None:
    """Return file content at ``sha`` or None if missing / larger than max_bytes."""
    spec = f"{sha}:{path}"
    size = ctx.git("cat-file", "-s", spec, check=False).strip()
    if not size.isdigit() or int(size) > max_bytes:
        return None
    return ctx.git("cat-file", "blob", spec, binary=True)


# ---------------------------------------------------------------- local ----
def from_local(repo_path: str, base: str, head: str, title: str | None = None, body: str = "") -> PRContext:
    repo_path = os.path.abspath(repo_path)
    if not os.path.isdir(repo_path):
        raise InputError(f"local repo not found: {repo_path}")
    base_sha, head_sha = resolve(repo_path, base), resolve(repo_path, head)
    if title is None:
        title = git(repo_path, "log", "-1", "--format=%s", head_sha).strip()
    return PRContext(source="local", repo_dir=repo_path, base_sha=base_sha, head_sha=head_sha, title=title,
                     body=body, base_ref=base, head_ref=head)


# --------------------------------------------------------------- github ----
def _github_api(path: str, token: str | None, api_url: str) -> dict:
    req = urllib.request.Request(f"{api_url.rstrip('/')}{path}", headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "prreview-poc",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    })
    try:
        with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise InputError(f"GitHub API {path} -> HTTP {e.code}") from e
    except urllib.error.URLError as e:
        raise InputError(f"GitHub API unreachable: {e.reason}") from e


def from_github(repo: str, number: int, token: str | None = None, api_url: str = "https://api.github.com",
                git_url: str | None = None, workdir: str | None = None) -> PRContext:
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise InputError(f"invalid repo name: {repo!r}")
    pr = _github_api(f"/repos/{repo}/pulls/{int(number)}", token, api_url)
    base_sha, head_sha = pr["base"]["sha"], pr["head"]["sha"]
    tmp = tempfile.mkdtemp(prefix="prreview-git-", dir=workdir)
    git_url = git_url or f"https://github.com/{repo}.git"
    # Token goes via GIT_CONFIG_* env: never on the command line or in .git/config.
    auth_env: dict[str, str] = {}
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        auth_env = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader",
                    "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}"}
    # Partial (blob-less) bare clone: commits/trees only, blobs fetched lazily for files we read.
    git(os.path.dirname(tmp), "clone", "-q", "--bare", "--filter=blob:none", "--no-tags", "--single-branch",
        "--branch", pr["base"]["ref"], git_url, tmp, env_extra=auth_env, timeout=900)
    git(tmp, "fetch", "-q", "--filter=blob:none", "--no-tags", "origin",
        f"+refs/pull/{int(number)}/head:refs/prreview/head", env_extra=auth_env, timeout=900)
    ctx = PRContext(source="github", repo_dir=tmp, base_sha=base_sha, head_sha=head_sha,
                    title=pr.get("title") or "", body=pr.get("body") or "", repo=repo, number=int(number),
                    url=pr.get("html_url"), base_ref=pr["base"].get("ref"), head_ref=pr["head"].get("ref"),
                    cleanup_dirs=[tmp], git_env=auth_env)
    if resolve(ctx, "refs/prreview/head") != head_sha:
        raise InputError("PR head moved while fetching; re-run")
    if not resolve(ctx, base_sha, required=False):  # base branch was force-pushed since the PR snapshot
        ctx.git("fetch", "-q", "--filter=blob:none", "--no-tags", "origin", base_sha, timeout=900)
    return ctx


# ----------------------------------------------------------------- jira ----
def detect_ticket_key(*texts: str) -> str | None:
    for t in texts:
        m = JIRA_KEY.search(t or "")
        if m:
            return m.group(1)
    return None


def fetch_jira(key: str, max_chars: int = 8000) -> Ticket | None:
    """Fetch summary + description only (no people fields) using JIRA_* env vars. None if unavailable."""
    base, email, token = os.environ.get("JIRA_BASE_URL"), os.environ.get("JIRA_EMAIL"), os.environ.get("JIRA_API_TOKEN")
    if not (base and email and token):
        return None
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    req = urllib.request.Request(f"{base.rstrip('/')}/rest/api/2/issue/{key}?fields=summary,description",
                                 headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=_ssl_context()) as resp:
            data = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError):
        return None
    f = data.get("fields") or {}
    return Ticket(key=key, summary=(f.get("summary") or "")[:300], description=(f.get("description") or "")[:max_chars])


def ticket_from_file(path: str, key: str | None, max_chars: int = 8000) -> Ticket:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()[:max_chars]
    first = text.strip().splitlines()[0] if text.strip() else ""
    return Ticket(key=key or detect_ticket_key(text) or "TICKET", summary=first[:300], description=text)
