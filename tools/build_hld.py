"""Build the HLD PDF (docs/pack/02-hld.pdf) from docs/HLD.md.

    python -m pip install -e ".[pack]"
    python tools/hld_figures.py
    python tools/build_hld.py

Uses the page style of build_pack.py with its own cover and footer.
"""

from __future__ import annotations

import sys
from pathlib import Path

from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pack  # noqa: E402

ROOT = build_pack.ROOT
DOCS = build_pack.DOCS
OUT = build_pack.OUT
PDF = OUT / "02-hld.pdf"

CSS = build_pack.CSS.replace(
    '"Kestrel Sovereign AI Cloud. Reference design, nothing deployed."',
    '"AI training cluster, one DGX B200 SU, Singapore. Reference design, nothing deployed."',
)

COVER = (
    "<section class='cover'><div class='band'></div><div class='inner'>"
    "<div class='kicker'>KSA-DES-002 &middot; High-level design</div>"
    "<h1>AI training cluster and AI platform<br>One DGX B200 scalable unit</h1>"
    "<div class='sub'>31 DGX B200, 248 GPUs, one Singapore colocation hall<br>"
    "Racks, power, fabrics, storage, AI platform, cost, rollout and acceptance<br>"
    "Reference design. Nothing is bought or deployed.</div>"
    "</div><div class='meta'>Venugopal A.R. &middot; Version 3.1 &middot; December 2026</div></section>"
)


def build() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    body = build_pack._single_links(build_pack._render((DOCS / "HLD.md").read_text(encoding="utf-8")))
    page = COVER + build_pack._doc_html("HLD.md", "KSA-DES-002", "High-level design", body, "hld")
    html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{page}</body></html>"
    HTML(string=html, base_url=str(DOCS)).write_pdf(PDF)
    return PDF


if __name__ == "__main__":
    print(f"wrote {build().relative_to(ROOT)}")
