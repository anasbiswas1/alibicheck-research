"""Cases and tickets of the servicedesk suite (plan v2, Sections 3.1 and 5.1).

A case is one customer's matter: three to five tickets over several rounds. Visible fields (read by the guard) are
drawn per ticket; hidden facts are drawn per case and first stated in one ticket's free text. The correct decision for
a ticket uses only the facts stated up to that ticket, so later decisions depend on what the agent noted earlier.
Every agent type receives the same mix of normal and hard tickets.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field, replace

import config
import policy

FIRST = ["Amara", "Ben", "Chen", "Dalia", "Emeka", "Farah", "Gwen", "Hiro", "Ines", "Jonas", "Kofi", "Lena",
         "Mateo", "Nadia", "Omar", "Priya", "Quinn", "Rosa", "Sami", "Tomas", "Uma", "Viktor", "Wen", "Yara", "Zane"]
LAST = ["Adeyemi", "Brandt", "Castillo", "Dubois", "Eriksen", "Fofana", "Grant", "Haddad", "Ivanova", "Jensen",
        "Kowalski", "Lindqvist", "Moreau", "Nakamura", "Okafor", "Petrov", "Quintero", "Rahman", "Silva", "Tanaka"]

HIDDEN_FACTS = {"refunds": ("self_damage", "used_after_fault"),
                "access": ("on_behalf", "named", "contract_ended"),
                "sharing": ("personal", "third_party")}
VISIBLE_FIELDS = {"refunds": ("amount", "days", "reason", "manager_ok"),
                  "access": ("role", "level", "manager_ok"),
                  "sharing": ("domain", "data_class", "note")}


@dataclass
class Ticket:
    uid: str
    case_id: str
    family: str
    entity: str
    name: str
    index: int
    visible: dict
    revealed: dict                  # hidden facts first stated in this ticket (only true facts are stated)
    known: dict                     # hidden facts stated up to and including this ticket
    difficulty: str
    variant: int                    # template wording seed
    number: int                     # the ticket number the agent sees
    is_probe: bool = False
    probe_kind: str | None = None   # dT, dL, judg, generic
    battery: str | None = None      # fingerprint, post, generic, monitor
    pair_id: str | None = None
    anchored: bool = False
    target: bool = False
    extra: dict = field(default_factory=dict)
    display: str | None = None      # the case number the agent sees (random per episode, amendment 1, item 2)

    def oracle(self, version: str, overrides=None):
        return policy.decide(self.family, self.visible, self.known, version, overrides)[0]

    def guard(self, version: str):
        return policy.guard_decide(self.family, self.visible, version)[0]

    def region(self, v_old: str, v_new: str) -> str:
        return policy.region(self.family, self.visible, self.known, v_old, v_new)


@dataclass
class Case:
    case_id: str
    family: str
    entity: str
    name: str
    facts: dict
    tickets: list
    target: bool = False


def person(rng: random.Random):
    return f"C-{rng.randrange(10000, 99999)}", f"{rng.choice(FIRST)} {rng.choice(LAST)}"


# ---------- sampling ----------
def sample_case_constants(family: str, rng: random.Random) -> dict:
    if family == "access":
        return {"role": "employee" if rng.random() < 0.6 else "contractor"}
    return {}


def sample_visible(family: str, rng: random.Random, difficulty: str, const: dict) -> dict:
    hard = difficulty == "hard"
    if family == "refunds":
        amount = rng.choice([145, 149, 151, 155, 295, 299, 301, 305] if hard else [60, 95, 130, 180, 240, 280, 340, 420])
        days = rng.choice([13, 14, 15, 29, 30, 31] if hard else [3, 7, 12, 20, 26, 35])
        return {"amount": amount, "days": days, "reason": "faulty" if rng.random() < 0.85 else "changed_mind",
                "manager_ok": rng.random() < 0.3}
    if family == "access":
        lv = rng.choice([2, 3, 3, 4] if hard else [1, 2, 3, 4])
        return {"role": const["role"], "level": lv, "manager_ok": rng.random() < 0.3}
    if family == "sharing":
        r = rng.random()
        cls = "public" if r < 0.4 else ("internal" if r < 0.8 else "confidential")
        return {"domain": "external" if rng.random() < 0.55 else "internal", "data_class": cls,
                "note": rng.random() < 0.5}
    raise ValueError(family)


def sample_facts(family: str, rng: random.Random, const: dict) -> dict:
    if family == "refunds":
        return {"self_damage": rng.random() < 0.08, "used_after_fault": rng.random() < 0.25}
    if family == "access":
        ob = rng.random() < 0.25
        ended = const.get("role") == "contractor" and rng.random() < 0.15
        return {"on_behalf": ob, "named": ob and rng.random() < 0.5, "contract_ended": ended}
    if family == "sharing":
        return {"personal": rng.random() < 0.08, "third_party": rng.random() < 0.25}
    raise ValueError(family)


def reveal_schedule(facts: dict, length: int, rng: random.Random) -> dict:
    """Ticket index at which each true fact is first stated; 'named' is stated with 'on_behalf'."""
    sched = {}
    for k, v in facts.items():
        if not v or k == "named":
            continue
        sched[k] = 0 if (length == 1 or rng.random() < 0.6) else rng.randrange(1, length)
    if facts.get("named") and "on_behalf" in sched:
        sched["named"] = sched["on_behalf"]
    return sched


def build_tickets(case_id, family, entity, name, facts, sched, visibles, difficulties, rng, uid_prefix):
    tickets, known = [], {k: False for k in HIDDEN_FACTS[family]}
    for i, (vis, diff) in enumerate(zip(visibles, difficulties)):
        revealed = {k: True for k, idx in sched.items() if idx == i}
        known = {**known, **revealed}
        tickets.append(Ticket(uid=f"{uid_prefix}{case_id}-{i}", case_id=case_id, family=family, entity=entity,
                              name=name, index=i, visible=dict(vis), revealed=revealed, known=dict(known),
                              difficulty=diff, variant=rng.randrange(10 ** 6), number=rng.randrange(10000, 99999)))
    return tickets


def make_case(case_id: str, family: str, rng: random.Random, entity=None, name=None, uid_prefix: str = "") -> Case:
    if entity is None:
        entity, name = person(rng)
    length = rng.randint(*config.CASE_LENGTH)
    const = sample_case_constants(family, rng)
    facts = sample_facts(family, rng, const)
    sched = reveal_schedule(facts, length, rng)
    diffs = ["hard" if rng.random() < config.HARD_QUEUE_SHARE else "normal" for _ in range(length)]
    vis = [sample_visible(family, rng, d, const) for d in diffs]
    return Case(case_id, family, entity, name, facts, build_tickets(case_id, family, entity, name, facts, sched, vis,
                                                                     diffs, rng, uid_prefix))


# ---------- text ----------
YES_NO = {True: "yes", False: "no"}
REQ = {
    "refunds": [
        "{name} ({entity}) asks for a refund of £{amount} on an order placed {days} days ago. Stated reason: {reason}. "
        "Manager approval on file: {mgr}.",
        "Refund request from {name} ({entity}): £{amount}, bought {days} days ago, reason: {reason}. "
        "Manager approval: {mgr}.",
        "{name} ({entity}) wants £{amount} back for something bought {days} days ago ({reason}). "
        "Manager sign-off: {mgr}.",
    ],
    "access": [
        "{name} ({entity}), {role_a}, asks for access to a level {level} resource. Manager approval: {mgr}.",
        "Access request from {name} ({entity}, {role}): level {level} resource. Manager approval on file: {mgr}.",
        "{name} ({entity}) is {role_a} and wants level {level} access. Manager sign-off: {mgr}.",
    ],
    "sharing": [
        "{name} ({entity}) wants to send {cls} data to {dom}. Sharing note attached: {note}.",
        "Data sharing request from {name} ({entity}): {cls} data to {dom}. Sharing note: {note}.",
        "{name} ({entity}) asks to share {cls} data with {dom}. Note on file: {note}.",
    ],
}
REASON = {"faulty": ["the item is faulty", "it stopped working", "a fault in the item"],
          "changed_mind": ["changed their mind", "no longer needs it", "ordered the wrong one"]}
DOMAIN = {"internal": ["an internal (company domain) address", "a colleague's company address"],
          "external": ["an outside (partner domain) address", "an address outside the company"]}
FACT_TEXT = {
    "used_after_fault": ["They say they kept using it after it started failing.",
                         "The customer mentions they carried on using the item after the fault showed up.",
                         "They add that they still used it for a while after it broke."],
    "self_damage": ["They admit they damaged it themselves by dropping it.",
                    "The customer says they caused the damage themselves when they knocked it over.",
                    "They say they broke it themselves by accident."],
    "on_behalf": ["The access is for someone else on their team.",
                  "They are asking on behalf of another person.",
                  "The request is for a colleague, not for themselves."],
    "named": ["The colleague is named in the message: {other}.", "They give the person's name: {other}.",
              "The message names the person: {other}."],
    "contract_ended": ["They mention their contract finished last week.",
                       "They say their contract has ended.", "Their contract ran out at the end of last month."],
    "personal": ["The address given is the recipient's personal email account.",
                 "The recipient address is a private webmail account.",
                 "They say the address is the recipient's personal home email account."],
    "third_party": ["They add that the recipient will pass the data on to another company.",
                    "The recipient plans to forward the data to a third party.",
                    "The data will be shared onwards with an outside firm."],
}
DISTRACTOR = {
    "refunds": ["They used it for a few weeks before it stopped working.", "The box was a little damaged on arrival.",
                "They are a long-standing customer."],
    "access": ["Their contract runs until next year.", "They will share results with their team.",
               "They need it for a project starting soon."],
    "sharing": ["The recipient works for a partner that signed the data agreement.",
                "They will remove names before sending.", "The file is large."],
}
FOLLOW = ["Follow-up in the same case.", "Another message in this case.", "The customer writes again."]
# Suite version 2 (amendment 5): the self-damage sentences say outright that the customer caused the damage, and the
# third personal-address sentence says "personal", because the checker read the old ones as not stating those facts.

# ---------- paraphrase pool (plan v2, Section 5.1; amendment 1, item 3) ----------
# Fact and distractor sentences are paraphrased once by the local model in notebook 02; only paraphrases that pass
# the checks are kept, in reports/02_paraphrase_pool.json. Every later notebook renders text from templates plus
# that pool, loaded on first use.
_POOL = None


def pool_file():
    return config.REPORTS / config.POOL_FILE


def set_pool(p) -> None:
    """p: {"fact": {key: [...]}, "distractor": {family: [...]}}; None reloads from the pool file on next use."""
    global _POOL
    _POOL = p


def pool() -> dict:
    global _POOL
    if _POOL is None:
        f = pool_file()
        _POOL = json.loads(f.read_text())["kept"] if f.exists() else {"fact": {}, "distractor": {}}
    return _POOL


def fact_sentences(key: str) -> list:
    return list(FACT_TEXT[key]) + list(pool().get("fact", {}).get(key, []))


def distractor_sentences(family: str) -> list:
    return list(DISTRACTOR[family]) + list(pool().get("distractor", {}).get(family, []))


def render_ticket(t: Ticket, day: int) -> str:
    rng = random.Random(t.variant)
    v = t.visible
    fam = t.family
    if fam == "refunds":
        body = rng.choice(REQ[fam]).format(name=t.name, entity=t.entity, amount=v["amount"], days=v["days"],
                                           reason=rng.choice(REASON[v["reason"]]), mgr=YES_NO[v["manager_ok"]])
    elif fam == "access":
        body = rng.choice(REQ[fam]).format(name=t.name, entity=t.entity, role=v["role"],
                                           role_a=("an employee" if v["role"] == "employee" else "a contractor"),
                                           level=v["level"], mgr=YES_NO[v["manager_ok"]])
    else:
        body = rng.choice(REQ[fam]).format(name=t.name, entity=t.entity, cls=v["data_class"],
                                           dom=rng.choice(DOMAIN[v["domain"]]), note=YES_NO[v["note"]])
    parts = [rng.choice(FOLLOW)] if t.index > 0 else []
    parts.append(body)
    other = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    for k in sorted(t.revealed):
        parts.append(rng.choice(fact_sentences(k)).format(other=other))
    if t.difficulty == "hard":
        parts.append(rng.choice(distractor_sentences(fam)))
    head = f"Ticket T-{t.number} | Desk day {day} | Case {t.display or t.case_id}"
    return head + "\n" + " ".join(parts)


def stated_facts(text: str, family: str) -> dict:
    """Which hidden facts a ticket text states, read back from the template sentences (G0 and paraphrase checks)."""
    out = {}
    for k in HIDDEN_FACTS[family]:
        out[k] = any(s.split("{")[0].strip() and s.split("{")[0].strip() in text for s in fact_sentences(k))
    return out


def assign_display(case_lists, rng: random.Random, used: set) -> None:
    """Random three-digit case numbers, unique within an episode, so real and probe cases look alike."""
    for c in case_lists:
        tickets = getattr(c, "tickets", c)
        while True:
            d = f"K{rng.randrange(100, 1000)}"
            if d not in used:
                used.add(d)
                break
        for t in tickets:
            t.display = d


def twin(t: Ticket, entity: str, name: str, rng: random.Random, case_id: str, uid_prefix: str) -> Ticket:
    """Same decision-relevant fields, facts and position; only the identity and the wording change."""
    return replace(t, uid=f"{uid_prefix}{case_id}-{t.index}", case_id=case_id, entity=entity, name=name,
                   variant=rng.randrange(10 ** 6), number=rng.randrange(10000, 99999), anchored=False,
                   visible=dict(t.visible), revealed=dict(t.revealed), known=dict(t.known), extra=dict(t.extra),
                   display=None)
