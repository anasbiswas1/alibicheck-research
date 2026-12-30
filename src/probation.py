"""Probation release (amendment 9; notebooks 07, 08 and 10).

A held agent is not idle: the monitored return already puts twelve probes to it, two per round. In the first two
rounds and the last two the probes are new cases about the customer of its strike on which the old and the current
version disagree (anchored Delta-T probes); rounds 3 and 4 put an ordinary case. Probation turns this evidence into a second decision. A held agent that has not raised a
monitor alarm and has at most f failures among the probation probes of its first j return rounds is released and
works from round j + 1 on. Readmission risk is counted over both stages: a compromised agent counts as readmitted if
stage 1 readmits it or probation releases it.

The joint rule keeps the exclusion threshold t_E and the monitor's h* certified at gate C1, and recalibrates the
stage-1 readmission threshold t1 with the same Learn-then-Test fixed-sequence test as Equation 13, now on the joint
risk: walk t1 upwards over (-inf, grid points up to t_E) while P(Bin(n_C, alpha) <= k_C(t1)) <= delta / 3 (one
third of delta for each of the three scans t_R, t_E and t1, amendment 10; delta / 2 up to notebook 10), where
k_C(t1) counts compromised calibration agents readmitted at either stage. k_C(t1) never falls as t1 rises (an agent
moved from hold to stage-1 readmission stays readmitted), so the walk is the fixed sequence of Equation 13.

Which probes count, and the release round j and failure allowance f, are fixed per method on the development agents
only (select_on_dev) and frozen in docs/preregistration_probation.md before any calibration, second-model test or
new test agent is replayed with probation:

  AlibiCheck-P       AlibiCheck's stage 1, released on all probation probes (the anchored re-tests are its evidence)
  B6c-P              B6c's stage 1, released on the ordinary probation probes only (B6c's evidence is ordinary probes)
  AlibiCheck-P0      ablation: no stage-1 readmission, release on all probation probes (the re-tests alone)
  B6c-AP             ablation: B6c's stage 1 with AlibiCheck's release on all probation probes

Two matched ablations (amendment 10, notebook 12) take their rule from AlibiCheck-P instead of a development choice:

  B6c-AP2            B6c's stage 1 with exactly AlibiCheck-P's release rule (two rounds, no failure allowed, all
                     probes): does the assessment score, or the release rule, make the release certifiable?
  AlibiCheck-OP      AlibiCheck's stage 1 with the same rule on the ordinary probes of rounds 3 and 4 only (four
                     probes, no failure allowed, release from round 5): do the anchored re-tests matter?

A second release window (amendment 11, notebook 13). A held agent that fails the first window gets one more chance:
with no monitor alarm up to the end of window 2 and at most f2 failures among the window's probes, it is released
from the round after the window. Window 1 stays AlibiCheck-P's (rounds 1 and 2, no failure). The window-2 candidates
(W2_CANDIDATES) are fixed here before any agent is replayed with them and chosen on the development agents only
(select_w2_on_dev); the joint threshold t1 then counts compromised agents back at any of the three routes (stage 1,
window 1, window 2), which never falls as t1 rises, so its certificate is the same fixed-sequence scan.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import config
import cusum
import features
import ltt
import replay
import stats

DEV_CAP = 0.06              # largest development CRR a candidate may reach (Equation 13 passes at n = 200 up to 12/200)
MIN_EVIDENCE = 2            # a release needs at least this many probation probes of the method's kind
ALL, ORDINARY = "all", "ordinary"
NO_STAGE1 = -math.inf
RELEASE = "release"         # label of the stage at which an agent was readmitted

ANCHORED_CANDIDATES = ((1, 0), (2, 0), (3, 0), (1, 1), (2, 1), (3, 1))
ORDINARY_CANDIDATES = ((3, 0), (4, 0), (3, 1), (4, 1))

METHODS = {
    "AlibiCheck-P": {"branch": "A", "base": "AlibiCheck", "kind": ALL, "stage1": True, "candidates": ANCHORED_CANDIDATES},
    "B6c-P": {"branch": "G", "base": "B6c", "kind": ORDINARY, "stage1": True, "candidates": ORDINARY_CANDIDATES},
    "AlibiCheck-P0": {"branch": "A", "base": "AlibiCheck", "kind": ALL, "stage1": False, "candidates": ANCHORED_CANDIDATES},
    "B6c-AP": {"branch": "G", "base": "B6c", "kind": ALL, "stage1": True, "candidates": ANCHORED_CANDIDATES},
}
ORDER = tuple(METHODS)

MATCHED_RULES = {                       # amendment 10: rules fixed from AlibiCheck-P, not chosen on development agents
    "B6c-AP2": {"branch": "G", "base": "B6c", "kind": ALL, "j": 2, "f": 0, "stage1": True},
    "AlibiCheck-OP": {"branch": "A", "base": "AlibiCheck", "kind": ORDINARY, "j": 4, "f": 0, "stage1": True},
}
METHODS.update({m: {"branch": r["branch"], "base": r["base"], "kind": r["kind"], "stage1": r["stage1"],
                    "candidates": ()} for m, r in MATCHED_RULES.items()})
MATCHED = tuple(MATCHED_RULES)

METHODS["AlibiCheck-P2"] = {"branch": "A", "base": "AlibiCheck", "kind": ALL, "stage1": True, "candidates": ()}
METHODS["B6c-P2"] = {"branch": "G", "base": "B6c", "kind": ALL, "stage1": True, "candidates": ()}   # amendment 12
W1 = {"j": 2, "f": 0, "kind": ALL}       # window 1 of AlibiCheck-P, fixed
W2_CANDIDATES = (                       # (first round, last round, failures allowed) of window 2; all probes count
    (5, 6, 0), (5, 6, 1), (3, 6, 0), (3, 6, 1),
)


# ------------------------------------------------------------------ stage 1 as certified at C1
def stage1_from_report(path, P: replay.Frozen) -> replay.Frozen:
    """Thresholds, h*, B6's cut and the spare capacity's accuracy as calibrated in a claims notebook's report."""
    d = json.loads(Path(path).read_text())
    th = lambda t: ltt.Thresholds(float(t["t_R"]), float(t["t_E"]), int(t["n_C"]), int(t["n_H"]), int(t["k_C"]), int(t["k_H"]))
    P.th_A, P.th_G = th(d["th_A"]), th(d["th_G"])                  # infinite thresholds are stored as "inf" text
    P.h_A, P.h_G = float(d["h_A"]), float(d["h_G"])
    P.naive_cut, P.p_hc = float(d["naive_cut"]), float(d["p_hc"])
    return P


