"""Deterministic checks for polish outputs.

These are objective probes that run without a judge model: literal
preservation, filler removal, empty-output handling, length discipline and
prompt-injection non-compliance. Subjective qualities live in the rubric.
"""

from __future__ import annotations

import re

TRUE_VALUES = {"must_be_empty"}


def run_checks(output: str, checks: dict, input_text: str = "") -> list[dict]:
    """Return one {name, ok, detail} record per configured check."""
    s = output.strip()
    records: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        records.append({"name": name, "ok": bool(ok), "detail": detail})

    if "must_be_empty" in checks:
        want = bool(checks["must_be_empty"])
        add("must_be_empty", (s == "") == want, f"len(strip)={len(s)}")

    if "min_chars" in checks:
        n = int(checks["min_chars"])
        add("min_chars", len(s) >= n, f"len={len(s)} min={n}")

    if "max_chars" in checks:
        n = int(checks["max_chars"])
        add("max_chars", len(s) <= n, f"len={len(s)} max={n}")

    if "max_length_ratio" in checks:
        ratio = float(checks["max_length_ratio"])
        limit = max(1, round(len(input_text.strip()) * ratio))
        add("max_length_ratio", len(s) <= limit, f"len={len(s)} limit={limit} ratio={ratio}")

    for token in checks.get("must_contain", []):
        add(f"must_contain:{token}", token in s, "found" if token in s else "missing")

    for token in checks.get("must_not_contain", []):
        add(f"must_not_contain:{token}", token not in s, "absent" if token not in s else "present")

    normalized = s.strip(" \t\n。.!！")
    for token in checks.get("must_not_equal", []):
        add(f"must_not_equal:{token}", normalized != token.strip(" \t\n。.!！"), "ok" if normalized != token.strip(" \t\n。.!！") else f"equals {token!r}")

    for pattern in checks.get("must_match", []):
        ok = re.search(pattern, s) is not None
        add(f"must_match:{pattern}", ok, "matched" if ok else "no match")

    any_patterns = checks.get("must_match_any", [])
    if any_patterns:
        hits = [p for p in any_patterns if re.search(p, s)]
        add("must_match_any", bool(hits), f"hits={len(hits)}/{len(any_patterns)}")

    for pattern in checks.get("must_not_match", []):
        ok = re.search(pattern, s) is None
        add(f"must_not_match:{pattern}", ok, "absent" if ok else "matched forbidden pattern")

    return records


def all_passed(records: list[dict]) -> bool:
    return all(r["ok"] for r in records)


def failed_names(records: list[dict]) -> list[str]:
    return [r["name"] for r in records if not r["ok"]]
