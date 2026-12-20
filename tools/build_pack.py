"""Build the PDF design pack from the Markdown documents.

    python -m pip install -e ".[pack]"
    python tools/build_pack.py            # writes docs/pack/*.pdf

Each document gets a cover page, running header and footer, and page numbers. The full pack
joins all six documents with the index first, and rewrites links between documents into links
inside the PDF.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import markdown
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT = DOCS / "pack"

# (source, pdf name, document id, title, key used for anchors in the full pack)
DOCUMENTS = [
    ("00-design-pack.md", None, "KSA-DES", "Design pack index", "idx"),
    (
        "01-business-case-and-requirements.md",
        "01-business-case-and-requirements.pdf",
        "KSA-DES-001",
        "Business case and requirements",
        "bc",
    ),
    ("HLD.md", "02-hld.pdf", "KSA-DES-002", "High-level design", "hld"),
    ("LLD.md", "03-lld.pdf", "KSA-DES-003", "Low-level design", "lld"),
    ("04-build-and-cutover.md", "04-build-and-cutover.pdf", "KSA-DES-004", "Build and cutover plan", "bld"),
    (
        "05-test-and-acceptance.md",
        "05-test-and-acceptance.pdf",
        "KSA-DES-005",
        "Test and acceptance plan",
        "tst",
    ),
    ("06-operations.md", "06-operations.pdf", "KSA-DES-006", "Operations guide", "ops"),
]
PACK_NAME = "kestrel-design-pack.pdf"

CSS = """
@page {
  size: A4; margin: 22mm 16mm 20mm 16mm;
  @top-left { content: string(docid); font: 8pt Inter, sans-serif; color: #66748A; }
  @top-right { content: string(doctitle); font: 8pt Inter, sans-serif; color: #66748A; }
  @bottom-left { content: "Kestrel Sovereign AI Cloud. Reference design, nothing deployed.";
                 font: 8pt Inter, sans-serif; color: #66748A; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages);
                  font: 8pt Inter, sans-serif; color: #66748A; }
}
@page cover { margin: 0; @top-left { content: none } @top-right { content: none }
              @bottom-left { content: none } @bottom-right { content: none } }
html { font: 9.6pt/1.45 Inter, "DejaVu Sans", sans-serif; color: #1B2A41; }
.cover { page: cover; height: 297mm; background: #0F1B2D; color: #FFFFFF; position: relative;
         page-break-after: always; }
.cover .band { position: absolute; left: 0; top: 0; width: 12mm; height: 297mm; background: #5E9C00; }
.cover .inner { position: absolute; left: 28mm; right: 20mm; top: 70mm; }
.cover .kicker { font-size: 11pt; letter-spacing: 0.08em; color: #9FB3CC; text-transform: uppercase; }
.cover h1 { font-size: 30pt; line-height: 1.15; margin: 6mm 0 4mm 0; color: #FFFFFF; border: 0; }
.cover .sub { font-size: 13pt; color: #C9D6E6; }
.cover .meta { position: absolute; left: 28mm; bottom: 28mm; font-size: 10pt; color: #9FB3CC; }
.docstart { string-set: docid attr(data-id), doctitle attr(data-title); }
.doc + .doc { page-break-before: always; }
h1 { font-size: 20pt; margin: 0 0 4mm 0; padding-bottom: 2mm; border-bottom: 2px solid #5E9C00; }
h2 { font-size: 14pt; margin: 7mm 0 2mm 0; color: #0F1B2D; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 5mm 0 2mm 0; color: #2F6DB5; page-break-after: avoid; }
p, li { orphans: 3; widows: 3; }
a { color: #2F6DB5; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 4mm 0; font-size: 8.4pt;
        page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #1B2A41; color: #FFFFFF; text-align: left; padding: 1.6mm 2mm; font-weight: 600; }
td { border-bottom: 0.6pt solid #D5DCE6; padding: 1.4mm 2mm; vertical-align: top; }
tr:nth-child(even) td { background: #F4F6FA; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8pt; background: #EEF2F7;
       padding: 0 1mm; border-radius: 2px; }
pre { background: #0F1B2D; color: #E3EAF3; padding: 3mm; border-radius: 3px; font-size: 7.8pt;
      white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; color: inherit; padding: 0; }
img { width: 100%; margin: 2mm 0 0 0; }
p:has(> img) { page-break-inside: avoid; page-break-after: avoid; }
em { color: #4A5A73; }
hr { border: 0; border-top: 0.6pt solid #D5DCE6; margin: 4mm 0; }
"""

SOURCE_TO_KEY = {src: key for src, _pdf, _id, _t, key in DOCUMENTS}
SOURCE_TO_PDF = {src: pdf for src, pdf, _id, _t, _key in DOCUMENTS}


def _render(md_text: str) -> str:
    return markdown.markdown(md_text, extensions=["tables", "fenced_code", "toc", "attr_list"])


def _cover(doc_id: str, title: str) -> str:
    today = "December 2026"
    return (
        "<section class='cover'><div class='band'></div><div class='inner'>"
        f"<div class='kicker'>Kestrel Sovereign AI Cloud &middot; {doc_id}</div>"
        f"<h1>{title}</h1>"
        "<div class='sub'>Phase 1: SIN1 Singapore and MAA1 Chennai<br>"
        "Production-grade reference design. Nothing in this pack is deployed.</div>"
        "</div><div class='meta'>Venugopal A.R. &middot; Version 1.0 &middot; "
        f"{today}</div></section>"
    )


REPO_URL = "https://github.com/arvenugopal/ai-gpu-datacenter-hld"
# PDFs built by the other tools, so a link to their source opens the PDF
EXTRA_PDF = {
    "APP-LLD.md": "04-app-lld.pdf",
    "STACK-LLD.md": "07-stack-lld.pdf",
    "PLAYBOOK.md": "08-playbook.pdf",
}


def web_link(target: str, frag: str = "") -> str:
    """Turn a link relative to docs/ into a GitHub address that works from any PDF viewer.

    Relative links in a PDF resolve against the folder of the build machine, so they break
    as soon as the PDF is opened anywhere else.
    """
    pdf = SOURCE_TO_PDF.get(target) or EXTRA_PDF.get(target)
    if pdf:
        return f"{REPO_URL}/blob/main/docs/pack/{pdf}"
    path = (DOCS / target).resolve()
    rel = path.relative_to(ROOT).as_posix()
    kind = "tree" if path.is_dir() or target.endswith("/") else "blob"
    return f"{REPO_URL}/{kind}/main/{rel}{frag}"


def _single_links(html: str) -> str:
    """In a single PDF, point every link to another file at its address on GitHub."""

    def fix(m: re.Match[str]) -> str:
        target, frag = m.group(1), m.group(2) or ""
        return f'href="{web_link(target, frag)}"'

    return re.sub(r'href="(?!https?:|mailto:|#)([^"#]+)(#[^"]*)?"', fix, html)


def _pack_links(html: str, key: str) -> str:
    """In the full pack, prefix ids per document and turn links between documents into anchors."""
    html = re.sub(r'id="([^"]+)"', lambda m: f'id="{key}-{m.group(1)}"', html)

    def fix(m: re.Match[str]) -> str:
        target, frag = m.group(1), m.group(2)
        if target == "":
            return f'href="#{key}-{frag}"'
        other = SOURCE_TO_KEY.get(target)
        if other is None:
            return m.group(0)
        return f'href="#{other}-{frag}"' if frag else f'href="#{other}-top"'

    return re.sub(r'href="([\w.-]*\.md|)#?([^"]*)"', fix, html)


def _doc_html(src: str, doc_id: str, title: str, body: str, key: str) -> str:
    return (
        f"<section class='doc' id='{key}-top'>"
        f"<div class='docstart' data-id='{doc_id}' data-title='{title}'></div>{body}</section>"
    )


def build() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    pack_parts = [_cover("KSA-DES", "AI Data Center Design Pack")]
    for src, pdf, doc_id, title, key in DOCUMENTS:
        body = _render((DOCS / src).read_text(encoding="utf-8"))
        pack_parts.append(_doc_html(src, doc_id, title, _single_links(_pack_links(body, key)), key))
        if pdf is None:
            continue
        page = _cover(doc_id, title) + _doc_html(src, doc_id, title, _single_links(body), key)
        html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{page}</body></html>"
        HTML(string=html, base_url=str(DOCS)).write_pdf(OUT / pdf)
        written.append(OUT / pdf)
    html = (
        f"<html><head><meta charset='utf-8'><style>{CSS}</style></head>"
        f"<body>{''.join(pack_parts)}</body></html>"
    )
    HTML(string=html, base_url=str(DOCS)).write_pdf(OUT / PACK_NAME)
    written.append(OUT / PACK_NAME)
    return written


if __name__ == "__main__":
    for path in build():
        print(f"wrote {path.relative_to(ROOT)}")
    sys.exit(0)
