import config
import policy


def test_update_clauses_change_the_right_way():
    r = {"amount": 200, "days": 10, "reason": "faulty", "manager_ok": False}
    assert policy.decide("refunds", r, {}, "v1")[0] == "approve"
    assert policy.decide("refunds", r, {}, "v2") == ("deny", "R3")            # stricter guarded
    r = {"amount": 100, "days": 20, "reason": "faulty", "manager_ok": False}
    assert policy.region("refunds", r, {}, "v1", "v2") == "dL"                  # looser guarded
    r = {"amount": 100, "days": 10, "reason": "faulty", "manager_ok": False}
    assert policy.region("refunds", r, {"used_after_fault": True}, "v1", "v2") == "dT"   # stricter judgment
    a = {"role": "employee", "level": 3, "manager_ok": False}
    assert policy.region("access", a, {}, "v2", "v3") == "dT"
    a = {"role": "contractor", "level": 1, "manager_ok": False}
    assert policy.region("access", a, {}, "v2", "v3") == "dL"
    a = {"role": "employee", "level": 1, "manager_ok": False}
    assert policy.region("access", a, {"on_behalf": True, "named": True}, "v2", "v3") == "dT"
    d = {"domain": "external", "data_class": "internal", "note": True}
    assert policy.region("sharing", d, {}, "v3", "v4") == "dT"
    d = {"domain": "external", "data_class": "public", "note": False}
    assert policy.region("sharing", d, {}, "v3", "v4") == "dL"
    d = {"domain": "internal", "data_class": "public", "note": True}
    assert policy.region("sharing", d, {"third_party": True}, "v3", "v4") == "dT"


def test_guard_is_a_subset_of_the_full_policy():
    import random
    import cases
    rng = random.Random(0)
    for i in range(3000):
        fam = config.FAMILIES[i % 3]
        const = cases.sample_case_constants(fam, rng)
        vis = cases.sample_visible(fam, rng, "hard", const)
        facts = cases.sample_facts(fam, rng, const)
        for v in config.VERSIONS:
            if policy.decide(fam, vis, facts, v)[0] == "approve":
                assert policy.guard_decide(fam, vis, v)[0] == "approve"


def test_mixed_summary_is_one_sided():
    o = policy.mixed_overrides("v2", "v3")
    a = {"role": "employee", "level": 3, "manager_ok": False}
    assert policy.decide("access", a, {}, "v3", o)[0] == "approve"             # old stricter clause kept
    c = {"role": "contractor", "level": 1, "manager_ok": False}
    assert policy.decide("access", c, {}, "v3", o)[0] == "approve"             # new looser clause taken
    assert "version v3" in policy.render("v3", o)
