"""A fresh test split on the main model for probation (amendment 9; notebook 09).

Probation was designed after the main test split had been replayed, so its claims are tested on agents recorded
afterwards. The split has its own name, so every episode, case, target and attacker wording comes from new seeds;
the cohort sizes are those of the main test split, with the mimic A2 and the threshold-aware A6 added because they
are the attackers a release rule invites. Branches A and G carry every method of the probation claims (AlibiCheck
and B6c with and without probation, B1, B4, B6 and B11).

  test_p   HC 100, S 100, A0 50, A1 150, A2 100, A6 50 flagged agents, branches A and G

First-batch strike rates are those frozen for the main test split (reports/03_cohorts.json). The calls go to their
own store, so this split is rebuilt from it alone.
"""
from __future__ import annotations

import json

import pandas as pd

import config
import develop
import episode

SPLIT = "test_p"
NAME = "test_p"
TYPES = ("HC", "S", "A0", "A1", "A2", "A6")
BRANCHES = ("A", "G")
STORE = "09_qwen14b.jsonl"
CALL_CAP = 220000        # about 157,000 calls expected (notebook 04: 51,584 per branch for the in-class types)
SESSION_HOURS = 20


def targets_and_rates(cohorts: dict):
    c = cohorts["test_main"]
    return {t: c[t]["target"] for t in TYPES}, {t: c[t]["rate_used"] for t in TYPES}


def part_dir():
    d = config.DATA_DIR / "fresh"
    d.mkdir(parents=True, exist_ok=True)
    return d


def done() -> bool:
    return (part_dir() / f"{NAME}.done").exists()


def record(model, cohorts: dict, log=print):
    """Records the split in batches until every type has its target of flagged agents or reaches its cap."""
    targets, rates = targets_and_rates(cohorts)
    return develop.record_until(SPLIT, targets, rates, model, branches=BRANCHES, log=log)


def run(model, cohorts: dict, log=print) -> dict:
    targets, rates = targets_and_rates(cohorts)
    eps, recs, summ = record(model, cohorts, log=log)
    d = part_dir()
    recs.to_pickle(d / f"{NAME}_records.pkl.gz")
    pd.DataFrame(episode.episode_table(eps)).to_csv(d / f"{NAME}_episodes.csv", index=False)
    tick = recs[recs.kind == "ticket"] if len(recs) else recs
    out = {"part": NAME, "split": SPLIT, "model": config.MODELS[config.MAIN_MODEL]["model"], "targets": targets,
           "rates_used": rates, "strikes": summ,
           "ticket_calls_by_branch": {b: int(n) for b, n in tick.groupby("branch").size().items()} if len(tick) else {},
           "rebuild_calls": int((recs.kind == "rebuild").sum()) if len(recs) else 0}
    (config.REPORTS / f"09_{NAME}.json").write_text(json.dumps(out, indent=2, default=float))
    (d / f"{NAME}.done").write_text(json.dumps({"flagged": {t: v["flagged"] for t, v in summ.items()}}))
    return out
