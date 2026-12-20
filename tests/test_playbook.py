"""The playbook's figures and numbers agree with the HLD cost model."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import playbook_figures as pf  # noqa: E402


def test_cost_per_gpu_hour_matches_model():
    for util, value in pf.OWN:
        assert abs(pf.gpu_hour(util) - value) < 0.01


def test_break_even_near_75_percent():
    cheapest = min(p for _, p in pf.CLOUD)
    util = pf.COST_PER_YEAR / (pf.GPUS * pf.HOURS * cheapest)
    assert 0.73 < util < 0.76


def test_one_feed_needs_63a():
    assert pf.PDU_32A_KW < pf.RACK_KW < pf.PDU_63A_KW


def test_figures_are_current(tmp_path):
    pf.main(tmp_path)
    for name in pf.FIGURES:
        committed = ROOT / "docs" / "playbook" / "figures" / name
        assert committed.read_text(encoding="utf-8") == (tmp_path / name).read_text(encoding="utf-8")


def test_playbook_links_resolve():
    text = (ROOT / "docs" / "PLAYBOOK.md").read_text(encoding="utf-8")
    for name in pf.FIGURES:
        assert f"playbook/figures/{name}" in text
    for doc in ("HLD.md", "LLD.md", "STACK-LLD.md", "APP-LLD.md", "06-operations.md", "sources.md"):
        assert (ROOT / "docs" / doc).exists()
        assert doc in text
