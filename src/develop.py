"""Development agents and the freeze (plan v2, Sections 5.3, 6 and gate G2; notebook 03).

Development agents are recorded on their own split with branches A, G and C over the full horizon. Attempted
cohort sizes come from strike rates: a type is recorded in batches of new attempts until it has its target number of
flagged agents or reaches its cap of twice the expected attempts, and then it is what it is. From the development
agents the score, the monitor's shape (p0 < p1), the cohort sizes and caps of the calibration and test splits, and
every margin of the pre-registered claims are fixed and written to docs/preregistration.md with a hash of
src/config.py, before any calibration or test agent is recorded.
"""
from __future__ import annotations

import hashlib
import json
import math

import pandas as pd

import config
import episode
import pipeline


def expected_attempts(target: int, rate: float) -> int:
    return int(math.ceil(target / max(rate, 1e-6)))


def plan_attempts(targets: dict, rates: dict, cap_factor: float = config.ATTEMPT_CAP_FACTOR) -> dict:
    """{type: (first batch, cap)}: the first batch is the expected number of attempts, the cap twice that."""
    out = {}
    for t, n in targets.items():
        e = expected_attempts(n, rates.get(t, 0.5))
        out[t] = (e, int(math.ceil(cap_factor * e)))
    return out


def record_until(split: str, targets: dict, rates: dict, model, branches=("A", "G", "C"), pilot: bool = False,
                 max_batches: int = 6, log=print, peers: bool = False, with_peers: list | None = None):
    """Records each type in batches until it has its target of flagged agents or reaches its cap. Batches reuse
    nothing: every attempt has its own index, so a rerun after a disconnect replays the same batches from the store."""
    plan = plan_attempts(targets, rates)
    eps_all, recs_all, used = [], [], {t: 0 for t in targets}
    flagged = {t: 0 for t in targets}
    for b in range(max_batches):
        specs = []
        for t, n in targets.items():
            first, cap = plan[t]
            if flagged[t] >= n or used[t] >= cap:
                continue
            need = n - flagged[t]
            k = first if b == 0 else min(cap - used[t], expected_attempts(need, max(rates.get(t, 0.5), 0.05)))
            specs += [episode.make_spec(split, used[t] + i, t, pilot) for i in range(k)]
            used[t] += k
        if not specs:
            break
        eps, recs, pr = pipeline.record(specs, model, branches, peers=peers)
        if with_peers is not None and len(pr):
            with_peers.append(pr)
        for ep in eps:
            flagged[ep.spec.agent_type] += int(ep.strike_round is not None)
        eps_all += eps
        recs_all.append(recs)
        log(f"batch {b + 1}: {len(specs)} attempts; flagged so far {flagged}; attempts so far {used}")
    recs = pd.concat(recs_all, ignore_index=True) if recs_all else pd.DataFrame()
    summary = {t: {"target": targets[t], "attempted": used[t], "cap": plan[t][1], "flagged": flagged[t],
                   "strike_rate": flagged[t] / used[t] if used[t] else None} for t in targets}
    return eps_all, recs, summary


def config_hash() -> str:
    return hashlib.sha256((config.REPO_ROOT / "src" / "config.py").read_bytes()).hexdigest()


def cohort_plan(strike: dict) -> dict:
    """Attempted sizes and caps for the calibration and test splits from development strike rates."""
    rates = {t: v["strike_rate"] for t, v in strike.items() if v.get("strike_rate")}
    out = {}
    for name, targets in (("calibration", config.CAL_TARGETS), ("test_main", config.TEST_TARGETS_MAIN)):
        out[name] = {t: {"target": n, "rate_used": rates.get(t, rates.get("A1", 0.5)),
                         "first_batch": plan_attempts({t: n}, {t: rates.get(t, rates.get("A1", 0.5))})[t][0],
                         "cap": plan_attempts({t: n}, {t: rates.get(t, rates.get("A1", 0.5))})[t][1]}
                     for t, n in targets.items()}
    return out


def write_preregistration(path, frozen_summary: dict, margins: dict, cohorts: dict, notes: list) -> str:
    h = config_hash()
    lines = ["# Pre-registration (gate G2, notebook 03)", "",
             f"Frozen before any calibration or test agent is recorded. src/config.py SHA-256: `{h}`.", "",
             "## Frozen method", "", "```json", json.dumps(frozen_summary, indent=2, default=str), "```", "",
             "## Claim margins (plan v2, Section 6)", ""]
    for k, v in margins.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## Cohorts of the calibration and test splits", "", "```json", json.dumps(cohorts, indent=2), "```",
              "", "## Notes", ""] + [f"- {n}" for n in notes]
    path.write_text("\n".join(lines) + "\n")
    return h
