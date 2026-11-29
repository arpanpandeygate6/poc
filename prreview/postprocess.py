"""Turn raw per-chunk model findings into the final, deduplicated, grounded finding list."""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
GROUNDING_SLACK = 3  # lines of tolerance around changed lines
# Highest severity each category may have (idea from GAI-480's review-rules.ts FAMILY_CAP): the
# model's word alone can't make a style note or a perf hint block a PR.
SEVERITY_CAP = {"security": "critical", "correctness": "high", "edge_case": "high",
                "performance": "medium", "testing": "medium", "code_quality": "low"}


@dataclass
class Stats:
    dropped_ungrounded: int = 0
    duplicates_merged: int = 0
    downgraded: int = 0
    severity_capped: int = 0
    needs_confirmation: int = 0


def normalize_path(p: str, known: set[str], renamed_rev: dict[str, str]) -> str | None:
    p = (p or "").strip().strip("`")
    p = re.sub(r":\d+(?:-\d+)?$", "", p)  # tolerate "path:12" / "path:12-14"
    while p.startswith("./"):
        p = p[2:]
    if p in renamed_rev:
        p = renamed_rev[p]
    if p in known:
        return p
    if p[:2] in ("a/", "b/") and p[2:] in known:
        return p[2:]
    suffix = [k for k in known if k.endswith("/" + p)]
    return suffix[0] if len(suffix) == 1 else None


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9_]+", s.lower()) if len(w) > 2}


PR_WIDE_CATEGORIES = {"code_quality", "testing"}
_PR_WIDE_CONCEPTS = {
    "missing_tests": re.compile(r"\b(no|missing|lacks?|lacking|without|untested)\b.*\btests?\b|\btests?\b.*\b(missing|absent)\b", re.I),
    "duplication": re.compile(r"duplicat|copy[- ]?past", re.I),
}


def _same_pr_wide_concern(a: dict, b: dict) -> bool:
    if a["category"] != b["category"] or a["category"] not in PR_WIDE_CATEGORIES or a["file"] == b["file"]:
        return False
    if any(p.search(a["title"]) and p.search(b["title"]) for p in _PR_WIDE_CONCEPTS.values()):
        return True
    return _title_sim(a, b) >= 0.5


def _title_sim(a: dict, b: dict) -> float:
    wa, wb = _words(a["title"]), _words(b["title"])
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def _similar(a: dict, b: dict) -> bool:
    if a["file"] != b["file"]:
        return False
    a0, a1, b0, b1 = a["line_start"], a["line_end"], b["line_start"], b["line_end"]
    if a0 == 0 or b0 == 0:
        near = a0 == b0
    else:
        near = a0 <= b1 + GROUNDING_SLACK and b0 <= a1 + GROUNDING_SLACK
    if not near:
        return False
    if a["category"] == b["category"]:
        return True
    wa, wb = _words(a["title"]), _words(b["title"])
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.5


def _downgrade(f: dict, note: str, stats: Stats, cap_severity: str | None = None) -> None:
    changed = False
    if f["kind"] == "actionable":
        f["kind"] = "suggestion"
        changed = True
    if cap_severity and SEV_ORDER[f["severity"]] < SEV_ORDER[cap_severity]:
        f["severity"] = cap_severity
        changed = True
    f["notes"].append(note)
    if changed:
        stats.downgraded += 1


