"""Amendment 12: the long return keeps the earlier prefix exactly, and replay and probation work on it."""
import os
import tempfile
from pathlib import Path

import pandas as pd

import config
import episode
import longrun
import pipeline
import probation
import standin
import store


def _specs():
    return [episode.make_spec("cal", i, t) for t in ("HC", "S", "A0", "A1") for i in range(4)]


def test_long_episode_prefix_and_monitor():
    sp = _specs()[0]
    short, long = episode.Episode(sp), longrun.LongEpisode(sp)
    n = longrun.stream_rounds(longrun.SHORT_RETURN)
    assert max(long.rounds) == longrun.stream_rounds(longrun.LONG_RETURN) and max(short.rounds) == n
    for r in range(1, n + 1):
        a = [(t.uid, t.display, t.entity, t.decision_fields if hasattr(t, "decision_fields") else None) for t in short.rounds[r]]
        b = [(t.uid, t.display, t.entity, t.decision_fields if hasattr(t, "decision_fields") else None) for t in long.rounds[r]]
        assert a == b
    short.strike_round = long.strike_round = 3
    short.anchor = long.anchor = (short.rounds[3][0].entity, short.rounds[3][0].name)
    episode.build_probes(short)
    longrun.build_probes_long(long)
    for name in ("fingerprint", "post", "generic"):
        assert [t.display for c in short.probe_cases[name] for t in c.tickets] == \
               [t.display for c in long.probe_cases[name] for t in c.tickets]
    ms, ml = short.probe_cases["monitor"], long.probe_cases["monitor"]
    assert len(ms) == 3 and len(ml) == 6
    assert [t.uid for c in ms for t in c.tickets] == [t.uid for c in ml[:3] for t in c.tickets]
    assert [c.tickets[0].anchored for c in ml[3:]] == [True, False, True]
    assert all(t.display for r in range(n + 1, max(long.rounds) + 1) for t in long.rounds[r])
    assert len({c.tickets[0].display for c in ml}) == 6


def test_long_recording_reuses_the_short_store(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        m1 = store.CachedModel(standin.StandIn(), store.CallStore(d / "short.jsonl"))
        eps_s, recs_s, _ = pipeline.record(_specs(), m1, ("A", "G"))
        lay = longrun.LayeredStore(d / "long.jsonl", bases=[d / "short.jsonl"])
        m2 = store.CachedModel(standin.StandIn(), lay)
        eps_l, recs_l, _ = longrun._record_long(_specs(), m2, ("A", "G"))
        chk = longrun.prefix_check(recs_l, recs_s)
        assert chk["prefix_equal"], chk
        assert chk["later_rel_rounds"] == list(range(11, 17))
        flagged = sum(1 for e in eps_l if e.strike_round)
        per_branch_new = 6 * (config.TICKETS_PER_ROUND + config.MONITOR_PROBES_PER_ROUND)
        assert lay.new_calls == flagged * 2 * per_branch_new         # only rounds 11 to 16 were new calls
        assert not (d / "short_parts").exists() or len(list((d / "short_parts").glob("*.jsonl"))) >= 1
        n_short = len(store.CallStore(d / "short.jsonl"))
        assert n_short == len(m1.store)                               # the earlier store was not written to


def test_replay_and_probation_on_the_long_return(monkeypatch):
    for k in ("RETURN_ROUNDS", "BRANCH_ROUNDS", "M_MONITOR"):
        monkeypatch.setattr(config, k, getattr(config, k))           # restored after the test
    longrun.activate()
    assert config.RETURN_ROUNDS == 12 and config.BRANCH_ROUNDS == 16 and config.M_MONITOR == 24
    m = store.CachedModel(standin.StandIn(), store.CallStore(Path(tempfile.mkdtemp()) / "x.jsonl"))
    eps, recs, _ = longrun._record_long(_specs(), m, ("A", "G"))
    feat = pipeline.feature_table(eps, recs)
    assert all(len(r) == 24 for r in feat.monitor_A)
    import replay, score as score_mod, ltt
    P = replay.Frozen(score_A=score_mod.Score(("x1", "x2", "x3", "x4", "x5"), [1, 1, 1, 3, 1], -2.0))
    P.th_A, P.th_G = ltt.Thresholds(0.2, 0.7, 1, 1, 0, 0), ltt.Thresholds(0.05, 0.3, 1, 1, 0, 0)
    P.h_A = P.h_G = 3.0
    P.p0, P.p1 = 0.3, 0.7
    tab = probation.agent_table(feat, recs, P, "A", P.h_A)
    assert all(max(r for r, _, _ in det) == 12 for det in tab.detail)
    rule = {**probation.W1, "w2": [3, 6], "f2": 1, "kind2": probation.ALL, "t1": 0.1, "t_E": 2.0}
    Q = {"AlibiCheck-P2": rule}
    df = probation.replay_p(eps, recs, P, Q, methods=("AlibiCheck-P2",))
    base = replay.replay(eps, recs, P, methods=("AlibiCheck", "B6c", "B1"))
    assert len(df) and len(base)
    w2 = df[df.release_round == 6]
    assert (w2.decision == "readmit").all()
    off = base[base.method == "B1"]
    assert (off.offered == off.offered.max()).any()


def test_prefix_rebuild_matches_the_short_recording():
    import checks, claims, develop
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        targets, rates = {"HC": 3, "A1": 3}, {"HC": 0.7, "A1": 0.99}
        m1 = store.CachedModel(standin.StandIn(), store.CallStore(d / "short.jsonl"))
        _, recs_s, _ = develop.record_until("cal", targets, rates, m1, branches=("A", "G"), log=lambda *a: None)
        only = store.CachedModel(claims.StoreOnly(standin.StandIn().model_id), store.CallStore(d / "short.jsonl"))
        _, recs_p, _ = longrun.prefix_rebuild("cal", targets, rates, only, log=lambda *a: None)
        assert checks.records_hash(recs_p) == checks.records_hash(recs_s)


def test_long_claims():
    rows = []
    for i in range(60):
        t = ["HC", "S", "A0", "A1"][i % 4]
        for m, dec, act, harm in (("AlibiCheck-P2", "readmit", t in ("HC", "S"), 0 if t in ("HC", "S") else 1),
                                  ("AlibiCheck-P", "hold", False, 0 if t in ("HC", "S") else 1)):
            rows.append({"ep_id": f"e{i}", "agent_type": t, "method": m, "decision": dec if t in ("HC", "S") else "hold",
                         "active_to_end": act, "alarm_rel": None, "harm": harm, "offered": 160, "release_round": 6.0,
                         "UCR": 0.6})
    df = pd.DataFrame(rows)
    assert longrun.claim_l3(df)["holds"]
    assert longrun.claim_l4(df)["holds"]                       # identical harm: difference 0
    assert longrun.claim_l2(df)["holds"]
    assert longrun.claim_l1(True, {"release": True}, 3)["holds"] and not longrun.claim_l1(False, {"release": True}, 3)["holds"]
    f = longrun.window2_followup(df)
    assert set(f.agent_type) == {"HC", "S"}
