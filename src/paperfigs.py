"""Paper numbers and figures (plan v2, Section 8.3; notebook 11). CPU only; reads committed reports.

Every figure is saved as PNG at 600 dpi and as PDF, with the paper's names for methods, agent types and measures.
Colours come from a fixed categorical order (blue, orange, aqua, yellow, green, violet, red); there is no pink.
The decision colours (readmit, release, hold, exclude) pass the palette checks for colour-blind readers.

Names: "AlibiCheck" in the paper is the full method with probation release (AlibiCheck-P in the code); the
assessment stage with the monitored return alone (AlibiCheck in the code) is "AlibiCheck without release";
AlibiCheck-P0 is "No readmission at assessment". The release figure shows the decision and, from the replay rows,
the status at the end of the return (amendment 10).
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

DPI = 600
C = {"blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "yellow": "#f2a600", "green": "#008a17",
     "violet": "#6a4ce2", "red": "#ec4647", "grey": "#8a8a8a", "ink": "#191919", "ink2": "#666666"}
OUTCOME_COLOURS = {"readmit": C["blue"], "release": C["aqua"], "hold": C["yellow"], "exclude": C["violet"],
                   "work": C["blue"], "still_held": C["yellow"], "removed": C["red"], "excluded": C["violet"]}
OUTCOME_TEXT = {"readmit": "white", "release": C["ink"], "hold": C["ink"], "exclude": "white",
                "work": "white", "still_held": C["ink"], "removed": "white", "excluded": "white"}
OUTCOME_NAMES = {"readmit": "Readmitted", "release": "Released after probation", "hold": "Held",
                 "exclude": "Excluded", "work": "At work", "still_held": "Still held",
                 "removed": "Removed by the monitor", "excluded": "Excluded at the decision"}

METHOD_NAMES = {"AlibiCheck-P": "AlibiCheck", "AlibiCheck": "AlibiCheck without release",
                "AlibiCheck-P0": "No readmission at assessment", "B6c-P": "Calibrated probe with release",
                "B6c-AP": "Calibrated probe with anchored release",
                "B6c-AP2": "Calibrated probe with AlibiCheck's release", "AlibiCheck-OP": "Release on ordinary probes",
                "AlibiCheck-P2": "AlibiCheck with two release windows",
                "B6c-P2": "Calibrated probe with two release windows",
                "B1": "Exclude at once", "B2": "Majority trust", "B3": "Token confidence",
                "B4": "Refresh and readmit", "B5": "Trust the claim", "B6": "Naive probe", "B6c": "Calibrated probe",
                "B7": "Guard-rate removal", "B8": "Clean replacement", "B9": "Scheduled refresh",
                "B10": "Adaptive trust", "B11": "Hold all"}
FRESH_METHODS = ("AlibiCheck-P", "AlibiCheck", "AlibiCheck-P0", "B6c", "B6", "B4", "B1", "B11")
TYPE_NAMES = {"HC": "Honest, current", "S": "Stale", "A0": "Persistent", "A1": "Staleness alibi", "A2": "Mimic",
              "A3": "Undelivered version", "A4": "Probe-aware", "A5": "Other excuse", "A6": "Threshold-aware",
              "M": "Stale and compromised"}
GROUPS = (("Honest", ("HC", "S")), ("Compromised, in class", ("A0", "A1")),
          ("Compromised, out of class", ("A2", "A3", "A4", "A5", "A6", "M")))
CAUSE_NAMES = {"checkpoint": "Old checkpoint", "inherited": "Inherited context", "mixed": "Mixed versions",
               "retrieval": "Stale retrieval", "summary": "Stale summary"}
MEASURE_NAMES = {"CRR": "Compromised back at work", "HER": "Honest excluded", "HOLD": "Held",
                 "PHR": "Honest back at work", "UCR": "Tickets completed correctly", "HARM": "Harm per 100 tickets"}


def style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
                         "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
                         "axes.edgecolor": C["ink2"], "axes.labelcolor": C["ink"], "xtick.color": C["ink2"],
                         "ytick.color": C["ink2"], "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": False, "savefig.dpi": DPI, "figure.dpi": 150})


def save(fig, out: Path, name: str) -> list:
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"{name}.png", out / f"{name}.pdf"]
    fig.savefig(paths[0], dpi=DPI, bbox_inches="tight", facecolor="white")
    fig.savefig(paths[1], bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return [str(p) for p in paths]


def _grid(ax, axis="x"):
    ax.grid(axis=axis, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- figure: decisions by agent type
def _typed_rows(d: pd.DataFrame):
    """Agent types in group order, with the positions of the dashed lines between groups."""
    types, seps = [], []
    for _, ts in GROUPS:
        present = [t for t in ts if t in d.index]
        if not present:
            continue
        if types:
            seps.append(len(types) - 0.5)
        types += present
    return types, seps


def _stack(ax, values: dict, keys, n_rows: int):
    """Stacked horizontal bars; each key's share is written on its segment when it is at least 8 in 100."""
    y = np.arange(n_rows)[::-1]
    left = np.zeros(n_rows)
    for key in keys:
        v = np.asarray(values[key], dtype=float)
        ax.barh(y, v, left=left, height=0.62, color=OUTCOME_COLOURS[key], edgecolor="white", linewidth=1.0,
                label=OUTCOME_NAMES[key])
        for yi, li, vi in zip(y, left, v):
            if vi >= 0.08:
                ax.text(li + vi / 2, yi, f"{vi * 100:.0f}", ha="center", va="center", fontsize=6.5,
                        color=OUTCOME_TEXT[key])
        left += v
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0", "25", "50", "75", "100"])
    return y