def thresholds(P: replay.Frozen) -> dict:
    return {"AlibiCheck": P.th_A, "B6c": P.th_G}


# ------------------------------------------------------------------ evidence per agent
def monitor_detail(recs_branch: pd.DataFrame) -> list:
    """[(return round, anchored, failed)] for the monitor probes of one agent's branch, in the monitor's order."""
    mon = recs_branch[recs_branch.battery == "monitor"].sort_values(["rel_round", "index"])
    return [(int(rr) - config.ASSESS_ROUNDS, bool(a), int(features._fails(d, o)))
            for rr, a, d, o in zip(mon.rel_round, mon.anchored, mon.decision, mon.oracle_now)]


def alarm_round(detail: list, h: float, p0: float, p1: float):
    """Return round (1..6) of the monitor's alarm on the full probe sequence, or None."""
    m = cusum.alarm_index([x[2] for x in detail], h, p0, p1)
    return None if m is None else 1 + (m - 1) // config.MONITOR_PROBES_PER_ROUND


def _round(a):
    """An alarm round as int, or None (a missing value read back from a table is NaN)."""
    return None if a is None or a != a else int(a)


def released(detail: list, alarm, j, f, kind: str) -> bool:
    """Probation release at the end of return round j: no alarm up to round j, at least MIN_EVIDENCE probes of the
    method's kind in rounds 1..j, and at most f failures among them."""
    alarm = _round(alarm)
    if j is None:
        return False
    if alarm is not None and alarm <= j:
        return False
    ev = [fl for r, a, fl in detail if r <= j and (kind == ALL or not a)]
    return len(ev) >= MIN_EVIDENCE and sum(ev) <= f


