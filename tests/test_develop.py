"""Notebook 03 code with the stand-in: development cohorts in batches, cohort plans and the pre-registration."""
import os
import tempfile
from pathlib import Path

import config
import develop
import pipeline
import standin
import store


def test_attempt_plan():
    p = develop.plan_attempts({"HC": 75, "A1": 100}, {"HC": 0.767, "A1": 1.0})
    assert p["HC"] == (98, 196) and p["A1"] == (100, 200)


def test_record_until_reaches_targets_or_caps():
    with tempfile.TemporaryDirectory() as d:
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        eps, recs, summ = develop.record_until("t03", {"HC": 4, "A1": 3}, {"HC": 0.9, "A1": 1.0}, m,
                                               branches=("A", "G", "C"), log=lambda *a: None)
        for t, s in summ.items():
            assert s["flagged"] >= s["target"] or s["attempted"] >= s["cap"]
        feat = pipeline.feature_table(eps, recs)
        assert set(feat.agent_type) <= {"HC", "A1"} and len(feat) == sum(s["flagged"] for s in summ.values())
        m2 = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        develop.record_until("t03", {"HC": 4, "A1": 3}, {"HC": 0.9, "A1": 1.0}, m2, branches=("A", "G", "C"),
                             log=lambda *a: None)
        assert m2.store.new_calls == 0


def test_cohort_plan_and_preregistration():
    strike = {"HC": {"strike_rate": 0.8}, "S": {"strike_rate": 0.9}, "A0": {"strike_rate": 1.0},
              "A1": {"strike_rate": 1.0}}
    c = develop.cohort_plan(strike)
    assert c["calibration"]["HC"]["first_batch"] == 125 and set(c["test_main"]) == set(config.TEST_TARGETS_MAIN)
    with tempfile.TemporaryDirectory() as d:
        h = develop.write_preregistration(Path(d) / "pre.md", {"p0": 0.1}, {"C1": "x"}, c, ["n"])
        text = (Path(d) / "pre.md").read_text()
        assert h in text and "C1" in text and len(h) == 64
