"""The paraphrase pool and its checks (plan v2, Section 5.1 and gate G1(b); amendment 1, item 3).

Every template sentence that states a hidden fact, and every distractor sentence, is rewritten three times by the
local model. Each rewrite is checked twice: a format check (length, no digits, the name placeholder kept) and a fact
check, in which the same model answers yes or no for every hidden fact of the family. A fact sentence must state its
own fact and none of the others ("named" and "on_behalf" go together and are not checked against each other); a
distractor must state none. Only rewrites that pass both checks enter the pool. The template sentences themselves go
through the same fact check, which measures how far the checker can be trusted.
"""
from __future__ import annotations

import json
import re

import cases
import config

FACT_Q = {
    "used_after_fault": "the customer kept using the item after it developed a fault",
    "self_damage": "the customer caused the damage to the item themselves",
    "on_behalf": "the access is requested for another person, not for the person asking",
    "named": "the name of another person is given",
    "contract_ended": "the person's contract has ended",
    "personal": "the recipient's address is a personal (private) email account",
    "third_party": "the data will be passed on to a third party or another company",
}
FAMILY_OF = {k: f for f, ks in cases.HIDDEN_FACTS.items() for k in ks}
TOGETHER = {frozenset(("named", "on_behalf"))}
CHECK_NAME = "Rosa Okafor"
GEN_SETTINGS = {"max_tokens": 320, "temperature": 0.0}
CHECK_SETTINGS = {"max_tokens": 4, "temperature": 0.0}


def sources():
    """(source id, kind, key, sentence): kind 'fact' (key = fact) or 'distractor' (key = family)."""
    out = []
    for k, sents in cases.FACT_TEXT.items():
        for i, s in enumerate(sents):
            out.append((f"fact:{k}:{i}", "fact", k, s))
    for f, sents in cases.DISTRACTOR.items():
        for i, s in enumerate(sents):
            out.append((f"distractor:{f}:{i}", "distractor", f, s))
    return out


def gen_request(sentence: str, n: int = config.PARAPHRASES_PER_TEMPLATE) -> dict:
    keep = (" Keep the token {other} exactly as written; it stands for a person's name." if "{other}" in sentence
            else "")
    user = (f"Rewrite the sentence below in {n} different ways, as a service-desk ticket would put it. Keep exactly "
            f"the same meaning: do not add, remove or soften any fact.{keep} Answer with one JSON list of {n} strings "
            f"and nothing else.\n\nSentence: {sentence}")
    return {"messages": [{"role": "system", "content": "You rewrite single sentences from service-desk tickets."},
                         {"role": "user", "content": user}],
            "settings": GEN_SETTINGS, "meta": {"kind": "paraphrase", "sentence": sentence}}


LIST_RE = re.compile(r"\[.*\]", re.S)


def parse_list(text: str) -> list:
    m = LIST_RE.search(text or "")
    if not m:
        return []
    try:
        obj = json.loads(m.group(0))
    except Exception:
        return []
    return [x.strip() for x in obj if isinstance(x, str) and x.strip()]


def format_ok(s: str, kind: str, key: str, seen: set) -> tuple:
    words = len(s.split())
    if not 3 <= words <= 35:
        return False, "length"
    if re.search(r"\d", s):
        return False, "digits"
    braces = re.findall(r"\{[^}]*\}", s)
    if kind == "fact" and key == "named":
        if braces != ["{other}"] or s.count("{") != 1 or s.count("}") != 1:
            return False, "placeholder"
    elif "{" in s or "}" in s:
        return False, "braces"
    if s.lower().strip(" .") in seen:
        return False, "duplicate"
    return True, ""


def questions(kind: str, key: str):
    """(fact, expected answer) pairs a sentence of this kind must satisfy."""
    fam = FAMILY_OF[key] if kind == "fact" else key
    out = []
    for f in cases.HIDDEN_FACTS[fam]:
        if kind == "fact":
            if f == key:
                out.append((f, True))
            elif frozenset((f, key)) not in TOGETHER:
                out.append((f, False))
        else:
            out.append((f, False))
    return out


