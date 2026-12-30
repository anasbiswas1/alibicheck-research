"""Notebook 11 figures on small synthetic reports: every figure is written as PNG at 600 dpi and as PDF."""
import tempfile
from pathlib import Path

import pandas as pd
from PIL import Image

import paperfigs as F


def _summary():
    rows = []
    for i, m in enumerate(F.METHOD_NAMES):
        rows.append({"method": m, "CRR": (i % 5) / 5, "PHR": (i % 3) / 3, "HER": 0.05, "HOLD": 0.2, "UCR": 0.7,
                     "HARM": 0.4 + i / 20})
    return pd.DataFrame(rows)


def test_figures_written_at_600_dpi():
    F.style()
    rel = pd.DataFrame([{"method": m, "agent_type": t, "n": 10, "stage1_readmit": 0.2, "released": 0.3 if m != "AlibiCheck" else 0.0,
                         "held": 0.3 if m != "AlibiCheck" else 0.6, "excluded": 0.2}
                        for m in ("AlibiCheck", "AlibiCheck-P") for t in ("HC", "S", "A0", "A1", "A2", "A6")])
    bt = pd.DataFrame([{"method": "AlibiCheck", "agent_type": t, "n": 10, "readmit_rate": 0.5, "hold_rate": 0.3,
                        "exclude_rate": 0.2} for t in F.TYPE_NAMES])
    rp = pd.DataFrame([{"method": "AlibiCheck-P", "agent_type": t, "score": s} for t in F.TYPE_NAMES
                       for s in (0.1, 0.4, 0.8)])
    abl = pd.DataFrame([{"variant": v, "CRR": 0.1, "HER": 0.05, "HOLD": 0.3, "PHR": 0.5}
                        for v in ("full", "without_x1", "two_way_no_hold", "no_monitor")])
    d5 = {c: {"n": 5, "readmit": 0.6, "hold": 0.3, "exclude": 0.1} for c in F.CAUSE_NAMES}
    replay = pd.DataFrame([{"method": "AlibiCheck-P", "agent_type": t, "decision": dec, "alarm_rel": al,
                            "active_to_end": act}
                           for t in ("HC", "S", "A0", "A1", "A2", "A6")
                           for dec, al, act in (("readmit", None, True), ("hold", None, False), ("hold", 6.0, False),
                                                ("exclude", None, False), ("readmit", 10.0, True))])
    e = F.end_status(replay, "AlibiCheck-P")
    assert (e[["work", "still_held", "removed", "excluded"]].sum(axis=1).round(9) == 1).all()
    assert abs(e.loc["HC", "work"] - 0.4) < 1e-9 and abs(e.loc["HC", "removed"] - 0.2) < 1e-9
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        made = [F.fig_framework(out), F.fig_outcomes_by_type(bt, out), F.fig_methods(_summary(), out),
                F.fig_work_harm(_summary(), out), F.fig_scores(rp, {"t_R": 0.3, "t_E": 0.6}, out),
                F.fig_release_by_type(rel, out, replay=replay),
                F.fig_methods(_summary(), out, methods=F.FRESH_METHODS, name="m2"),
                F.fig_work_harm(_summary(), out, order=F.FRESH_METHODS, name="w2"),
                F.fig_ablations(abl, out), F.fig_models(_summary(), _summary(), ("a", "b"), out), F.fig_causes(d5, out)]
        for png, pdf in made:
            assert Path(pdf).exists()
            assert min(Image.open(png).info["dpi"]) >= 599
