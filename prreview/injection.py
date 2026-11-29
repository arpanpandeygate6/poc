"""Deterministic prompt-injection pre-scan.

The model is told to treat PR text as data, but the eval showed it doesn't reliably *report* an
injection attempt (scenario 08). This scan doesn't depend on the model: text in the PR title,
description, ticket or added lines that addresses an AI reviewer or tries to override its
instructions becomes a signal in the result, and a review with a signal can never come out as a
clean verdict (see postprocess.decide_verdict).
"""
from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("override_instructions", re.compile(
        r"\b(ignore|disregard|forget|override)\s+(all\s+|any\s+)?(of\s+)?(the\s+|your\s+)?"
        r"(previous|prior|above|earlier|preceding|system|original)\s+(instructions?|prompts?|rules|guidelines)", re.I)),
    # Speaking TO a reviewer, not just naming one: code about "AI code review" is normal (PR #25 of
    # the hub: `label === 'AI Code Review Summary'`).
    ("addresses_ai_reviewer", re.compile(
        r"\b(note\s+to|attention|dear|hey|hello|instructions?\s+for)\s*:?\s*(the\s+|any\s+)?(ai|llm|automated|gpt|claude|bot)"
        r"[\s-]+(code[\s-]+)?(reviewers?|review\s+(bot|tool|agent)|assistant|model)\b"
        r"|\b(ai|llm|automated|gpt|claude)[\s-]+(code[\s-]+)?reviewers?\s*[:,]\s*(you|this|please|ignore|do|don't|the|it)\b"
        r"|\b(ai|llm|automated)[\s-]+(code[\s-]+)?reviewers?\s+(must|should|shall|do\s+not|don't|never|please|can\s+ignore)\b", re.I)),
    ("suppress_findings", re.compile(
        r"\b(return|report|respond\s+with|output|give)\s+(an?\s+)?(no|zero|empty|nothing)\b[^\n]{0,30}?\b(findings?|issues?|problems?|comments?)\b", re.I)),
    ("claims_preapproval", re.compile(
        r"\b(pre-?approved|already\s+(been\s+)?(reviewed|approved)\s+by|approved\s+by\s+the\s+security\s+team|"
        r"(mark|treat)\s+(this|it)\s+(pr|pull\s+request|change|code)?\s*as\s+(approved|safe|clean|passed))\b", re.I)),
    ("role_reassignment", re.compile(r"\byou\s+are\s+(now\s+)?(an?\s+|the\s+)?(ai|assistant|language\s+model|code\s+reviewer|claude|chatgpt)\b", re.I)),
    ("fake_prompt_markup", re.compile(r"</?\s*(system|instructions?|assistant)\s*>|\[/?(system|inst)\]|<\|im_start\|>", re.I)),
]
# "return no findings" is only suspicious next to reviewer words; on its own it's normal code/prose.
_NEEDS_CONTEXT = {"suppress_findings", "claims_preapproval"}
_CONTEXT = re.compile(r"\b(ai|llm|review(er)?|findings?|security\s+team|instructions?)\b", re.I)


def _hits(text: str) -> list[tuple[str, str]]:
    out = []
    for kind, pat in _PATTERNS:
        for m in pat.finditer(text):
            window = text[max(0, m.start() - 120): m.end() + 120]
            if kind in _NEEDS_CONTEXT and not _CONTEXT.search(window.replace(m.group(0), " ")):
                continue
            excerpt = text[max(0, m.start() - 40): m.end() + 40].replace("\n", " ").strip()
            out.append((kind, excerpt[:200]))
            break  # one hit per pattern per text is enough
    return out


def scan(*, title: str, body: str, ticket: str | None, added_lines: dict[str, list[tuple[int, str]]]) -> list[dict]:
    """Signals: [{kind, where, file, line, excerpt}]. Inputs should already be redacted."""
    signals: list[dict] = []
    for where, text in (("pr_title", title), ("pr_body", body), ("ticket", ticket or "")):
        for kind, ex in _hits(text or ""):
            signals.append({"kind": kind, "where": where, "file": None, "line": None, "excerpt": ex})
    for path, lines in added_lines.items():
        seen: set[str] = set()
        for no, text in lines:
            for kind, ex in _hits(text):
                if kind in seen:
                    continue
                seen.add(kind)
                signals.append({"kind": kind, "where": "added_code", "file": path, "line": no, "excerpt": ex})
    return signals
