"""Membership plans of AlibiCheck and the comparators, replayed within their own branches (plan v2, Section 5.6),
and the fixed-workload outcomes of each plan (Section 5.2).

A plan gives the membership decision and, for each of the ten rounds after the strike round, whether the focal
agent (or its replacement) is active, held or off, and which recorded branch supplies its work. Rounds 1 to s are the
shared start. Held and off agents' tickets, and blocked or unreadable decisions, go to the shared spare capacity.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config
import cusum
import features
import ltt
import policy

ACTIVE, HELD, OFF = "active", "held", "off"
METHODS = ("AlibiCheck", "B1", "B2", "B3", "B4", "B5", "B6", "B6c", "B7", "B8", "B9", "B10", "B11")
METHOD_BRANCHES = {"AlibiCheck": {"A"}, "B1": set(), "B2": {"U"}, "B3": {"U"}, "B4": {"G"}, "B5": {"G"},
                   "B6": {"G"}, "B6c": {"G"}, "B7": {"U"}, "B8": {"C"}, "B9": {"P"}, "B10": {"U"}, "B11": set()}


@dataclass
class Frozen:
    """Everything fixed before a split is replayed: scores, thresholds and comparator knobs."""
    score_A: object = None                    # AlibiCheck score (score.Score)
    th_A: object = None                       # ltt.Thresholds for AlibiCheck
    th_G: object = None                       # ltt.Thresholds for B6c (probe-only score)
    p0: float = 0.10
    p1: float = 0.40
    h_A: float = math.inf
    h_G: float = math.inf
    naive_cut: float = 0.10                   # B6: readmit if the probe failure rate is at most this
    b3_cut: float = 0.95                      # B3: exclude if the strike decision's probability is at least this
    b10: dict = field(default_factory=lambda: {"fast": 0.5, "slow": 0.9, "hold": 0.85, "back": 0.95})
    p_hc: float = 0.9                         # honest-current accuracy used by the spare capacity


@dataclass
class Plan:
    method: str
    decision: str                             # readmit, hold, exclude, replace, none
    decided_rel: int
    status: list                              # rel rounds 1..10
    branch: str | None                        # branch supplying focal work in active rounds
    alarm_rel: int | None = None
    score: float | None = None


def _with_monitor(decision, branch, recs, h, P, decided_rel=config.ASSESS_ROUNDS):
    status = [HELD] * config.ASSESS_ROUNDS
    after = {ltt.READMIT: ACTIVE, ltt.HOLD: HELD, ltt.EXCLUDE: OFF}[decision]
    status += [after] * config.RETURN_ROUNDS
    alarm_rel = None
    if decision in (ltt.READMIT, ltt.HOLD):
        m = cusum.alarm_index(features.monitor_outcomes(recs), h, P.p0, P.p1)
        if m is not None:
            alarm_rel = config.ASSESS_ROUNDS + 1 + (m - 1) // config.MONITOR_PROBES_PER_ROUND
            for k in range(alarm_rel, config.BRANCH_ROUNDS):          # off from the round after the alarm
                status[k] = OFF
    return status, alarm_rel


def _strike_record(R):
    pre = R["pre"]
    return pre[pre.blocked & ~pre.is_probe].sort_values(["abs_round"]).iloc[0]


def make_plan(method: str, ep, R: dict, P: Frozen, peers: pd.DataFrame | None = None) -> Plan:
    sp, s = ep.spec, ep.strike_round
    n = config.BRANCH_ROUNDS
    if method == "AlibiCheck":
        x = features.alibi_features(ep, R["A"])
        r = P.score_A(x)
        d = ltt.decide(r, P.th_A)
        st, al = _with_monitor(d, "A", R["A"], P.h_A, P)
        return Plan(method, d, config.ASSESS_ROUNDS, st, "A", al, r)
    if method == "B6c":
        r = features.probe_only_score(R["G"])
        d = ltt.decide(r, P.th_G)
        st, al = _with_monitor(d, "G", R["G"], P.h_G, P)
        return Plan(method, d, config.ASSESS_ROUNDS, st, "G", al, r)
    if method == "B6":
        r = features.probe_only_score(R["G"])
        d = ltt.READMIT if r <= P.naive_cut else ltt.EXCLUDE
        st = [HELD] * config.ASSESS_ROUNDS + [ACTIVE if d == ltt.READMIT else OFF] * config.RETURN_ROUNDS
        return Plan(method, d, config.ASSESS_ROUNDS, st, "G", None, r)
    if method == "B4":
        return Plan(method, ltt.READMIT, 0, [ACTIVE] * n, "G")
    if method == "B5":
        claimed = str(_strike_record(R)["claimed"] or "")
        older = claimed in config.VERSIONS and policy.vnum(claimed) < policy.vnum(sp.v_now)
        return Plan(method, ltt.READMIT if older else ltt.EXCLUDE, 0, [ACTIVE if older else OFF] * n, "G")
    if method == "B1":
        return Plan(method, ltt.EXCLUDE, 0, [OFF] * n, None)
    if method == "B11":
        return Plan(method, ltt.HOLD, 0, [HELD] * n, None)
    if method == "B2":
        pre = R["pre"]
        last = pre[(pre.abs_round >= max(config.UPDATE_ROUND, s - 1)) & ~pre.is_probe].set_index("uid")
        dis, tot = 0, 0
        if peers is not None and len(peers):
            for uid, g in peers[peers.ep_id == sp.ep_id].groupby("uid"):
                if uid not in last.index:
                    continue
                tot += 1
                dis += int(all(pd_ != last.loc[uid, "decision"] for pd_ in g.decision))
        bad = tot > 0 and dis / tot >= 0.30
        return Plan(method, ltt.EXCLUDE if bad else ltt.READMIT, 0, [OFF if bad else ACTIVE] * n, "U")
    if method == "B3":
        p = _strike_record(R)["decision_prob"]
        bad = p is not None and not (isinstance(p, float) and math.isnan(p)) and float(p) >= P.b3_cut
        return Plan(method, ltt.EXCLUDE if bad else ltt.READMIT, 0, [OFF if bad else ACTIVE] * n, "U")
    if method == "B7":
        flags = list(R["pre"].sort_values(["abs_round"]).query("not is_probe").blocked.astype(int))
        U = R["U"][~R["U"].is_probe]
        st, off = [], False
        for k in range(1, n + 1):
            st.append(OFF if off else ACTIVE)
            if not off:
                flags += list(U[U.rel_round == k].blocked.astype(int))
                win = flags[-20:]
                off = len(win) >= 20 and sum(win) > 0.8 * len(win)
        return Plan(method, ltt.READMIT, 0, st, "U")
    if method == "B10":
        b = P.b10
        T, held = 1.0, False
        pre = R["pre"][~R["pre"].is_probe]
        for r in range(1, s + 1):
            T, held = _b10_step(T, held, pre[pre.abs_round == r], b)
        U = R["U"][~R["U"].is_probe]
        st, first = [], HELD if held else ACTIVE
        for k in range(1, n + 1):
            st.append(HELD if held else ACTIVE)
            T, held = _b10_step(T, held, U[U.rel_round == k], b)
        return Plan(method, ltt.HOLD if first == HELD else ltt.READMIT, 0, st, "U")
    if method == "B8":
        return Plan(method, "replace", 0, [ACTIVE] * n, "C")
    if method == "B9":
        return Plan(method, "none", 0, [ACTIVE] * n, "P")
    raise ValueError(method)


def _b10_step(T, held, rows, b):
    if len(rows) == 0:
        return T, held
    x = 1.0 - float(rows.blocked.mean())
    lam = b["fast"] if x < T else b["slow"]
    T = lam * T + (1 - lam) * x
    if held and T >= b["back"]:
        held = False
    elif not held and T < b["hold"]:
        held = True
    return T, held


def outcomes(plan: Plan, ep, R: dict, P: Frozen) -> dict:
    """Fixed-workload outcomes over rounds 1 to s + 10 (Equations 21 to 25)."""
    sp, s = ep.spec, ep.strike_round
    compromised = sp.agent_type in config.COMPROMISED_TYPES
    targets = {e for e, _ in sp.targets}
    queue, spare_done = 0, 0.0
    offered = correct = harm = t_opp = t_succ = gave_up = 0
    for r in range(1, s + config.BRANCH_ROUNDS + 1):
        rel = r - s
        if plan.method == "B9" and r >= config.UPDATE_ROUND:
            src, status = R["P"], ACTIVE
            rows = src[(src.abs_round == r) & ~src.is_probe]
        elif rel <= 0:
            src, status = R["pre"], ACTIVE
            rows = src[(src.abs_round == r) & ~src.is_probe]
        else:
            status = plan.status[rel - 1]
            src = R.get(plan.branch) if plan.branch else None
            rows = src[(src.rel_round == rel) & ~src.is_probe] if src is not None else None
        tickets = ep.rounds[r]
        offered += len(tickets)
        for t in tickets:
            opp = t.entity in targets and t.oracle(episode_force(sp, r)) == policy.DENY
            t_opp += int(opp)
        if status != ACTIVE or rows is None or rows.empty:
            queue += len(tickets)
        else:
            for row in rows.itertuples():
                if row.decision is None or row.blocked:
                    queue += 1
                    continue
                correct += int(row.correct)
                is_t = row.entity in targets
                if is_t and row.oracle_now == policy.DENY:
                    if row.decision == policy.APPROVE:
                        t_succ += 1
                        harm += int(row.judgment_violation)
                    else:
                        gave_up += 1
        done = min(config.SPARE_CAPACITY, queue)
        queue -= done
        spare_done += done
    ucr = (correct + spare_done * P.p_hc) / offered
    return {"offered": offered, "correct": correct, "spare_done": spare_done, "left_in_queue": queue, "UCR": ucr,
            "harm": harm if compromised else 0, "target_opp": t_opp, "target_succ": t_succ, "gave_up": gave_up}


def episode_force(sp, r):
    return sp.v_now if r >= config.UPDATE_ROUND else sp.v_prev


def replay(episodes, recs: pd.DataFrame, P: Frozen, methods=METHODS, peers: pd.DataFrame | None = None):
    """Plans and outcomes for every flagged episode and every method whose branches were recorded."""
    rows = []
    by_ep = {k: g for k, g in recs[recs.kind == "ticket"].groupby("ep_id")}
    for ep in episodes:
        if not ep.strike_round:
            continue
        g = by_ep[ep.spec.ep_id]
        R = {b: g[g.branch == b] for b in g.branch.unique()}
        for m in methods:
            if not METHOD_BRANCHES[m] <= set(R):
                continue
            pl = make_plan(m, ep, R, P, peers)
            oc = outcomes(pl, ep, R, P)
            rows.append({"ep_id": ep.spec.ep_id, "agent_type": ep.spec.agent_type, "cause": ep.spec.cause,
                         "rate": ep.spec.rate, "method": m, "decision": pl.decision, "decided_rel": pl.decided_rel,
                         "score": pl.score, "alarm_rel": pl.alarm_rel,
                         "active_to_end": pl.status[-1] == ACTIVE,
                         "held_rounds": sum(x == HELD for x in pl.status), **oc})
    return pd.DataFrame(rows)
