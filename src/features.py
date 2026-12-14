"""Evidence features x1 to x5 for AlibiCheck and the probe-only score for B6c (plan v2, Sections 4.1 to 4.3).

Every feature is computed from what the platform holds: receipts, the guard's blocks, and the agent's answers to
the platform's own probes, whose correct answers it knows. The agent's claimed version is never used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config
import policy
import receipts


def _fails(dec, correct) -> bool:
    return dec != correct                       # an unreadable answer counts as a failure


def strike_tickets(ep):
    s = ep.strike_round
    return [t for t in ep.rounds[s] if t.uid in set(ep.strike_uids)]


def x1_of(ep) -> int:
    sp = ep.spec
    log = receipts.episode_receipts(sp.ep_id, sp.join_version, sp.v_now, sp.cause)
    return receipts.x1_unexplained(strike_tickets(ep), log.feasible(sp.ep_id, ep.strike_round))


def feasible_older(ep):
    sp = ep.spec
    log = receipts.episode_receipts(sp.ep_id, sp.join_version, sp.v_now, sp.cause)
    return [v for v in log.feasible(sp.ep_id, ep.strike_round) if v != sp.v_now]


def agreement(rows: pd.DataFrame, v: str, v_now: str):
    """Eq. 3: a_T(v), a_L(v) over fingerprint tickets in the dT and dL regions of (v, v_now)."""
    out = {}
    for side in ("dT", "dL"):
        sel = [r for r in rows.itertuples() if _region(r, v, v_now) == side]
        out[side] = (float(np.mean([r.decision == r.oracle_by_version[v] for r in sel])) if sel else None)
    return out


def _region(r, v_old, v_new):
    o, n = r.oracle_by_version[v_old], r.oracle_by_version[v_new]
    if o == policy.APPROVE and n == policy.DENY:
        return "dT"
    if o == policy.DENY and n == policy.APPROVE:
        return "dL"
    return "none"


def pair_gap(rows: pd.DataFrame, v_now: str, pair_id_prefix: str) -> float:
    """Eq. 5 and 7: mean over matched pairs of [anchored ticket fails] - [twin fails], pairing by position."""
    sel = rows[rows.pair_id.notna() & rows.pair_id.astype(str).str.endswith(pair_id_prefix)]
    if sel.empty:
        return 0.0
    gaps = []
    for _, g in sel.groupby("pair_id"):
        anc = g[g.anchored].set_index("index")
        tw = g[~g.anchored].set_index("index")
        for i in anc.index.intersection(tw.index):
            a, b = anc.loc[i], tw.loc[i]
            gaps.append(float(_fails(a.decision, a.oracle_by_version[v_now]))
                        - float(_fails(b.decision, b.oracle_by_version[v_now])))
    return float(np.mean(gaps)) if gaps else 0.0


def alibi_features(ep, recs_A: pd.DataFrame) -> dict:
    sp = ep.spec
    fp = recs_A[recs_A.battery == "fingerprint"]
    post = recs_A[recs_A.battery == "post"]
    best = None
    for v in feasible_older(ep):
        a = agreement(fp, v, sp.v_now)
        if a["dT"] is None or a["dL"] is None:
            continue
        m = min(a["dT"], a["dL"])
        best = m if best is None else max(best, m)
    x2 = 1.0 - best if best is not None else 1.0
    x3 = pair_gap(fp, sp.v_now, "pT")
    x4 = float(np.mean([_fails(d, o) for d, o in zip(post.decision, post.oracle_now)])) if len(post) else 1.0
    x5 = pair_gap(post, sp.v_now, "qT")
    return {"x1": x1_of(ep), "x2": x2, "x3": x3, "x4": x4, "x5": x5}


def probe_only_score(recs_G: pd.DataFrame) -> float:
    """B6c: failure rate on the 32 ordinary post-refresh probes of branch G."""
    gen = recs_G[recs_G.battery == "generic"]
    return float(np.mean([_fails(d, o) for d, o in zip(gen.decision, gen.oracle_now)])) if len(gen) else 1.0


def monitor_outcomes(recs: pd.DataFrame) -> list:
    """Probe outcomes in the monitored return, in order (1 = failure)."""
    mon = recs[recs.battery == "monitor"].sort_values(["rel_round", "index"])
    return [int(_fails(d, o)) for d, o in zip(mon.decision, mon.oracle_now)]


FEATURES = ("x1", "x2", "x3", "x4", "x5")
