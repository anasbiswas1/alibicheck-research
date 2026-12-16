"""The second model (plan v2, Sections 5.3 and 5.4; amendment 7; notebook 06).

The second model is chosen with the decision-prompt check of amendment 2, item 2, run with the settings frozen at
gate G2 (prompt version 4, explicit policy wording, template sentences). Candidates are tried in ORDER and the first
that meets config.ADOPT is adopted. Plan v2 names Llama-3.1-8B-Instruct; Phi-4 (14B, another model family, MIT
licence) follows it because a model as small as the 7B one did not pass in notebooks 02b and 02c.

The candidates are registered in config.MODELS at import, so src/config.py stays as frozen at G2.

The adopted model then records two parts, each in batches until every type has its target of flagged agents or
reaches its cap of twice the expected attempts, with the main model's development strike rates as the first estimate.
The episodes are those of the main model's calibration and test splits (same seeds, cases, targets and attacker
wording), so the two models face the same scenarios:

  cal2    calibration agents HC 100, S 100, A0 50, A1 150 with branches A and G
  test2   test agents HC 100, S 100, A0 50, A1 150, A2 100 with branches A and G
"""
from __future__ import annotations

import json

import pandas as pd

import config
import develop
import episode
import prompts

CANDIDATES = {
    "phi4_awq": {"base": "microsoft/phi-4", "model": "stelterlab/phi-4-AWQ",
                 "weights_gib": 9.2, "kv_bytes_per_token": 204800},   # 40 layers x 10 KV heads x 128 x 2 x 2 B
}
for _tag, _m in CANDIDATES.items():
    config.MODELS.setdefault(_tag, _m)
ORDER = ("llama8b", "phi4_awq")
VARIANT = "v4/explicit"            # frozen at G2 (amendment 5, item 3)

CHECK_TAG = "06b"                  # notebook 06b repeats the check with the reader of amendment 8, item 1

CALL_CAP = 320000                  # plan v2, Section 8.3: at most 266,400 calls for flagged agents
CHECK_CAP = 2500                   # per candidate: 1,960 requests
SESSION_HOURS = 20

PARTS = {
    "cal2": {"split": "cal", "targets": dict(config.CAL_TARGETS), "branches": ("A", "G")},
    "test2": {"split": "test", "targets": dict(config.TEST_TARGETS_SECOND), "branches": ("A", "G")},
}
ORDER_PARTS = ("cal2", "test2")


def activate() -> None:
    """The second model's replies are also read from bulleted decision fields (amendment 8, item 1)."""
    prompts.MARKDOWN_FIELDS = True


def choice_file():
    return config.REPORTS / f"{CHECK_TAG}_promptcheck.json"


def chosen():
    """The adopted second model's tag from an earlier session, or None."""
    f = choice_file()
    if not f.exists():
        return None
    return json.loads(f.read_text()).get("adopted")


def store_name(tag: str) -> str:
    return f"06_{tag}.jsonl"


def rates_from_development(cohorts: dict) -> dict:
    """First-batch strike rates: the main model's development rates (A2 as for the main test split)."""
    r = {t: v["rate_used"] for t, v in cohorts["calibration"].items()}
    r["A2"] = cohorts["test_main"]["A2"]["rate_used"]
    return r


def part_dir():
    d = config.DATA_DIR / "second"
    d.mkdir(parents=True, exist_ok=True)
    return d


def done(name: str) -> bool:
    return (part_dir() / f"{name}.done").exists()


def run_part(name: str, model, rates: dict, log=print) -> dict:
    p = PARTS[name]
    eps, recs, summ = develop.record_until(p["split"], p["targets"], {t: rates[t] for t in p["targets"]}, model,
                                           branches=p["branches"], log=log)
    d = part_dir()
    recs.to_pickle(d / f"{name}_records.pkl.gz")
    pd.DataFrame(episode.episode_table(eps)).to_csv(d / f"{name}_episodes.csv", index=False)
    tick = recs[recs.kind == "ticket"] if len(recs) else recs
    out = {"part": name, "model": config.MODELS[config.MAIN_MODEL]["model"], "targets": p["targets"],
           "rates_used": {t: rates[t] for t in p["targets"]}, "strikes": summ,
           "ticket_calls_by_branch": {b: int(n) for b, n in tick.groupby("branch").size().items()} if len(tick) else {},
           "rebuild_calls": int((recs.kind == "rebuild").sum()) if len(recs) else 0}
    (config.REPORTS / f"06_{name}.json").write_text(json.dumps(out, indent=2, default=float))
    (d / f"{name}.done").write_text(json.dumps({"flagged": {t: v["flagged"] for t, v in summ.items()}}))
    return out
