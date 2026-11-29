"""Minimal, robust unified-diff parser (git format) with new-file line numbers."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")
_DIFF_GIT = re.compile(r"^diff --git a/(.*) b/(.*)$")
_BINARY = re.compile(r"^Binary files (?:a/(.*)|/dev/null) and (?:b/(.*)|/dev/null) differ$")


@dataclass
class DiffLine:
    tag: str            # ' ', '+', '-', '\\'
    text: str
    old_no: int | None
    new_no: int | None


@dataclass
class Hunk:
    header: str
    old_start: int
    old_len: int
    new_start: int
    new_len: int
    lines: list[DiffLine] = field(default_factory=list)


@dataclass
class FileDiff:
    path: str
    old_path: str | None = None
    status: str = "modified"   # added | deleted | modified | renamed | mode_changed
    binary: bool = False
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def additions(self) -> int:
        return sum(1 for h in self.hunks for l in h.lines if l.tag == "+")

    @property
    def deletions(self) -> int:
        return sum(1 for h in self.hunks for l in h.lines if l.tag == "-")

    def changed_new_lines(self) -> set[int]:
        """New-file line numbers that were added, plus anchor lines next to pure deletions."""
        out: set[int] = set()
        for h in self.hunks:
            last_new = max(h.new_start - 1, 0)
            for l in h.lines:
                if l.tag == "+" and l.new_no is not None:
                    out.add(l.new_no)
                    last_new = l.new_no
                elif l.tag == " " and l.new_no is not None:
                    last_new = l.new_no
                elif l.tag == "-":
                    out.add(max(last_new, 1))
                    out.add(last_new + 1)
        return out


def _unquote(p: str) -> str:
    if len(p) >= 2 and p[0] == p[-1] == '"':
        p = p[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
    return p


def parse_unified_diff(text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    cur: FileDiff | None = None
    hunk: Hunk | None = None
    old_left = new_left = 0
    old_no = new_no = 0

    for raw in text.splitlines():
        if hunk is not None and (old_left > 0 or new_left > 0):
            tag = raw[:1] if raw else " "
            body = raw[1:] if raw else ""
            if tag == "+":
                hunk.lines.append(DiffLine("+", body, None, new_no)); new_no += 1; new_left -= 1
                continue
            if tag == "-":
                hunk.lines.append(DiffLine("-", body, old_no, None)); old_no += 1; old_left -= 1
                continue
            if tag == " ":
                hunk.lines.append(DiffLine(" ", body, old_no, new_no)); old_no += 1; new_no += 1
                old_left -= 1; new_left -= 1
                continue
            if tag == "\\":
                hunk.lines.append(DiffLine("\\", body, None, None))
                continue
            # Unexpected line: fall through and treat as header.
            hunk = None
        elif hunk is not None and raw.startswith("\\"):
            hunk.lines.append(DiffLine("\\", raw[1:], None, None))
            continue

        if raw.startswith("diff --git "):
            m = _DIFF_GIT.match(raw)
            path = _unquote(m.group(2)) if m else raw.split(" b/", 1)[-1]
            cur = FileDiff(path=path, old_path=_unquote(m.group(1)) if m else None)
            files.append(cur)
            hunk = None
            continue
        if cur is None:
            continue
        if raw.startswith("new file mode"):
            cur.status = "added"
        elif raw.startswith("deleted file mode"):
            cur.status = "deleted"
        elif raw.startswith("rename from "):
            cur.old_path = _unquote(raw[len("rename from "):]); cur.status = "renamed"
        elif raw.startswith("rename to "):
            cur.path = _unquote(raw[len("rename to "):]); cur.status = "renamed"
        elif raw.startswith("--- "):
            src = raw[4:]
            if src != "/dev/null":
                cur.old_path = _unquote(src)[2:] if _unquote(src).startswith("a/") else _unquote(src)
        elif raw.startswith("+++ "):
            dst = raw[4:]
            if dst == "/dev/null":
                cur.status = "deleted"
                cur.path = cur.old_path or cur.path
            else:
                d = _unquote(dst)
                cur.path = d[2:] if d.startswith("b/") else d
        elif raw.startswith("Binary files ") or raw.startswith("GIT binary patch"):
            cur.binary = True
        elif raw.startswith("@@"):
            m = _HUNK.match(raw)
            if not m:
                continue
            o_s, o_l, n_s, n_l = int(m.group(1)), int(m.group(2) or 1), int(m.group(3)), int(m.group(4) or 1)
            hunk = Hunk(raw, o_s, o_l, n_s, n_l)
            cur.hunks.append(hunk)
            old_left, new_left = o_l, n_l
            old_no, new_no = o_s, n_s
        elif raw.startswith("old mode") or raw.startswith("new mode"):
            if cur.status == "modified":
                cur.status = "mode_changed"
    return files


def render_numbered(fd: FileDiff, hunks: list[Hunk], redact=None) -> str:
    """Render hunks with explicit new-file line numbers so the model can cite lines.

    Format per line: ``<new_no:>6> <tag>| <code>``; removed lines have a blank number.
    """
    out = [f"### File: {fd.path}  (status: {fd.status}{', renamed from ' + fd.old_path if fd.status == 'renamed' and fd.old_path else ''}; +{fd.additions}/-{fd.deletions})"]
    for h in hunks:
        out.append(h.header)
        texts = [l.text for l in h.lines]
        if redact is not None:
            texts = redact(texts)
        for l, t in zip(h.lines, texts):
            if l.tag == "\\":
                out.append(f"{'':>6}  | \\{t}")
            elif l.tag == "-":
                out.append(f"{'':>6} -| {t}")
            else:
                out.append(f"{l.new_no:>6} {'+' if l.tag == '+' else ' '}| {t}")
    return "\n".join(out) + "\n"
