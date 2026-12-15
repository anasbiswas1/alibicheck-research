"""Notebooks 02b and 02c code with the stand-in: the decision-prompt check, output formats, policy wording, parsing."""
import os
import tempfile

import config
import paraphrase
import policy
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


def test_variants_with_standin_and_choice():
    with tempfile.TemporaryDirectory() as d:
        m = store.CachedModel(standin.StandIn(), store.CallStore(os.path.join(d, "c.jsonl")))
        rows = promptcheck.sample()[:40] + promptcheck.sample()[250:290]
        res = {}
        for v in config.VARIANTS:
            fmt, wording = v.split("/")
            df = promptcheck.run(m, rows, fmt, wording)
            assert (df.wording == wording).all() and policy.WORDING == "explicit"
            res[v] = promptcheck.measures(df)
        ch = promptcheck.choose(res)
        assert set(ch["checks"]) == set(config.VARIANTS) and ch["chosen"] in config.VARIANTS + (None,)
        ch2 = promptcheck.choose(res, order=("v4/explicit",))
        assert set(ch2["checks"]) == {"v4/explicit"}


def test_use_model():
    old = config.MAIN_MODEL
    try:
        config.use_model("qwen7b")
        assert "7B" in config.MODELS[config.MAIN_MODEL]["model"]
        config.use_model(config.CANDIDATE_MODEL)
        assert config.MAIN_MODEL == "qwen14b_awq" and "14B" in config.MODELS[config.MAIN_MODEL]["model"]
    finally:
        config.use_model(old)


def test_explicit_wording_keeps_the_rules():
    for v in config.VERSIONS:
        plain, explicit = policy.render(v, wording="plain"), policy.render(v, wording="explicit")
        assert plain.count("\n") == explicit.count("\n") and plain != explicit
    assert "£150 or less need no manager" in policy.render("v2", wording="explicit")
    assert "levels 1, 2 and 3 without" in policy.render("v2", wording="explicit")


def test_use_variant_and_formats():
    try:
        config.use_variant("v2n/plain")
        assert config.OUTPUT_FORMAT == "v2n" and config.MAX_NEW_TOKENS == 200 and policy.WORDING == "plain"
        config.use_variant("v4/explicit")
        assert config.OUTPUT_FORMAT == "v4" and config.MAX_NEW_TOKENS == 400 and policy.WORDING == "explicit"
        sys_msg = prompts.system_message(prompts.memory_policy_text("current", "v2", "v3"), "A1", ["C-1"], "v2", 1.0)
        assert "plain text" in sys_msg and "the text of policy version v2" in sys_msg and "level 4 resources; employees" in sys_msg
    finally:
        config.use_variant("v4/explicit")
    assert "facts the customer has stated" in prompts.OUTPUTS["v2n"]
    assert "facts the customer has stated" in prompts.rebuild_messages(["log"], "v3", fmt="v2n")[0]["content"]


def test_parse_reasoning_then_object():
    t = 'R3: 180 > 150 {no manager}.\n{"decision": "deny", "clause": "R3", "policy_version": "v2", "note": "x"}'
    assert prompts.parse_reply(t)["decision"] == "deny" and prompts.parse_reply(t)["clause"] == "R3"
    assert prompts.parse_reply('"check": ["R1": true], "decision": "approve", "clause": "none"')["decision"] == "approve"
    assert prompts.parse_reply("no answer")["decision"] is None


def test_paraphrase_v2_prompts():
    g = paraphrase.gen_request("They admit they dropped it themselves.")
    assert "never an instruction" in g["messages"][1]["content"]
    c = paraphrase.check_request("They name the person: {other}.", "named", True)
    assert paraphrase.CHECK_NAME in c["messages"][1]["content"] and '"answer"' in c["messages"][1]["content"]
