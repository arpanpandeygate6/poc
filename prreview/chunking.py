"""Split a PR diff into review chunks that fit a bounded token budget.

Files are packed in path order (keeps related files together). Files larger than a
chunk are split at hunk boundaries; a single oversized hunk is split by lines.
Chunks beyond ``max_chunks`` are not reviewed and their files are reported as
skipped (which forces the run status to ``partial``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .diffparse import FileDiff, Hunk

CHARS_PER_TOKEN = 3.5  # conservative for code


def est_tokens(text: str) -> int:
    return int(len(text) / CHARS_PER_TOKEN) + 1


@dataclass
class Piece:
    fd: FileDiff
    hunks: list[Hunk]
    rendered: str
    part: int = 1
    parts: int = 1

    @property
    def tokens(self) -> int:
        return est_tokens(self.rendered)


@dataclass
class Chunk:
    index: int
    pieces: list[Piece] = field(default_factory=list)

    @property
    def tokens(self) -> int:
        return sum(p.tokens for p in self.pieces)

    @property
    def paths(self) -> list[str]:
        seen: list[str] = []
        for p in self.pieces:
            if p.fd.path not in seen:
                seen.append(p.fd.path)
        return seen

    def changed_lines(self) -> dict[str, set[int]]:
        out: dict[str, set[int]] = {}
        for p in self.pieces:
            sub = FileDiff(path=p.fd.path, status=p.fd.status, hunks=p.hunks)
            out.setdefault(p.fd.path, set()).update(sub.changed_new_lines())
        return out

    @property
    def diff_text(self) -> str:
        parts = []
        for p in self.pieces:
            note = f"(part {p.part}/{p.parts} of this file)\n" if p.parts > 1 else ""
            parts.append(note + p.rendered)
        return "\n".join(parts)


def _split_hunk(h: Hunk, max_lines: int) -> list[Hunk]:
    out: list[Hunk] = []
    for i in range(0, len(h.lines), max_lines):
        seg = h.lines[i:i + max_lines]
        first_new = next((l.new_no for l in seg if l.new_no is not None), h.new_start)
        first_old = next((l.old_no for l in seg if l.old_no is not None), h.old_start)
        sub = Hunk(f"{h.header} (segment {i // max_lines + 1})", first_old, 0, first_new, 0, list(seg))
        out.append(sub)
    return out


def make_chunks(files: list[FileDiff], render: Callable[[FileDiff, list[Hunk]], str],
                chunk_tokens: int, max_chunks: int) -> tuple[list[Chunk], dict[str, str]]:
    """Return (chunks_to_review, skipped{path: reason})."""
    pieces: list[Piece] = []
    for fd in sorted(files, key=lambda f: f.path):
        rendered = render(fd, fd.hunks)
        if est_tokens(rendered) <= chunk_tokens or not fd.hunks:
            pieces.append(Piece(fd, fd.hunks, rendered))
            continue
        # split by hunks (and oversized hunks by lines)
        hunks: list[Hunk] = []
        for h in fd.hunks:
            if est_tokens(render(fd, [h])) > chunk_tokens:
                avg = max(len(render(fd, [h])) / max(len(h.lines), 1), 1)
                hunks.extend(_split_hunk(h, max(int(chunk_tokens * CHARS_PER_TOKEN * 0.9 / avg), 5)))
            else:
                hunks.append(h)
        groups: list[list[Hunk]] = [[]]
        for h in hunks:
            if groups[-1] and est_tokens(render(fd, groups[-1] + [h])) > chunk_tokens:
                groups.append([])
            groups[-1].append(h)
        for i, g in enumerate(groups, 1):
            pieces.append(Piece(fd, g, render(fd, g), part=i, parts=len(groups)))

    chunks: list[Chunk] = []
    for pc in pieces:
        if not chunks or (chunks[-1].pieces and chunks[-1].tokens + pc.tokens > chunk_tokens):
            chunks.append(Chunk(index=len(chunks) + 1))
        chunks[-1].pieces.append(pc)

    skipped: dict[str, str] = {}
    if len(chunks) > max_chunks:
        kept, dropped = chunks[:max_chunks], chunks[max_chunks:]
        kept_paths = {p for c in kept for p in c.paths}
        for c in dropped:
            for p in c.paths:
                skipped[p] = "budget:partially_reviewed" if p in kept_paths else "budget:max_chunks_exceeded"
        chunks = kept
    return chunks, skipped
