"""Secret and personal-data masking.

Everything that is sent to the model (diff, workspace files, PR text, ticket text)
passes through :class:`Redactor` first. Masked values are replaced with
``[REDACTED:<kind>]`` so the model can still tell that *a* credential was
hard-coded without ever seeing it.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

# (kind, pattern). Order matters: more specific patterns first.
_TOKEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA|AGPA|AIDA|AROA)[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{22,})")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("openai_key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{20,}")),
    ("stripe_key", re.compile(r"\b(?:sk|rk|pk)_(?:live|test)_[0-9A-Za-z]{16,}")),
    ("slack_token", re.compile(r"\bxox[abposre]-[A-Za-z0-9-]{10,}")),
    ("slack_webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("atlassian_token", re.compile(r"\bATATT[A-Za-z0-9_\-=]{20,}")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    # user:password@host in URLs / connection strings
    ("url_credentials", re.compile(r"(?<=://)[^/\s:@'\"]+:[^/\s@'\"]+(?=@)")),
]

# key = "literal" / key: 'literal' where the key name looks secret-ish.
_ASSIGNMENT = re.compile(
    r"""(?ix)
    (?P<key>[\w.\-]*(?:password|passwd|pwd|secret|token|api[_\-]?key|apikey|access[_\-]?key|
        private[_\-]?key|client[_\-]?secret|auth[_\-]?key|credential)[\w.\-]*["']?)
    (?P<sep>\s*(?::=|=>|=|:)\s*)
    (?P<q>["'`])(?P<val>[^"'`\s]{6,})(?P=q)
    """
)

_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@(?P<domain>[A-Za-z0-9.\-]+\.[A-Za-z]{2,})\b")
_SAFE_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "users.noreply.github.com"}
_PHONE = re.compile(r"(?<![\w.])\+?\d{1,3}[\s.-]?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w.])")

_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----")
_PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----")

# Values that are obviously placeholders are left alone to keep the diff readable.
_PLACEHOLDER = re.compile(r"^(?:\$\{.*\}|<.*>|\{\{.*\}\}|x+|\*+|changeme|example|placeholder|dummy|test|none|null)$", re.I)


def _mask(kind: str) -> str:
    return f"[REDACTED:{kind}]"


class Redactor:
    """Stateful redactor (keeps counts; tracks multi-line PEM blocks across lines)."""

    def __init__(self, mask_pii: bool = True) -> None:
        self.mask_pii = mask_pii
        self.counts: Counter[str] = Counter()

    # -- single line -------------------------------------------------------
    def redact_line(self, line: str) -> str:
        for kind, pat in _TOKEN_PATTERNS:
            line, n = pat.subn(_mask(kind), line)
            if n:
                self.counts[kind] += n

        def _assign(m: re.Match[str]) -> str:
            val = m.group("val")
            if val.startswith("[REDACTED:") or _PLACEHOLDER.match(val):
                return m.group(0)
            self.counts["secret_assignment"] += 1
            return f"{m.group('key')}{m.group('sep')}{m.group('q')}{_mask('secret_assignment')}{m.group('q')}"

        line = _ASSIGNMENT.sub(_assign, line)

        if self.mask_pii:
            def _email(m: re.Match[str]) -> str:
                if m.group("domain").lower() in _SAFE_EMAIL_DOMAINS:
                    return m.group(0)
                self.counts["email"] += 1
                return _mask("email")

            line = _EMAIL.sub(_email, line)
            line, n = _PHONE.subn(_mask("phone"), line)
            if n:
                self.counts["phone"] += n
        return line

    # -- multiple lines (handles PEM private key blocks) -------------------
    def redact_lines(self, lines: Iterable[str]) -> list[str]:
        out: list[str] = []
        in_pem = False
        for line in lines:
            if in_pem:
                if _PEM_END.search(line):
                    in_pem = False
                    out.append(_PEM_END.sub(_mask("private_key_end"), line))
                else:
                    out.append(_mask("private_key"))
                continue
            if _PEM_BEGIN.search(line):
                self.counts["private_key"] += 1
                in_pem = not _PEM_END.search(line)
                out.append(_mask("private_key"))
                continue
            out.append(self.redact_line(line))
        return out

    def redact_text(self, text: str) -> str:
        if not text:
            return text
        trailing_nl = text.endswith("\n")
        res = "\n".join(self.redact_lines(text.split("\n")[:-1] if trailing_nl else text.split("\n")))
        return res + ("\n" if trailing_nl else "")

    def summary(self) -> dict[str, int]:
        return dict(sorted(self.counts.items()))
