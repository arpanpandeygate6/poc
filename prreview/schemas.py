"""Schema loading and validation for model output and final review result."""
from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources

from jsonschema import Draft202012Validator

MAX_FINDINGS_PER_CHUNK = 60


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    return json.loads(resources.files("prreview").joinpath("schemas", f"{name}.schema.json").read_text())


@lru_cache(maxsize=None)
def _validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(load(name))


def errors(name: str, doc) -> list[str]:
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message[:200]}"
            for e in sorted(_validator(name).iter_errors(doc), key=lambda e: list(e.absolute_path))]


def validate_model_output(doc: dict) -> list[str]:
    problems = errors("model_output", doc)
    if not problems:
        if len(doc["findings"]) > MAX_FINDINGS_PER_CHUNK:
            problems.append(f"too many findings ({len(doc['findings'])} > {MAX_FINDINGS_PER_CHUNK})")
        for i, f in enumerate(doc["findings"]):
            if not f["title"].strip() or not f["rationale"].strip():
                problems.append(f"findings/{i}: empty title/rationale")
            if f["line_start"] < 0 or f["line_end"] < 0:
                problems.append(f"findings/{i}: negative line number")
    return problems


def validate_result(doc: dict) -> list[str]:
    return errors("review_result", doc)
