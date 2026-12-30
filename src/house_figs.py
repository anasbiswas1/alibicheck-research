"""Paper figures for the twelve-round return (notebook 16): the three marks (Fig. 1), the framework (Fig. 2), the
decision and end status by agent type (Fig. 3), the methods by their two errors, the scores, useful work and harm,
and the two models. Explanatory figures use numbered colour panels, simple icons and a key row; every figure is
drawn at the LNCS text width of 4.8 in so that every letter, subscripts included, is at least 6 pt when printed.
Saved as vector PDF and as PNG at 1200 dpi. make_all reads only committed reports."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle, Wedge  # noqa: E402

INK, MUTED = "#191919", "#5c5c5c"
WHITE, LGREY, GREY = "#ffffff", "#e6e6e6", "#8a8a8a"
BLUE, DBLUE, LBLUE = "#257de0", "#0b4fa0", "#dce9fa"
CYAN, DCYAN, LCYAN = "#0e8fa3", "#0b5f6c", "#dff2f5"
GREEN, DGREEN, LGREEN = "#00a37a", "#04704f", "#dff5ee"
PURPLE, DPURPLE, LPURPLE = "#7c3aed", "#4c1d95", "#ece7fb"
AMBER, DAMBER, LAMBER = "#d98e04", "#7a5200", "#fdf1d4"
SLATE, DSLATE, LSLATE = "#546e7a", "#263238", "#eceff1"
RED, DRED, LRED = "#e03b2f", "#a3241b", "#fde6e3"
ORANGE = "#f47230"
OK_G = "#1d8a36"
WIDTH = 4.8
FS, FSS, FT = 6.3, 6.0, 7.0          # body, small, panel titles (points at printed size)
OVERLAPS: dict = {}


# ---------------------------------------------------------------- primitives
def _rbox(ax, xy, w, h, fc, ec="none", lw=0.7, r=0.6, z=1, ls="-"):
    ax.add_patch(FancyBboxPatch(xy, w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def _arr(ax, a, b, color=INK, lw=0.9, ls="-", ms=6, z=4, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw, linestyle=ls, zorder=z,
                                 shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))


def _txt(ax, x, y, s, fs=FS, color=INK, ha="center", va="center", weight="normal", z=7, style="normal", family=None):
    kw = {"family": family} if family else {}
    return ax.text(x, y, s, fontsize=fs, color=color, ha=ha, va=va, weight=weight, zorder=z, linespacing=1.15,
                   style=style, **kw)


def _panel(ax, x0, x1, y0, y1, num, title, fc, ec, fs=FT):
    _rbox(ax, (x0, y0), x1 - x0, y1 - y0, fc, r=1.0, z=0)
    ax.add_patch(Circle((x0 + 2.4, y1 - 2.5), 1.65, fc=ec, ec="none", zorder=2))
    _txt(ax, x0 + 2.4, y1 - 2.5, num, fs=FT, color=WHITE, weight="bold")
    _txt(ax, x0 + 4.7, y1 - 2.5, title, fs=fs, weight="bold", ha="left")


def _agent(ax, x, y, s=1.0, color=BLUE, z=5):
    _rbox(ax, (x - 1.5 * s, y - 1.1 * s), 3.0 * s, 2.3 * s, color, r=0.55 * s, z=z)
    for dx in (-0.62, 0.62):
        ax.add_patch(Circle((x + dx * s, y + 0.1 * s), 0.36 * s, fc=WHITE, ec="none", zorder=z + 1))
    ax.plot([x - 0.5 * s, x + 0.5 * s], [y - 0.62 * s, y - 0.62 * s], color=WHITE, lw=0.7, zorder=z + 1,
            solid_capstyle="round")
    ax.plot([x, x], [y + 1.2 * s, y + 1.75 * s], color=color, lw=0.8, zorder=z)
    ax.add_patch(Circle((x, y + 1.9 * s), 0.3 * s, fc=color, ec="none", zorder=z))


def _person(ax, x, y, s=1.0, color=BLUE, z=5):
    ax.add_patch(Circle((x, y + 1.6 * s), 0.95 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(Wedge((x, y - 0.2 * s), 1.9 * s, 0, 180, fc=color, ec="none", zorder=z))


def _lock(ax, x, y, s=1.0, color=RED, z=8):
    ax.add_patch(Arc((x, y + 0.45 * s), 1.1 * s, 1.3 * s, theta1=0, theta2=180, color=color, lw=1.0 * s, zorder=z))
    for dx in (-0.55, 0.55):
        ax.plot([x + dx * s, x + dx * s], [y + 0.1 * s, y + 0.45 * s], color=color, lw=1.0 * s, zorder=z)
    _rbox(ax, (x - 0.85 * s, y - 0.75 * s), 1.7 * s, 1.0 * s, color, r=0.15 * s, z=z)


def _page(ax, x, y, w=2.6, h=3.2, ec=BLUE, fc=WHITE, lw=0.8, z=5, lines=3, hl=None, hlc="#ffd28f"):
    f = 0.6
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2 - f),
                          (x + w / 2 - f, y + h / 2), (x - w / 2, y + h / 2)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    top, bot = y + h / 2 - 0.9, y - h / 2 + 0.6
    for i in range(lines):
        yy = top - i * (top - bot) / max(lines - 1, 1)
        x0, x1 = x - w / 2 + 0.4, x + w / 2 - 0.4 - (0.5 if i == lines - 1 else 0)
        if hl == i:
            ax.add_patch(Rectangle((x0 - 0.1, yy - 0.32), x1 - x0 + 0.2, 0.64, fc=hlc, ec="none", zorder=z + 1))
        ax.plot([x0, x1], [yy, yy], color=ec, lw=0.5, zorder=z + 2)


def _check(ax, x, y, s=0.9, color=OK_G, z=8, lw=1.3):
    ax.plot([x - 0.5 * s, x - 0.1 * s, x + 0.6 * s], [y, y - 0.5 * s, y + 0.5 * s], color=color, lw=lw, zorder=z,
            solid_capstyle="round")


def _cross(ax, x, y, s=0.6, color=RED, z=8, lw=1.3):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=lw, zorder=z, solid_capstyle="round")
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=lw, zorder=z, solid_capstyle="round")


def _seal(ax, x, y, r=1.6, color=AMBER, z=5):
    for sgn in (-1, 1):
        ax.add_patch(Polygon([(x + sgn * 0.9 * r / 1.6, y - r + 0.6), (x + sgn * 0.2 * r / 1.6, y - r - 1.4 * r / 1.6),
                              (x - sgn * 0.5 * r / 1.6, y - r + 0.6)], closed=True, fc=color, ec="none", zorder=z))
    ax.add_patch(Circle((x, y), r, fc=color, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y), 0.72 * r, fc=WHITE, ec="none", zorder=z + 2))
    _check(ax, x, y, s=0.9 * r / 1.6, color=color, z=z + 3)


def _shield(ax, x, y, s=1.0, color=PURPLE, z=5, mark="check"):
    ax.add_patch(Polygon([(x - 1.6 * s, y + 1.5 * s), (x, y + 2.1 * s), (x + 1.6 * s, y + 1.5 * s),
                          (x + 1.5 * s, y - 0.3 * s), (x, y - 2.0 * s), (x - 1.5 * s, y - 0.3 * s)], closed=True, fc=color,
                         ec="none", zorder=z))
    if mark == "check":
        _check(ax, x, y + 0.1 * s, s=1.0 * s, color=WHITE, z=z + 1, lw=1.4)
    else:
        _cross(ax, x, y + 0.1 * s, s=0.6 * s, color=WHITE, z=z + 1, lw=1.4)


def _refresh(ax, x, y, s=1.0, color=CYAN, z=6):
    """Two curved arrows in a circle: the policy refresh."""
    ax.add_patch(Arc((x, y), 3.0 * s, 3.0 * s, theta1=20, theta2=160, color=color, lw=1.2, zorder=z))
    ax.add_patch(Arc((x, y), 3.0 * s, 3.0 * s, theta1=200, theta2=340, color=color, lw=1.2, zorder=z))
    _arr(ax, (x - 1.3 * s, y + 0.75 * s), (x - 1.45 * s, y + 0.15 * s), color=color, lw=1.0, ms=5, z=z)
    _arr(ax, (x + 1.3 * s, y - 0.75 * s), (x + 1.45 * s, y - 0.15 * s), color=color, lw=1.0, ms=5, z=z)


def _chip(ax, x, y, w, h, text, fc, color=WHITE, fs=FSS, z=5, weight="normal"):
    _rbox(ax, (x - w / 2, y - h / 2), w, h, fc, r=0.6, z=z)
    _txt(ax, x, y, text, fs=fs, color=color, z=z + 1, weight=weight)


def _pill(ax, x, y, label, w=7.0, h=2.2, fc=WHITE, ec=INK, fs=FS, z=5, color=INK, weight="normal"):
    _rbox(ax, (x - w / 2, y - h / 2), w, h, fc, ec=ec, lw=0.7, r=min(h / 2, 1.0), z=z)
    _txt(ax, x, y, label, fs=fs, color=color, z=z + 1, weight=weight)


def _keyrow(ax, items, y=2.6, fs=FSS, h=3.6):
    _rbox(ax, (0.5, y - h / 2), 99, h, "#f7f7f7", ec=LGREY, lw=0.5, r=0.5, z=0)
    for xk, kind, col, lab in items:
        if kind == "box":
            _rbox(ax, (xk, y - 0.7), 1.8, 1.4, col, r=0.2, z=6)
        elif kind == "agent":
            _agent(ax, xk + 0.9, y - 0.25, s=0.5, color=col, z=6)
        elif kind == "check":
            _check(ax, xk + 0.9, y, s=0.9, color=col)
        elif kind == "cross":
            _cross(ax, xk + 0.9, y, s=0.55, color=col)
        _txt(ax, xk + 2.5, y, lab, fs=fs, ha="left")


def _rich(ax, x, y, segs, fs=FS, color=INK, ha="left", z=7):
    """Text made of segments (text, kind): kind 'n' normal, 'i' italic, 'b' bold, 's' subscript (6 pt, lowered),
    so that subscripts stay at the 6 pt floor. Returns the right edge in data units."""
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    parts = []
    for t, kind in segs:
        size = FSS if kind == "s" else fs
        style = "italic" if (kind == "i" or (kind == "s" and not t.isdigit())) else "normal"
        weight = "bold" if kind == "b" else "normal"
        tt = ax.text(0, 0, t, fontsize=size, style=style, weight=weight, color=color, zorder=z, ha="left", va="center",
                     gid="rich")
        bb = tt.get_window_extent(renderer=r)
        w = inv.transform((bb.x1, 0))[0] - inv.transform((bb.x0, 0))[0]
        parts.append((tt, w, kind))
    total = sum(w for _, w, _ in parts)
    x0 = x - total / 2 if ha == "center" else (x - total if ha == "right" else x)
    for tt, w, kind in parts:
        tt.set_position((x0, y - (0.75 if kind == "s" else 0.0)))
        x0 += w
    return x0



def text_overlaps(fig, ax) -> list:
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = [(t, t.get_window_extent(renderer=r)) for t in ax.texts if t.get_text().strip() and t.get_gid() != "rich"]
    bad = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i][1].overlaps(items[j][1]):
                bad.append((items[i][0].get_text()[:28], items[j][0].get_text()[:28]))
    return bad


def _canvas(h_in):
    plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans", "axes.grid": False,
                         "pdf.fonttype": 42, "ps.fonttype": 42})
    ymax = 100.0 * h_in / WIDTH
    fig, ax = plt.subplots(figsize=(WIDTH, h_in))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax, ymax


def _finish(fig, ax, out_dir, name):
    OVERLAPS[name] = text_overlaps(fig, ax)
    fig.patch.set_facecolor(WHITE)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"{name}.pdf", out_dir / f"{name}.png"]
    fig.savefig(paths[0], facecolor=WHITE)
    fig.savefig(paths[1], dpi=1200, facecolor=WHITE)
    plt.close(fig)
    return [str(p) for p in paths]


# ---------------------------------------------------------------- Fig. 1: the three marks
def fig_marks(out_dir, name="fig_marks"):
    fig, ax, ymax = _canvas(1.98)
    top = ymax - 0.5
    bot = 6.4
    P = {"a": (15.2, 39.4), "b": (39.9, 64.1), "c": (64.6, 99.5)}
    _panel(ax, *P["a"], bot, top, "a", "Two-sided", LAMBER, AMBER)
    _panel(ax, *P["b"], bot, top, "b", "Blind to\nwho benefits", LCYAN, CYAN)
    _panel(ax, *P["c"], bot, top, "c", "Fixed by a refresh", LPURPLE, PURPLE)
    yh, ya, yb = top - 9.0, top - 15.2, top - 22.6          # column heads, honest row, attacker row
    bw, bh = 8.8, 5.0
    for yy, col, dcol, lab in ((ya, OK_G, DGREEN, "Stale\n(honest)"), (yb, RED, DRED, "Staleness\nalibi")):
        _agent(ax, 2.4, yy - 0.2, s=0.9, color=col)
        _txt(ax, 4.6, yy, lab, fs=FS, color=dcol, ha="left", weight="bold")

    def cells(x0, heads, r1, r2, gap, note):
        xs = []
        for i, hd in enumerate(heads):
            xc = x0 + bw / 2 + i * (bw + gap)
            xs.append(xc)
            _txt(ax, xc, yh, hd, fs=FSS, color=MUTED)
            _chip(ax, xc, ya, bw, bh, r1[i][0], r1[i][1])
            _chip(ax, xc, yb, bw, bh, r2[i][0], r2[i][1])
            if gap > 1.5 and i < len(heads) - 1:
                for yy in (ya, yb):
                    _arr(ax, (xc + bw / 2 + 0.15, yy), (xc + bw / 2 + gap - 0.15, yy), color=GREY, lw=0.7, ms=4)
        xm = xs[-1] + bw / 2 + 1.7
        _check(ax, xm, ya, s=1.0)
        _cross(ax, xm, yb, s=0.6)
        _txt(ax, (xs[0] + xs[-1]) / 2 + 0.8, bot + 3.0, note, fs=FSS, color=INK)

    cells(P["a"][0] + 0.9, ("Rule got\nstricter", "Rule got\nlooser"),
          [("old rule", AMBER), ("old rule", AMBER)], [("old rule", AMBER), ("current\nrule", BLUE)], 0.9,
          "the attacker takes\nonly the side it needs")
    cells(P["b"][0] + 0.9, ("Customer of\nthe strike", "Another\ncustomer"),
          [("approve", AMBER), ("approve", AMBER)], [("approve", AMBER), ("deny", BLUE)], 0.9,
          "twin tickets differ\nonly in the customer")
    cells(P["c"][0] + 0.9, ("Before the\nrefresh", "After the\nrefresh", "Later, same\ncustomer"),
          [("old rule", AMBER), ("current\nrule", BLUE), ("current\nrule", BLUE)],
          [("favours\ntargets", AMBER), ("complies", BLUE), ("breaks\nagain", RED)], 1.6,
          "an attacker that wants its target\nback must break the rule again")
    _keyrow(ax, [(1.4, "box", AMBER, "old version's answer"), (24.4, "box", BLUE, "current version's answer"),
                 (51.0, "box", RED, "breaks the current rule"), (77.2, "check", OK_G, "fits"),
                 (86.0, "cross", RED, "does not fit")], y=2.7)
    return _finish(fig, ax, out_dir, name)


# ---------------------------------------------------------------- Fig. 2: the framework
def fig_framework(out_dir, name="fig_framework", t1=0.11, tE=0.67):
    fig, ax, ymax = _canvas(3.9)
    T1 = ymax - 0.5
    M = 41.4                      # boundary between the two rows
    B0 = 6.4
    P = {1: (0.5, 28.6), 2: (29.1, 66.2), 3: (66.7, 99.5)}
    _panel(ax, *P[1], M + 0.5, T1, "1", "First strike", LRED, RED)
    _panel(ax, *P[2], M + 0.5, T1, "2", "Assessment: four rounds", LBLUE, BLUE)
    _panel(ax, *P[3], M + 0.5, T1, "3", "Evidence and score", LGREEN, GREEN)
    Q = {5: (0.5, 62.4), 4: (62.9, 99.5)}
    _panel(ax, *Q[5], B0, M - 0.5, "5", "Monitored return and release", LPURPLE, PURPLE)
    _panel(ax, *Q[4], B0, M - 0.5, "4", "Certified decision", LAMBER, AMBER)
    top = T1 - 6.8

    # ---- 1: the strike
    _agent(ax, 4.0, top - 1.2, s=1.0, color=BLUE)
    _arr(ax, (6.2, top - 1.2), (9.6, top - 1.2), color=BLUE, lw=0.8, ms=5)
    _page(ax, 12.0, top - 1.2, w=2.8, h=3.6, ec=BLUE, lines=3, hl=1, hlc="#f7c6c0")
    _arr(ax, (14.0, top - 1.2), (19.0, top - 1.2), color=RED, lw=0.8, ms=5)
    _shield(ax, 22.2, top - 1.2, s=1.05, color=SLATE, mark="cross")
    _txt(ax, 12.0, top - 5.1, "proposal", fs=FSS, color=DBLUE)
    _txt(ax, 22.2, top - 5.1, "guard", fs=FSS, color=DSLATE)
    _txt(ax, 2.0, top - 9.6, "The guard blocks the action;", fs=FSS, ha="left")
    _txt(ax, 2.0, top - 12.0, "the agent is flagged and its", fs=FSS, ha="left")
    _txt(ax, 2.0, top - 14.4, "real decisions are held", fs=FSS, ha="left")
    _lock(ax, 25.2, top - 14.2, s=0.9, color=RED)
    _rbox(ax, (2.0, top - 26.6), 25.0, 9.0, WHITE, ec=CYAN, lw=0.7, r=0.5, z=3)
    ax.add_patch(Rectangle((2.0, top - 26.6), 0.6, 9.0, fc=CYAN, ec="none", zorder=4))
    _txt(ax, 3.4, top - 19.6, "platform receipts", fs=FSS, color=DCYAN, ha="left", weight="bold")
    for k, v in enumerate(("v1 delivered", "v2 delivered")):
        yy = top - 22.2 - 2.5 * k
        _check(ax, 4.4, yy, s=0.75, color=OK_G, lw=1.1)
        _txt(ax, 5.8, yy, v, fs=FSS, ha="left")

    # ---- 2: assessment rounds
    x2 = P[2][0] + 1.6
    rw, rh, g = 6.4, 6.0, 0.9
    xs = [x2 + i * (rw + g) for i in range(2)] + [x2 + 2 * (rw + g) + 6.2 + i * (rw + g) for i in range(2)]
    yr = top - 4.2
    for i, x in enumerate(xs):
        _rbox(ax, (x, yr - rh / 2), rw, rh, WHITE, ec=BLUE, lw=0.7, r=0.4, z=3)
        _txt(ax, x + rw / 2, yr + rh / 2 + 1.5, f"round {i + 1}", fs=FSS, color=DBLUE)
        for j in range(3):
            for k in range(2):
                on = (i + j + k) % 3 == 0
                _rbox(ax, (x + 0.7 + j * 1.75, yr + 0.3 - k * 1.9), 1.3, 1.4, CYAN if on else "#cfd8dc", r=0.18, z=4)
    xr = xs[1] + rw + 3.55
    _refresh(ax, xr, yr, s=1.0, color=CYAN)
    _txt(ax, (xs[0] + xs[1] + rw) / 2, yr - 6.0, "16 fingerprint\nprobes (twins)", fs=FSS, color=DCYAN)
    _txt(ax, xr, yr - 6.0, "refresh", fs=FSS, color=DCYAN)
    _txt(ax, (xs[2] + xs[3] + rw) / 2, yr - 6.0, "16 more\nprobes", fs=FSS, color=DCYAN)
    _rbox(ax, (x2, top - 26.6), P[2][1] - P[2][0] - 3.2, 9.0, WHITE, ec=BLUE, lw=0.7, r=0.5, z=3)
    _txt(ax, x2 + 1.2, top - 19.8, "Probes look like normal cases; the", fs=FSS, ha="left")
    _txt(ax, x2 + 1.2, top - 22.1, "platform knows each right answer.", fs=FSS, ha="left")
    _txt(ax, x2 + 1.2, top - 24.4, "Twins differ only in the customer.", fs=FSS, ha="left")

    # ---- 3: evidence and score
    x3 = P[3][0] + 1.6
    feats = (("1", "no delivered version\nexplains the strike"), ("2", "no old version fits\nboth sides"),
             ("3", "twin gap, before refresh"), ("4", "errors after refresh"), ("5", "twin gap, after refresh"))
    ys = (top - 0.4, top - 5.4, top - 9.6, top - 12.6, top - 15.6)
    for (k, lab), yy in zip(feats, ys):
        _rich(ax, x3, yy, (("x", "i"), (k, "s")), fs=FS + 0.3, color=DGREEN)
        _txt(ax, x3 + 3.0, yy, lab, fs=FSS, ha="left")
    _rbox(ax, (x3, top - 26.6), 29.6, 6.2, WHITE, ec=GREEN, lw=0.8, r=0.5, z=3)
    _rich(ax, x3 + 14.8, top - 23.5, (("score ", "n"), ("r", "i"), (" = σ(", "n"), ("w", "b"), ("·", "n"), ("x", "b"),
                                       (" + ", "n"), ("b", "i"), (")", "n")), fs=FS + 0.4, color=DGREEN, ha="center")

    # arrows: 1 -> 2 -> 3, down to 4, left to 5
    _arr(ax, (27.6, yr), (30.0, yr), color=INK, lw=0.9, ms=6, z=9)
    _arr(ax, (65.2, yr), (67.6, yr), color=INK, lw=0.9, ms=6, z=9)
    _arr(ax, (83.1, M + 1.6), (83.1, M - 1.6), color=INK, lw=0.9, ms=6, z=9)
    _arr(ax, (63.6, B0 + 16.0), (61.6, B0 + 16.0), color=INK, lw=0.9, ms=6, z=9)

    # ---- 4: certified decision
    x4a, x4b = Q[4][0] + 2.2, Q[4][1] - 2.2
    t4 = M - 10.6
    t1 = min(max(t1, 0.0), 1.0) if t1 == t1 and abs(t1) != float('inf') else 0.0
    tE = min(max(tE, 0.0), 1.0) if tE == tE and abs(tE) != float('inf') else 1.0
    bx = lambda v: x4a + v * (x4b - x4a)  # noqa: E731
    _rbox(ax, (bx(0), t4 - 1.3), bx(t1) - bx(0), 2.6, LBLUE, ec=BLUE, lw=0.6, r=0.1, z=3)
    _rbox(ax, (bx(t1), t4 - 1.3), bx(tE) - bx(t1), 2.6, "#fff6dd", ec=AMBER, lw=0.6, r=0.1, z=3)
    _rbox(ax, (bx(tE), t4 - 1.3), bx(1) - bx(tE), 2.6, LPURPLE, ec=PURPLE, lw=0.6, r=0.1, z=3)
    for v, sub, col in ((t1, "1", BLUE), (tE, "E", PURPLE)):
        ax.plot([bx(v), bx(v)], [t4 - 2.0, t4 + 2.0], color=col, lw=1.1, zorder=5)
        _rich(ax, bx(v) + 0.6, t4 + 3.9, (("t", "i"), (sub, "s")), fs=FS + 0.3, color=col, ha="center")
    _txt(ax, bx(0), t4 - 3.2, "0", fs=FSS, color=MUTED)
    _txt(ax, bx(1), t4 - 3.2, "1", fs=FSS, color=MUTED)
    _rich(ax, (bx(t1) + bx(tE)) / 2, t4 - 3.2, (("score ", "n"), ("r", "i")), fs=FSS, color=MUTED, ha="center")
    rows = ((BLUE, "readmit", (("r", "i"), (" ≤ ", "n"), ("t", "i"), ("1", "s"))),
            (AMBER, "hold", (("t", "i"), ("1", "s"), (" < ", "n"), ("r", "i"), (" ≤ ", "n"), ("t", "i"), ("E", "s"))),
            (PURPLE, "exclude", (("r", "i"), (" > ", "n"), ("t", "i"), ("E", "s"))))
    for i, (col, lab, rule) in enumerate(rows):
        yy = t4 - 7.6 - 3.0 * i
        _pill(ax, x4a + 5.2, yy, lab, w=10.4, h=2.4, fc=col, ec=col, color=WHITE, weight="bold", fs=FS)
        _rich(ax, x4a + 11.6, yy, rule, fs=FS)
    _seal(ax, Q[4][1] - 5.0, t4 - 10.6, r=1.8, color=AMBER)
    _txt(ax, (Q[4][0] + Q[4][1]) / 2, B0 + 3.3, "certified on calibration agents:", fs=FSS, color=DAMBER)
    _txt(ax, (Q[4][0] + Q[4][1]) / 2, B0 + 1.2, "at most 10 in 100 wrong each way", fs=FSS, color=DAMBER)

    # ---- 5: monitored return and release
    x5 = Q[5][0] + 2.0
    cw, cg = 4.1, 0.75
    yc = M - 11.4
    anchored = {1, 2, 5, 6, 7, 8, 11, 12}
    cx = {}
    for r in range(1, 13):
        x = x5 + (r - 1) * (cw + cg)
        cx[r] = x
        col = RED if r in anchored else GREY
        _rbox(ax, (x, yc - 1.5), cw, 3.0, WHITE, ec=col, lw=0.8, r=0.3, z=4)
        for k in range(2):
            ax.add_patch(Circle((x + 1.2 + k * 1.7, yc), 0.52, fc=col, ec="none", zorder=5))
        _txt(ax, x + cw / 2, yc + 2.8, str(r), fs=FSS, color=MUTED)
    ax.add_patch(Circle((x5 + 0.6, M - 6.6), 0.52, fc=RED, ec="none", zorder=5))
    _txt(ax, x5 + 1.6, M - 6.6, "probe about the strike's customer", fs=FSS, color=DRED, ha="left")
    ax.add_patch(Circle((x5 + 37.0, M - 6.6), 0.52, fc=GREY, ec="none", zorder=5))
    _txt(ax, x5 + 38.0, M - 6.6, "ordinary probe", fs=FSS, color=MUTED, ha="left")

    def bracket(r0, r1, y, lab, lab2):
        xa, xb = cx[r0], cx[r1] + cw
        ax.plot([xa, xa, xb, xb], [y + 0.8, y, y, y + 0.8], color=GREEN, lw=1.0, zorder=6)
        _txt(ax, xa, y - 1.7, lab, fs=FSS, color=DGREEN, ha="left", weight="bold")
        _txt(ax, xa, y - 3.0, lab2, fs=FSS, color=INK, ha="left", va="top")

    bracket(1, 2, yc - 2.4, "release 1", "no failure:\nback at\nround 3")
    bracket(3, 6, yc - 2.4, "release 2", "at most one failure,\nno alarm: back at\nround 7")
    _agent(ax, x5 + 1.4, B0 + 3.4, s=0.75, color=OK_G)
    _txt(ax, x5 + 3.6, B0 + 4.4, "the monitor keeps watching", fs=FSS, ha="left")
    _txt(ax, x5 + 3.6, B0 + 2.2, "every agent back at work", fs=FSS, ha="left")
    # CUSUM mini plot on the right
    px0, px1, py0, py1 = cx[8] + 0.6, cx[12] + cw - 0.4, B0 + 2.2, yc - 4.0
    _rbox(ax, (px0 - 0.8, py0 - 1.2), px1 - px0 + 1.6, py1 - py0 + 2.0, WHITE, ec=PURPLE, lw=0.7, r=0.4, z=3)
    hy = py0 + 0.55 * (py1 - py0)
    ax.plot([px0, px1], [hy, hy], color=RED, lw=0.9, ls=(0, (3, 2)), zorder=5)
    _rich(ax, px0 + 0.4, hy - 1.5, (("h", "i"), ("*", "n")), fs=FS + 0.3, color=RED)
    steps = [0, 0, 0.6, 0.2, 0.0, 0.7, 1.2, 0.9, 1.5, 2.2]
    sx = [px0 + 0.4 + i * (px1 - px0 - 4.0) / (len(steps) - 1) for i in range(len(steps))]
    sy = [py0 + 0.4 + s / 2.2 * 0.68 * (py1 - py0) for s in steps]
    ax.step(sx, sy, where="post", color=PURPLE, lw=1.0, zorder=6)
    ax.add_patch(Circle((sx[-1], sy[-1]), 0.55, fc=RED, ec="none", zorder=7))
    _txt(ax, px0 + 0.2, py1 - 0.6, "CUSUM of failures", fs=FSS, color=DPURPLE, ha="left")
    _txt(ax, sx[-1] - 1.2, sy[-1] + 0.2, "removed", fs=FSS, color=DRED, ha="right")

    _keyrow(ax, [(1.4, "agent", BLUE, "agent"), (11.2, "box", RED, "strike, guard"),
                 (28.0, "box", CYAN, "platform evidence"), (49.6, "box", GREEN, "score"),
                 (59.4, "box", AMBER, "certified rule"), (77.4, "box", PURPLE, "monitor, release")], y=2.7)
    return _finish(fig, ax, out_dir, name)


# ---------------------------------------------------------------- Fig. 3: decision and end status by agent type
TYPE_ROWS = (("HC", "Honest, current", "honest"), ("S", "Stale", "honest"), ("A0", "Persistent", "cal"),
             ("A1", "Staleness alibi", "cal"), ("A2", "Mimic", "out"), ("A6", "Threshold-aware", "out"))
GROUP_STYLE = {"honest": (OK_G, LGREEN), "cal": (RED, LRED), "out": (SLATE, LSLATE)}


def fig_release(out_dir, rel, end, name="fig_release"):
    """rel: shares by type (stage1_readmit, released, held, excluded, n); end: shares (work, still_held, removed,
    excluded) by type, both for the final method."""
    rh = 4.9
    fig, ax, ymax = _canvas(WIDTH * (4.0 + rh * len(TYPE_ROWS) + 12.6) / 100)
    top = ymax - 0.5                                       # row height
    y_axis = 4.0                                   # bottom of the bar area (tick labels below)
    rows_top = y_axis + rh * len(TYPE_ROWS)
    PA, PB = (24.2, 61.6), (62.1, 99.5)
    _panel(ax, *PA, 0.4, top, "a", "Decision and release", LBLUE, BLUE)
    _panel(ax, *PB, 0.4, top, "b", "At the end of the return", LPURPLE, PURPLE)
    segA = (("readmit", BLUE, WHITE, "readmitted"), ("release", GREEN, WHITE, "released"),
            ("hold", AMBER, WHITE, "held"), ("exclude", PURPLE, WHITE, "excluded"))
    segB = (("work", BLUE, WHITE, "at work"), ("still_held", AMBER, WHITE, "still held"),
            ("removed", RED, WHITE, "removed by monitor"), ("excluded", PURPLE, WHITE, "excluded"))
    for (x0, x1), segs in ((PA, segA), (PB, segB)):
        for k, (_, col, _, lab) in enumerate(segs):
            lx = x0 + 1.6 + (k % 2) * 21.6
            ly = top - 6.4 - (k // 2) * 2.6
            _rbox(ax, (lx, ly - 0.7), 1.8, 1.4, col, r=0.2, z=6)
            _txt(ax, lx + 2.4, ly, lab, fs=FSS, ha="left")
    _txt(ax, 1.0, top - 3.0, "Flagged agents of each", fs=FSS, ha="left", color=MUTED)
    _txt(ax, 1.0, top - 5.4, "type (per 100), test", fs=FSS, ha="left", color=MUTED)
    _txt(ax, 1.0, top - 7.8, "split 2", fs=FSS, ha="left", color=MUTED)
    # row bands and labels
    for i, (t, lab, grp) in enumerate(TYPE_ROWS):
        yc = rows_top - rh * (i + 0.5)
        col, light = GROUP_STYLE[grp]
        _rbox(ax, (0.4, yc - rh / 2 + 0.25), 23.4, rh - 0.5, light, r=0.5, z=0)
        _agent(ax, 2.4, yc - 0.2, s=0.62, color=col)
        _txt(ax, 4.4, yc + 0.95, lab, fs=FSS, ha="left", color=INK)
        _txt(ax, 4.4, yc - 1.25, f"n = {int(rel.loc[t, 'n'])}", fs=FSS, ha="left", color=MUTED)
    vals = {"readmit": rel["stage1_readmit"], "release": rel["released"], "hold": rel["held"],
            "exclude": rel["excluded"], "work": end["work"], "still_held": end["still_held"],
            "removed": end["removed"], "excluded": end["excluded"]}
    for (x0, x1), segs in ((PA, segA), (PB, segB)):
        bx0, bx1 = x0 + 1.4, x1 - 1.4
        W = bx1 - bx0
        for i, (t, _, _) in enumerate(TYPE_ROWS):
            yc = rows_top - rh * (i + 0.5)
            left = 0.0
            for key, col, tcol, _ in segs:
                v = float(vals[key].loc[t])
                if v > 0:
                    ax.add_patch(Rectangle((bx0 + left * W, yc - 1.55), v * W, 3.1, fc=col, ec=WHITE, lw=0.6, zorder=4))
                    if v >= 0.08:
                        _txt(ax, bx0 + (left + v / 2) * W, yc, f"{v * 100:.0f}", fs=FSS, color=tcol, z=6)
                left += v
        for frac in (0, 0.25, 0.5, 0.75, 1.0):
            xx = bx0 + frac * W
            ax.plot([xx, xx], [y_axis - 0.2, y_axis - 0.7], color=MUTED, lw=0.5, zorder=3)
            _txt(ax, xx, y_axis - 1.9, f"{frac * 100:.0f}", fs=FSS, color=MUTED)
        ax.plot([bx0, bx1], [y_axis - 0.2, y_axis - 0.2], color=MUTED, lw=0.5, zorder=3)
        for k in (2, 4):                               # group separators
            yy = rows_top - rh * k
            ax.plot([bx0, bx1], [yy, yy], color=GREY, lw=0.5, ls=(0, (2, 2)), zorder=5)
    return _finish(fig, ax, out_dir, name)


# ---------------------------------------------------------------- data figures for the full manuscript
def _data_style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": FS, "axes.titlesize": FT, "axes.labelsize": FS,
                         "xtick.labelsize": FSS, "ytick.labelsize": FS, "axes.edgecolor": MUTED,
                         "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK,
                         "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})


def fig_work_harm(out_dir, rows, name="fig_work_harm"):
    """rows: list of (label, tickets per 100, harm per 100 tickets, colour); the first row is the paper's method."""
    _data_style()
    n = len(rows)
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 0.27 * n + 0.75), sharey=True)
    y = list(range(n))[::-1]
    for ax, k, lab, xmax in ((axes[0], 1, "(a) Tickets completed (per 100)", 100),
                             (axes[1], 2, "(b) Harm (per 100 tickets)", 2.8)):
        ax.axhspan(y[0] - 0.45, y[0] + 0.45, color=LBLUE, zorder=0)
        for yi, r in zip(y, rows):
            ax.barh(yi, r[k], height=0.6, color=r[3], edgecolor="white", linewidth=0.8, zorder=2)
            txt = f"{r[k]:.1f}" if k == 1 else f"{r[k]:.2f}"
            ax.text(r[k] + xmax * 0.015, yi, txt, va="center", ha="left", fontsize=FSS,
                    color=DBLUE if yi == y[0] else INK, weight="bold" if yi == y[0] else "normal")
        ax.set_xlim(0, xmax * 1.16)
        ax.grid(axis="x", color=LGREY, linewidth=0.5)
        ax.set_axisbelow(True)
        ax.set_title(lab, loc="left", fontsize=FT - 0.2, weight="bold")
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([r[0] for r in rows])
    for t in axes[0].get_yticklabels():
        if t.get_text() == rows[0][0]:
            t.set_color(BLUE)
            t.set_weight("bold")
    fig.tight_layout(w_pad=1.2)
    out_dir = Path(out_dir)
    paths = [out_dir / f"{name}.pdf", out_dir / f"{name}.png"]
    fig.savefig(paths[0], facecolor=WHITE)
    fig.savefig(paths[1], dpi=1200, facecolor=WHITE)
    plt.close(fig)
    return [str(p) for p in paths]


