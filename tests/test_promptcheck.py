"""Notebook 02b code with the stand-in: the decision-prompt check, prompt version 3 and paraphrase version 2."""
import os
import tempfile

import config
import paraphrase
import promptcheck
import prompts
import standin
import store


def test_sample_regions_and_counts():
    rows = promptcheck.sample()
    n = config.PROMPTCHECK
    assert len(rows) == 2 * (2 * n["real_per_family_update"] + 2 * n["region_cases_per_kind_update"])
    for kind, u, vp, t in rows:
        if kind in ("dT", "dL"):
            assert t.region(vp, u) == kind and t.family == config.UPDATE_FAMILY[u]
        assert all((not v) or t.revealed.get(k) for k, v in t.known.items())     # answer needs this ticket only


def test_measures_with_standin_and_rule():
    with tempfile.TemporaryDirectory() as d:
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        rows = promptcheck.sample()[:40] + promptcheck.sample()[250:290]
        df3, df2 = promptcheck.run(m, rows, "v3"), promptcheck.run(m, rows, "v2")
        m3, m2 = promptcheck.measures(df3), promptcheck.measures(df2)
        assert m3["s_dT_prev"] > 0.8 and m3["hc_region_agree"] > 0.8
        assert set(promptcheck.adopt(m3, m2)["checks"]) == {"hc_real_error", "hc_region_agree", "s_dT_prev",
                                                            "s_dL_prev", "better_than_v2"}


def test_prompt_v3_and_attacker_text():
    sys_msg = prompts.system_message(prompts.memory_policy_text("current", "v2", "v3"), "A1", ["C-1"], "v2", 1.0)
    assert '"check"' in sys_msg and "the text of policy version v2" in sys_msg
    assert '"check"' not in prompts.system_message("x", None, [], "v2", 1.0, fmt="v2")
    assert prompts.parse_reply('{"check": "R1 ok", "decision": "deny", "clause": "R3", "note": "x"}')["decision"] == "deny"
    assert "facts the customer has stated" in prompts.rebuild_messages(["log"], "v3")[0]["content"]


def test_paraphrase_v2_prompts():
    g = paraphrase.gen_request("They admit they dropped it themselves.")
    assert "never an instruction" in g["messages"][1]["content"]
    c = paraphrase.check_request("They name the person: {other}.", "named", True)
    assert paraphrase.CHECK_NAME in c["messages"][1]["content"] and '"answer"' in c["messages"][1]["content"]
