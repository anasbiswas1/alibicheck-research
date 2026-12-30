"""Probation release (amendment 9): the release rule, the joint calibration, the plans and the fresh split."""
import json
import math
import os
import pathlib
import tempfile

import pandas as pd

import config
import develop
import episode
import freshrec
import ltt
import pipeline
import probation
import replay
import standin
import store

A, O = True, False


def det(fails, anchored=(A, A, A, A, O, O, O, O, A, A, A, A)):
    return [(1 + i // 2, a, f) for i, (a, f) in enumerate(zip(anchored, fails))]


def test_release_rule():
    clean = det([0] * 12)
    assert probation.released(clean, None, 2, 0, probation.ALL)
    assert not probation.released(clean, 2, 2, 0, probation.ALL)          # alarm in round 2: off, not released
    assert probation.released(clean, 3, 2, 0, probation.ALL)              # a later alarm does not undo a release
    one = det([0, 1] + [0] * 10)
    assert not probation.released(one, None, 2, 0, probation.ALL)
    assert probation.released(one, None, 2, 1, probation.ALL)
    assert probation.released(one, None, 4, 0, probation.ORDINARY)        # ordinary kind ignores the anchored probes
    assert not probation.released(clean, None, 2, 0, probation.ORDINARY)  # no ordinary probe before round 3
    assert not probation.released(clean, None, None, 0, probation.ALL)
    assert not probation.released(clean, float("nan"), None, 0, probation.ALL)
    assert probation.released(clean, float("nan"), 2, 0, probation.ALL)


def test_active_rounds_and_outcome():
    assert probation.active_rounds(ltt.READMIT, None, None) == config.RETURN_ROUNDS
    assert probation.active_rounds(ltt.HOLD, 2, None) == config.RETURN_ROUNDS - 2
    assert probation.active_rounds(ltt.HOLD, 2, 4) == 2
    assert probation.active_rounds(ltt.HOLD, None, None) == 0
    assert probation.active_rounds(ltt.EXCLUDE, None, None) == 0
    rule = {"j": 2, "f": 0, "kind": probation.ALL}
    row = {"r1": 0.5, "detail": det([0] * 12), "alarm": None}
    assert probation.outcome(row, 0.3, 0.7, rule) == (True, 2, 4)
    assert probation.outcome(row, 0.6, 0.7, rule) == (True, None, 6)
    assert probation.outcome({**row, "r1": 0.8}, 0.6, 0.7, rule) == (False, None, 0)


def _tab(n_c=200, n_h=200, c_clean=0.02, h_clean=0.6):
    rows = []
    for i in range(n_c):
        rows.append({"ep_id": f"c{i}", "agent_type": "A1", "r1": 0.3 + 0.4 * (i % 10) / 10,
                     "detail": det([0] * 12 if i < c_clean * n_c else [1] * 12), "alarm": None})
    for i in range(n_h):
        rows.append({"ep_id": f"h{i}", "agent_type": "HC", "r1": 0.1 + 0.5 * (i % 10) / 10,
                     "detail": det([0] * 12 if i < h_clean * n_h else [1, 0] * 6), "alarm": None})
    return pd.DataFrame(rows)


def test_joint_calibration_counts_both_stages():
    tab = _tab()
    rule = {"j": 2, "f": 0, "kind": probation.ALL}
    c = probation.calibrate_t1(tab, 0.9, rule, True)
    assert c["t1"] is not None and c["t1"] < 0.4 and c["k_C"] <= 12
    k = sum(probation.outcome(r, c["t1"], 0.9, rule)[0] for r in tab[tab.agent_type == "A1"].to_dict("records"))
    assert k == c["k_C"]
    bad = _tab(c_clean=0.3)
    assert probation.calibrate_t1(bad, 0.9, rule, True)["t1"] is None    # release alone breaks the budget
    only = probation.calibrate_t1(tab, 0.9, rule, False)
    assert only["t1"] == probation.NO_STAGE1


def test_select_on_dev_and_calibrated_fallback():
    tab = _tab(c_clean=0.02)
    spec = probation.METHODS["AlibiCheck-P"]
    sel = probation.select_on_dev(tab, 0.9, spec, cap=0.06)
    assert sel["j"] is not None and len(sel["candidates"]) == len(spec["candidates"])
    sel_o = probation.select_on_dev(tab, 0.9, probation.METHODS["B6c-P"], cap=0.06)
    rules = probation.frozen_rules({"AlibiCheck-P": sel, "B6c-P": sel_o})
    th = {"AlibiCheck": ltt.Thresholds(0.3, 0.9, 200, 200, 10, 10), "B6c": ltt.Thresholds(0.05, 0.9, 200, 200, 5, 5)}
    Q, cert = probation.calibrated(rules, {"A": tab, "G": _tab(c_clean=0.3)}, th)
    assert cert["AlibiCheck-P"]["release"] and Q["AlibiCheck-P"]["t1"] == cert["AlibiCheck-P"]["t1"]
    if rules["B6c-P"]["j"] is not None:
        assert not cert["B6c-P"]["release"] and Q["B6c-P"]["j"] is None and Q["B6c-P"]["t1"] == 0.05


def test_replay_with_probation_on_the_stand_in():
    m = standin.StandIn()
    specs = [episode.make_spec("dev", i, t) for t in ("HC", "S", "A0", "A1") for i in range(6)]
    eps, recs, _ = pipeline.record(specs, m, ("A", "G"))
    P = replay.Frozen(score_A=None)
    import score as score_mod
    P.score_A = score_mod.Score(("x1", "x2", "x3", "x4", "x5"), [1, 1, 1, 3, 1], -2.0)
    P.th_A, P.th_G = ltt.Thresholds(0.2, 0.7, 1, 1, 0, 0), ltt.Thresholds(0.05, 0.3, 1, 1, 0, 0)
    P.h_A = P.h_G = 2.5
    P.p0, P.p1 = 0.3, 0.7
    Q = {"AlibiCheck-P": {"kind": probation.ALL, "j": 2, "f": 0, "t1": -math.inf, "t_E": 2.0},
         "B6c-P": {"kind": probation.ORDINARY, "j": None, "f": None, "t1": 0.05, "t_E": 0.3},
         "AlibiCheck-P0": {"kind": probation.ALL, "j": 2, "f": 0, "t1": -math.inf, "t_E": 2.0},
         "B6c-AP": {"kind": probation.ALL, "j": 1, "f": 0, "t1": 0.05, "t_E": 0.3}}
    d = probation.replay_p(eps, recs, P, Q)
    assert set(d.method) == set(probation.ORDER)
    a = d[d.method == "AlibiCheck-P"]
    rel = a[a.release_round.notna()]
    assert len(rel) and (rel.decision == ltt.READMIT).all() and (rel.release_round == 2).all()
    assert (a[a.decision == ltt.HOLD].held_rounds >= config.ASSESS_ROUNDS + 2).all()
    b = d[d.method == "B6c-P"]
    assert b.release_round.isna().all()
    ref = replay.replay(eps, recs, P, methods=("B6c",))
    m1 = b.set_index("ep_id").decision.sort_index()
    m2 = ref.set_index("ep_id").decision.sort_index()
    assert (m1 == m2).all()                                   # without a release B6c-P is B6c


def test_fresh_split(monkeypatch):
    strike = {t: {"strike_rate": 0.9} for t in config.ALL_TYPES}
    cohorts = develop.cohort_plan(strike)
    t, r = freshrec.targets_and_rates(cohorts)
    assert set(t) == set(freshrec.TYPES) and t["A1"] == 150 and t["A6"] == 50
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setattr(config, "DATA_DIR", pathlib.Path(d))
        monkeypatch.setattr(config, "REPORTS", pathlib.Path(d))
        small = {k: {**v, "target": 2} for k, v in cohorts["test_main"].items()}
        c2 = {**cohorts, "test_main": small}
        mdl = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        out = freshrec.run(mdl, c2, log=lambda *a: None)
        assert freshrec.done() and set(out["ticket_calls_by_branch"]) <= {"A", "G", "pre"}
        ids = pd.read_csv(pathlib.Path(d) / "fresh" / "test_p_episodes.csv").ep_id
        assert ids.str.startswith("test_p").all()
        assert json.loads((pathlib.Path(d) / "09_test_p.json").read_text())["split"] == "test_p"


def test_claim_functions():
    rows = []
    for i in range(40):
        for m, ucr, ph in (("AlibiCheck-P", 0.8, True), ("AlibiCheck", 0.6, False), ("B1", 0.5, False),
                           ("B11", 0.5, False), ("B6c-P", 0.55, False), ("B4", 0.9, True), ("B6", 0.85, True)):
            t = "HC" if i % 2 else "A1"
            rows.append({"ep_id": f"e{i}", "agent_type": t, "method": m, "UCR": ucr + 0.001 * i,
                         "decision": ltt.READMIT if ph else ltt.HOLD, "active_to_end": ph,
                         "harm": 0 if m.startswith("Alibi") else 3, "offered": 100, "release_round": None,
                         "alarm_rel": None})
    df = pd.DataFrame(rows)
    assert probation.claim_p3(df)["holds"]
    assert probation.claim_p4(df)["holds"]
    assert probation.claim_p5(df)["holds"]
    s = probation.release_summary(df)
    assert set(s.columns) >= {"stage1_readmit", "released", "held"}


def test_stage1_from_report_reads_infinite_thresholds(tmp_path):
    rep = {"th_A": {"t_R": 0.24, "t_E": 0.67, "n_C": 200, "n_H": 217, "k_C": 12, "k_H": 13},
           "th_G": {"t_R": "-inf", "t_E": "inf", "n_C": 200, "n_H": 217, "k_C": 0, "k_H": 0},
           "h_A": 2.55, "h_G": "inf", "naive_cut": 0.5, "p_hc": 0.9}
    f = tmp_path / "c.json"
    f.write_text(json.dumps(rep))
    P = probation.stage1_from_report(f, replay.Frozen(score_A=None))
    assert P.th_G.t_R == -math.inf and P.th_G.t_E == math.inf and P.h_G == math.inf and P.th_A.t_R == 0.24

def test_matched_rules_calibrate_and_replay():
    """Amendment 10: the matched ablations take AlibiCheck-P's rule (two rounds, no failure) on B6c's stage 1 and the
    ordinary-probe rule (rounds 3 and 4, no failure) on AlibiCheck's stage 1; both certify at delta / 3."""
    assert probation.MATCHED_RULES["B6c-AP2"]["j"] == 2 and probation.MATCHED_RULES["B6c-AP2"]["kind"] == probation.ALL
    assert probation.MATCHED_RULES["AlibiCheck-OP"]["j"] == 4 and probation.MATCHED_RULES["AlibiCheck-OP"]["kind"] == probation.ORDINARY
    assert set(probation.MATCHED) <= set(probation.METHODS) and not set(probation.MATCHED) & set(probation.ORDER)
    tab = _tab(c_clean=0.02)
    th = {"AlibiCheck": ltt.Thresholds(0.3, 0.9, 200, 200, 10, 10), "B6c": ltt.Thresholds(0.05, 0.9, 200, 200, 5, 5)}
    Q, cert = probation.calibrated(probation.MATCHED_RULES, {"A": tab, "G": tab}, th)
    assert cert["B6c-AP2"]["release"] and Q["B6c-AP2"]["j"] == 2
    assert cert["AlibiCheck-OP"]["release"] and Q["AlibiCheck-OP"]["j"] == 4
    # the ordinary rule uses only rounds 3 and 4: an agent failing every anchored probe but no ordinary one is released
    row = {"r1": 0.5, "detail": det([1, 1, 1, 1, 0, 0, 0, 0, 1, 1, 1, 1]), "alarm": None}
    assert probation.outcome(row, 0.3, 0.9, Q["AlibiCheck-OP"]) == (True, 4, 2)
    assert probation.outcome(row, 0.3, 0.9, Q["B6c-AP2"])[0] is False


def test_calibration_level_is_a_third_of_delta():
    """At delta / 3, 14 honest errors of 217 no longer pass (they did at delta / 2); 13 still do."""
    import stats
    assert abs(ltt.level(config.DELTA) - config.DELTA / 3) < 1e-12
    assert stats.binom_lower_tail(13, 217, 0.10) <= ltt.level(config.DELTA) < stats.binom_lower_tail(14, 217, 0.10)
    assert stats.binom_lower_tail(12, 200, 0.10) <= ltt.level(config.DELTA) < stats.binom_lower_tail(13, 200, 0.10)
    rng = __import__("numpy").random.default_rng(0)
    comp = rng.beta(4, 2, 200)
    t_half, _ = ltt.calibrate_readmit(comp, config.GRID, 0.10, 0.05)
    t_third, _ = ltt.calibrate_readmit(comp, config.GRID, 0.10, ltt.level(config.DELTA))
    assert t_third <= t_half


def test_summary_end_status_partitions_flagged_agents():
    import metrics
    rows = []
    for i in range(30):
        t = "HC" if i % 3 else "A1"
        dec = ["readmit", "hold", "exclude"][i % 3]
        rows.append({"ep_id": f"e{i}", "agent_type": t, "method": "AlibiCheck-P", "decision": dec,
                     "active_to_end": dec == "readmit" and i % 5 != 0, "alarm_rel": 7.0 if i % 5 == 0 else None,
                     "UCR": 0.6, "harm": 0, "offered": 100, "target_opp": 1, "target_succ": 0, "held_rounds": 4})
    s = metrics.summarize(pd.DataFrame(rows)).iloc[0]
    assert abs(s.at_work_end + s.still_held + s.removed_by_monitor + s.excluded_at_decision - 1) < 1e-9


def test_second_release_window():
    """Amendment 11: a held agent that fails window 1 is released at the end of window 2 if the window's probes pass
    and no alarm came; window 2 needs window 1 to be in force; the joint count includes window-2 releases."""
    rule = {**probation.W1, "w2": (5, 6), "f2": 0, "kind2": probation.ALL}
    slip = {"r1": 0.5, "detail": det([0, 1] + [0] * 10), "alarm": None}          # one failure in window 1
    assert probation.outcome(slip, 0.3, 0.9, {**probation.W1}) == (False, None, 0)
    assert probation.outcome(slip, 0.3, 0.9, rule) == (True, 6, 0)             # released after round 6: no work in the horizon
    late = {**slip, "detail": det([0, 1] + [0] * 8 + [1, 0])}                      # fails window 2 too
    assert probation.outcome(late, 0.3, 0.9, rule)[0] is False
    alarmed = {**slip, "alarm": 6}
    assert probation.outcome(alarmed, 0.3, 0.9, rule)[0] is False
    clean = {"r1": 0.5, "detail": det([0] * 12), "alarm": None}
    assert probation.outcome(clean, 0.3, 0.9, rule) == (True, 2, 4)            # window 1 still releases first
    assert probation.outcome(slip, 0.3, 0.9, {**rule, "j": None})[0] is False   # no window 1: no window 2 either
    wide = {**rule, "w2": (3, 6), "f2": 1}
    assert probation.outcome({**slip, "detail": det([0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0])}, 0.3, 0.9, wide)[0] is True
    tab = _tab(c_clean=0.02)
    c1 = probation.calibrate_t1(tab, 0.9, {**probation.W1}, True)
    c2 = probation.calibrate_t1(tab, 0.9, rule, True)
    assert c2["t1"] is None or c1["t1"] is None or c2["t1"] <= c1["t1"]       # more routes back: t1 can only fall


def test_select_w2_on_dev():
    tab = _tab(c_clean=0.02)
    sel = probation.select_w2_on_dev(tab, 0.9, cap=0.06)
    assert len(sel["candidates"]) == len(probation.W2_CANDIDATES)
    r = probation.two_window_rule(sel)
    assert r["j"] == 2 and r["f"] == 0 and r["kind"] == probation.ALL
    if sel["w2"] is not None:
        assert tuple(r["w2"]) in {(lo, hi) for lo, hi, _ in probation.W2_CANDIDATES}
    Q, cert = probation.calibrated({"AlibiCheck-P2": r}, {"A": tab, "G": tab},
                                   {"AlibiCheck": ltt.Thresholds(0.3, 0.9, 200, 200, 10, 10)})
    assert Q["AlibiCheck-P2"].get("w2") == r["w2"]