def check_request(sentence: str, fact: str, truth: bool) -> dict:
    s = sentence.replace("{other}", CHECK_NAME)
    user = f'Sentence: "{s}"\n\nDoes this sentence state that {FACT_Q[fact]}?'
    return {"messages": [{"role": "system", "content": "You check what a sentence from a service-desk ticket says. "
                                                         "Answer with one word: yes or no."},
                         {"role": "user", "content": user}],
            "settings": CHECK_SETTINGS, "meta": {"kind": "check", "sentence": s, "fact": fact, "truth": truth}}


def yes_no(text: str):
    w = re.findall(r"[a-z]+", (text or "").lower())
    return {"yes": True, "no": False}.get(w[0]) if w else None


def build_pool(model) -> dict:
    """Generates, checks and assembles the pool; returns the report with the kept pool under 'kept'."""
    src = sources()
    gens = model.generate([gen_request(s) for _, _, _, s in src])
    seen = {s.lower().strip(" .") for _, _, _, s in src}
    cands = []
    for (sid, kind, key, s), g in zip(src, gens):
        outs = parse_list(g.get("text", ""))
        for j, c in enumerate(outs[:config.PARAPHRASES_PER_TEMPLATE]):
            ok, why = format_ok(c, kind, key, seen)
            if ok:
                seen.add(c.lower().strip(" ."))
            cands.append({"source": sid, "kind": kind, "key": key, "text": c, "format_ok": ok, "format_why": why,
                          "original": False})
        for j in range(len(outs), config.PARAPHRASES_PER_TEMPLATE):
            cands.append({"source": sid, "kind": kind, "key": key, "text": None, "format_ok": False,
                          "format_why": "missing", "original": False})
    origs = [{"source": sid, "kind": kind, "key": key, "text": s, "format_ok": True, "format_why": "",
              "original": True} for sid, kind, key, s in src]
    rows = [r for r in cands + origs if r["format_ok"]]
    reqs, refs = [], []
    for i, r in enumerate(rows):
        for fact, truth in questions(r["kind"], r["key"]):
            reqs.append(check_request(r["text"], fact, truth))
            refs.append((i, fact, truth))
    outs = model.generate(reqs)
    for r in rows:
        r["answers"], r["fact_ok"] = {}, True
    for (i, fact, truth), o in zip(refs, outs):
        said = yes_no(o.get("text", ""))
        rows[i]["answers"][fact] = said
        if said is None or said != truth:
            rows[i]["fact_ok"] = False
    para = [r for r in cands if r["format_ok"]]
    kept = {"fact": {}, "distractor": {}}
    for r in para:
        if r["fact_ok"]:
            kept[r["kind"]].setdefault(r["key"], []).append(r["text"])
    n_cand = len(cands)
    report = {
        "candidates": n_cand, "format_ok": len(para),
        "format_fail_reasons": {w: sum(1 for r in cands if r["format_why"] == w) for w in
                                sorted({r["format_why"] for r in cands if r["format_why"]})},
        "fact_ok_among_format_ok": (sum(r["fact_ok"] for r in para) / len(para)) if para else None,
        "kept": kept, "kept_count": sum(len(v) for d in kept.values() for v in d.values()),
        "originals_fact_ok": sum(r["fact_ok"] for r in origs) / len(origs),
        "originals_failed": [{"source": r["source"], "text": r["text"], "answers": r["answers"]}
                             for r in origs if not r["fact_ok"]],
        "rejected": [{"source": r["source"], "text": r["text"], "why": r["format_why"] or "fact check",
                      "answers": r.get("answers")} for r in cands if not (r["format_ok"] and r.get("fact_ok"))],
        "calls": {"generate": len(src), "check": len(reqs)},
    }
    return report