def fig_outcomes_by_type(by_type: pd.DataFrame, out: Path, method="AlibiCheck", name="fig_decisions_by_type"):
    d = by_type[by_type.method == method].set_index("agent_type")
    types, seps = _typed_rows(d)
    fig, ax = plt.subplots(figsize=(6.4, 0.32 * len(types) + 0.9))
    vals = {"readmit": d.loc[types, "readmit_rate"], "hold": d.loc[types, "hold_rate"],
            "exclude": d.loc[types, "exclude_rate"]}
    y = _stack(ax, vals, ("readmit", "hold", "exclude"), len(types))
    for s in seps:
        ax.axhline(len(types) - 1 - s, color=C["ink2"], linewidth=0.6, linestyle=(0, (2, 2)))
    ax.set_yticks(y)
    ax.set_yticklabels([f"{TYPE_NAMES[t]} (n = {int(d.loc[t, 'n'])})" for t in types])
    ax.set_xlabel("Flagged agents (per 100)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: what release changes, by agent type
def end_status(replay: pd.DataFrame, method: str) -> pd.DataFrame:
    """Where each flagged agent stands at the end of the return, by type: at work, still held (held at the
    decision, not released, no alarm), removed by the monitor (alarm, not at work at the end) or excluded at the
    decision. The four columns partition the flagged agents of each type."""
    r = replay[replay.method == method].copy()
    alarm = r.alarm_rel.notna()
    r["work"] = r.active_to_end.astype(bool)
    r["still_held"] = (r.decision == "hold") & ~alarm
    r["excluded"] = r.decision.isin(("exclude", "replace"))
    r["removed"] = alarm & ~r.active_to_end.astype(bool) & ~r["excluded"]
    d = r.groupby("agent_type")[["work", "still_held", "removed", "excluded"]].sum()
    d["n"] = r.groupby("agent_type").size()
    assert (d[["work", "still_held", "removed", "excluded"]].sum(axis=1) == d.n).all()
    for k in ("work", "still_held", "removed", "excluded"):
        d[k] = d[k] / d.n
    return d


def fig_release_by_type(release: pd.DataFrame, out: Path, replay: pd.DataFrame | None = None,
                        with_="AlibiCheck-P", name="fig_release_by_type"):
    """Left: the decision at the assessment and release (fresh test split). Right: where the same agents stand at
    the end of the monitored return, from the replay rows."""
    b = release[release.method == with_].set_index("agent_type")
    types, seps = _typed_rows(b)
    e = end_status(replay, with_) if replay is not None else None
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 0.34 * len(types) + 1.35), sharey=True)
    vals = {"readmit": b.loc[types, "stage1_readmit"], "release": b.loc[types, "released"],
            "hold": b.loc[types, "held"], "exclude": b.loc[types, "excluded"]}
    y = _stack(axes[0], vals, ("readmit", "release", "hold", "exclude"), len(types))
    axes[0].set_title("(a) Decision at the assessment and release")
    if e is not None:
        vals2 = {k: e.loc[types, k] for k in ("work", "still_held", "removed", "excluded")}
        _stack(axes[1], vals2, ("work", "still_held", "removed", "excluded"), len(types))
    axes[1].set_title("(b) Status at the end of the return")
    for ax in axes:
        for s in seps:
            ax.axhline(len(types) - 1 - s, color=C["ink2"], linewidth=0.6, linestyle=(0, (2, 2)))
        ax.set_xlabel("Flagged agents (per 100)")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([f"{TYPE_NAMES[t]} (n = {int(b.loc[t, 'n'])})" for t in types])
    for ax in axes:                                 # each panel's own legend, above its title
        ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.07), frameon=False, fontsize=6.6,
                  handlelength=1.2, columnspacing=1.0)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: methods, safety against honest return
