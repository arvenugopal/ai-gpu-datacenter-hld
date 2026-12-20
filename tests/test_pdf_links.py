"""Links in the PDFs must work from any viewer, so none may point at the build machine."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

pytest.importorskip("markdown")
pytest.importorskip("weasyprint")
import build_pack  # noqa: E402

SOURCES = ["PLAYBOOK.md", "06-operations.md", "01-business-case-and-requirements.md", "LLD.md"]


@pytest.mark.parametrize("src", SOURCES)
def test_no_relative_links_left(src):
    html = build_pack._single_links(build_pack._render((ROOT / "docs" / src).read_text(encoding="utf-8")))
    for href in re.findall(r'href="([^"]+)"', html):
        assert href.startswith(("http://", "https://", "#", "mailto:")), href


def test_known_targets():
    assert build_pack.web_link("HLD.md").endswith("/blob/main/docs/pack/02-hld.pdf")
    assert build_pack.web_link("PLAYBOOK.md").endswith("/blob/main/docs/pack/08-playbook.pdf")
    assert build_pack.web_link("runbooks/").endswith("/tree/main/docs/runbooks")
    assert build_pack.web_link("sources.md", "#x").endswith("/blob/main/docs/sources.md#x")
