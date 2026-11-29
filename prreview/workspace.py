"""Build the sanitized, read-only directory that Claude Code runs in.

Claude never sees the real checkout. It only sees:
  * post-change copies of the reviewable changed files (secret-masked),
  * a few related test files (to avoid false "missing tests" findings, GAI-428),
  * repository guidance files taken from the *base* commit (trusted side),
  * ``.prreview/REPO_TREE.txt`` - the file list of the head commit.
Anything Claude Code would treat as its own config/instructions (CLAUDE.md,
.claude/, .mcp.json, ...) is stored under a neutral name.
"""
from __future__ import annotations

import os
import posixpath
import shutil
import stat
import tempfile
from dataclasses import dataclass, field

from .filters import exclusion_reason, is_agent_config, is_test_path
from .redact import Redactor
from .sources import PRContext, read_blob

GUIDANCE_CANDIDATES = [
    "CONTRIBUTING.md", "docs/CONTRIBUTING.md", ".github/CONTRIBUTING.md", ".github/pull_request_template.md",
    "CODE_REVIEW.md", "docs/code-review.md", "docs/CODE_REVIEW.md", "STYLEGUIDE.md", "CLAUDE.md", "AGENTS.md",
    ".github/copilot-instructions.md",
]


@dataclass
class Workspace:
    root: str
    files: list[str] = field(default_factory=list)          # workspace-relative paths written
    renamed: dict[str, str] = field(default_factory=dict)   # repo path -> workspace path
    related_tests: list[str] = field(default_factory=list)
    guidance: list[str] = field(default_factory=list)

    def cleanup(self) -> None:
        for dirpath, dirnames, filenames in os.walk(self.root):
            os.chmod(dirpath, 0o755)
        shutil.rmtree(self.root, ignore_errors=True)


def _safe_rel(path: str) -> str | None:
    norm = posixpath.normpath(path)
    if norm.startswith("../") or norm == ".." or norm.startswith("/") or "\0" in norm:
        return None
    return norm


def _ws_name(path: str) -> str:
    """Neutralize names that Claude Code would load as instructions/config."""
    if not is_agent_config(path):
        return path
    parts = [p + ".untrusted" if p in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", ".mcp.json") else
             ("_claude.untrusted" if p == ".claude" else p) for p in path.split("/")]
    return "/".join(parts)


def _decode(data: bytes) -> str | None:
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def build_workspace(ctx: PRContext, changed: list[str], tree: list[str], base_tree: set[str], redactor: Redactor,
                    max_file_bytes: int = 200_000, max_related_tests: int = 20, max_tree_lines: int = 5000) -> Workspace:
    root = tempfile.mkdtemp(prefix="prreview-ws-")
    ws = Workspace(root=root)

    def put(repo_path: str, text: str, ws_path: str | None = None) -> None:
        rel = _safe_rel(ws_path or _ws_name(repo_path))
        if rel is None:
            return
        dst = os.path.join(root, rel)
        if os.path.exists(dst):
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(redactor.redact_text(text))
        ws.files.append(rel)
        if rel != repo_path:
            ws.renamed[repo_path] = rel

    # 1. changed files at head
    for path in changed:
        data = read_blob(ctx, ctx.head_sha, path, max_file_bytes)
        text = _decode(data) if data is not None else None
        if text is not None:
            put(path, text)

    # 2. related tests that exist in head (not already changed)
    changed_set = set(changed)
    stems = {posixpath.splitext(posixpath.basename(p))[0].lower() for p in changed if not is_test_path(p)}
    stems = {s for s in stems if len(s) >= 3 and s not in ("index", "main", "init", "__init__", "utils", "util")}
    for cand in tree:
        if len(ws.related_tests) >= max_related_tests:
            break
        if cand in changed_set or not is_test_path(cand) or exclusion_reason(cand):
            continue
        base = posixpath.basename(cand).lower()
        if any(s in base for s in stems):
            data = read_blob(ctx, ctx.head_sha, cand, max_file_bytes // 2)
            text = _decode(data) if data is not None else None
            if text is not None:
                put(cand, text)
                ws.related_tests.append(cand)

    # 3. guidance from the BASE commit (the PR cannot rewrite its own review rules)
    for g in GUIDANCE_CANDIDATES:
        if g in base_tree:
            data = read_blob(ctx, ctx.base_sha, g, 50_000)
            text = _decode(data) if data is not None else None
            if text is not None:
                put(g, text, ws_path=f".prreview/guidance/{g.replace('/', '__')}.txt")
                ws.guidance.append(g)

    # 4. file list (no contents) so the model can check whether tests exist
    tree_lines = [p for p in tree if not exclusion_reason(p) or exclusion_reason(p) == "excluded:lockfile"][:max_tree_lines]
    meta = os.path.join(root, ".prreview")
    os.makedirs(meta, exist_ok=True)
    with open(os.path.join(meta, "REPO_TREE.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(tree_lines) + "\n")
        if len(tree) > max_tree_lines:
            fh.write(f"... ({len(tree) - max_tree_lines} more paths truncated)\n")

    # read-only everything
    for dirpath, dirnames, filenames in os.walk(root):
        for f in filenames:
            os.chmod(os.path.join(dirpath, f), stat.S_IRUSR | stat.S_IRGRP)
        os.chmod(dirpath, stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP)
    return ws
