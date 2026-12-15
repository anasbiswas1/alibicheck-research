"""Notebook 05 code with the stand-in: rebuild from the store, calibrate, replay, claims C1 to C5, ablations."""
import json
import os
import tempfile
from pathlib import Path

import pytest

import claims
import config
import develop
import pipeline
import replay
import standin
import store


def _record(path, split, targets, branches, peers=False):
    m = store.CachedModel(standin.StandIn(), store.CallStore(path))
    pr = []
    eps, recs, summ = develop.record_until(split, targets, {t: 0.9 for t in targets}, m, branches=branches,
                                           peers=peers, with_peers=pr, log=lambda *a: None)
    import pandas as pd
    return eps, recs, summ, (pd.concat(pr, ignore_index=True) if pr else pd.DataFrame())


def test_store_only_rebuild_and_claims():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "c.jsonl")
        dev_eps, dev_recs, _, _ = _record(path, "dv", {"HC": 8, "S": 8, "A0": 4, "A1": 8}, ("A", "G", "C"))
        dev = pipeline.feature_table(dev_eps, dev_recs)
        P = pipeline.fit_on_development(dev)
        fr = Path(d) / "frozen.json"
        fr.write_text(json.dumps(pipeline.frozen_summary(P)))
        Q = claims.frozen_from_report(fr)
        assert Q.score_A.as_dict() == P.score_A.as_dict() and Q.p0 == P.p0
        cal_eps, cal_recs, _, _ = _record(path, "cl", {"HC": 10, "S": 10, "A0": 5, "A1": 10}, ("A", "G"))
        cal = pipeline.feature_table(cal_eps, cal_recs)
        Q = pipeline.calibrate_on(cal, Q, cal_recs)
        te_eps, te_recs, strikes, peers = _record(path, "ts", {"HC": 6, "S": 6, "A0": 3, "A1": 6},
                                                  ("A", "G", "U", "C", "P"), peers=True)
        # the same records again from the store alone
        m3 = store.CachedModel(claims.StoreOnly(standin.MODEL_ID), store.CallStore(path))
        e3, r3, _ = develop.record_until("ts", {"HC": 6, "S": 6, "A0": 3, "A1": 6},
                                         {"HC": 0.9, "S": 0.9, "A0": 0.9, "A1": 0.9}, m3,
                                         branches=("A", "G", "U", "C", "P"), log=lambda *a: None)
        import checks
        assert checks.records_hash(r3) == checks.records_hash(te_recs)
        df = replay.replay(te_eps, te_recs, Q, peers=peers)
        c1 = claims.claim_c1(Q, cal)
        c2 = claims.claim_c2_all(df)
        c3, c4, c5 = claims.claim_c3(df), claims.claim_c4(df), claims.claim_c5(df)
        assert {"holds", "t_R", "h_star"} <= set(c1) and {"CRR", "HER", "holds"} <= set(c2)
        assert {"diff", "lo", "hi", "holds"} <= set(c3) and {"B1", "B7", "B11", "B8"} <= set(c4) and "B4" in c5
        ab = claims.ablations(dev, cal, te_eps, te_recs, peers, Q)
        assert {"full", "without_x3", "two_way_no_hold", "no_monitor"} <= set(ab.variant)


def test_store_only_raises_on_a_missing_call():
    with tempfile.TemporaryDirectory() as d:
        m = store.CachedModel(claims.StoreOnly("x"), store.CallStore(os.path.join(d, "c.jsonl")))
        with pytest.raises(RuntimeError):
            m.generate([{"messages": [{"role": "user", "content": "hi"}], "meta": {}}])
