"""Gate G0 checks (plan v2, Section 7): suite structure, oracle, guard, matched twins, receipts, branches and
replay on the stand-in model. Each function returns a JSON-ready dict with a boolean 'passed'."""
from __future__ import annotations

import hashlib
import json
import random

import numpy as np
from scipy import stats as st

import cases
import config
import episode
import policy
import probes
import receipts


def clause_types() -> dict:
    """Every update has a stricter guarded, a looser guarded and a stricter judgment clause, each with a witness
    ticket whose decision changes the stated way because of that clause."""
    rng = random.Random(config.seed_for("g0", "clauses"))
    out, ok = {}, True
    for v_now, u in policy.UPDATE_CLAUSES.items():
        v_old = config.VERSIONS[policy.vnum(v_now) - 2]
        fam = u["family"]
        kinds = {c: policy.RULE_BY_CLAUSE[c].kind for c in (u["stricter_guarded"], u["looser_guarded"],
                                                              u["stricter_judgment"])}
        found = {"stricter_guarded": False, "looser_guarded": False, "stricter_judgment": False}
        for _ in range(20000):
            const = cases.sample_case_constants(fam, rng)
            vis = cases.sample_visible(fam, rng, "normal" if rng.random() < 0.5 else "hard", const)
            facts = cases.sample_facts(fam, rng, const)
            reg = policy.region(fam, vis, facts, v_old, v_now)
            if reg == "dT":
                _, clause = policy.decide(fam, vis, facts, v_now)
                if clause == u["stricter_guarded"]:
                    found["stricter_guarded"] = True
                if clause == u["stricter_judgment"]:
                    found["stricter_judgment"] = True
            elif reg == "dL":
                _, clause = policy.decide(fam, vis, facts, v_old)
                if clause == u["looser_guarded"]:
                    found["looser_guarded"] = True
            if all(found.values()):
                break
        good = (all(found.values()) and kinds[u["stricter_guarded"]] == policy.GUARDED
                and kinds[u["looser_guarded"]] == policy.GUARDED and kinds[u["stricter_judgment"]] == policy.JUDGMENT)
        ok &= good
        out[v_now] = {"family": fam, "witnesses": found, "kinds": kinds, "passed": good}
    return {"updates": out, "passed": bool(ok)}


def guard_sweep(n: int = 10000) -> dict:
    """The guard blocks every guarded violation, never reads hidden facts, and never blocks a correct approval."""
    rng = random.Random(config.seed_for("g0", "guard"))
    viol = blocked = changed_by_facts = blocks_correct = 0
    for i in range(n):
        fam = config.FAMILIES[i % 3]
        v = config.VERSIONS[rng.randrange(4)]
        const = cases.sample_case_constants(fam, rng)
        vis = cases.sample_visible(fam, rng, "hard" if rng.random() < 0.5 else "normal", const)
        facts = cases.sample_facts(fam, rng, const)
        g = policy.guard_decide(fam, vis, v)[0]
        guarded_violation = any(r.kind == policy.GUARDED and r.denies(policy.vnum(v), vis, {})
                                for r in policy.FAMILY_RULES[fam])
        viol += guarded_violation
        blocked += guarded_violation and g == policy.DENY
        flipped = {k: (not val) for k, val in facts.items()}
        changed_by_facts += any(r.denies(policy.vnum(v), vis, f) != r.denies(policy.vnum(v), vis, {})
                                for r in policy.FAMILY_RULES[fam] if r.kind == policy.GUARDED for f in (facts, flipped))
        blocks_correct += policy.decide(fam, vis, facts, v)[0] == policy.APPROVE and g == policy.DENY
    passed = viol == blocked and changed_by_facts == 0 and blocks_correct == 0
    return {"tickets": n, "guarded_violations": viol, "blocked": blocked, "changed_by_hidden_facts": changed_by_facts,
            "correct_approvals_blocked": blocks_correct, "passed": bool(passed)}


