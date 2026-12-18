"""Draw the figures for the HLD (docs/hld/figures/*.svg).

    python tools/hld_figures.py [out_dir]

Every number in a figure comes from the tables in docs/HLD.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
INK, SUB, GRID, LINE = "#1B2A41", "#5B6B82", "#D5DBE5", "#9AA7BA"
GPU, NET, MGT, STO, HOT, COLD = "#E8F1DA", "#DCE8F7", "#EDE7F6", "#FFF1D6", "#FBE3DE", "#E3F2FB"
ACCENT, BLUE, AMBER = "#4E8200", "#2D6DB5", "#B26B00"

# Rack power at maximum, kW. Sources in HLD section 6.
DGX_KW = 14.3
QM9700_KW = 1.72
SN5600_KW = 2.08
SN2201_KW = 0.098


def t(x, y, s, size=13, w=400, fill=INK, anchor="start"):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;")
    return (
        f"<text x='{x:.1f}' y='{y:.1f}' font-family=\"{FONT}\" font-size='{size}' "
        f"font-weight='{w}' fill='{fill}' text-anchor='{anchor}'>{s}</text>"
    )


def r(x, y, w, h, fill="#FFFFFF", stroke=LINE, rx=3, sw=1):
    return (
        f"<rect x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='{h:.1f}' rx='{rx}' "
        f"fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>"
    )


def ln(x1, y1, x2, y2, stroke=LINE, sw=1, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    return f"<path d='M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}' fill='none' stroke='{stroke}' stroke-width='{sw}'{d}/>"


def svg(w, h, title, sub, body):
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' "
        f"role='img' aria-label='{title}'>\n<title>{title}</title>\n"
        f"<rect width='{w}' height='{h}' fill='#FFFFFF'/>\n"
        + t(30, 38, title, 21, 700)
        + "\n"
        + t(30, 62, sub, 14, 400, SUB)
        + "\n"
        + "\n".join(body)
        + "\n</svg>\n"
    )


# ---------------------------------------------------------------- racks


def racks():
    """Return the rack list: (name, kind, contents, kW)."""
    out = []
    n = 0
    for row in "AB":
        for i in range(1, 9):
            dgx = 2 if not (row == "B" and i == 8) else 1
            n += dgx
            out.append((f"{row}0{i}", "compute", f"{dgx} x DGX B200", dgx * DGX_KW))
    n1 = 8 * QM9700_KW + SN2201_KW * 2
    n2 = 8 * QM9700_KW + 2 * SN5600_KW + 2 * 1.0 + SN2201_KW
    # 5 management servers, 2 storage appliances, 3 service nodes, 4 object store nodes
    m1 = 5 * 1.0 + 2 * 3.0 + 3 * 1.0 + 4 * 1.25 + SN2201_KW
    out.append(("N1", "network", "8 compute leaf", n1))
    out.append(("N2", "network", "spine, storage, in-band, UFM", n2))
    out.append(("M1", "mgmt", "servers, storage, object store", m1))
    assert n == 31
    return out


def floor_plan():
    W, H = 1100, 560
    b = []
    rw, rd = 92, 70  # drawn rack width and depth
    x0 = 70
    rows = {
        "A": ["A01", "A02", "A03", "A04", "N1", "A05", "A06", "A07", "A08"],
        "B": ["B01", "B02", "B03", "B04", "N2", "B05", "B06", "B07", "B08", "M1"],
    }
    kinds = {name: kind for name, kind, _, _ in racks()}
    ya, yb = 150, 150 + rd + 110
    b.append(r(x0 - 20, 95, rw * 10 + 40, 45, COLD, COLD, 0))
    b.append(t(x0 - 10, 123, "Cold aisle (front of row A)", 13, 600, BLUE))
    b.append(r(x0 - 20, ya + rd, rw * 10 + 40, 110, HOT, "#E3A89C", 0, 1.5))
    b.append(
        t(
            x0 - 10,
            ya + rd + 30,
            "Contained hot aisle (rears of rows A and B face each other)",
            13,
            600,
            "#A2402E",
        )
    )
    b.append(
        t(
            x0 - 10,
            ya + rd + 52,
            "Overhead fiber tray runs along this aisle; leaf racks N1 and N2 sit in the middle of each row",
            12,
            400,
            SUB,
        )
    )
    b.append(r(x0 - 20, yb + rd, rw * 10 + 40, 45, COLD, COLD, 0))
    b.append(t(x0 - 10, yb + rd + 28, "Cold aisle (front of row B)", 13, 600, BLUE))
    fills = {"compute": GPU, "network": NET, "mgmt": MGT}
    for row, y in (("A", ya), ("B", yb)):
        for i, name in enumerate(rows[row]):
            x = x0 + i * rw
            b.append(r(x + 3, y, rw - 6, rd, fills[kinds[name]], LINE))
            b.append(t(x + rw / 2, y + 30, name, 15, 700, INK, "middle"))
            label = {"compute": "2 x DGX", "network": "network", "mgmt": "mgmt, storage"}[kinds[name]]
            if name == "B08":
                label = "1 x DGX"
            b.append(t(x + rw / 2, y + 50, label, 11, 400, SUB, "middle"))
        b.append(t(x0 - 40, y + 40, row, 18, 700, SUB, "middle"))
    # legend
    lx = 80
    for fill, label in (
        (GPU, "Compute rack, 28.6 kW max"),
        (NET, "Network rack"),
        (MGT, "Management and storage rack"),
    ):
        b.append(r(lx, 500, 18, 18, fill, LINE))
        b.append(t(lx + 26, 514, label, 12.5, 400, INK))
        lx += 290
    b.append(
        t(
            30,
            545,
            "19 racks in two rows. Rack width drawn at 600 mm; final rack model and floor position are set in the LLD.",
            12,
            400,
            SUB,
        )
    )
    return svg(
        W,
        H,
        "Floor layout, one scalable unit",
        "16 compute racks, 2 network racks, 1 management and storage rack",
        b,
    )


def elevations():
    W, H = 1100, 760
    b = []
    U = 13  # px per U
    top = 110
    units = 42
    cols = [
        (
            "Compute rack (A01 to B07)",
            [
                (3, 10, "DGX B200  (10U)", GPU),
                (16, 10, "DGX B200  (10U)", GPU),
                (42, 1, "Fiber patch panel", "#F2F4F7"),
            ],
        ),
        (
            "N1 compute leaf rack",
            [(20 + i, 1, f"QM9700 leaf L{i + 1}", NET) for i in range(8)]
            + [(30 + i, 1, f"Rail {i + 1} fiber patch", "#F2F4F7") for i in range(8)]
            + [(40, 1, "SN2201 OOB", "#F2F4F7"), (41, 1, "SN2201 OOB", "#F2F4F7")],
        ),
        (
            "N2 spine and services rack",
            [(18 + i, 1, f"QM9700 spine S{i + 1}", NET) for i in range(4)]
            + [
                (23 + i, 1, f"QM9700 storage {n}", STO)
                for i, n in enumerate(["leaf 1", "leaf 2", "spine 1", "spine 2"])
            ]
            + [(28, 2, "SN5600 in-band 1", NET), (31, 2, "SN5600 in-band 2", NET)]
            + [
                (34, 1, "UFM appliance 1", MGT),
                (35, 1, "UFM appliance 2", MGT),
                (40, 1, "SN2201 OOB", "#F2F4F7"),
            ],
        ),
        (
            "M1 management and storage rack",
            [(3 + 2 * i, 2, f"Mgmt server {i + 1}", MGT) for i in range(5)]
            + [
                (15, 2, "Storage appliance 1", STO),
                (18, 2, "Storage appliance 2", STO),
            ]
            + [(21 + 2 * i, 2, f"Service node {i + 1}", MGT) for i in range(3)]
            + [(28 + 2 * i, 2, f"Object store node {i + 1}", STO) for i in range(4)]
            + [
                (40, 1, "SN2201 OOB", "#F2F4F7"),
            ],
        ),
    ]
    cw = 230
    for c, (title, items) in enumerate(cols):
        x = 40 + c * (cw + 30)
        b.append(t(x + cw / 2, top - 14, title, 13, 700, INK, "middle"))
        b.append(r(x, top, cw, units * U, "#FAFBFC", INK, 2, 1.5))
        for u in range(1, units + 1, 5):
            y = top + (units - u) * U
            b.append(t(x - 6, y + U - 3, u, 9, 400, SUB, "end"))
        for start, height, label, fill in items:
            y = top + (units - (start + height - 1)) * U
            b.append(r(x + 4, y + 1, cw - 8, height * U - 2, fill, LINE, 1))
            b.append(
                t(
                    x + cw / 2,
                    y + height * U / 2 + 4,
                    label,
                    10.5 if height == 1 else 12,
                    600 if height > 1 else 400,
                    INK,
                    "middle",
                )
            )
    b.append(
        t(
            30,
            top + units * U + 34,
            "U numbers count from the bottom. Heavy DGX systems (142.4 kg each) sit low. Empty U positions get blanking panels.",
            12,
            400,
            SUB,
        )
    )
    b.append(
        t(
            30,
            top + units * U + 54,
            "Storage, object store, management and service node heights are placeholders until the vendor quotes; the LLD fixes every U position.",
            12,
            400,
            SUB,
        )
    )
    return svg(
        W,
        H,
        "Rack elevations",
        "Front view, 42U shown as the usable minimum; PDUs are vertical zero-U strips",
        b,
    )


def fabric():
    W, H = 1100, 600
    b = []
    rails = ["#2D6DB5", "#4E8200", "#B26B00", "#7A4FB3", "#A2402E", "#1F8A8A", "#5B6B82", "#C2185B"]
    # spines
    sx = [300, 470, 640, 810]
    for i, x in enumerate(sx):
        b.append(r(x - 60, 95, 120, 40, NET, BLUE, 4))
        b.append(t(x, 120, f"Spine S{i + 1}", 13, 700, INK, "middle"))
    lx = [110 + i * 125 for i in range(8)]
    for i, x in enumerate(lx):
        for s in sx:
            b.append(ln(x, 245, s, 135, GRID, 1))
        b.append(r(x - 52, 245, 104, 40, NET, rails[i], 4, 2))
        b.append(t(x, 270, f"Leaf L{i + 1}", 13, 700, INK, "middle"))
    b.append(r(270, 174, 560, 24, "#FFFFFF", "#FFFFFF", 4, 0))
    b.append(
        t(
            550,
            190,
            "Each leaf: 32 ports down, 32 up (8 to each spine). Non-blocking.",
            12.5,
            600,
            INK,
            "middle",
        )
    )
    # nodes
    ny = 410
    nodes = [
        ("DGX 1", 120),
        ("DGX 2", 260),
        ("DGX 3", 400),
        ("...", 540),
        ("DGX 30", 680),
        ("DGX 31", 820),
        ("UFM x2", 960),
    ]
    for name, x in nodes:
        if name == "...":
            b.append(t(x, ny + 25, "...", 22, 700, SUB, "middle"))
            continue
        b.append(r(x - 55, ny, 110, 42, GPU if name.startswith("DGX") else MGT, LINE, 4))
        b.append(t(x, ny + 26, name, 13, 700, INK, "middle"))
        if name.startswith("DGX"):
            for k, lxx in enumerate(lx):
                b.append(
                    ln(x - 42 + k * 12, ny, lxx - 42 + (nodes.index((name, x)) * 14) % 80, 285, rails[k], 1.1)
                )
        else:
            for lxx in lx[:4]:
                b.append(ln(x, ny, lxx + 40, 285, SUB, 1, "4 3"))
    b.append(
        t(
            30,
            495,
            "Rail k of every DGX (GPU k and its ConnectX-7 port) lands on leaf Lk. Traffic between GPUs on the same rail crosses one switch.",
            12.5,
            400,
            INK,
        )
    )
    rows = [
        ("Compute nodes", "31 DGX B200, 248 GPUs, 8 x NDR 400 Gb/s each"),
        ("Switches", "8 leaf + 4 spine QM9700 (64 x NDR 400 Gb/s each)"),
        ("Links", "252 node and UFM links, 256 leaf to spine links"),
    ]
    y = 525
    for k, v in rows:
        b.append(t(30, y, k, 12.5, 700, INK))
        b.append(t(190, y, v, 12.5, 400, INK))
        y += 22
    return svg(
        W,
        H,
        "Compute fabric, rail-optimised fat tree",
        "NVIDIA DGX SuperPOD B200 reference architecture, one scalable unit",
        b,
    )


def phases():
    W, H = 1100, 520
    b = []
    boxes = [
        (
            40,
            "Phase 0: pilot",
            [
                "Facility ready for 19 racks",
                "Build N1, N2, M1 in full",
                "4 DGX in A01, A02",
                "1 storage appliance",
                "Object store, MLflow, gateway",
            ],
            GPU,
        ),
        (
            400,
            "Phase 1: full unit",
            [
                "27 more DGX in 14 racks",
                "Second storage appliance",
                "Full fabric burn-in",
                "Slurm and Kubernetes live",
                "First model served end to end",
            ],
            GPU,
        ),
        (
            760,
            "Phase 2: service",
            [
                "Training and inference",
                "partitions in production",
                "Operations hand-over",
                "Capacity review at 6 months",
            ],
            GPU,
        ),
    ]
    for x, title, lines, fill in boxes:
        b.append(r(x, 230, 300, 180, fill, ACCENT, 6, 1.5))
        b.append(t(x + 16, 258, title, 16, 700))
        for i, s in enumerate(lines):
            b.append(t(x + 16, 286 + i * 24, s, 13, 400))
    for x, g in ((340, "G1"), (700, "G2")):
        b.append(
            f"<polygon points='{x + 30},{290} {x + 46},{315} {x + 30},{340} {x + 14},{315}' fill='#FFFFFF' stroke='{AMBER}' stroke-width='2'/>"
        )
        b.append(t(x + 30, 320, g, 12, 700, AMBER, "middle"))
    deps = [
        (
            40,
            "Before Phase 0",
            [
                "Gate G0: investment approved",
                "Colo contract: 30 kW per rack,",
                "500 kW IT for the hall",
                "Purchase orders placed",
                "NVIDIA support position for K8s",
            ],
        ),
        (
            400,
            "Gate G1 needs",
            [
                "Racks A01 and A02 hold",
                "28.6 kW with inlet in range",
                "Pilot benchmarks recorded",
                "Assumptions A3 to A6 replaced",
                "Inference baseline on 1 DGX",
            ],
        ),
        (
            760,
            "Gate G2 needs",
            [
                "All 31 nodes pass burn-in",
                "NCCL and storage targets met",
                "Runbooks and on-call staffed",
                "Security review closed",
                "Data to endpoint test passed",
            ],
        ),
    ]
    for x, title, lines in deps:
        b.append(r(x, 84, 300, 138, "#F7F8FA", LINE, 6))
        b.append(t(x + 16, 106, title, 13.5, 700, SUB))
        for i, s in enumerate(lines):
            b.append(t(x + 16, 132 + i * 19, s, 12.5, 400))
        b.append(ln(x + 150, 222, x + 150, 230, SUB, 1.5, "4 3"))
    b.append(
        t(
            30,
            446,
            "A gate is a go or no-go review. Phase 1 hardware is ordered with Phase 0 but racks are only powered after G1.",
            12.5,
            400,
            SUB,
        )
    )
    b.append(
        t(
            30,
            468,
            "Durations come from vendor lead times at order and are tracked in the build plan, not in this HLD.",
            12.5,
            400,
            SUB,
        )
    )
    return svg(W, H, "Phased rollout and gates", "Each phase starts only when the gate before it passes", b)


def power_chart():
    W, H = 1100, 520
    b = []
    data = racks()
    x0, y0, ph = 80, 430, 320
    vmax = 35.0
    bw = 38
    gap = (920 - bw * len(data)) / (len(data) - 1)
    for v in (0, 10, 20, 30):
        y = y0 - v / vmax * ph
        b.append(ln(x0, y, x0 + 960, y, GRID))
        b.append(t(x0 - 10, y + 4, f"{v}", 11.5, 400, SUB, "end"))
    b.append(t(x0 - 40, y0 - ph - 14, "kW", 11.5, 600, SUB))
    ylim = y0 - 30 / vmax * ph
    b.append(ln(x0, ylim, x0 + 960, ylim, AMBER, 2, "6 4"))
    b.append(t(x0 + 960, ylim - 8, "Facility requirement: 30 kW per rack", 12, 600, AMBER, "end"))
    for i, (name, kind, _, kw) in enumerate(data):
        x = x0 + 20 + i * (bw + gap)
        hgt = kw / vmax * ph
        fill = {"compute": ACCENT, "network": BLUE, "mgmt": "#7A4FB3"}[kind]
        b.append(
            f"<path d='M{x:.1f},{y0} L{x:.1f},{y0 - hgt + 4:.1f} Q{x:.1f},{y0 - hgt:.1f} {x + 4:.1f},{y0 - hgt:.1f} L{x + bw - 4:.1f},{y0 - hgt:.1f} Q{x + bw:.1f},{y0 - hgt:.1f} {x + bw:.1f},{y0 - hgt + 4:.1f} L{x + bw:.1f},{y0} Z' fill='{fill}'/>"
        )
        b.append(t(x + bw / 2, y0 + 18, name, 11, 600, INK, "middle"))
        if name in ("A01", "B08", "N1", "N2", "M1"):
            b.append(t(x + bw / 2, y0 - hgt - 6, f"{kw:.1f}", 11.5, 600, INK, "middle"))
    lx = 80
    for fill, label in ((ACCENT, "Compute"), (BLUE, "Network"), ("#7A4FB3", "Management and storage")):
        b.append(r(lx, 470, 14, 14, fill, fill, 2))
        b.append(t(lx + 22, 482, label, 12.5))
        lx += 200
    total = sum(d[3] for d in data)
    b.append(
        t(
            30,
            508,
            f"Total IT load at maximum: {total:.0f} kW. M1 includes vendor allowances that the storage and server quotes replace.",
            12,
            400,
            SUB,
        )
    )
    return svg(
        W,
        H,
        "Power per rack at maximum load",
        "Nameplate maximum, not typical draw. Sources in HLD section 6.",
        b,
    )


def ai_platform():
    W, H = 1100, 640
    b = [
        "<defs><marker id='ah' markerWidth='10' markerHeight='8' refX='9' refY='4' orient='auto'>"
        f"<path d='M0,0 L10,4 L0,8 Z' fill='{SUB}'/></marker></defs>"
    ]

    def arrow(x1, y1, x2, y2, dash=None):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        return (
            f"<path d='M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}' fill='none' stroke='{SUB}' "
            f"stroke-width='1.6' marker-end='url(#ah)'{d}/>"
        )

    TRAIN, SERVE, SVC, GATE = GPU, COLD, MGT, STO
    bw, bh = 180, 78

    def box(x, y, title, l1, l2, fill):
        b.append(r(x, y, bw, bh, fill, LINE, 6, 1.2))
        b.append(t(x + 12, y + 24, title, 13.5, 700))
        b.append(t(x + 12, y + 45, l1, 11.5, 400, SUB))
        b.append(t(x + 12, y + 62, l2, 11.5, 400, SUB))

    y1, y2 = 110, 290
    xs = [40, 255, 470, 685, 900]
    row1 = [
        ("Data intake", "Review for rights and PDPA", "Dataset register", SVC),
        ("Object store", "1 PB usable, S3 API", "Raw, curated, archive", SVC),
        ("Prepare data", "Clean, dedupe, tokenise", "Slurm jobs", TRAIN),
        ("Train or fine-tune", "NeMo, FP8, Slurm, pyxis", "27 DGX partition", TRAIN),
        ("Checkpoints", "Parallel file system", "Archived to object store", TRAIN),
    ]
    for x, (a, c, d, f) in zip(xs, row1, strict=True):
        box(x, y1, a, c, d, f)
    for i in range(4):
        b.append(arrow(xs[i] + bw, y1 + bh / 2, xs[i + 1] - 4, y1 + bh / 2))
    row2 = [
        ("Applications", "Internal apps and agents", "One API key per team", "#FFFFFF"),
        ("Gateway", "Auth, quotas, request log", "NeMo Guardrails rails", SVC),
        ("Serve", "NIM or vLLM, OpenAI API", "Kubernetes, 4 DGX", SERVE),
        ("Registry", "MLflow, lineage, aliases", "Alias decides what serves", SVC),
        ("Eval gate", "lm-eval-harness and", "team task tests", GATE),
    ]
    for x, (a, c, d, f) in zip(xs, row2, strict=True):
        box(x, y2, a, c, d, f)
    b.append(arrow(xs[4] + bw / 2, y1 + bh, xs[4] + bw / 2, y2 - 4))
    for i in range(4, 0, -1):
        b.append(arrow(xs[i], y2 + bh / 2, xs[i - 1] + bw + 4, y2 + bh / 2))
    b.append(t(xs[4] + bw / 2 + 8, y1 + bh + 58, "candidate", 11, 600, SUB))
    b.append(t((xs[3] + xs[4] + bw) / 2, y2 - 8, "pass", 11, 600, AMBER, "middle"))
    b.append(t((xs[2] + xs[3] + bw) / 2, y2 - 8, "alias moves", 11, 600, SUB, "middle"))

    my = 440
    b.append(r(40, my, 1040, 64, "#F7F8FA", LINE, 6))
    b.append(t(56, my + 26, "Monitor", 13.5, 700))
    b.append(
        t(
            56,
            my + 47,
            "DCGM GPU metrics, Slurm and Kubernetes jobs, tokens per second, time to first token, errors, "
            "guardrail blocks. Prometheus, kept in Singapore",
            11.5,
            400,
            SUB,
        )
    )
    for x in (xs[2], xs[1]):
        b.append(ln(x + bw / 2, y2 + bh, x + bw / 2, my, SUB, 1.2, "4 3"))
    b.append(ln(xs[0] + bw / 2, my, xs[0] + bw / 2, y2 + bh + 30, SUB, 1.2, "4 3"))
    b.append(t(xs[0] + bw / 2 + 8, y2 + bh + 46, "feedback and new data", 11, 600, SUB))
    b.append(arrow(xs[0] + bw / 2, y2 + bh + 30, xs[0] + bw / 2 + 0.01, y1 + bh + 4, "4 3"))

    lx, ly = 40, 548
    for fill, label in (
        (TRAIN, "Training partition, 27 DGX"),
        (SERVE, "Inference partition, 4 DGX"),
        (SVC, "Service nodes and rack M1"),
        (GATE, "Promotion check"),
    ):
        b.append(r(lx, ly, 16, 16, fill, LINE, 3))
        b.append(t(lx + 24, ly + 13, label, 12.5))
        lx += 250
    b.append(
        t(
            30,
            606,
            "A model reaches an application only through the eval gate and a registry alias. Rollback moves the alias back.",
            12.5,
            400,
            SUB,
        )
    )
    return svg(
        W,
        H,
        "AI platform: from data to a served model",
        "Components and where they run. Details in HLD section 11",
        b,
    )


FIGURES = {
    "hld3-01-floor-layout.svg": floor_plan,
    "hld3-02-rack-elevations.svg": elevations,
    "hld3-03-compute-fabric.svg": fabric,
    "hld3-04-phases.svg": phases,
    "hld3-05-rack-power.svg": power_chart,
    "hld3-06-ai-platform.svg": ai_platform,
}


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in FIGURES.items():
        (out / name).write_text(fn(), encoding="utf-8")
        print(f"wrote {name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "hld" / "figures")