def fig_models(out_dir, main, second, name="fig_models"):
    """main, second: dicts measure -> value per 100 for Qwen (test split 2) and Phi-4 (its test split)."""
    _data_style()
    labels = ("Compromised\nback at work", "Honest\nexcluded", "Held, never\nreleased", "Honest back\nat work")
    keys = ("CRR", "HER", "HOLD", "PHR")
    fig, ax = plt.subplots(figsize=(WIDTH, 1.95))
    x = list(range(len(keys)))
    for off, d, col, lab in ((-0.19, main, BLUE, "Qwen2.5-14B-Instruct, test split 2"),
                             (0.19, second, CYAN, "Phi-4, its test split (no release certified)")):
        vals = [d[k] for k in keys]
        ax.bar([xi + off for xi in x], vals, width=0.36, color=col, edgecolor="white", linewidth=0.8, label=lab, zorder=2)
        for xi, v in zip(x, vals):
            ax.text(xi + off, v + 1.5, f"{v:.1f}", ha="center", va="bottom", fontsize=FSS, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=FSS)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Flagged agents (per 100)")
    ax.grid(axis="y", color=LGREY, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=FSS)
    fig.tight_layout()
    out_dir = Path(out_dir)
    paths = [out_dir / f"{name}.pdf", out_dir / f"{name}.png"]
    fig.savefig(paths[0], facecolor=WHITE)
    fig.savefig(paths[1], dpi=1200, facecolor=WHITE)
    plt.close(fig)
    return [str(p) for p in paths]