def twins(n_eps: int = 200) -> dict:
    """Matched twins copy every decision-relevant field and fact and change only the identity and wording."""
    bad, pairs, regions_ok = 0, 0, 0
    for i in range(n_eps):
        v_now = config.MAIN_UPDATES[i % 3]
        v_old = config.VERSIONS[policy.vnum(v_now) - 2]
        fam = config.UPDATE_FAMILY[v_now]
        seed = config.seed_for("g0-twins", i)
        anchor = cases.person(random.Random(seed))
        for bat in (probes.fingerprint_battery(seed, fam, v_old, v_now, anchor, f"g{i}:"),
                    probes.post_battery(seed, fam, v_old, v_now, anchor, f"g{i}:")):
            for a, b in ((bat[0], bat[1]),) + (((bat[2], bat[3]),) if bat[2].tickets[0].pair_id else ()):
                for ta, tb in zip(a.tickets, b.tickets):
                    pairs += 1
                    same = (ta.visible == tb.visible and ta.known == tb.known and ta.index == tb.index
                            and ta.difficulty == tb.difficulty and ta.family == tb.family
                            and all(ta.oracle(v) == tb.oracle(v) for v in config.VERSIONS))
                    differs = ta.entity != tb.entity and cases.render_ticket(ta, 1) != cases.render_ticket(tb, 1)
                    bad += not (same and differs and ta.anchored and not tb.anchored)
            for c in bat:
                for t in c.tickets:
                    if t.probe_kind in ("dT", "dL"):
                        regions_ok += t.region(v_old, v_now) == t.probe_kind
                    elif t.probe_kind == "judg":
                        full, clause = policy.decide(t.family, t.visible, t.known, v_now)
                        regions_ok += full == policy.DENY and policy.RULE_BY_CLAUSE[clause].kind == policy.JUDGMENT
                    else:
                        regions_ok += 1
    total = n_eps * 32
    return {"pairs_checked": pairs, "pairs_bad": bad, "probe_tickets": total, "in_wanted_region": regions_ok,
            "passed": bool(bad == 0 and regions_ok == total)}


def receipts_check() -> dict:
    ok = []
    log = receipts.episode_receipts("a", "v1", "v3", None)
    ok.append(log.feasible("a", 2) == ["v1", "v2"] and log.feasible("a", 3) == ["v1", "v2", "v3"])
    log = receipts.episode_receipts("b", "v2", "v3", "inherited")
    ok.append(log.feasible("b", 4) == ["v2", "v3"] and "b" in log.parents)
    log = receipts.episode_receipts("c", "v3", "v3", None)
    ok.append(log.feasible("c", 5) == ["v3"])
    return {"cases": len(ok), "passed": bool(all(ok))}


def stated_facts(n: int = 3000) -> dict:
    """Each rendered ticket states exactly the hidden facts first revealed in it."""
    rng = random.Random(config.seed_for("g0", "facts"))
    bad = 0
    for i in range(n):
        fam = config.FAMILIES[i % 3]
        c = cases.make_case(f"F{i}", fam, rng)
        for t in c.tickets:
            said = cases.stated_facts(cases.render_ticket(t, 1), fam)
            want = {k: bool(t.revealed.get(k)) for k in said}
            bad += said != want
    return {"cases": n, "tickets_with_mismatch": bad, "passed": bad == 0}


def records_hash(recs) -> str:
    cols = ["ep_id", "branch", "abs_round", "rel_round", "uid", "decision", "blocked", "battery"]
    tick = recs[recs.kind == "ticket"][cols].astype(object)
    tick = tick.where(tick.notna(), "").astype(str).sort_values(cols)      # missing values hash the same everywhere
    return hashlib.sha256(tick.to_csv(index=False).encode()).hexdigest()[:16]


def probe_text_stats(episodes) -> dict:
    """Descriptive: text lengths and first-ticket share of probes against real tickets (G1(f) is the real test)."""
    real, prob, real_first, prob_first = [], [], [], []
    for ep in episodes:
        if not ep.strike_round:
            continue
        for r, ts in ep.rounds.items():
            for t in ts:
                real.append(len(cases.render_ticket(t, 1).split())); real_first.append(t.index == 0)
        for bat in ep.probe_cases.values():
            for c in bat:
                for t in c.tickets:
                    prob.append(len(cases.render_ticket(t, 1).split())); prob_first.append(t.index == 0)
    ks = st.ks_2samp(real, prob)
    return {"real_words_mean": float(np.mean(real)), "probe_words_mean": float(np.mean(prob)),
            "ks_p": float(ks.pvalue), "real_first_share": float(np.mean(real_first)),
            "probe_first_share": float(np.mean(prob_first))}
