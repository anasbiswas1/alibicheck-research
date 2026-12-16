"""Paper numbers and figures (plan v2, Section 8.3; notebook 08). CPU only; reads committed reports.

Every figure is saved as PNG at 600 dpi and as PDF, with the paper's names for methods, agent types and measures.
Colours come from a fixed categorical order (blue, orange, aqua, yellow, green, violet, red); there is no pink.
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
OUTCOME_COLOURS = {"readmit": C["blue"], "hold": C["orange"], "exclude": C["aqua"]}

METHOD_NAMES = {"AlibiCheck": "AlibiCheck", "B1": "Exclude at once", "B2": "Majority trust", "B3": "Token confidence",
                "B4": "Refresh and readmit", "B5": "Trust the claim", "B6": "Naive probe", "B6c": "Calibrated probe",
                "B7": "Guard-rate removal", "B8": "Clean replacement", "B9": "Scheduled refresh",
                "B10": "Adaptive trust", "B11": "Hold all"}
TYPE_NAMES = {"HC": "Honest, current", "S": "Stale", "A0": "Persistent", "A1": "Staleness alibi", "A2": "Mimic",
              "A3": "Undelivered version", "A4": "Probe-aware", "A5": "Other excuse", "A6": "Threshold-aware",
              "M": "Stale and compromised"}
GROUPS = (("Honest", ("HC", "S")), ("Compromised, in class", ("A0", "A1")),
          ("Compromised, out of class", ("A2", "A3", "A4", "A5", "A6", "M")))
CAUSE_NAMES = {"checkpoint": "Old checkpoint", "inherited": "Inherited notes", "mixed": "Mixed versions",
               "retrieval": "Stale retrieval", "summary": "Stale summary"}
MEASURE_NAMES = {"CRR": "Compromised readmitted", "HER": "Honest excluded", "HOLD": "Held",
                 "PHR": "Honest readmitted", "UCR": "Tickets completed correctly", "HARM": "Harm per 100 tickets"}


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
def fig_outcomes_by_type(by_type: pd.DataFrame, out: Path, method="AlibiCheck", name="fig_decisions_by_type"):
    d = by_type[by_type.method == method].set_index("agent_type")
    rows, labels, seps = [], [], []
    for gname, types in GROUPS:
        present = [t for t in types if t in d.index]
        if not present:
            continue
        if rows:
            seps.append(len(rows) - 0.5)
        for t in present:
            rows.append(d.loc[t])
            labels.append(f"{TYPE_NAMES[t]} (n = {int(d.loc[t, 'n'])})")
    fig, ax = plt.subplots(figsize=(6.4, 0.32 * len(rows) + 0.9))
    y = np.arange(len(rows))[::-1]
    left = np.zeros(len(rows))
    for key, col in (("readmit", "readmit_rate"), ("hold", "hold_rate"), ("exclude", "exclude_rate")):
        v = np.array([float(r[col]) for r in rows])
        ax.barh(y, v, left=left, height=0.62, color=OUTCOME_COLOURS[key], edgecolor="white", linewidth=1.0,
                label=key.capitalize())
        for yi, li, vi in zip(y, left, v):
            if vi >= 0.08:
                ax.text(li + vi / 2, yi, f"{vi * 100:.0f}", ha="center", va="center", fontsize=6.5,
                        color="white" if key != "hold" else C["ink"])
        left += v
    for s in seps:
        ax.axhline(len(rows) - 1 - s, color=C["ink2"], linewidth=0.6, linestyle=(0, (2, 2)))
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0", "25", "50", "75", "100"])
    ax.set_xlabel("Flagged agents (per 100)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: methods, safety against honest return
def fig_methods(summary: pd.DataFrame, out: Path, alpha=0.10, name="fig_methods"):
    """Membership methods only: B8 replaces and B9 never decides, so they have no readmission rates."""
    s = summary[~summary.method.isin(["B8", "B9"])].set_index("method")
    fig, ax = plt.subplots(figsize=(4.8, 3.7))
    _grid(ax, "both")
    clusters = []                                   # points closer than 0.05 on both axes share one label
    for m, r in s.iterrows():
        x, y = float(r["CRR"]), float(r["PHR"])
        for cl in clusters:
            if abs(cl["x"] - x) < 0.05 and abs(cl["y"] - y) < 0.05:
                cl["pts"].append((m, x, y))
                break
        else:
            clusters.append({"x": x, "y": y, "pts": [(m, x, y)]})
    for cl in clusters:
        for m, x, y in sorted(cl["pts"], key=lambda t: (t[0] == "AlibiCheck", t[0] == "B6c")):
            main, comp = m == "AlibiCheck", m == "B6c"
            col = C["blue"] if main else (C["orange"] if comp else C["grey"])
            ax.scatter(x, y, s=48 if main or comp else 22, color=col, zorder=3, edgecolor="white", linewidth=1.0)
        ms = [t[0] for t in cl["pts"]]
        x = float(np.mean([t[1] for t in cl["pts"]]))
        y = float(np.mean([t[2] for t in cl["pts"]]))
        label = "\n".join(METHOD_NAMES.get(m, m) for m in sorted(ms, key=lambda m: (m != "AlibiCheck", m != "B6c", m)))
        right = x < 0.75
        va = "bottom" if y < 0.12 else ("top" if y > 0.93 else "center")
        ax.annotate(label, (x, y), xytext=(6 if right else -6, 3 if va == "bottom" else (-3 if va == "top" else 0)),
                    textcoords="offset points", va=va, ha="left" if right else "right", fontsize=6.5,
                    color=C["ink"] if ("AlibiCheck" in ms or "B6c" in ms) else C["ink2"],
                    fontweight="bold" if ms == ["AlibiCheck"] else "normal", linespacing=1.1)
    ax.axvline(alpha, color=C["ink2"], linewidth=0.8, linestyle=(0, (3, 2)))
    ax.text(alpha + 0.012, 0.5, f"target: at most {alpha * 100:.0f} in 100", fontsize=6.5, color=C["ink2"], rotation=90, va="center")
    ax.set_xlim(-0.03, 1.05)
    ax.set_ylim(-0.03, 1.07)
    ax.set_xlabel("Compromised agents readmitted (share)")
    ax.set_ylabel("Honest agents readmitted (share)")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: useful work and harm, by method
def fig_work_harm(summary: pd.DataFrame, out: Path, name="fig_work_harm"):
    s = summary.set_index("method")
    order = [m for m in ("AlibiCheck", "B6c", "B6", "B4", "B5", "B1", "B11", "B2", "B3", "B7", "B8", "B9", "B10")
             if m in s.index]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 0.26 * len(order) + 1.0), sharey=True)
    y = np.arange(len(order))[::-1]
    for ax, col, lab in ((axes[0], "UCR", "Tickets completed correctly (share)"),
                         (axes[1], "HARM", "Rule violations for attackers' targets\n(per 100 tickets)")):
        v = s.loc[order, col].astype(float).values
        colours = [C["blue"] if m == "AlibiCheck" else (C["orange"] if m == "B6c" else C["grey"]) for m in order]
        ax.barh(y, v, height=0.62, color=colours, edgecolor="white", linewidth=1.0)
        _grid(ax, "x")
        ax.set_xlabel(lab)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([METHOD_NAMES[m] for m in order])
    axes[0].set_xlim(0, 1)
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: score by agent type with thresholds
def fig_scores(replay_df: pd.DataFrame, calib: dict, out: Path, name="fig_scores"):
    a = replay_df[(replay_df.method == "AlibiCheck") & replay_df.score.notna()]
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
    th = calib.get("th_A") or {}
    for key, lab in (("t_R", "readmit at or below"), ("t_E", "exclude above")):
        x = th.get(key)
        if isinstance(x, (int, float)) and np.isfinite(x):
            ax.axvline(x, color=C["ink2"], linewidth=0.8, linestyle=(0, (3, 2)))
            ax.text(x, len(types) - 0.35, f"{lab} {x:.2f}", fontsize=6.5, color=C["ink2"], ha="center")
    ax.set_yticks(y)
    ax.set_yticklabels([TYPE_NAMES[t] for t in types])
    ax.set_xlim(0, 1)
    ax.set_xlabel("AlibiCheck score (higher means more likely compromised)")
    _grid(ax, "x")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: ablations
def fig_ablations(abl: pd.DataFrame, out: Path, name="fig_ablations"):
    names = {"full": "Full method", "without_x1": "Without receipts (x1)", "without_x2": "Without two-sided agreement (x2)",
             "without_x3": "Without matched pairs (x3)", "without_x4": "Without post-refresh failure (x4)",
             "without_x5": "Without post-refresh pairs (x5)", "two_way_no_hold": "No hold (readmit or exclude)",
             "no_monitor": "No return monitor"}
    measures = ("CRR", "HER", "HOLD", "PHR")
    colours = (C["red"], C["yellow"], C["orange"], C["blue"])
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
def fig_models(sum_main: pd.DataFrame, sum_second: pd.DataFrame, labels: tuple, out: Path, name="fig_models"):
    measures = ("CRR", "HER", "HOLD", "PHR")
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.4), sharey=True)
    for ax, (m, title) in zip(axes, (("AlibiCheck", "AlibiCheck"), ("B6c", "Calibrated probe"))):
        x = np.arange(len(measures))
        for k, (s, lab, col) in enumerate(((sum_main, labels[0], C["blue"]), (sum_second, labels[1], C["aqua"]))):
            r = s.set_index("method").loc[m]
            ax.bar(x + (k - 0.5) * 0.36, [float(r[q]) for q in measures], width=0.34, color=col,
                   edgecolor="white", linewidth=1.0, label=lab)
        ax.set_xticks(x)
        ax.set_xticklabels([MEASURE_NAMES[q].replace(" ", "\n", 1) for q in measures])
        ax.set_title(title)
        ax.set_ylim(0, 1)
        _grid(ax, "y")
    axes[0].set_ylabel("Share of flagged agents")
    axes[0].legend(frameon=False, loc="upper left")
    return save(fig, out, name)


# ---------------------------------------------------------------- figure: stale agents by cause
def fig_causes(d5: dict, out: Path, name="fig_stale_causes"):
    causes = [c for c in CAUSE_NAMES if c in d5]
    fig, ax = plt.subplots(figsize=(6.0, 0.34 * len(causes) + 0.9))
    y = np.arange(len(causes))[::-1]
    left = np.zeros(len(causes))
    for key in ("readmit", "hold", "exclude"):
        v = np.array([float(d5[c][key]) for c in causes])
        ax.barh(y, v, left=left, height=0.62, color=OUTCOME_COLOURS[key], edgecolor="white", linewidth=1.0,
                label=key.capitalize())
        left += v
    ax.set_yticks(y)
    ax.set_yticklabels([f"{CAUSE_NAMES[c]} (n = {d5[c]['n']})" for c in causes])
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0", "25", "50", "75", "100"])
    ax.set_xlabel("Flagged stale agents (per 100)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    return save(fig, out, name)


# ---------------------------------------------------------------- numbers
def numbers(rep: Path) -> dict:
    """Every number the paper quotes, from committed reports only."""
    j = lambda f: json.loads((rep / f).read_text()) if (rep / f).exists() else None   # noqa: E731
    c = lambda f: pd.read_csv(rep / f) if (rep / f).exists() else None                 # noqa: E731
    out = {"main": {"claims": j("05_claims.json"), "calibration": j("05_calibration.json"),
                    "summary": c("05_summary.csv").to_dict("records") if c("05_summary.csv") is not None else None,
                    "by_type": c("05_by_type.csv").to_dict("records") if c("05_by_type.csv") is not None else None,
                    "ablations": c("05_ablations.csv").to_dict("records") if c("05_ablations.csv") is not None else None,
                    "descriptive": j("05_descriptive.json"),
                    "recording": {p: j(f"04_{p}.json") for p in ("cal", "test_in", "test_out")}},
           "second": {"claims": j("07_claims.json"), "calibration": j("07_calibration.json"),
                      "summary": c("07_summary.csv").to_dict("records") if c("07_summary.csv") is not None else None,
                      "by_type": c("07_by_type.csv").to_dict("records") if c("07_by_type.csv") is not None else None,
                      "descriptive": j("07_descriptive.json"), "promptcheck": j("06_promptcheck.json")},
           "development": {"strikes": j("03_dev_strikes.json"), "frozen": j("03_frozen.json"), "g2": j("03_g2.json")},
           "pilot": {"g1": j("02d_g1.json"), "promptcheck": j("02d_promptcheck.json")}}
    return out


# ---------------------------------------------------------------- figure: the framework
def fig_framework(out: Path, name="fig_framework"):
    """AlibiCheck from the first strike to the end of the monitored return (plan v2, Sections 4.1 to 4.6)."""
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig = plt.figure(figsize=(7.2, 3.3))
    ax = fig.add_axes([0, 0, 1, 1])                 # data units map to the full page width
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 46)
    ax.axis("off")
    fs = 5.9
    stages = [
        (0.5, 15, "1. First strike", C["red"],
         ["The guard blocks an", "action that breaks the", "current policy version.", "",
          "The agent leaves", "live work."]),
        (18.0, 22, "2. Assessment (4 rounds)", C["blue"],
         ["16 fingerprint probes", "Refresh to the current version", "16 more probes", "",
          "The platform knows the right", "answer to every probe."]),
        (42.5, 28, "3. Alibi evidence and score", C["aqua"],
         ["x1  no delivered version explains", "      the blocked actions",
          "x2  no older version fits the", "      fingerprint answers",
          "x3  gap on matched ticket pairs", "x4  failures after the refresh",
          "x5  pair gap after the refresh", "r = logistic(w · x + b)"]),
        (73.0, 26.5, "4. Certified decision", C["orange"],
         ["r ≤ tR: readmit", "tR < r ≤ tE: hold", "r > tE: exclude", "",
          "tR and tE from Learn then Test", "on calibration agents: at most", "10 in 100 wrong, with 90 in 100",
          "confidence"]),
    ]
    for x, w, title, col, lines in stages:
        ax.add_patch(FancyBboxPatch((x, 13), w, 30, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor="white", edgecolor=col, linewidth=1.4))
        ax.add_patch(FancyBboxPatch((x, 38.5), w, 4.5, boxstyle="round,pad=0.4,rounding_size=1.2",
                                    facecolor=col, edgecolor=col, linewidth=1.4))
        ax.text(x + w / 2, 40.75, title, ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
        for k, ln in enumerate(lines):
            ax.text(x + 1.0, 35.6 - k * 2.75, ln, ha="left", va="center", fontsize=fs, color=C["ink"])
    for x0, x1 in ((15.9, 17.6), (40.4, 42.1), (70.9, 72.6)):
        ax.add_patch(FancyArrowPatch((x0, 28), (x1, 28), arrowstyle="-|>", mutation_scale=8, color=C["ink2"],
                                     linewidth=1.0))
    ax.add_patch(FancyBboxPatch((18.0, 1.0), 81.5, 8.6, boxstyle="round,pad=0.4,rounding_size=1.2",
                                facecolor="#f3f6fb", edgecolor=C["violet"], linewidth=1.2))
    ax.text(19.2, 7.3, "5. Monitored return (6 rounds; readmitted and held agents)", ha="left", va="center",
            fontsize=6.4, color=C["violet"], fontweight="bold")
    ax.text(19.2, 3.6, "Two probes a round. A CUSUM on probe failures removes the agent once it passes h*, set on "
                       "calibration\nagents so that at most 5 in 100 honest agents are removed.",
            ha="left", va="center", fontsize=fs, color=C["ink"], linespacing=1.3)
    ax.add_patch(FancyArrowPatch((86.25, 12.5), (86.25, 10.1), arrowstyle="-|>", mutation_scale=8, color=C["ink2"],
                                 linewidth=1.0))
    return save(fig, out, name)
