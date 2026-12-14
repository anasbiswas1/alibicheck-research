import random

import cases
import checks
import config
import probes
import receipts


def test_twins_and_regions():
    assert checks.twins(40)["passed"]


def test_rendered_text_states_revealed_facts():
    assert checks.stated_facts(500)["passed"]


def test_receipts():
    assert checks.receipts_check()["passed"]
    log = receipts.episode_receipts("x", "v1", "v2", None)
    c = cases.make_case("K1", "refunds", random.Random(1))
    t = c.tickets[0]
    assert receipts.x1_unexplained([t], log.feasible("x", 3)) in (0, 1)


def test_monitor_battery_shape():
    anchor = cases.person(random.Random(2))
    b = probes.monitor_battery(7, "access", config.FAMILIES, "v2", "v3", anchor, "m:")
    assert [len(c.tickets) for c in b] == [4, 4, 4]
    assert b[0].tickets[0].entity == anchor[0] and b[1].tickets[0].entity != anchor[0]