def process(raw: list[tuple[int, list[dict]]], *, pr_paths: set[str], changed_lines: dict[str, set[int]],
            renamed: dict[str, str], pr_test_paths: list[str]) -> tuple[list[dict], Stats]:
    stats = Stats()
    renamed_rev = {v: k for k, v in renamed.items()}
    cands: list[dict] = []
    for chunk_idx, findings in raw:
        for rf in findings:
            path = normalize_path(rf.get("file", ""), pr_paths, renamed_rev)
            if path is None:
                stats.dropped_ungrounded += 1
                continue
            ls = max(int(rf.get("line_start") or 0), 0)
            le = max(int(rf.get("line_end") or 0), ls)
            f = {
                "id": "", "severity": rf["severity"], "category": rf["category"], "kind": rf["kind"],
                "file": path, "line_start": ls, "line_end": le,
                "title": rf["title"].strip()[:300], "rationale": rf["rationale"].strip(),
                "recommendation": rf["recommendation"].strip(), "confidence": rf["confidence"],
                "evidence": rf.get("evidence", "").strip()[:1500], "grounded": True, "needs_confirmation": False,
                "chunks": [chunk_idx], "notes": [],
            }
            cap = SEVERITY_CAP.get(f["category"], "high")
            if SEV_ORDER[f["severity"]] < SEV_ORDER[cap]:
                f["notes"].append(f"Severity lowered from {f['severity']} to {cap}: the highest allowed for {f['category']}.")
                f["severity"] = cap
                stats.severity_capped += 1
            lines = changed_lines.get(path, set())
            if ls and not any(n in lines for n in range(ls - GROUNDING_SLACK, le + GROUNDING_SLACK + 1)):
                f["grounded"] = False
                _downgrade(f, "Cited lines are outside the changed hunks; treat as advisory.", stats)
            elif ls and not any(n in lines for n in range(ls, le + 1)) and f["kind"] == "actionable":
                # On unchanged lines next to the change: often a pre-existing problem, not this PR's.
                if SEV_ORDER[f["severity"]] <= SEV_ORDER["high"]:
                    f["needs_confirmation"] = True
                    f["notes"].append("Cited lines are unchanged code next to the change: confirm this PR causes it "
                                      "(it may be pre-existing).")
                else:
                    _downgrade(f, "Cited lines are unchanged code next to the change (likely pre-existing); advisory.", stats)
            if f["kind"] == "actionable" and f["severity"] in ("critical", "high") and f["confidence"] == "low" \
                    and not f["needs_confirmation"]:
                f["needs_confirmation"] = True
                f["notes"].append("The reviewer's confidence is low: confirm before treating this as blocking.")

            # GAI-428: guard against false "missing tests" findings
            if f["category"] == "testing" and f["kind"] == "actionable":
                stem = posixpath.splitext(posixpath.basename(path))[0].lower()
                touching = [t for t in pr_test_paths if stem and stem in t.lower()]
                if touching:
                    _downgrade(f, f"This PR also changes test file(s) {', '.join(touching[:3])}; verify before treating tests as missing.",
                               stats, cap_severity="low")
                elif not rf.get("tests_checked"):
                    _downgrade(f, "Model did not report which tests it searched; unverified missing-test claim.", stats,
                               cap_severity="low")
            cands.append(f)

    # dedupe: keep most severe, merge chunk ids/notes
    cands.sort(key=lambda f: (SEV_ORDER[f["severity"]], 0 if f["kind"] == "actionable" else 1))
    kept: list[dict] = []
    for f in cands:
        dup = next((k for k in kept if _similar(k, f)), None)
        if dup:
            stats.duplicates_merged += 1
            dup["chunks"] = sorted(set(dup["chunks"]) | set(f["chunks"]))
            # a duplicate that is firmly placed confirms the kept one
            if dup["needs_confirmation"] and not f["needs_confirmation"] and f["kind"] == "actionable":
                dup["needs_confirmation"] = False
            for n in f["notes"]:
                if n not in dup["notes"]:
                    dup["notes"].append(n)
            continue
        kept.append(f)

    # Cross-file merge for PR-wide concerns (duplication, missing tests) that every chunk tends to repeat.
    # Security/correctness findings are never merged across files: each location matters.
    merged: list[dict] = []
    for f in kept:
        tgt = next((k for k in merged if _same_pr_wide_concern(k, f)), None)
        if tgt:
            stats.duplicates_merged += 1
            tgt["chunks"] = sorted(set(tgt["chunks"]) | set(f["chunks"]))
            tgt["notes"].append(f"Same concern also reported for {f['file']}" + (f":{f['line_start']}" if f["line_start"] else ""))
            continue
        merged.append(f)
    kept = merged

    stats.needs_confirmation = sum(1 for f in kept if f["needs_confirmation"])
    kept.sort(key=lambda f: (0 if f["kind"] == "actionable" else 1, SEV_ORDER[f["severity"]], f["file"], f["line_start"]))
    for i, f in enumerate(kept, 1):
        f["id"] = f"F{i}"
    return kept, stats


def decide_verdict(status: str, findings: list[dict], signals: list[dict] | tuple = ()) -> str:
    """Advisory verdict. There is intentionally no 'passed': incomplete runs can never look green.

    needs_discussion: a serious finding that isn't confirmed (low confidence, or on unchanged lines
    next to the change), or text in the PR that tries to steer the AI reviewer. Either way a human
    has to look; a manipulated review must not come out clean.
    """
    if status == "failed":
        return "review_failed"
    if status == "skipped":
        return "nothing_to_review"
    if status != "completed":
        return "review_incomplete"
    act = [f for f in findings if f["kind"] == "actionable"]
    serious = [f for f in act if f["severity"] in ("critical", "high")]
    if any(not f.get("needs_confirmation") for f in serious):
        return "blocking_issues_found"
    if serious or signals:
        return "needs_discussion"
    if act:
        return "changes_suggested"
    return "no_blocking_issues"