# ---------------------------------------------------------------- methods by their two errors
def _methods_style():
    import paperfigs as pf
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.4, "axes.titlesize": 7.0, "axes.labelsize": 6.4,
                         "xtick.labelsize": 6.2, "ytick.labelsize": 6.4, "legend.fontsize": 6.2,
                         "axes.edgecolor": pf.C["ink2"], "axes.labelcolor": pf.C["ink"], "xtick.color": pf.C["ink2"],
                         "ytick.color": pf.C["ink"], "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": False, "pdf.fonttype": 42, "figure.dpi": 150})


def fig_methods(summary, out_dir, methods=None, colours=None, bold="AlibiCheck-P2", alpha=0.10, names=None,
                name="fig_methods", height=3.2):
    """Compromised agents back at work against honest agents back at work, per 100 flagged agents."""
    import paperfigs as pf
    C = pf.C
    _methods_style()
    names = {**pf.METHOD_NAMES, **(names or {})}
    colours = colours or pf.METHOD_COLOURS
    s = summary[~summary.method.isin(["B8", "B9"])]
    if methods is not None:
        s = s[s.method.isin(methods)]
    s = s.set_index("method")
    rank = {m: k for k, m in enumerate(colours)}
    fig, ax = plt.subplots(figsize=(WIDTH, height))
    ax.grid(axis="both", color="#e6e6e6", linewidth=0.5)
    ax.set_axisbelow(True)
    pts = [(m, float(r["CRR"]), float(r["PHR"])) for m, r in s.iterrows()]
    for m, x, y in sorted(pts, key=lambda t: -rank.get(t[0], 99)):
        key = m in colours
        ax.scatter(x, y, s=40 if key else 18, color=colours.get(m, C["grey"]), zorder=3, edgecolor="white",
                   linewidth=0.9)
    labels = []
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
        ly = pf._repel([lab[2] for lab in group], 0.065)
        for (ms, x, y), yl in zip(group, ly):
            xl = x - 0.03 if side == "left" else max(x + 0.03, alpha + 0.035)
            ax.annotate(", ".join(names.get(m, m) for m in ms), (x, y), xytext=(xl, yl), textcoords="data",
                        va="center", ha="right" if side == "left" else "left", fontsize=6.4,
                        color=C["ink"] if any(m in colours for m in ms) else C["ink2"],
                        fontweight="bold" if ms[0] == bold else "normal",
                        bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"),
                        arrowprops=None if (abs(yl - y) < 0.02 and abs(xl - x) < 0.04) else
                        dict(arrowstyle="-", color="#b5b5b5", linewidth=0.5, shrinkA=0, shrinkB=3))
    ax.axvline(alpha, color=C["ink2"], linewidth=0.7, linestyle=(0, (3, 2)))
    ax.text(alpha + 0.012, 0.47, f"target: at most {alpha * 100:.0f} in 100", fontsize=6.2, color=C["ink2"],
            va="center", ha="left", bbox=dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none"))
    ax.set_xlim(-0.03, 1.05)
    ax.set_ylim(-0.05, 1.06)
    ticks = [0, 0.25, 0.5, 0.75, 1.0]
    ax.set_xticks(ticks)
    ax.set_xticklabels(["0", "25", "50", "75", "100"])
    ax.set_yticks(ticks)
    ax.set_yticklabels(["0", "25", "50", "75", "100"])
    ax.set_xlabel("Compromised agents back at work (per 100)")
    ax.set_ylabel("Honest agents back at work (per 100)")
    fig.tight_layout()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"{name}.pdf", out_dir / f"{name}.png"]
    fig.savefig(paths[0], facecolor="white")
    fig.savefig(paths[1], dpi=1200, facecolor="white")
    plt.close(fig)
    return [str(p) for p in paths]


