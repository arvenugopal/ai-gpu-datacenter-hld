"""Build the PDFs for the software stack LLD and the App LLD.

    python -m pip install -e ".[pack]"
    python tools/stack_figures.py
    python tools/build_stack.py           # docs/pack/07-stack-lld.pdf and docs/pack/04-app-lld.pdf

Uses the page style of build_pack.py with its own covers and footers.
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
FOOTER = '"AI training cluster, one DGX B200 SU, Singapore. Reference design, nothing deployed."'

# (source, pdf, document id, short title, cover title, cover lines, version)
BOOKS = [
    (
        "STACK-LLD.md",
        "07-stack-lld.pdf",
        "KSA-DES-007",
        "Software stack LLD",
        "Software stack design<br>Driver to served model",
        "31 DGX B200, 248 GPUs, one Singapore colocation hall<br>"
        "Versions, delivery, tuning, licensing, monitoring, upgrade and rollback<br>"
        "Reference design. Nothing is bought or deployed.",
        "1.0",
    ),
    (
        "APP-LLD.md",
        "04-app-lld.pdf",
        "KSA-DES-004",
        "Application LLD",
        "Application low-level design<br>AI platform services",
        "Gateway, guardrails, registry, object store and model serving<br>"
        "on one DGX B200 scalable unit<br>Reference design. Nothing is bought or deployed.",
        "1.0",
    ),
]


def build_one(src, pdf, docid, short, title, lines, version) -> Path:
    css = build_pack.CSS.replace('"Kestrel Sovereign AI Cloud. Reference design, nothing deployed."', FOOTER)
    cover = (
        "<section class='cover'><div class='band'></div><div class='inner'>"
        f"<div class='kicker'>{docid} &middot; {short}</div><h1>{title}</h1>"
        f"<div class='sub'>{lines}</div></div>"
        f"<div class='meta'>Venugopal A.R. &middot; Version {version} &middot; December 2026</div></section>"
    )
    body = build_pack._single_links(build_pack._render((DOCS / src).read_text(encoding="utf-8")))
    page = cover + build_pack._doc_html(src, docid, short, body, docid.lower())
    html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{page}</body></html>"
    out = OUT / pdf
    OUT.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(DOCS)).write_pdf(out)
    return out


if __name__ == "__main__":
    for book in BOOKS:
        print(f"wrote {build_one(*book).relative_to(ROOT)}")
