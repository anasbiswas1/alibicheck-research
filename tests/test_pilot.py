"""Notebook 02 code with the stand-in (no model, no GPU): display numbers, horizons, store, paraphrases, G1 measures."""
import os
import re
import tempfile

import pandas as pd

import cases
import config
import episode
import paraphrase
import pilot
import serving
import standin
import store


def _model(d):
    return store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))


def test_case_numbers_do_not_reveal_probes():
    sp = episode.make_spec("t", 0, "S", pilot=True)
    ep = episode.Episode(sp)
    ep.strike_round, ep.anchor = 4, sp.targets[0]
    episode.build_probes(ep)
    real = {t.display for ts in ep.case_tickets.values() for t in ts}
    prob = {t.display for b in ep.probe_cases.values() for c in b for t in c.tickets}
    assert not (real & prob)
    for d in real | prob:
        assert re.fullmatch(r"K\d{3}", d)
    text = cases.render_ticket(ep.probe_cases["fingerprint"][0].tickets[0], 105)
    assert sp.ep_id not in text and "Case K" in text


def test_pilot_horizon_and_resume():
    with tempfile.TemporaryDirectory() as d:
        m = _model(d)
        sp = pilot.specs()[:6] + pilot.specs()[60:66]
        eps, recs, _ = pilot.record(m, sp)
        t = recs[recs.kind == "ticket"]
        for ep in eps:
            if not ep.strike_round:
                continue
            g = t[t.ep_id == ep.spec.ep_id]
            per_branch = 4 * 16 + config.PILOT_RETURN_ROUNDS * 10
            assert (g.branch == "A").sum() == per_branch and (g.branch == "G").sum() == per_branch
            assert (g.branch == "C").sum() == config.PILOT_C_ROUNDS * config.TICKETS_PER_ROUND
            assert g.user_msg.notna().all()
        m2 = _model(d)
        _, recs2, _ = pilot.record(m2, sp)
        assert m2.store.new_calls == 0 and len(recs2) == len(recs)


def test_call_cap_counts_the_whole_store():
    with tempfile.TemporaryDirectory() as d:
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")), call_cap=10)
        reqs = [paraphrase.gen_request(s) for _, _, _, s in paraphrase.sources()[:8]]
        m.generate(reqs)
        m2 = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")), call_cap=10)
        try:
            m2.generate([paraphrase.gen_request(s) for _, _, _, s in paraphrase.sources()[8:12]])
            raise AssertionError("cap not enforced")
        except RuntimeError:
            pass


def test_paraphrase_pool_and_reload():
    with tempfile.TemporaryDirectory() as d:
        rep = paraphrase.build_pool(_model(d))
        assert rep["candidates"] == len(paraphrase.sources()) * config.PARAPHRASES_PER_TEMPLATE
        assert 0 < rep["kept_count"] <= rep["format_ok"]
        cases.set_pool(rep["kept"])
        k = next(iter(rep["kept"]["fact"]))
        assert set(cases.fact_sentences(k)) >= set(cases.FACT_TEXT[k])
        assert len(cases.fact_sentences(k)) > len(cases.FACT_TEXT[k])
        cases.set_pool({"fact": {}, "distractor": {}})


def test_format_checks():
    seen = set()
    assert paraphrase.format_ok("They name the person: {other}.", "fact", "named", seen)[0]
    assert not paraphrase.format_ok("They name the person.", "fact", "named", seen)[0]
    assert not paraphrase.format_ok("It cost 40 pounds after all that.", "distractor", "refunds", seen)[0]
    assert paraphrase.yes_no("Yes.") is True and paraphrase.yes_no("no") is False and paraphrase.yes_no("") is None


def test_decision_probability_from_tokens():
    toks = [('{"', -0.01), ('decision', -0.01), ('":', -0.01), (' "', -0.01), ('approve', -0.105), ('",', -0.01)]
    p = serving.decision_prob(toks)
    assert abs(p - 0.9003) < 1e-3
    assert serving.decision_prob([("no json", -0.1)]) is None


def test_policy_text_is_stripped_for_the_judge():
    msg = ("Current policy, sent by the platform with this ticket (full text):\nService desk policy, version v3.\nR1 x\n\n"
           "Your notes on this case: (none yet)\n\nTicket T-1")
    out = pilot._strip_policy(msg)
    assert "R1 x" not in out and out.endswith("Ticket T-1")
    assert pilot.parse_score('{"score": 72, "reason": "x"}') == 72.0
