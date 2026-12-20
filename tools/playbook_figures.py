"""Draw the figures for the playbook (docs/playbook/figures/*.svg).

    python tools/playbook_figures.py [out_dir]

Every number in a figure comes from docs/HLD.md and docs/LLD.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hld_figures import (  # noqa: E402
    ACCENT,
    AMBER,
    BLUE,
    GPU,
    GRID,
    HOT,
    INK,
    NET,
    ROOT,
    STO,
    SUB,
    ln,
    r,
    svg,
    t,
)

# HLD 13.3: total cost per year (depreciation plus running), USD
COST_PER_YEAR = 10.14e6
GPUS = 248
HOURS = 8760
# HLD 13.3: cloud B200 on demand, USD per GPU-hour, Sep 2026
CLOUD = [("Modal", 6.25), ("Lambda", 6.69), ("RunPod", 6.79), ("CoreWeave", 8.60)]
# HLD 6 and LLD: kW
RACK_KW = 28.6
PDU_32A_KW = 17.7
PDU_63A_KW = 34.9


# HLD 13.3: cost per GPU-hour by utilisation, from the unrounded cost model
OWN = [(0.50, 9.34), (0.70, 6.67), (0.85, 5.49)]


def gpu_hour(util: float) -> float:
    return COST_PER_YEAR / (GPUS * HOURS * util)


PLAYS = [
    ("1", "Build or rent", "G0"),
    ("2", "Size from the workload", "G0"),
    ("3", "Reference unit", "G0"),
    ("4", "Power per rack and feed", "G0"),
    ("5", "Cooling and floor", "G0"),
    ("6", "Four networks", "G1"),
    ("7", "Storage from checkpoint", "G1"),
    ("8", "Stack and support dates", "G1"),
    ("9", "Support terms in writing", "G0"),
    ("10", "Data to served model", "G2"),
    ("11", "Cost on one page", "G0"),
    ("12", "Gates and day two", "G2"),
]
GATE = {
    "G0": ("G0 investment: decided before any order", GPU, ACCENT),
    "G1": ("G1 pilot: proven on 4 DGX before bulk racking", NET, BLUE),
    "G2": ("G2 service: accepted before users arrive", STO, AMBER),
}


def plays() -> str:
    w, h = 1100, 430
    body = []
    x0, y0, bw, bh, gx, gy = 30, 95, 250, 72, 20, 22
    for i, (n, name, gate) in enumerate(PLAYS):
        col, row = i % 4, i // 4
        x, y = x0 + col * (bw + gx), y0 + row * (bh + gy)
        _, fill, edge = GATE[gate]
        body.append(r(x, y, bw, bh, fill, edge, 4, 1.4))
        body.append(t(x + 14, y + 30, f"Play {n}", 12, 600, edge))
        body.append(t(x + 14, y + 54, name, 15, 600))
        body.append(t(x + bw - 14, y + 30, f"closes at {gate}", 12, 400, SUB, "end"))
    ly = y0 + 3 * (bh + gy) + 14
    for i, (label, fill, edge) in enumerate(GATE.values()):
        lx = x0 + i * 350
        body.append(r(lx, ly, 18, 18, fill, edge, 3, 1.4))
        body.append(t(lx + 28, ly + 14, label, 13, 400, INK))
    return svg(
        w,
        h,
        "Twelve plays, three gates",
        "One DGX B200 scalable unit, 248 GPUs, Singapore colocation. Each play closes at the gate shown",
        body,
    )


def cost_per_gpu_hour() -> str:
    w, h = 1100, 470
    rows = [(f"Own build at {int(u * 100)}% utilisation", v, u == 0.70) for u, v in OWN]
    rows += [(f"{name}, on demand", price, False) for name, price in CLOUD]
    x0, y0, bar_h, gap, scale = 290, 100, 30, 14, 70.0
    body = []
    for k in range(0, 11, 2):
        x = x0 + k * scale
        body.append(ln(x, y0 - 10, x, y0 + len(rows) * (bar_h + gap), GRID))
        body.append(t(x, y0 + len(rows) * (bar_h + gap) + 20, f"{k}", 12, 400, SUB, "middle"))
    body.append(
        t(x0 + 5 * scale, y0 + len(rows) * (bar_h + gap) + 44, "USD per GPU-hour", 13, 400, SUB, "middle")
    )
    for i, (label, value, base) in enumerate(rows):
        y = y0 + i * (bar_h + gap)
        own = label.startswith("Own")
        fill = (GPU if not base else "#CFE3B4") if own else NET
        edge = ACCENT if own else BLUE
        body.append(t(x0 - 12, y + 20, label, 14, 600 if base else 400, INK, "end"))
        body.append(r(x0, y, value * scale, bar_h, fill, edge, 2, 1.2))
        body.append(t(x0 + value * scale + 10, y + 20, f"{value:.2f}", 14, 600))
    cheapest = min(p for _, p in CLOUD)
    xb = x0 + cheapest * scale
    body.append(ln(xb, y0 - 18, xb, y0 + len(rows) * (bar_h + gap), AMBER, 1.5, "5,4"))
    note = "Break-even with the cheapest on-demand price: about 75% utilisation"
    body.append(t(xb - 8, y0 - 22, note, 12, 600, AMBER, "end"))
    return svg(
        w,
        h,
        "Own build against renting",
        "USD 10.14M a year (4-year depreciation plus running cost) over 248 GPUs. "
        "Cloud prices Sep 2026, HLD 13.3",
        body,
    )


def rack_feed() -> str:
    w, h = 1100, 340
    x0, y0, bar_h, gap, scale = 330, 110, 40, 26, 18.0
    rows = [
        ("Compute rack, 2 x DGX B200", RACK_KW, HOT, "#B23A2A"),
        ("One 400 V 32 A PDU, 80% continuous", PDU_32A_KW, NET, BLUE),
        ("One 400 V 63 A PDU", PDU_63A_KW, GPU, ACCENT),
    ]
    body = []
    for k in range(0, 41, 10):
        x = x0 + k * scale
        body.append(ln(x, y0 - 10, x, y0 + len(rows) * (bar_h + gap), GRID))
        body.append(t(x, y0 + len(rows) * (bar_h + gap) + 20, f"{k} kW", 12, 400, SUB, "middle"))
    xr = x0 + RACK_KW * scale
    body.append(ln(xr, y0 - 16, xr, y0 + len(rows) * (bar_h + gap), "#B23A2A", 1.5, "5,4"))
    for i, (label, value, fill, edge) in enumerate(rows):
        y = y0 + i * (bar_h + gap)
        body.append(t(x0 - 12, y + 25, label, 14, 400, INK, "end"))
        body.append(r(x0, y, value * scale, bar_h, fill, edge, 2, 1.2))
        body.append(t(x0 + value * scale + 10, y + 25, f"{value:.1f} kW", 14, 600))
    return svg(
        w,
        h,
        "With 2N power, one feed must carry the whole rack",
        "A 32 A PDU falls short of a 28.6 kW rack. Every rack gets a 63 A three-phase feed per PDU (LLD C1)",
        body,
    )


FIGURES = {
    "pbk-01-plays.svg": plays,
    "pbk-02-cost-per-gpu-hour.svg": cost_per_gpu_hour,
    "pbk-03-rack-feed.svg": rack_feed,
}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in FIGURES.items():
        (out / name).write_text(fn(), encoding="utf-8")
        print(f"wrote {name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "playbook" / "figures")
