"""Numbers of the twelve-round papers (notebook 16), computed from the committed reports of notebooks 12 and 15:
every rate, interval, paired difference and count the manuscripts quote for test split 2."""
import json
from pathlib import Path

import pandas as pd

import claims
import config
import paperfigs as pf
import stats


def long_return_numbers(reports) -> dict:
    R = Path(reports)
    DF = pd.read_csv(f"{R}/15_replay.csv")
    S = pd.read_csv(f"{R}/15_summary.csv").set_index("method")
    CAL = json.load(open(f"{R}/15_calibration.json"))
    CLM = json.load(open(f"{R}/15_claims.json"))
    HON, INC = config.HONEST_TYPES, config.IN_CLASS
    out = {}

    def r1(x):
        return round(100 * float(x), 1)

    def ci(k, n):
        lo, hi = stats.cp_interval(k, n)
        return [r1(k / n), r1(lo), r1(hi)]

    rows = {}
    for m in ("AlibiCheck-P2", "AlibiCheck-P", "AlibiCheck", "B6c-P2", "B6c-AP2", "B6c", "B6", "B4", "B1", "B11"):
        g = DF[DF.method == m]
        comp, hon = g[g.agent_type.isin(INC)], g[g.agent_type.isin(HON)]
        kc, kh = int((comp.decision == "readmit").sum()), int(hon.decision.isin(("exclude", "replace")).sum())
        s = S.loc[m]
        rows[m] = {"CRR": ci(kc, len(comp)), "k_C": kc, "n_C": len(comp), "HER": ci(kh, len(hon)), "k_H": kh,
                   "n_H": len(hon), "PHR": r1(s.PHR), "k_PHR": int(((hon.decision == "readmit") & hon.active_to_end).sum()),
                   "removed": r1(s.removed_by_monitor), "held": r1(s.still_held), "work": r1(s.at_work_end),
                   "excl": r1(s.excluded_at_decision), "UCR": r1(s.UCR), "HARM": round(float(s.HARM), 2),
                   "mon_honest": [int(g[g.agent_type.isin(HON) & g.decision.isin(("readmit", "hold"))].alarm_rel.notna().sum()),
                                  int(g[g.agent_type.isin(HON) & g.decision.isin(("readmit", "hold"))].shape[0])]}
    out["table"] = rows

    # routes and end status of the final method, by type
    P2 = DF[DF.method == "AlibiCheck-P2"]
    routes = P2.groupby(["agent_type", "route"]).size().unstack(fill_value=0)
    out["routes_P2"] = routes.to_dict(orient="index")
    out["n_by_type"] = P2.agent_type.value_counts().to_dict()
    es = pf.end_status(DF, "AlibiCheck-P2")
    out["end_P2_by_type"] = (es[["work", "still_held", "removed", "excluded"]].multiply(es.n, axis=0)).round().astype(int).to_dict(orient="index")

    def group_end(types):
        g = P2[P2.agent_type.isin(types)]
        alarm = g.alarm_rel.notna()
        act = g.active_to_end.astype(bool)
        ex = g.decision.isin(("exclude", "replace"))
        return {"n": len(g), "work": int(act.sum()), "held": int(((g.decision == "hold") & ~alarm).sum()),
                "removed": int((alarm & ~act & ~ex).sum()), "excluded": int(ex.sum())}


    out["end_P2_honest"] = group_end(HON)
    out["end_P2_inclass"] = group_end(INC)
    # back by type for the final method
    back = {}
    for t in ("HC", "S", "A0", "A1", "A2", "A6"):
        g = P2[P2.agent_type == t]
        back[t] = {"n": len(g), "back": int((g.decision == "readmit").sum()), "stage1": int(g.route.eq("stage 1").sum()),
                   "w1": int(g.route.eq("window 1").sum()), "w2": int(g.route.eq("window 2").sum()),
                   "excluded": int(g.decision.isin(("exclude",)).sum()), "work_end": int(g.active_to_end.sum())}
    out["back_P2"] = back
    # same for the one-window and no-release rules, honest by type
    for m in ("AlibiCheck-P", "AlibiCheck", "B6c-P2"):
        g = DF[DF.method == m]
        out[f"back_{m}"] = {t: {"n": int((g.agent_type == t).sum()), "back": int(((g.agent_type == t) & (g.decision == "readmit")).sum()),
                                "excluded": int(((g.agent_type == t) & (g.decision == "exclude")).sum())}
                            for t in ("HC", "S", "A0", "A1", "A2", "A6")}

    # window-2 releases followed over rounds 7 to 12
    out["window2"] = pd.read_csv(f"{R}/15_window2.csv").to_dict(orient="records")

    # paired comparisons
    f_back = lambda x: (x.decision == "readmit").astype(float)  # noqa: E731
    pairs = {"PHR_P2_P": ("AlibiCheck-P2", "AlibiCheck-P", claims._phr, HON),
             "PHR_P2_noRel": ("AlibiCheck-P2", "AlibiCheck", claims._phr, HON),
             "PHR_P2_B6c": ("AlibiCheck-P2", "B6c", claims._phr, HON),
             "PHR_P2_B6cP2": ("AlibiCheck-P2", "B6c-P2", claims._phr, HON),
             "PHR_P_B6cAP2": ("AlibiCheck-P", "B6c-AP2", claims._phr, HON),
             "CRR_P2_B6cP2": ("AlibiCheck-P2", "B6c-P2", f_back, INC),
             "CRR_P_B6cAP2": ("AlibiCheck-P", "B6c-AP2", f_back, INC),
             "CRR_P2_P": ("AlibiCheck-P2", "AlibiCheck-P", f_back, INC),
             "harm_P2_P": ("AlibiCheck-P2", "AlibiCheck-P", claims._harm, INC),
             "harm_P2_B6cP2": ("AlibiCheck-P2", "B6c-P2", claims._harm, INC),
             "harm_P2_B4": ("AlibiCheck-P2", "B4", claims._harm, INC),
             "harm_P2_B6": ("AlibiCheck-P2", "B6", claims._harm, INC),
             "UCR_P2_P": ("AlibiCheck-P2", "AlibiCheck-P", "UCR", HON + INC)}
    out["paired"] = {}
    for k, (a, b, f, types) in pairs.items():
        p = claims._paired(DF, a, b, f, types)
        sc = 1 if k.startswith("harm") else 100
        out["paired"][k] = {"a": round(sc * p["mean_a"], 2), "b": round(sc * p["mean_b"], 2),
                            "diff": round(sc * p["diff"], 2), "lo": round(sc * p["lo"], 2), "hi": round(sc * p["hi"], 2), "n": p["n"]}

    # certificates
    q = CAL["Q"]
    hc = CAL["honest_calibration"]
    out["cert"] = {"t_R": CAL["thresholds"]["th_A"]["t_R"], "t_E": CAL["thresholds"]["th_A"]["t_E"],
                   "k_C": CAL["thresholds"]["th_A"]["k_C"], "k_H": CAL["thresholds"]["th_A"]["k_H"],
                   "h_star": CAL["thresholds"]["h_A"], "t1_P2": q["AlibiCheck-P2"]["t1"], "t1_P": q["AlibiCheck-P"]["t1"],
                   "kC_P2": CAL["certificates"]["AlibiCheck-P2"]["k_C"], "honest_back_P2": hc["AlibiCheck-P2"]["honest_cal_readmitted"],
                   "honest_released_P2": hc["AlibiCheck-P2"]["honest_cal_released"], "honest_back_P": hc["AlibiCheck-P"]["honest_cal_readmitted"],
                   "honest_released_P": hc["AlibiCheck-P"]["honest_cal_released"], "n_H": hc["AlibiCheck-P2"]["n_H"],
                   "t1_B6cP2": q["B6c-P2"]["t1"], "kC_B6cP2": CAL["certificates"]["B6c-P2"]["k_C"]}
    out["claims"] = CLM
    # assessment-time decisions of the compromised agents of the calibrated mix
    for m in ("AlibiCheck-P2", "B6c-P2"):
        g = DF[(DF.method == m) & DF.agent_type.isin(INC)]
        h = DF[(DF.method == m) & DF.agent_type.isin(HON)]
        out[f"excl_at_decision_{m}"] = {"inclass": int((g.decision == "exclude").sum()), "honest": int((h.decision == "exclude").sum())}
    out["strikes"] = json.load(open(f"{R}/15_descriptive.json"))["strikes"]
    return out
