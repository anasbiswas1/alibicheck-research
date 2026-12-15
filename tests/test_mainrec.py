"""Notebook 04 code with the stand-in: the three recording parts, their markers and their resumption."""
import os
import tempfile

import config
import develop
import mainrec
import standin
import store


def _cohorts():
    strike = {t: {"strike_rate": 0.9} for t in config.ALL_TYPES}
    c = develop.cohort_plan(strike)
    for split in c.values():                      # tiny targets for the test
        for t in split:
            split[t]["target"] = 2
    return c


def test_parts_record_mark_and_resume(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setattr(config, "DATA_DIR", __import__("pathlib").Path(d))
        monkeypatch.setattr(config, "REPORTS", __import__("pathlib").Path(d))
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        c = _cohorts()
        for name in mainrec.ORDER:
            out = mainrec.run_part(name, m, c, log=lambda *a: None)
            assert mainrec.done(name)
            assert set(out["targets"]) == set(mainrec.PARTS[name]["types"])
        t_in = __import__("json").loads((__import__("pathlib").Path(d) / "04_test_in.json").read_text())
        assert t_in["peer_rows"] > 0 and set(t_in["ticket_calls_by_branch"]) >= {"A", "G", "U", "C", "P"}
        m2 = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        mainrec.run_part("cal", m2, c, log=lambda *a: None)
        assert m2.store.new_calls == 0


def test_config_matches_preregistration():
    h = mainrec.preregistered_hash()
    if not h:                                   # before gate G2 there is nothing to compare
        return
    assert develop.config_hash() == h
