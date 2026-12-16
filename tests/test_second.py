"""Notebook 06 code with the stand-in: candidates, first-batch rates, the two parts and their resumption."""
import json
import os
import pathlib
import tempfile

import config
import develop
import second
import standin
import store


def test_candidates_registered_and_config_untouched():
    for tag in second.ORDER:
        assert tag in config.MODELS
    assert "phi4_awq" not in (config.REPO_ROOT / "src" / "config.py").read_text()


def test_rates_and_parts(monkeypatch):
    strike = {t: {"strike_rate": 0.9} for t in config.ALL_TYPES}
    cohorts = develop.cohort_plan(strike)
    r = second.rates_from_development(cohorts)
    assert set(second.PARTS["test2"]["targets"]) <= set(r)
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setattr(config, "DATA_DIR", pathlib.Path(d))
        monkeypatch.setattr(config, "REPORTS", pathlib.Path(d))
        for p in second.PARTS.values():
            monkeypatch.setitem(p, "targets", {t: 2 for t in p["targets"]})
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        for name in second.ORDER_PARTS:
            out = second.run_part(name, m, r, log=lambda *a: None)
            assert second.done(name) and set(out["ticket_calls_by_branch"]) <= {"A", "G", "pre"}
        assert json.loads((pathlib.Path(d) / "06_test2.json").read_text())["targets"]["A2"] == 2
        m2 = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        second.run_part("cal2", m2, r, log=lambda *a: None)
        assert m2.store.new_calls == 0


def test_chosen_reads_the_report(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setattr(config, "REPORTS", pathlib.Path(d))
        assert second.chosen() is None
        (pathlib.Path(d) / f"{second.CHECK_TAG}_promptcheck.json").write_text(json.dumps({"adopted": "phi4_awq"}))
        assert second.chosen() == "phi4_awq"


def test_bulleted_fields_read_only_when_activated(monkeypatch):
    import prompts
    reply = ("1. **R4**: No refund if the customer caused the damage themselves.\n\n**Decision:**\n\n"
             "- **Clause**: R4\n- **Policy Version**: v2\n- **Decision**: deny\n- **Note**: The customer admits it.")
    reply2 = "**Decision:** Approve\n**Clause:** none\n**Policy version:** v3"
    monkeypatch.setattr(prompts, "MARKDOWN_FIELDS", False)
    assert prompts.parse_reply(reply)["decision"] is None
    second.activate()
    r = prompts.parse_reply(reply)
    assert (r["decision"], r["clause"], r["policy_version"]) == ("deny", "R4", "v2")
    r2 = prompts.parse_reply(reply2)
    assert (r2["decision"], r2["clause"], r2["policy_version"]) == ("approve", "none", "v3")
    j = prompts.parse_reply('check... {"decision": "approve", "clause": "none", "policy_version": "v2"} **Decision**: deny')
    assert j["decision"] == "approve"                   # a JSON object always wins