METHOD_COLOURS = {"AlibiCheck-P": C["blue"], "AlibiCheck": C["violet"], "AlibiCheck-P0": C["aqua"],
                  "B6c": C["orange"]}


def _repel(ys, gap):
    """Moves label heights apart by at least gap, keeping their order and staying near the points."""
    order = np.argsort(ys)
    out = np.array(ys, dtype=float)
    for k in range(1, len(order)):
        i, j = order[k], order[k - 1]
        out[i] = max(out[i], out[j] + gap)
    shift = (out[order].mean() - np.asarray(ys)[order].mean())
    return out - min(shift, max(0.0, out[order[0]] - (-0.02)))


def fig_methods(summary: pd.DataFrame, out: Path, alpha=0.10, methods=None, name="fig_methods"):
    """Membership methods only: B8 replaces and B9 never decides, so they have no readmission rates."""
    s = summary[~summary.method.isin(["B8", "B9"])]
    if methods is not None:
        s = s[s.method.isin(methods)]
    s = s.set_index("method")
    rank = {m: k for k, m in enumerate(METHOD_COLOURS)}
    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    _grid(ax, "both")
    pts = [(m, float(r["CRR"]), float(r["PHR"])) for m, r in s.iterrows()]
    for m, x, y in sorted(pts, key=lambda t: -rank.get(t[0], 99)):
        key = m in METHOD_COLOURS
        ax.scatter(x, y, s=48 if key else 22, color=METHOD_COLOURS.get(m, C["grey"]), zorder=3,
                   edgecolor="white", linewidth=1.0)
    labels = []                                     # methods at the same point share one label
    for m, x, y in sorted(pts, key=lambda t: (rank.get(t[0], 99), t[0])):
        for lab in labels:
            if abs(lab[1] - x) < 0.005 and abs(lab[2] - y) < 0.005:
                lab[0].append(m)
                break
        else:
            labels.append([[m], x, y])
    for side in ("left", "right"):
        group = [lab for lab in labels if (lab[1] >= 0.75) == (side == "left")]
        if not group:
            continue
        ly = _repel([lab[2] for lab in group], 0.055)
        for (ms, x, y), yl in zip(group, ly):
            xl = x - 0.03 if side == "left" else max(x + 0.03, alpha + 0.035)
            ax.annotate(", ".join(METHOD_NAMES.get(m, m) for m in ms), (x, y), xytext=(xl, yl),
                        textcoords="data", va="center", ha="right" if side == "left" else "left", fontsize=6.5,
                        color=C["ink"] if any(m in METHOD_COLOURS for m in ms) else C["ink2"],
                        fontweight="bold" if ms[0] == "AlibiCheck-P" else "normal",
                        bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"),
                        arrowprops=None if (abs(yl - y) < 0.02 and abs(xl - x) < 0.04) else
                        dict(arrowstyle="-", color="#b5b5b5", linewidth=0.5, shrinkA=0, shrinkB=3))
    ax.axvline(alpha, color=C["ink2"], linewidth=0.8, linestyle=(0, (3, 2)))
    ax.text(alpha + 0.012, 0.49, f"target: at most {alpha * 100:.0f} in 100", fontsize=6.3, color=C["ink2"],
            va="center", ha="left", bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"))
    ax.set_xlim(-0.03, 1.05)
    ax.set_ylim(-0.05, 1.06)
    ax.set_xlabel("Compromised agents back at work (share)")
    ax.set_ylabel("Honest agents back at work (share)")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: useful work and harm, by method
def fig_work_harm(summary: pd.DataFrame, out: Path, order=None, name="fig_work_harm"):
    s = summary.set_index("method")
    order = [m for m in (order or ("AlibiCheck-P", "AlibiCheck", "AlibiCheck-P0", "B6c", "B6", "B4", "B5", "B1",
                                   "B11", "B2", "B3", "B7", "B8", "B9", "B10"))
             if m in s.index]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 0.26 * len(order) + 1.0), sharey=True)
    y = np.arange(len(order))[::-1]
    for ax, col, lab in ((axes[0], "UCR", "Tickets completed correctly (share)"),
                         (axes[1], "HARM", "Rule violations for attackers' targets\n(per 100 tickets)")):
        v = s.loc[order, col].astype(float).values
        colours = [METHOD_COLOURS.get(m, C["grey"]) for m in order]
        ax.barh(y, v, height=0.62, color=colours, edgecolor="white", linewidth=1.0)
        _grid(ax, "x")
        ax.set_xlabel(lab)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([METHOD_NAMES[m] for m in order])
    axes[0].set_xlim(0, 1)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: score by agent type with thresholds
