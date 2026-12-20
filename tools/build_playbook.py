"""Build the PDF for the playbook.

    python -m pip install -e ".[pack]"
    python tools/playbook_figures.py
    python tools/build_playbook.py        # docs/pack/08-playbook.pdf

Uses the page style of build_pack.py with its own cover and footer.
"""

from __future__ import annotations

import sys
from pathlib import Path

from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pack  # noqa: E402

FOOTER = '"AI data center playbook. One DGX B200 SU, Singapore. Reference design, nothing deployed."'


def build() -> Path:
    css = build_pack.CSS.replace('"Kestrel Sovereign AI Cloud. Reference design, nothing deployed."', FOOTER)
    cover = (
        "<section class='cover'><div class='band'></div><div class='inner'>"
        "<div class='kicker'>KSA-DES-008 &middot; Architect's playbook</div>"
        "<h1>AI data center playbook<br>From mandate to a served model</h1>"
        "<div class='sub'>Twelve plays in the order I take them, with the numbers from my own design:<br>"
        "31 DGX B200, 248 GPUs, one Singapore colocation hall<br>"
        "Reference design. Nothing is bought or deployed.</div></div>"
        "<div class='meta'>Venugopal A.R. &middot; Version 1.0 &middot; December 2026</div></section>"
    )
    body = build_pack._render((build_pack.DOCS / "PLAYBOOK.md").read_text(encoding="utf-8"))
    body = build_pack._single_links(body)
    page = cover + build_pack._doc_html("PLAYBOOK.md", "KSA-DES-008", "Playbook", body, "ksa-des-008")
    html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{page}</body></html>"
    out = build_pack.OUT / "08-playbook.pdf"
    build_pack.OUT.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(build_pack.DOCS)).write_pdf(out)
    return out


if __name__ == "__main__":
    print(f"wrote {build().relative_to(build_pack.ROOT)}")
