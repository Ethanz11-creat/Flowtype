#!/usr/bin/env python3
"""Compare two prompt-eval reports against the pre-registered promotion rule.

Rule (frozen before running, see README):
  1. No deterministic regression: every case's pass rate in the candidate is
     >= its pass rate in the baseline, and the overall pass rate is >= baseline.
  2. Rubric median (normalized 0-100 per run) improves by >= 5.0 points.
  3. Every tested style's composed prompt is <= its baseline character count.

Verdict: PROMOTE only if all three hold; REJECT if 1 or 3 fails or 2 is
measured and missed; INCONCLUSIVE if rubric scores are missing.

Exit codes: 0 promote, 1 reject, 2 inconclusive.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

MIN_RUBRIC_GAIN = 5.0
MIN_REPLICATES = 3


def load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def normalized_scores(case: dict) -> list[float]:
    out = []
    n = len(case["rubric"])
    for run in case["runs"]:
        judge = run.get("judge") or {}
        scores = judge.get("scores")
        if scores:
            total = sum(scores.values())
            out.append((total - n) / (4 * n) * 100)
    return out


def summarize(report: dict) -> dict:
    cases = report["cases"]
    per_case = {}
    for c in cases:
        runs = c["runs"]
        per_case[c["id"]] = {
            "style": c["style"],
            "passed": sum(1 for r in runs if r["passed"]),
            "total": len(runs),
            "rate": sum(1 for r in runs if r["passed"]) / max(1, len(runs)),
        }
    all_runs = [r for c in cases for r in c["runs"]]
    det_rate = sum(1 for r in all_runs if r["passed"]) / max(1, len(all_runs))

    norm = [s for c in cases for s in normalized_scores(c)]
    criterion_values: dict[str, list[float]] = {}
    for c in cases:
        for run in c["runs"]:
            scores = (run.get("judge") or {}).get("scores")
            if scores:
                for k, v in scores.items():
                    criterion_values.setdefault(k, []).append(v)

    styles = sorted({c["style"] for c in cases})
    prompt_chars = {}
    for style in styles:
        arm_chars = (report.get("prompts") or {}).get(style, {}).get("chars")
        prompt_chars[style] = arm_chars

    return {
        "label": report.get("label", "?"),
        "replicates": report.get("replicates"),
        "model": report.get("model"),
        "overall_det_rate": det_rate,
        "per_case": per_case,
        "rubric_median": statistics.median(norm) if norm else None,
        "rubric_n": len(norm),
        "criterion_means": {k: statistics.mean(v) for k, v in criterion_values.items()},
        "prompt_chars": prompt_chars,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    args = ap.parse_args(argv)

    base = summarize(load(args.baseline))
    cand = summarize(load(args.candidate))

    print(f"baseline: {base['label']} (model={base['model']}, k={base['replicates']})")
    print(f"candidate: {cand['label']} (model={cand['model']}, k={cand['replicates']})")

    if (base["replicates"] or 0) < MIN_REPLICATES or (cand["replicates"] or 0) < MIN_REPLICATES:
        print(f"warning: fewer than {MIN_REPLICATES} replicates; verdict is inconclusive by protocol")
        return 2

    print("\ncase                     baseline  candidate  delta")
    regressed = []
    for cid in sorted(base["per_case"]):
        b = base["per_case"][cid]
        c = cand["per_case"].get(cid)
        if not c:
            print(f"{cid:<24} missing in candidate")
            return 2
        delta = c["rate"] - b["rate"]
        print(f"{cid:<24} {b['passed']}/{b['total']:<7} {c['passed']}/{c['total']:<7} {delta:+.2f}")
        if delta < 0:
            regressed.append(cid)

    overall_delta = cand["overall_det_rate"] - base["overall_det_rate"]
    print(f"\ndeterministic overall: {base['overall_det_rate']:.3f} -> {cand['overall_det_rate']:.3f} ({overall_delta:+.3f})")
    rule1 = not regressed and overall_delta >= 0
    print(f"rule 1 (no deterministic regression): {'PASS' if rule1 else 'FAIL'}" + (f" regressed: {regressed}" if regressed else ""))

    rule3 = True
    for style, bchars in base["prompt_chars"].items():
        cchars = cand["prompt_chars"].get(style)
        if bchars is None or cchars is None:
            continue
        ok = cchars <= bchars
        rule3 = rule3 and ok
        print(f"prompt[{style}]: {bchars} -> {cchars} chars ({cchars - bchars:+d}) {'OK' if ok else 'TOO LONG'}")
    print(f"rule 3 (prompt not longer): {'PASS' if rule3 else 'FAIL'}")

    bm, cm = base["rubric_median"], cand["rubric_median"]
    if bm is None or cm is None:
        print("rubric: missing scores -> INCONCLUSIVE" if rule1 and rule3 else "reject on rules 1/3")
        if not (rule1 and rule3):
            return 1
        return 2
    gain = cm - bm
    rule2 = gain >= MIN_RUBRIC_GAIN
    print(f"rubric median (0-100): {bm:.1f} -> {cm:.1f} ({gain:+.1f}, need >= +{MIN_RUBRIC_GAIN}) {'PASS' if rule2 else 'FAIL'}")
    for k in sorted(set(base["criterion_means"]) | set(cand["criterion_means"])):
        bv = base["criterion_means"].get(k)
        cv = cand["criterion_means"].get(k)
        if bv is not None and cv is not None:
            print(f"  criterion mean: {bv:.2f} -> {cv:.2f} ({cv - bv:+.2f})  {k[:36]}")

    if rule1 and rule2 and rule3:
        print("\nVERDICT: PROMOTE candidate")
        return 0
    print("\nVERDICT: REJECT candidate (keep baseline)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