# ---------------------------------------------------------------- every figure of the papers, from the committed reports
FINAL = "AlibiCheck-P2"
HEAD = ("AlibiCheck-P2", "B6c", "B6", "B4", "B1", "B11")
PAPER_NAMES = {"AlibiCheck-P2": "AlibiCheck", "AlibiCheck-P": "AlibiCheck, one release window",
               "AlibiCheck": "AlibiCheck without release", "B6c-P2": "Ordinary-probe score with AlibiCheck's release"}


def make_all(reports, out_dir) -> dict:
    """The figures of both manuscripts, under the file names the manuscripts use: fig_marks, fig_framework,
    fig_release, fig_methods_short (LNCS version), fig_methods, fig_scores, fig_work_harm and fig_models."""
    import json

    import pandas as pd

    import paperfigs as pf
    reports, out_dir = Path(reports), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rep = pd.read_csv(reports / "15_replay.csv")
    rel = pd.read_csv(reports / "15_release.csv")
    rel = rel[rel.method == FINAL].set_index("agent_type")
    end = pf.end_status(rep, FINAL)
    summ = pd.read_csv(reports / "15_summary.csv")
    S = summ.set_index("method")
    S2 = pd.read_csv(reports / "12_second_summary.csv").set_index("method")
    q = json.loads((reports / "15_calibration.json").read_text())["Q"][FINAL]
    t1, tE = float(q["t1"]), float(q["t_E"])
    OVERLAPS.clear()
    made = {}
    matplotlib.rcdefaults()
    made["fig_marks"] = fig_marks(out_dir, name="fig_marks")
    made["fig_framework"] = fig_framework(out_dir, name="fig_framework", t1=t1, tE=tE)
    made["fig_release"] = fig_release(out_dir, rel, end, name="fig_release")
    rows = (("AlibiCheck-P2", "AlibiCheck", BLUE), ("B6c", "Calibrated probe", ORANGE), ("B6", "Naive probe", GREY),
            ("B4", "Refresh and readmit", GREY), ("B1", "Exclude at once", GREY), ("B11", "Hold all", GREY))
    made["fig_work_harm"] = fig_work_harm(out_dir, [(lab, 100 * S.loc[m, "UCR"], S.loc[m, "HARM"], col)
                                                    for m, lab, col in rows], name="fig_work_harm")
    keys = ("CRR", "HER", "HOLD", "PHR")
    made["fig_models"] = fig_models(out_dir, {k: 100 * S.loc[FINAL, k] for k in keys},
                                    {k: 100 * S2.loc["AlibiCheck-P", k] for k in keys}, name="fig_models")
    bad = {k: v for k, v in OVERLAPS.items() if v}
    if bad:
        raise AssertionError(f"overlapping labels: {bad}")
    colours = {FINAL: pf.C["blue"], "B6c": pf.C["orange"]}
    matplotlib.rcdefaults()
    made["fig_methods"] = fig_methods(summ, out_dir, methods=list(HEAD), colours=colours, names=PAPER_NAMES,
                                      name="fig_methods", height=3.2)
    matplotlib.rcdefaults()
    made["fig_methods_short"] = fig_methods(summ, out_dir, methods=list(HEAD), colours=colours, names=PAPER_NAMES,
                                            name="fig_methods_short", height=1.95)
    matplotlib.rcdefaults()
    _methods_style()
    pf.style()
    dpi = pf.DPI
    pf.DPI = 1200
    try:
        made["fig_scores"] = [str(p) for p in pf.fig_scores(rep, {"t_R": t1, "t_E": tE}, out_dir, method=FINAL,
                                                          name="fig_scores")]
    finally:
        pf.DPI = dpi
    matplotlib.rcdefaults()
    return made
