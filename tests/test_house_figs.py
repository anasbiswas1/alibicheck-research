"""Notebook 16: the paper figures and the paper numbers of the twelve-round return."""
import tempfile
from pathlib import Path

import pandas as pd
import pytest

import house_figs as H

REPORTS = Path(__file__).resolve().parents[1] / "reports"


def test_explanatory_figures_have_no_overlapping_text():
    with tempfile.TemporaryDirectory() as d:
        H.OVERLAPS.clear()
        made = H.fig_marks(d) + H.fig_framework(d, t1=0.11, tE=0.67)
        assert all(Path(p).exists() for p in made)
        assert not any(H.OVERLAPS.values()), H.OVERLAPS


def test_framework_thresholds_are_clipped():
    with tempfile.TemporaryDirectory() as d:
        H.OVERLAPS.clear()
        H.fig_framework(d, name="clip", t1=-0.5, tE=float("nan"))
        assert (Path(d) / "clip.pdf").exists()


def test_methods_figure_on_a_small_summary():
    rows = [{"method": m, "CRR": c, "PHR": p} for m, c, p in
            (("AlibiCheck-P2", 0.04, 0.82), ("B6c", 0.01, 0.05), ("B6", 0.92, 0.95), ("B1", 0.0, 0.0))]
    with tempfile.TemporaryDirectory() as d:
        made = H.fig_methods(pd.DataFrame(rows), d, methods=["AlibiCheck-P2", "B6c", "B6", "B1"],
                             colours={"AlibiCheck-P2": "#257de0", "B6c": "#f47230"}, names=H.PAPER_NAMES,
                             name="m", height=1.95)
        assert [Path(p).suffix for p in made] == [".pdf", ".png"]
        assert all(Path(p).stat().st_size > 0 for p in made)


@pytest.mark.skipif(not (REPORTS / "15_replay.csv").exists(), reason="reports of notebook 15 not present")
def test_paper_numbers_from_the_committed_reports():
    import papernums
    n = papernums.long_return_numbers(REPORTS)
    final = n["table"]["AlibiCheck-P2"]
    assert final["k_C"] <= final["n_C"] and final["k_H"] <= final["n_H"]
    assert 0 <= final["CRR"][0] <= 100 and final["CRR"][1] <= final["CRR"][0] <= final["CRR"][2]
