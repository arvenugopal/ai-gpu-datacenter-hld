"""Pass rule of the evaluation gate (LLD section 10.5, su1/platform/eval-gate.yaml).

Inputs are the "results" blocks that lm-evaluation-harness writes, one for the version that
serves now and one for the candidate. The gate passes only if no metric drops by more than
the allowed noise, the general mean does not fall, and the strict metrics do not fall at all.
"""

from __future__ import annotations

from dataclasses import dataclass

Scores = dict[str, dict[str, float]]  # task -> {"value": x, "stderr": s}


@dataclass(frozen=True)
class Verdict:
    passed: bool
    reasons: tuple[str, ...]


def decide(
    serving: Scores,
    candidate: Scores,
    general: list[str],
    strict: list[str],
    noise: float = 1.0,
) -> Verdict:
    reasons: list[str] = []
    for task in general + strict:
        if task not in candidate:
            reasons.append(f"{task}: no result for the candidate")
            continue
        if task not in serving:
            reasons.append(f"{task}: no result for the serving version")
            continue
        s, c = serving[task], candidate[task]
        allowed = 0.0 if task in strict else noise * s.get("stderr", 0.0)
        if c["value"] < s["value"] - allowed:
            reasons.append(f"{task}: {c['value']:.4f} is below {s['value']:.4f} - {allowed:.4f}")
    shared = [t for t in general if t in serving and t in candidate]
    if shared:
        mean_s = sum(serving[t]["value"] for t in shared) / len(shared)
        mean_c = sum(candidate[t]["value"] for t in shared) / len(shared)
        if mean_c < mean_s:
            reasons.append(f"general mean {mean_c:.4f} is below {mean_s:.4f}")
    return Verdict(passed=not reasons, reasons=tuple(reasons))
