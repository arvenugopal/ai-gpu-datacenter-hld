"""Command line: `aidc check`, `aidc report`, `aidc gen`, `aidc verify`."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from aidc import config, render, sizing

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_generated(design: config.Design, root: Path, only: str | None = None) -> list[Path]:
    written = []
    for rel, fn in render.GENERATED_FILES.items():
        if only and not rel.startswith(only):
            continue
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(fn(design), encoding="utf-8")
        written.append(path)
    return written


_SVG_METADATA = re.compile(r"<metadata>.*?</metadata>|\s+xmlns:\w+=\"[^\"]*\"", re.DOTALL)


def _normalise(rel: str, text: str) -> str:
    """Ignore metadata that some file stores add to SVG files on write."""
    return _SVG_METADATA.sub("", text) if rel.endswith(".svg") else text


def _drift(design: config.Design, root: Path) -> list[str]:
    stale = []
    for rel, fn in render.GENERATED_FILES.items():
        path = root / rel
        if not path.exists():
            stale.append(rel)
            continue
        current = _normalise(rel, path.read_text(encoding="utf-8"))
        if current != _normalise(rel, fn(design)):
            stale.append(rel)
    return stale


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aidc", description="AI data center sizing tool")
    parser.add_argument("--config", default=str(config.DEFAULT_CONFIG))
    parser.add_argument("--root", default=str(REPO_ROOT), help="repository root for outputs")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="run design rules; exit 1 if any fail")
    sub.add_parser("report", help="write docs/generated/sizing-report.md")
    sub.add_parser("gen", help="write every generated file").add_argument(
        "target", nargs="?", choices=["all", "slurm"], default="all"
    )
    sub.add_parser("verify", help="exit 1 if generated files differ from config")
    args = parser.parse_args(argv)

    design = config.load(args.config)
    root = Path(args.root)

    if args.command == "check":
        failed = 0
        for name, passed, detail in sizing.design_checks(design):
            print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
            failed += not passed
        return 1 if failed else 0
    if args.command == "report":
        for path in _write_generated(design, root, only="docs/"):
            print(f"wrote {path.relative_to(root)}")
        return 0
    if args.command == "gen":
        only = "slurm/" if args.target == "slurm" else None
        for path in _write_generated(design, root, only=only):
            print(f"wrote {path.relative_to(root)}")
        return 0
    if args.command == "verify":
        stale = _drift(design, root)
        for rel in stale:
            print(f"out of date: {rel} (run `aidc gen`)")
        return 1 if stale else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
