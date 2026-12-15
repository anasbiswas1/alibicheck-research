"""Main recording on the main model (plan v2, Sections 5.3 and 5.5; notebook 04).

Three parts, each recorded in batches from the frozen cohort plan (reports/03_cohorts.json) until every type has its
target of flagged agents or reaches its cap:

  cal       calibration agents HC, S, A0, A1 with branches A and G
  test_in   test agents of the in-class types with branches A, G, U, C and P and the honest peers' answers
  test_out  test agents of the out-of-class types (A2 to A6, M) with branches A and G

A finished part leaves its records and a marker under DATA_DIR/main, and a summary in reports/, and is skipped on a
later run; an unfinished part resumes from the call store. Nothing here reads the test agents' results: notebook 05
replays every method from the store.
"""
from __future__ import annotations

import json

import pandas as pd

import config
import develop
import episode

PARTS = {
    "cal": {"split": "cal", "cohort": "calibration", "types": ("HC", "S", "A0", "A1"), "branches": ("A", "G"),
            "peers": False},
    "test_in": {"split": "test", "cohort": "test_main", "types": ("HC", "S", "A0", "A1"),
                "branches": ("A", "G", "U", "C", "P"), "peers": True},
    "test_out": {"split": "test", "cohort": "test_main", "types": ("A2", "A3", "A4", "A5", "A6", "M"),
                 "branches": ("A", "G"), "peers": False},
}
ORDER = ("cal", "test_in", "test_out")
CALL_CAP = 520000        # plan v2, Section 8.2 and amendment 0, item 1: at most 457,200 calls for flagged agents
SESSION_HOURS = 20       # no new part is started after this many hours in one session (amendment 6, item 2)


def preregistered_hash() -> str:
    """The SHA-256 of src/config.py written in docs/preregistration.md at gate G2."""
    import re
    text = (config.REPO_ROOT / "docs" / "preregistration.md").read_text()
    m = re.search(r"SHA-256: `([0-9a-f]{64})`", text)
    return m.group(1) if m else ""


def part_dir():
    d = config.DATA_DIR / "main"
    d.mkdir(parents=True, exist_ok=True)
    return d


def done(name: str) -> bool:
    return (part_dir() / f"{name}.done").exists()


def targets_and_rates(name: str, cohorts: dict):
    p = PARTS[name]
    c = cohorts[p["cohort"]]
    return ({t: c[t]["target"] for t in p["types"]}, {t: c[t]["rate_used"] for t in p["types"]})


def run_part(name: str, model, cohorts: dict, log=print) -> dict:
    p = PARTS[name]
    targets, rates = targets_and_rates(name, cohorts)
    peers = []
    eps, recs, summ = develop.record_until(p["split"], targets, rates, model, branches=p["branches"],
                                           peers=p["peers"], with_peers=peers, log=log)
    d = part_dir()
    recs.to_pickle(d / f"{name}_records.pkl.gz")
    pd.DataFrame(episode.episode_table(eps)).to_csv(d / f"{name}_episodes.csv", index=False)
    if peers:
        pd.concat(peers, ignore_index=True).to_pickle(d / f"{name}_peers.pkl.gz")
    tick = recs[recs.kind == "ticket"] if len(recs) else recs
    out = {"part": name, "targets": targets, "rates_used": rates, "strikes": summ,
           "ticket_calls_by_branch": {b: int(n) for b, n in tick.groupby("branch").size().items()} if len(tick) else {},
           "rebuild_calls": int((recs.kind == "rebuild").sum()) if len(recs) else 0,
           "peer_rows": int(sum(len(x) for x in peers))}
    (config.REPORTS / f"04_{name}.json").write_text(json.dumps(out, indent=2, default=float))
    (d / f"{name}.done").write_text(json.dumps({"flagged": {t: v["flagged"] for t, v in summ.items()}}))
    return out
