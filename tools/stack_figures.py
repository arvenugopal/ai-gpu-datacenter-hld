"""Draw the figures for the software stack LLD (docs/stack/figures/*.svg).

    python tools/stack_figures.py [out_dir]

Versions and dates come from su1/stack/stack-matrix.yaml and docs/STACK-LLD.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hld_figures import AMBER, BLUE, GPU, GRID, INK, LINE, MGT, NET, STO, SUB, r, t  # noqa: E402

RED = "#B23A2E"


def svg(w: int, h: int, body: list[str]) -> str:
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
        f"<rect width='{w}' height='{h}' fill='#FFFFFF'/>" + "".join(body) + "</svg>\n"
    )


def arrow(x1, y1, x2, y2, color=LINE):
    return (
        f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{color}' stroke-width='1.6'/>"
        f"<polygon points='{x2},{y2} {x2 - 7},{y2 - 4} {x2 - 7},{y2 + 4}' fill='{color}'/>"
    )


def layers() -> str:
    rows = [
        (
            "Platform services",
            "Gateway, guardrails, MLflow, eval gate",
            "Podman on service nodes",
            "App LLD",
            MGT,
            "",
        ),
        (
            "Serving",
            "Model-free NIM 2.1.7, safety NIMs 1.10.1",
            "Kubernetes, digest pins",
            "Per model",
            NET,
            "NIM",
        ),
        (
            "Distributed inference",
            "Dynamo 1.7.x: phase 2, on a trigger",
            "Kubernetes operator",
            "Not at build",
            NET,
            "Dynamo",
        ),
        (
            "Engines",
            "vLLM 0.33 in NIM; TRT-LLM only inside NIM profiles",
            "Inside containers",
            "With NIM",
            NET,
            "TRT-LLM",
        ),
        (
            "Training",
            "NeMo 26.06: Megatron Core 0.18, TE 2.16 FP8",
            "Slurm, enroot, pyxis",
            "Per project",
            GPU,
            "NeMo",
        ),
        (
            "Framework libraries",
            "CUDA 13.5, cuBLAS, cuDNN 9.28, NCCL 2.32",
            "NGC images, mirrored",
            "Monthly NGC",
            GPU,
            "CUDA",
        ),
        (
            "Cluster software",
            "Slurm 26.05; GPU Operator 26.7.3, Kueue",
            "BCM roles; Terraform",
            "Quarterly",
            STO,
            "",
        ),
        (
            "Node image",
            "DGX OS 7, driver R620 620.70.10, DOCA 3.6.1, DCGM 4.7.0",
            "BCM software image",
            "Quarterly",
            STO,
            "",
        ),
        (
            "Firmware",
            "DGX B200 26.03.1, ConnectX-7, BlueField-3",
            "BCM firmware update",
            "Twice a year",
            STO,
            "",
        ),
    ]
    w, top, rh = 1100, 92, 50
    body = [
        t(
            24,
            34,
            "Figure 1. Software stack layers on the SU, who delivers each one, and how often it changes",
            16,
            600,
        ),
        t(24, 58, "Tags on the right mark the five technologies in the source article.", 12, 400, SUB),
    ]
    for i, head in enumerate(["Layer", "What runs (release 27.1)", "Delivered by", "Change cadence"]):
        body.append(t([24, 230, 640, 870][i], top - 10, head, 12, 600, SUB))
    for i, (name, what, how, cad, fill, tag) in enumerate(rows):
        y = top + i * rh
        body.append(r(20, y, 1000, rh - 8, fill))
        body.append(t(32, y + 27, name, 13, 600))
        body.append(t(230, y + 27, what, 12))
        body.append(t(640, y + 27, how, 12, 400, SUB))
        body.append(t(870, y + 27, cad, 12, 400, SUB))
        if tag:
            body.append(r(1030, y + 8, 60, 26, "#FFFFFF", BLUE, 13))
            body.append(t(1060, y + 26, tag, 11, 600, BLUE, "middle"))
    y = top + len(rows) * rh + 14
    body.append(
        t(
            24,
            y,
            "Hardware: 31 DGX B200 (248 GPUs), NDR InfiniBand rails, BlueField-3 storage and in-band ports (HLD).",
            12,
            400,
            SUB,
        )
    )
    return svg(w, y + 20, body)


def release_train() -> str:
    steps = [
        ("1. Matrix change", "PR to stack-matrix.yaml", "aidc stack-check in CI"),
        ("2. Build", "BCM image clone", "mirror NGC by digest, scan"),
        ("3. Canary", "1 training + 1 inference DGX", "7 days of real jobs"),
        ("4. Gate GS", "node-acceptance.sh, NCCL,", "MFU and serving vs baseline"),
        ("5. Roll out", "batches of 4 training DGX,", "inference one node at a time"),
    ]
    w, h = 1100, 300
    body = [
        t(
            24,
            34,
            "Figure 2. Quarterly stack release: every change goes through one canary and one gate",
            16,
            600,
        )
    ]
    bw, gap, y = 196, 20, 80
    for i, (head, a, b) in enumerate(steps):
        x = 24 + i * (bw + gap)
        body.append(r(x, y, bw, 92, GPU if i < 4 else NET))
        body.append(t(x + 12, y + 28, head, 13, 600))
        body.append(t(x + 12, y + 52, a, 11, 400, SUB))
        body.append(t(x + 12, y + 70, b, 11, 400, SUB))
        if i < len(steps) - 1:
            body.append(arrow(x + bw, y + 46, x + bw + gap, y + 46))
    body.append(r(24, 210, 1052, 64, "#FBE3DE", "#E2B3AA"))
    body.append(
        t(
            40,
            236,
            "Rollback at any step: set the BCM category back to the previous image and reboot; helm rollback the",
            12,
            400,
            RED,
        )
    )
    body.append(
        t(
            40,
            256,
            "chart; revert the digest change in Git. The previous image is kept until the next release passes its gate.",
            12,
            400,
            RED,
        )
    )
    return svg(w, h, body)


def support_timeline() -> str:
    x0, x1, y0 = 140, 1060, 90
    years = list(range(2026, 2033))
    span = (x1 - x0) / (len(years) - 1)

    def x(year: int, month: int) -> float:
        return x0 + (year - years[0] + (month - 1) / 12) * span

    body = [t(24, 34, "Figure 3. Driver branch support against the service life of the SU", 16, 600)]
    for i, yr in enumerate(years):
        xx = x0 + i * span
        body.append(f"<line x1='{xx:.1f}' y1='{y0 - 10}' x2='{xx:.1f}' y2='{y0 + 210}' stroke='{GRID}'/>")
        body.append(t(xx, y0 - 16, yr, 12, 400, SUB, "middle"))
    sx, ex = x(2027, 9), x(2031, 9)
    body.append(r(sx, y0, ex - sx, 30, "#EEF3FA", "#C9D6EA"))
    body.append(t(24, y0 + 20, "Service life", 12, 600))
    body.append(
        t(sx + 8, y0 + 20, "Sep 2027 to Sep 2031 (assumption A-S1, 4-year depreciation)", 11, 400, SUB)
    )
    bars = [
        ("R595 PB", (2026, 1), (2027, 3), AMBER, "end of life Mar 2027"),
        ("R580 LTSB", (2025, 8), (2028, 6), AMBER, "end of life Jun 2028: 9 months of service"),
        ("R620 LTSB", (2026, 11), (2029, 9), BLUE, "end of life Sep 2029: 24 months, chosen"),
        ("Next LTSB", (2029, 3), (2032, 6), LINE, "assumed: one planned branch change in 2029"),
    ]
    for i, (name, a, b, color, note) in enumerate(bars):
        y = y0 + 50 + i * 40
        xa, xb = max(x0, x(*a)), min(x1, x(*b))
        body.append(t(24, y + 18, name, 12, 600))
        body.append(r(xa, y, xb - xa, 26, color, color))
        body.append(t(xb + 8 if xb < 900 else xa + 8, y + 18, note, 11, 400, INK if xb < 900 else "#FFFFFF"))
    body.append(
        t(
            24,
            y0 + 236,
            "Bars start at the first AI Enterprise release on the branch (R620: Infra 9.0, Nov 2026). The next LTSB is an assumption. Sources in section 15.",
            11,
            400,
            SUB,
        )
    )
    return svg(1100, y0 + 250, body)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in (
        ("stack-01-layers.svg", layers),
        ("stack-02-release-train.svg", release_train),
        ("stack-03-support-timeline.svg", support_timeline),
    ):
        (out / name).write_text(fn(), encoding="utf-8")
        print(f"wrote {out / name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "stack" / "figures")