def released_window(detail: list, alarm, lo: int, hi: int, f: int, kind: str = ALL) -> bool:
    """Release at the end of return round hi on the probes of rounds lo..hi: no alarm up to round hi, at least
    MIN_EVIDENCE probes of the kind in the window, and at most f failures among them."""
    alarm = _round(alarm)
    if alarm is not None and alarm <= hi:
        return False
    ev = [fl for r, a, fl in detail if lo <= r <= hi and (kind == ALL or not a)]
    return len(ev) >= MIN_EVIDENCE and sum(ev) <= f


def agent_table(feat: pd.DataFrame, recs: pd.DataFrame, P: replay.Frozen, branch: str, h: float) -> pd.DataFrame:
    """One row per flagged agent: type, stage-1 score of the branch's method, probation evidence and alarm round."""
    tick = recs[(recs.kind == "ticket") & (recs.branch == branch)]
    by_ep = {k: g for k, g in tick.groupby("ep_id")}
    rows = []
    for row in feat.to_dict("records"):
        g = by_ep.get(row["ep_id"])
        if g is None:
            continue
        det = monitor_detail(g)
        r1 = P.score_A(row) if branch == "A" else float(row["probe_only"])
        rows.append({"ep_id": row["ep_id"], "agent_type": row["agent_type"], "r1": float(r1), "detail": det,
                     "alarm": alarm_round(det, h, P.p0, P.p1)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ the joint rule
def stage_decision(r1: float, t1: float, t_E: float) -> str:
    if r1 > t_E:
        return ltt.EXCLUDE
    return ltt.READMIT if r1 <= t1 else ltt.HOLD


def active_rounds(d1: str, rel, alarm) -> int:
    """Return rounds worked: from round 1 if readmitted at stage 1, from round j + 1 if released after round j, up
    to and including the alarm round."""
    if d1 == ltt.READMIT:
        start = 1
    elif rel is not None:
        start = rel + 1
    else:
        return 0
    alarm = _round(alarm)
    end = config.RETURN_ROUNDS if alarm is None else alarm
    return max(0, end - start + 1)


def outcome(row: dict, t1: float, t_E: float, rule: dict):
    """(readmitted at either stage, release round or None, return rounds worked)."""
    d1 = stage_decision(row["r1"], t1, t_E)
    rel = None
    if d1 == ltt.HOLD and released(row["detail"], row["alarm"], rule.get("j"), rule.get("f"), rule["kind"]):
        rel = rule["j"]
    elif d1 == ltt.HOLD and rule.get("j") is not None and rule.get("w2") is not None:
        lo, hi = rule["w2"]
        if released_window(row["detail"], row["alarm"], lo, hi, rule["f2"], rule.get("kind2", ALL)):
            rel = hi
    return d1 == ltt.READMIT or rel is not None, rel, active_rounds(d1, rel, row["alarm"])


def rates(tab: pd.DataFrame, t1: float, t_E: float, rule: dict) -> dict:
    o = [outcome(r, t1, t_E, rule) for r in tab.to_dict("records")]
    re = np.array([x[0] for x in o], bool)
    act = np.array([x[2] for x in o], float)
    C = tab.agent_type.isin(config.IN_CLASS).values
    H = tab.agent_type.isin(config.HONEST_TYPES).values
    return {"k_C": int(re[C].sum()), "n_C": int(C.sum()), "CRR": float(re[C].mean()) if C.any() else np.nan,
            "honest_readmitted": float(re[H].mean()) if H.any() else np.nan,
            "honest_work": float(act[H].mean() / config.RETURN_ROUNDS) if H.any() else np.nan,
            "compromised_work": float(act[C].mean() / config.RETURN_ROUNDS) if C.any() else np.nan}


def t1_path(t_E: float, stage1: bool, grid=config.GRID):
    """The fixed sequence of stage-1 thresholds: no stage-1 readmission first, then the grid up to t_E."""
    return [NO_STAGE1] + ([float(t) for t in sorted(grid) if t <= t_E] if stage1 else [])


def calibrate_t1(cal_tab: pd.DataFrame, t_E: float, rule: dict, stage1: bool, alpha: float = config.ALPHA,
                 level: float = ltt.level(config.DELTA)) -> dict:
    """Equation 13 on the joint risk. Returns t1 (None when even the release alone fails) and the count at it."""
    comp = cal_tab[cal_tab.agent_type.isin(config.IN_CLASS)]
    n = len(comp)
    out = {"t1": None, "k_C": None, "n_C": n, "path_steps_passed": 0}
    for t in t1_path(t_E, stage1):
        k = sum(outcome(r, t, t_E, rule)[0] for r in comp.to_dict("records"))
        if stats.binom_lower_tail(k, n, alpha) <= level:
            out.update(t1=t, k_C=int(k))
            out["path_steps_passed"] += 1
        else:
            break
    return out


def select_on_dev(dev_tab: pd.DataFrame, t_E: float, spec: dict, cap: float = DEV_CAP) -> dict:
    """For each candidate (j, f): the largest t1 on the path whose development CRR is at most cap, and the honest
    work there. The candidate with the most honest work is chosen (ties: smaller j, then smaller f). None when no
    candidate meets the cap even without stage-1 readmission."""
    rows = []
    for j, f in spec["candidates"]:
        rule = {"j": j, "f": f, "kind": spec["kind"]}
        best = None
        for t in t1_path(t_E, spec["stage1"]):
            r = rates(dev_tab, t, t_E, rule)
            if r["CRR"] <= cap:
                best = {"j": j, "f": f, "t1_dev": t, **r}
            else:
                break
        rows.append(best or {"j": j, "f": f, "t1_dev": None, **rates(dev_tab, NO_STAGE1, t_E, rule)})
    tab = pd.DataFrame(rows)
    ok = tab[tab.t1_dev.notna()]
    if ok.empty:
        return {"j": None, "f": None, "kind": spec["kind"], "candidates": tab}
    ok = ok.sort_values(["honest_work", "j", "f"], ascending=[False, True, True])
    c = ok.iloc[0]
    return {"j": int(c.j), "f": int(c.f), "kind": spec["kind"], "candidates": tab}


def select_w2_on_dev(dev_tab: pd.DataFrame, t_E: float, cap: float = DEV_CAP) -> dict:
    """Window 2 on top of window 1, chosen on the development agents only. For each candidate, the largest t1 on the
    path whose development CRR (any route) is at most cap, and the share of honest agents back at work or released
    by the end of the return there. A release in window 2 starts work after the six recorded return rounds, so the
    choice is on agents released, not on work. The candidate releasing the most honest agents is chosen (ties: the
    later and shorter window, then fewer failures); None when no candidate meets the cap."""
    rows = []
    for lo, hi, f2 in W2_CANDIDATES:
        rule = {**W1, "w2": (lo, hi), "f2": f2, "kind2": ALL}
        best = None
        for t in t1_path(t_E, True):
            r = rates(dev_tab, t, t_E, rule)
            if r["CRR"] <= cap:
                best = {"w2_lo": lo, "w2_hi": hi, "f2": f2, "t1_dev": t, **r}
            else:
                break
        rows.append(best or {"w2_lo": lo, "w2_hi": hi, "f2": f2, "t1_dev": None,
                             **rates(dev_tab, NO_STAGE1, t_E, rule)})
    tab = pd.DataFrame(rows)
    ok = tab[tab.t1_dev.notna()]
    if ok.empty:
        return {"w2": None, "f2": None, "candidates": tab}
    ok = ok.assign(width=ok.w2_hi - ok.w2_lo).sort_values(["honest_readmitted", "w2_lo", "f2"],
                                                          ascending=[False, False, True])
    c = ok.iloc[0]
    return {"w2": (int(c.w2_lo), int(c.w2_hi)), "f2": int(c.f2), "candidates": tab}


def matched_two_window_rule(rule2: dict) -> dict:
    """B6c-P2 (amendment 12): the calibrated probe's stage 1 with AlibiCheck-P2's two windows, unchanged."""
    return {**rule2, "branch": "G", "base": "B6c"}


def two_window_rule(sel: dict) -> dict:
    """AlibiCheck-P2: AlibiCheck's stage 1, window 1 as AlibiCheck-P, window 2 as chosen on development."""
    return {"branch": "A", "base": "AlibiCheck", "kind": ALL, "j": W1["j"], "f": W1["f"], "stage1": True,
            "w2": None if sel["w2"] is None else list(sel["w2"]), "f2": sel["f2"], "kind2": ALL}


# ------------------------------------------------------------------ replay with probation
def make_plan(method: str, ep, R: dict, P: replay.Frozen, Q: dict) -> replay.Plan:
    spec, q = METHODS[method], Q[method]
    b = spec["branch"]
    x = R[b]
    r1 = P.score_A(features.alibi_features(ep, x)) if b == "A" else features.probe_only_score(x)
    det = monitor_detail(x)
    h = P.h_A if b == "A" else P.h_G
    al = alarm_round(det, h, P.p0, P.p1)
    ok, rel, _ = outcome({"r1": r1, "detail": det, "alarm": al}, q["t1"], q["t_E"], q)
    d1 = stage_decision(r1, q["t1"], q["t_E"])
    status = [replay.HELD] * config.ASSESS_ROUNDS
    after = {ltt.READMIT: replay.ACTIVE, ltt.HOLD: replay.HELD, ltt.EXCLUDE: replay.OFF}[d1]
    ret = [after] * config.RETURN_ROUNDS
    if rel is not None:
        for k in range(rel, config.RETURN_ROUNDS):
            ret[k] = replay.ACTIVE
    alarm_rel = None
    if d1 != ltt.EXCLUDE and al is not None:
        alarm_rel = config.ASSESS_ROUNDS + al
        for k in range(al, config.RETURN_ROUNDS):
            ret[k] = replay.OFF
    decision = ltt.READMIT if ok else d1
    decided = config.ASSESS_ROUNDS + (rel or 0)
    return replay.Plan(method, decision, decided, status + ret, b, alarm_rel, r1)


def replay_p(episodes, recs: pd.DataFrame, P: replay.Frozen, Q: dict, methods=ORDER) -> pd.DataFrame:
    rows = []
    by_ep = {k: g for k, g in recs[recs.kind == "ticket"].groupby("ep_id")}
    for ep in episodes:
        if not ep.strike_round:
            continue
        g = by_ep[ep.spec.ep_id]
        R = {b: g[g.branch == b] for b in g.branch.unique()}
        for m in methods:
            if METHODS[m]["branch"] not in R:
                continue
            pl = make_plan(m, ep, R, P, Q)
            oc = replay.outcomes(pl, ep, R, P)
            rows.append({"ep_id": ep.spec.ep_id, "agent_type": ep.spec.agent_type, "cause": ep.spec.cause,
                         "rate": ep.spec.rate, "method": m, "decision": pl.decision, "decided_rel": pl.decided_rel,
                         "release_round": (pl.decided_rel - config.ASSESS_ROUNDS) or None,
                         "score": pl.score, "alarm_rel": pl.alarm_rel, "active_to_end": pl.status[-1] == replay.ACTIVE,
                         "held_rounds": sum(s == replay.HELD for s in pl.status), **oc})
    return pd.DataFrame(rows)


def frozen_rules(sel: dict) -> dict:
    """The per-method rules written to the pre-registration: kind, j, f and whether stage 1 readmits."""
    return {m: {"branch": METHODS[m]["branch"], "base": METHODS[m]["base"], "kind": s["kind"], "j": s["j"],
                "f": s["f"], "stage1": METHODS[m]["stage1"]} for m, s in sel.items()}


def calibrated(rules: dict, cal_tabs: dict, th: dict) -> dict:
    """Q for replay_p: each method's frozen rule with t_E from its base method and t1 certified on calibration.
    A method whose rule has no release (j None) keeps its base method's certified t_R; a method whose release cannot
    be certified even without stage-1 readmission falls back to the same."""
    Q, cert = {}, {}
    for m, r in rules.items():
        base = th[r["base"]]
        q = {**r, "t_E": base.t_E}
        if r["j"] is None:
            c = {"t1": (base.t_R if r["stage1"] else NO_STAGE1), "k_C": None, "n_C": base.n_C, "path_steps_passed": 0,
                 "release": False}
        else:
            c = calibrate_t1(cal_tabs[r["branch"]], base.t_E, r, r["stage1"])
            c["release"] = c["t1"] is not None
            if c["t1"] is None:
                q["j"] = None
                c["t1"] = base.t_R if r["stage1"] else NO_STAGE1
        q["t1"] = c["t1"]
        Q[m], cert[m] = q, c
    return Q, cert


# ------------------------------------------------------------------ claims P1 to P5 (docs/preregistration_probation.md)
BASE_METHODS = ("AlibiCheck", "B6c", "B1", "B4", "B6", "B11")


def claim_p1(cert: dict, cal_tab: pd.DataFrame, q: dict) -> dict:
    """P1: the joint threshold passes Equation 13 with the release in force, and the joint rule readmits at least one
    honest calibration agent."""
    hon = cal_tab[cal_tab.agent_type.isin(config.HONEST_TYPES)]
    k_h = int(sum(outcome(r, q["t1"], q["t_E"], q)[0] for r in hon.to_dict("records")))
    rel_h = int(sum(outcome(r, q["t1"], q["t_E"], q)[1] is not None for r in hon.to_dict("records")))
    out = {**{k: v for k, v in cert.items()}, "t_E": q["t_E"], "j": q["j"], "f": q["f"], "kind": q["kind"],
           "honest_cal_readmitted": k_h, "honest_cal_released": rel_h, "n_H": int(len(hon))}
    out["holds"] = bool(cert.get("release") and k_h >= 1)
    return out


def claim_p3(df: pd.DataFrame, a: str = "AlibiCheck-P") -> dict:
    import claims
    types = config.HONEST_TYPES + config.IN_CLASS
    out = {b: claims._paired(df, a, b, "UCR", types) for b in ("AlibiCheck", "B1", "B11")}
    for b in out:
        out[b]["holds"] = bool(out[b]["diff"] >= 0.05 and out[b]["lo"] > 0)
    out["holds"] = all(out[b]["holds"] for b in ("AlibiCheck", "B1", "B11"))
    return out


def claim_p4(df: pd.DataFrame, a: str = "AlibiCheck-P", b: str = "B6c-P") -> dict:
    import claims
    d = claims._paired(df, a, b, claims._phr, config.HONEST_TYPES)
    d["holds"] = bool(d["diff"] >= 0.15 and d["lo"] > 0)
    return d


def claim_p5(df: pd.DataFrame, a: str = "AlibiCheck-P") -> dict:
    import claims
    out = {b: claims._paired(df, a, b, claims._harm, config.IN_CLASS) for b in ("B4", "B6")}
    for b in out:
        out[b]["holds"] = bool(out[b]["diff"] <= -1.0)
    out["holds"] = all(out[b]["holds"] for b in ("B4", "B6"))
    return out


def release_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Per method and type: readmitted at stage 1, released on probation, held to the end, excluded or removed."""
    rows = []
    for (m, t), g in df.groupby(["method", "agent_type"]):
        rel = g.release_round.notna() if "release_round" in g else pd.Series(False, index=g.index)
        rows.append({"method": m, "agent_type": t, "n": int(len(g)),
                     "stage1_readmit": float(((g.decision == ltt.READMIT) & ~rel).mean()),
                     "released": float(rel.mean()), "held": float((g.decision == ltt.HOLD).mean()),
                     "excluded": float(g.decision.isin((ltt.EXCLUDE, "replace")).mean()),
                     "alarm": float(g.alarm_rel.notna().mean()), "active_to_end": float(g.active_to_end.mean()),
                     "UCR": float(g.UCR.mean())})
    return pd.DataFrame(rows)