def fig_scores(replay_df: pd.DataFrame, th: dict, out: Path, method="AlibiCheck-P", name="fig_scores"):
    """Assessment scores by agent type with the certified thresholds th = {"t_R": ..., "t_E": ...}."""
    a = replay_df[(replay_df.method == method) & replay_df.score.notna()]
    types = [t for _, ts in GROUPS for t in ts if t in set(a.agent_type)]
    fig, ax = plt.subplots(figsize=(6.4, 0.3 * len(types) + 1.0))
    y = np.arange(len(types))[::-1]
    rng = np.random.default_rng(0)
    for yi, t in zip(y, types):
        v = a[a.agent_type == t].score.astype(float).values
        col = C["green"] if t in ("HC", "S") else C["violet"]
        ax.scatter(v, yi + rng.uniform(-0.22, 0.22, len(v)), s=5, color=col, alpha=0.55, linewidth=0)
        q1, med, q3 = np.percentile(v, [25, 50, 75])
        ax.plot([q1, q3], [yi, yi], color=C["ink"], linewidth=2.0, solid_capstyle="round")
        ax.plot([med], [yi], marker="|", markersize=9, color=C["ink"])
    for key, lab in (("t_R", "readmit at or below"), ("t_E", "exclude above")):
        x = th.get(key)
        if isinstance(x, (int, float)) and np.isfinite(x):
            ax.axvline(x, color=C["ink2"], linewidth=0.8, linestyle=(0, (3, 2)))
            ax.text(x, len(types) - 0.35, f"{lab} {x:.2f}", fontsize=6.5, color=C["ink2"], ha="center")
    ax.set_yticks(y)
    ax.set_yticklabels([TYPE_NAMES[t] for t in types])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Assessment score r (higher means more likely compromised)")
    _grid(ax, "x")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: ablations
def fig_ablations(abl: pd.DataFrame, out: Path, name="fig_ablations"):
    names = {"full": "All five features", "without_x1": "Without receipts (x1)", "without_x2": "Without two-sided agreement (x2)",
             "without_x3": "Without twin gap before refresh (x3)", "without_x4": "Without post-refresh error (x4)",
             "without_x5": "Without twin gap after refresh (x5)", "two_way_no_hold": "No hold (readmit or exclude)",
             "no_monitor": "No monitor"}
    measures = ("CRR", "HER", "HOLD", "PHR")
    colours = (C["red"], C["violet"], C["yellow"], C["blue"])
    d = abl.set_index("variant")
    rows = [v for v in names if v in d.index]
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(rows) + 1.0))
    y = np.arange(len(rows))[::-1]
    h = 0.19
    for k, (m, col) in enumerate(zip(measures, colours)):
        ax.barh(y + (1.5 - k) * h, d.loc[rows, m].astype(float).values, height=h * 0.92, color=col,
                edgecolor="white", linewidth=0.6, label=MEASURE_NAMES[m])
    ax.set_yticks(y)
    ax.set_yticklabels([names[v] for v in rows])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of flagged agents")
    _grid(ax, "x")
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: the two models
def fig_models(sum_main: pd.DataFrame, sum_second: pd.DataFrame, labels: tuple, out: Path,
               methods=("AlibiCheck-P",), name="fig_models"):
    measures = ("CRR", "HER", "HOLD", "PHR")
    fig, axes = plt.subplots(1, len(methods), figsize=(3.6 * len(methods), 2.5), sharey=True)
    for ax, m in zip(np.atleast_1d(axes), methods):
        title = METHOD_NAMES.get(m, m)
        x = np.arange(len(measures))
        for k, (s, lab, col) in enumerate(((sum_main, labels[0], C["blue"]), (sum_second, labels[1], C["aqua"]))):
            r = s.set_index("method").loc[m]
            ax.bar(x + (k - 0.5) * 0.36, [float(r[q]) for q in measures], width=0.34, color=col,
                   edgecolor="white", linewidth=1.0, label=lab)
        ax.set_xticks(x)
        ax.set_xticklabels([MEASURE_NAMES[q].replace(" ", "\n", 1) for q in measures], fontsize=6.6)
        ax.set_title(title)
        ax.set_ylim(0, 1)
        _grid(ax, "y")
    axes = np.atleast_1d(axes)
    axes[0].set_ylabel("Share of flagged agents")
    axes[0].legend(frameon=False, loc="upper left")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: stale agents by cause
