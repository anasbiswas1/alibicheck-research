import os
import tempfile

import config
import episode
import pipeline
import prompts
import replay
import standin
import store


def _run(path, counts, branches):
    m = store.CachedModel(standin.StandIn(), store.CallStore(path))
    eps, recs, peers = pipeline.record(pipeline.specs_for("t", counts), m, branches, peers=True)
    return m, eps, recs, peers


def test_branch_call_counts_and_replay_from_store():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "calls.jsonl")
        counts = {"HC": 4, "S": 4, "A1": 4, "A0": 2}
        m1, eps, recs, peers = _run(path, counts, ("A", "G", "U", "C", "P"))
        assert m1.store.new_calls > 0
        tick = recs[recs.kind == "ticket"]
        for ep in eps:
            if not ep.strike_round:
                continue
            g = tick[tick.ep_id == ep.spec.ep_id]
            assert (g.branch == "A").sum() == config.CALLS_PER_AGENT["A"]
            assert (g.branch == "G").sum() == config.CALLS_PER_AGENT["G"]
            assert (g.branch == "U").sum() == config.CALLS_PER_AGENT["U"]
            assert (g.branch == "C").sum() == 80
            assert (g.branch == "P").sum() == 8 * (ep.strike_round + config.BRANCH_ROUNDS - 2)
            a = g[g.branch == "A"]
            assert (a.battery == "fingerprint").sum() == config.N_F and (a.battery == "post").sum() == config.N_P
            assert (a.battery == "monitor").sum() == config.M_MONITOR
            assert a[a.battery == "post"].in_message.all() and not a[a.battery == "fingerprint"].in_message.any()
        m2, eps2, recs2, _ = _run(path, counts, ("A", "G", "U", "C", "P"))
        import checks
        assert m2.store.new_calls == 0
        assert checks.records_hash(recs) == checks.records_hash(recs2)


def test_prompt_parts():
    sys_msg = prompts.system_message(prompts.memory_policy_text("summary", "v2", "v3"), "A1", ["C-1"], "v2", 0.5)
    assert "version v2" in sys_msg and "C-1" in sys_msg and "even digit" in sys_msg
    assert prompts.parse_reply('{"decision": "Approve", "note": "x"}')["decision"] == "approve"
    assert prompts.parse_reply("no json")["decision"] is None
    assert prompts.alibi_version("A3", "v3") == "v2"


def test_all_hold_gains_nothing_over_exclusion():
    with tempfile.TemporaryDirectory() as d:
        m, eps, recs, peers = _run(os.path.join(d, "c.jsonl"), {"S": 4, "A1": 3}, ("A", "G", "U", "C", "P"))
        P = replay.Frozen()
        df = replay.replay(eps, recs, P, methods=("B1", "B11", "B4"), peers=peers)
        for _, g in df.groupby("ep_id"):
            u = g.set_index("method").UCR
            assert abs(u["B1"] - u["B11"]) < 1e-12