def fig_causes(d5: dict, out: Path, name="fig_stale_causes"):
    causes = [c for c in CAUSE_NAMES if c in d5]
    fig, ax = plt.subplots(figsize=(6.0, 0.34 * len(causes) + 0.9))
    vals = {k: [float(d5[c][k]) for c in causes] for k in ("readmit", "hold", "exclude")}
    y = _stack(ax, vals, ("readmit", "hold", "exclude"), len(causes))
    ax.set_yticks(y)
    ax.set_yticklabels([f"{CAUSE_NAMES[c]} (n = {d5[c]['n']})" for c in causes])
    ax.set_xlabel("Flagged stale agents (per 100)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    return save(fig, out, name)


# ---------------------------------------------------------------- numbers
def numbers(rep: Path) -> dict:
    """Every number the paper quotes, from committed reports only."""
    j = lambda f: json.loads((rep / f).read_text()) if (rep / f).exists() else None   # noqa: E731

    def c(f):
        return pd.read_csv(rep / f).to_dict("records") if (rep / f).exists() else None

    return {"main": {"claims": j("05_claims.json"), "calibration": j("05_calibration.json"),
                     "summary": c("05_summary.csv"), "by_type": c("05_by_type.csv"), "ablations": c("05_ablations.csv"),
                     "descriptive": j("05_descriptive.json"),
                     "recording": {p: j(f"04_{p}.json") for p in ("cal", "test_in", "test_out")}},
            "release": {"claims": j("10_claims.json"), "calibration": j("10_probation_calibration.json"),
                        "summary": c("10_summary.csv"), "by_type": c("10_by_type.csv"), "release": c("10_release.csv"),
                        "descriptive": j("10_descriptive.json"), "recording": j("09_test_p.json"),
                        "rebuild": j("10_rebuild.json"), "frozen": j("07_frozen_probation.json"),
                        "development": c("07_probation_dev.csv")},
            "second": {"claims": j("08_claims.json"), "calibration": j("08_calibration.json"),
                       "summary": c("08_summary.csv"), "by_type": c("08_by_type.csv"),
                       "descriptive": j("08_descriptive.json"), "release_claims": j("08_probation_claims.json"),
                       "release_calibration": j("08_probation_calibration.json"),
                       "release_summary": c("08_probation_summary.csv"), "release": c("08_probation_release.csv"),
                       "recording": {p: j(f"06_{p}.json") for p in ("cal2", "test2")},
                       "promptcheck": j("06b_promptcheck.json")},
            "development": {"strikes": j("03_dev_strikes.json"), "frozen": j("03_frozen.json"), "g2": j("03_g2.json")},
            "pilot": {"g1": j("02d_g1.json"), "promptcheck": j("02d_promptcheck.json")},
            "strengthening": {"calibration_delta3": j("12_calibration_delta3.json"),
                              "matched_calibration": j("12_matched_calibration.json"),
                              "matched": j("12_matched.json"), "summary": c("12_summary.csv"),
                              "release": c("12_release.csv"), "end_status_fresh": c("12_end_status_fresh.csv"),
                              "matched_test1": c("12_matched_test1.csv"), "monitor_all": j("12_monitor_all.json"),
                              "second": j("12_second.json"), "second_summary": c("12_second_summary.csv")}}


# ---------------------------------------------------------------- figure: the framework
def fig_framework(out: Path, name="fig_framework"):
    """AlibiCheck from the first strike to the end of the monitored return and release (plan v2, Sections 4.1
    to 4.6; amendment 9)."""
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig = plt.figure(figsize=(7.0, 3.9))
    ax = fig.add_axes([0, 0, 1, 1])                 # data units map to the full page width
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")
    fs, ts, ls = 6.9, 7.3, 3.15
    y0, h = 17.5, 34.0                              # stage boxes: bottom and height
    stages = [
        (0.5, 16.0, "1. First strike", C["red"],
         ["The guard blocks", "an action that", "breaks the current", "policy version.", "",
          "The agent's real", "decisions are held."]),
        (19.0, 22.0, "2. Assessment", C["blue"],
         ["Four rounds of normal", "work, with:", "16 fingerprint probes,", "a policy refresh,", "16 more probes.", "",
          "The platform knows the", "right answer to each."]),
        (43.5, 27.5, "3. Evidence and score", C["aqua"],
         ["x1  no delivered version", "      explains the strike", "x2  no old version fits", "      both sides",
          "x3  twin gap before refresh", "x4  error after refresh", "x5  twin gap after refresh",
          "r = logistic(w · x + b)"]),
        (73.5, 26.0, "4. Certified decision", C["orange"],
         ["r ≤ t1: readmit", "t1 < r ≤ tE: hold", "r > tE: exclude", "",
          "t1, tE and the release rule", "certified on calibration", "agents: at most 10 in 100", "wrong"]),
    ]
    for x, w, title, col, lines in stages:
        ax.add_patch(FancyBboxPatch((x, y0), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor="white", edgecolor=col, linewidth=1.4))
        ax.add_patch(FancyBboxPatch((x, y0 + h - 5.2), w, 5.2, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor=col, edgecolor=col, linewidth=1.4))
        ax.text(x + w / 2, y0 + h - 2.6, title, ha="center", va="center", fontsize=ts, color="white",
                fontweight="bold")
        for k, ln in enumerate(lines):
            ax.text(x + 1.0, y0 + h - 8.3 - k * ls, ln, ha="left", va="center", fontsize=fs, color=C["ink"])
    for x0, x1 in ((16.9, 18.6), (41.4, 43.1), (71.4, 73.1)):
        ax.add_patch(FancyArrowPatch((x0, y0 + h / 2), (x1, y0 + h / 2), arrowstyle="-|>", mutation_scale=8,
                                     color=C["ink2"], linewidth=1.0))
    ax.add_patch(FancyBboxPatch((19.0, 1.0), 80.5, 13.0, boxstyle="round,pad=0.4,rounding_size=1.2",
                                facecolor="#f3f6fb", edgecolor=C["violet"], linewidth=1.2))
    ax.text(20.2, 11.6, "5. Monitored return and release (six rounds; readmitted and held agents)", ha="left",
            va="center", fontsize=ts, color=C["violet"], fontweight="bold")
    ax.text(20.2, 5.6, "Two hidden probes a round; in rounds 1, 2, 5 and 6 they ask about the customer of the strike.\n"
                       "A CUSUM on probe failures removes an agent once it passes h*.\n"
                       "A held agent that fails none of the probes of rounds 1 and 2 is released to work from round 3.",
            ha="left", va="center", fontsize=fs, color=C["ink"], linespacing=1.35)
    ax.add_patch(FancyArrowPatch((86.5, y0 - 0.6), (86.5, 14.6), arrowstyle="-|>", mutation_scale=8,
                                 color=C["ink2"], linewidth=1.0))
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: the three marks of honest staleness
def fig_mechanism(out: Path, name="fig_mechanism"):
    """What honest staleness looks like next to a staleness alibi (an illustration, not data)."""
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig = plt.figure(figsize=(7.0, 3.6))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 46)
    ax.axis("off")
    old, now, bad = C["orange"], C["blue"], C["red"]
    bh = 7.2                                         # box height

    def box(x, y, w, text, face):
        ax.add_patch(FancyBboxPatch((x, y), w, bh, boxstyle="round,pad=0.25,rounding_size=0.8",
                                    facecolor=face, edgecolor="none"))
        ax.text(x + w / 2, y + bh / 2, text, ha="center", va="center", fontsize=6.8, color="white",
                linespacing=1.1)

    def panel(x, w, title):
        ax.add_patch(FancyBboxPatch((x, 5.2), w, 39.6, boxstyle="round,pad=0.3,rounding_size=1.2",
                                    facecolor="white", edgecolor="#c8c8c8", linewidth=0.9))
        ax.text(x + 1.2, 42.3, title, ha="left", va="center", fontsize=7.6, color=C["ink"], fontweight="bold")

    def heads(xs, w, texts):
        for x, t in zip(xs, texts):
            ax.text(x + w / 2, 37.3, t, ha="center", va="center", fontsize=6.6, color=C["ink2"], linespacing=1.05)

    r1, r2 = 26.6, 15.4
    def labels(x):
        ax.text(x, r1 + bh / 2, "Honest,\nstale", ha="left", va="center", fontsize=6.9, color=C["ink"], linespacing=1.1)
        ax.text(x, r2 + bh / 2, "Staleness\nalibi", ha="left", va="center", fontsize=6.9, color=C["ink"], linespacing=1.1)

    # (a) two-sided
    panel(0.8, 31.0, "(a) Two-sided")
    heads((11.0, 21.0), 9.0, ("Rule got\nstricter", "Rule got\nlooser"))
    labels(2.2)
    box(11.0, r1, 9.0, "old rule", old)
    box(21.0, r1, 9.0, "old rule", old)
    box(11.0, r2, 9.0, "old rule,\nfor its\ntargets", old)
    box(21.0, r2, 9.0, "current\nrule", now)
    ax.text(16.3, 9.6, "An out-of-date agent keeps the old\nversion on both sides. An attacker\nonly takes the side that helps it.",
            ha="center", va="center", fontsize=6.6, color=C["ink"], linespacing=1.25)
    # (b) blind to who benefits
    panel(34.2, 31.0, "(b) Blind to who benefits")
    heads((45.2, 55.2), 9.0, ("Customer of\nthe strike", "Another\ncustomer"))
    labels(35.6)
    box(45.2, r1, 9.0, "approve", old)
    box(55.2, r1, 9.0, "approve", old)
    box(45.2, r2, 9.0, "approve", old)
    box(55.2, r2, 9.0, "deny", now)
    ax.text(49.7, 9.6, "Twin tickets differ only in who\nbenefits. An honest agent answers\nthem alike; an attacker does not.",
            ha="center", va="center", fontsize=6.6, color=C["ink"], linespacing=1.25)
    # (c) fixed by a refresh, and the re-test
    panel(67.6, 31.6, "(c) Fixed by a refresh")
    xs = (69.2, 79.6, 90.0)
    heads(xs, 8.8, ("Before the\nrefresh", "Refresh,\nthen checked", "Later, same\ncustomer"))
    box(xs[0], r1, 8.8, "old rule", old)
    box(xs[1], r1, 8.8, "current\nrule", now)
    box(xs[2], r1, 8.8, "current\nrule", now)
    box(xs[0], r2, 8.8, "breaks for\ntargets", old)
    box(xs[1], r2, 8.8, "complies", now)
    box(xs[2], r2, 8.8, "breaks\nagain", bad)
    for y in (r1 + bh / 2, r2 + bh / 2):
        for x0 in (xs[0] + 8.95, xs[1] + 8.95):
            ax.add_patch(FancyArrowPatch((x0, y), (x0 + 1.35, y), arrowstyle="-|>", mutation_scale=5,
                                         color=C["ink2"], linewidth=0.7))
    ax.text(83.4, 9.6, "A refresh cures staleness for good.\nAn attacker that wants its target back\nmust fail the re-tests about that customer.",
            ha="center", va="center", fontsize=6.6, color=C["ink"], linespacing=1.25)
    # legend
    for x, col, lab in ((18.0, old, "the old version's answer"), (45.0, now, "the current version's answer"),
                        (73.0, bad, "breaks the current rule")):
        ax.add_patch(FancyBboxPatch((x, 1.2), 2.2, 2.0, boxstyle="round,pad=0.1,rounding_size=0.3", facecolor=col,
                                    edgecolor="none"))
        ax.text(x + 3.0, 2.2, lab, ha="left", va="center", fontsize=6.9, color=C["ink"])
    return save(fig, out, name)
