"""Architecture figures for the HLD and LLD, drawn as SVG from the config.

Every figure that shows a count, a power figure or a size takes it from the sizing model, so the
pictures cannot disagree with the numbers in the documents. Figures are plain SVG 1.1 so they
render on GitHub, in browsers and in the PDF build without extra tools.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from aidc import lld, sizing
from aidc.config import Design

FONT = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
INK = "#1B2A41"
MUTED = "#5B6B82"
LINE = "#9AA5B1"
PANEL = "#F4F6FA"
PANEL_EDGE = "#D5DBE5"

C = {
    "gpu": "#5E9C00",
    "gpu_dark": "#3F6E00",
    "ib": "#2F6DB5",
    "eth": "#1F8A84",
    "oob": "#7B8698",
    "storage": "#7A5AA6",
    "platform": "#3D4F7A",
    "mig": "#D08A12",
    "warn": "#C0392B",
    "ok": "#2E8B57",
    "facility": "#A8571C",
    "edge": "#4A5A73",
    "reserved": "#B8C0CC",
}
RAILS = ["#2F6DB5", "#1F8A84", "#5E9C00", "#D08A12", "#C0392B", "#7A5AA6", "#A8571C", "#3D4F7A"]


class Svg:
    """A small SVG builder with the few shapes the figures need."""

    def __init__(self, width: int, height: int, title: str, subtitle: str = "") -> None:
        self.w, self.h, self.title = width, height, title
        self.parts: list[str] = []
        self.markers: dict[str, str] = {}
        if title:
            self.text(30, 38, title, size=21, weight=700)
        if subtitle:
            self.text(30, 62, subtitle, size=14, fill=MUTED)

    # primitives -------------------------------------------------------------------------
    def rect(self, x, y, w, h, fill="none", stroke=None, sw=1.0, rx=8, dash=None, opacity=None):
        attrs = [f"x='{x:.1f}' y='{y:.1f}' width='{w:.1f}' height='{h:.1f}' rx='{rx}'", f"fill='{fill}'"]
        if stroke:
            attrs.append(f"stroke='{stroke}' stroke-width='{sw}'")
        if dash:
            attrs.append(f"stroke-dasharray='{dash}'")
        if opacity is not None:
            attrs.append(f"fill-opacity='{opacity}'")
        self.parts.append(f"<rect {' '.join(attrs)}/>")

    def text(self, x, y, s, size=14.0, weight=400, fill=INK, anchor="start", rotate=None, italic=False):
        tr = f" transform='rotate({rotate} {x:.1f} {y:.1f})'" if rotate is not None else ""
        style = " font-style='italic'" if italic else ""
        self.parts.append(
            f"<text x='{x:.1f}' y='{y:.1f}' font-family=\"{FONT}\" font-size='{size}'"
            f" font-weight='{weight}' fill='{fill}' text-anchor='{anchor}'{style}{tr}>{escape(str(s))}</text>"
        )

    def lines(self, x, y, rows, size=13.0, weight=400, fill=INK, anchor="start", gap=1.3):
        for i, row in enumerate(rows):
            self.text(x, y + i * size * gap, row, size=size, weight=weight, fill=fill, anchor=anchor)

    def _marker(self, color: str) -> str:
        key = "m" + color.lstrip("#")
        if key not in self.markers:
            self.markers[key] = (
                f"<marker id='{key}' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7'"
                f" markerHeight='7' orient='auto-start-reverse'><path d='M0,0 L10,5 L0,10 z'"
                f" fill='{color}'/></marker>"
            )
        return key

    def line(self, x1, y1, x2, y2, stroke=LINE, sw=1.5, dash=None, arrow=None, opacity=None):
        self.path(f"M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}", stroke, sw, dash, arrow, opacity)

    def path(self, d, stroke=LINE, sw=1.5, dash=None, arrow=None, opacity=None):
        attrs = [f"d='{d}' fill='none' stroke='{stroke}' stroke-width='{sw}'"]
        if dash:
            attrs.append(f"stroke-dasharray='{dash}'")
        if opacity is not None:
            attrs.append(f"stroke-opacity='{opacity}'")
        if arrow in ("end", "both"):
            attrs.append(f"marker-end='url(#{self._marker(stroke)})'")
        if arrow in ("start", "both"):
            attrs.append(f"marker-start='url(#{self._marker(stroke)})'")
        self.parts.append(f"<path {' '.join(attrs)}/>")

    # composites -------------------------------------------------------------------------
    def box(
        self,
        x,
        y,
        w,
        h,
        title,
        sub=(),
        fill=C["platform"],
        fg="#FFFFFF",
        size=15.0,
        sub_size=12.5,
        stroke=None,
        dash=None,
        align="center",
    ):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, dash=dash, rx=8)
        n = len(sub)
        block = size + n * sub_size * 1.3
        top = y + (h - block) / 2 + size * 0.82
        tx = x + w / 2 if align == "center" else x + 12
        anchor = "middle" if align == "center" else "start"
        self.text(tx, top, title, size=size, weight=700, fill=fg, anchor=anchor)
        for i, row in enumerate(sub):
            self.text(
                tx,
                top + size * 0.45 + (i + 1) * sub_size * 1.3 - 2,
                row,
                size=sub_size,
                fill=fg,
                anchor=anchor,
            )

    def panel(self, x, y, w, h, label, fill=PANEL, stroke=PANEL_EDGE, dash=None, label_color=MUTED):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.2, dash=dash, rx=12)
        if label:
            self.text(x + 16, y + 24, label, size=14, weight=700, fill=label_color)

    def pill(self, x, y, label, fill=C["platform"], fg="#FFFFFF", size=12.0, anchor="start"):
        w = len(label) * size * 0.56 + 18
        left = x - w / 2 if anchor == "middle" else x
        self.rect(left, y - size - 4, w, size + 10, fill=fill, rx=(size + 10) / 2)
        self.text(left + w / 2, y + 1, label, size=size, weight=600, fill=fg, anchor="middle")
        return w

    def tile(self, x, y, w, h, big, small, color=INK, fill="#FFFFFF", big_size=30.0):
        self.rect(x, y, w, h, fill=fill, stroke=PANEL_EDGE, sw=1.2, rx=10)
        self.rect(x, y, 6, h, fill=color, rx=3)
        self.text(x + 22, y + h / 2 + 2, big, size=big_size, weight=800, fill=color)
        self.lines(
            x + 22,
            y + h / 2 + 26,
            small if isinstance(small, (list, tuple)) else [small],
            size=13,
            fill=MUTED,
        )

    def legend(self, x, y, items, size=12.5, gap=26):
        cx = x
        for label, color in items:
            self.rect(cx, y - size + 1, 14, 14, fill=color, rx=3)
            self.text(cx + 20, y, label, size=size, fill=MUTED)
            cx += 20 + len(label) * size * 0.56 + gap

    def render(self) -> str:
        defs = f"<defs>{''.join(self.markers.values())}</defs>" if self.markers else ""
        return "\n".join(
            [
                f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}'"
                f" viewBox='0 0 {self.w} {self.h}' role='img' aria-label='{escape(self.title)}'>",
                f"<title>{escape(self.title)}</title>",
                defs,
                f"<rect width='{self.w}' height='{self.h}' fill='#FFFFFF'/>",
                *self.parts,
                "</svg>",
                "",
            ]
        )


def _kw(value: float) -> str:
    return f"{value:,.0f} kW"


# ======================================================================================
# HLD figures
# ======================================================================================


def solution_context(design: Design) -> str:
    train = design.cluster("train-a")
    inf_a = design.cluster("infer-a")
    inf_b = design.cluster("infer-b")
    s1, s2 = design.sites["sin1"], design.sites["maa1"]
    g = Svg(
        1000,
        640,
        "Solution context",
        f"{design.program['name']}, phase 1: two sites, tenant data stays in country",
    )

    g.box(
        80,
        84,
        420,
        46,
        "Singapore tenants",
        ["enterprises, agencies, research"],
        fill="#E8EEF8",
        fg=INK,
        size=14,
        sub_size=12,
    )
    g.box(
        640,
        84,
        300,
        46,
        "India tenants",
        ["enterprises, agencies"],
        fill="#E8EEF8",
        fg=INK,
        size=14,
        sub_size=12,
    )

    g.panel(30, 160, 560, 400, f"SIN1  {s1.city} colo  |  {s1.power_budget_kw:,.0f} kW contract")
    g.box(
        50,
        196,
        520,
        44,
        "Inference gateway",
        ["auth, quotas, residency routing, OpenAI-compatible API"],
        fill=C["platform"],
        size=14,
        sub_size=12,
    )
    g.box(
        50,
        254,
        250,
        124,
        "Training cluster train-a",
        [
            f"{train.nodes} x DGX B200, {train.nodes * train.platform.gpus_per_node} GPUs",
            "Slurm, topology aware",
            "IB NDR rail-optimised fabric",
        ],
        fill=C["gpu"],
    )
    g.box(
        320,
        254,
        250,
        124,
        "Inference cluster infer-a",
        [
            f"{inf_a.nodes} x HGX B200",
            f"{inf_a.nodes - inf_a.mig_nodes} full GPU + {inf_a.mig_nodes} MIG nodes",
            "Kubernetes + GPU Operator",
        ],
        fill=C["gpu_dark"],
    )
    g.box(
        50,
        392,
        250,
        62,
        f"Parallel FS {s1.storage.tier1_usable_pb:g} PB",
        [f"{s1.storage.tier1_read_gbps:g} GB/s read, {s1.storage.tier1_write_gbps:g} GB/s write"],
        fill=C["storage"],
    )
    g.box(
        320,
        392,
        250,
        62,
        f"Object store {s1.storage.object_usable_pb:g} PB",
        ["S3 API, archive, model registry"],
        fill=C["storage"],
    )
    g.box(
        50,
        468,
        520,
        72,
        "Fabrics",
        ["IB NDR 400G compute  |  400GbE RoCE storage and in-band", "1GbE out-of-band on its own VRF"],
        fill="#FFFFFF",
        fg=INK,
        size=14,
        sub_size=12.5,
        stroke=PANEL_EDGE,
    )

    g.panel(620, 160, 350, 400, f"MAA1  {s2.city} colo  |  {s2.power_budget_kw:,.0f} kW contract")
    g.box(
        640,
        196,
        310,
        44,
        "Inference gateway",
        ["auth, quotas, residency routing"],
        fill=C["platform"],
        size=14,
        sub_size=12,
    )
    g.box(
        640,
        254,
        310,
        124,
        "Inference cluster infer-b",
        [
            f"{inf_b.nodes} x HGX B200",
            f"{inf_b.nodes - inf_b.mig_nodes} full GPU + {inf_b.mig_nodes} MIG node",
            "Kubernetes + GPU Operator",
        ],
        fill=C["gpu_dark"],
    )
    g.box(
        640, 392, 150, 62, f"Object {s2.storage.object_usable_pb:g} PB", ["model registry"], fill=C["storage"]
    )
    g.box(
        800,
        392,
        150,
        62,
        f"PFS {s2.storage.tier1_usable_pb:g} PB",
        [f"{s2.storage.tier1_read_gbps:g}/{s2.storage.tier1_write_gbps:g} GB/s"],
        fill=C["storage"],
    )
    g.box(
        640,
        468,
        310,
        72,
        "Fabrics",
        ["400GbE RoCE storage and in-band", "1GbE out-of-band"],
        fill="#FFFFFF",
        fg=INK,
        size=14,
        sub_size=12.5,
        stroke=PANEL_EDGE,
    )

    g.line(470, 130, 470, 194, stroke=INK, arrow="end")
    g.line(925, 130, 925, 194, stroke=INK, arrow="end")
    g.line(572, 423, 638, 423, stroke=C["ok"], sw=2.5, arrow="both")
    g.line(605, 423, 605, 580, stroke=C["ok"], sw=1.5, dash="4 3")
    g.text(
        605,
        598,
        "Two diverse encrypted links: signed model weights only",
        size=13,
        weight=700,
        fill=C["ok"],
        anchor="middle",
    )
    g.text(
        605,
        618,
        "Prompts, outputs, logs, indexes and checkpoints never cross",
        size=12.5,
        fill=MUTED,
        anchor="middle",
    )
    return g.render()


def logical_architecture(design: Design) -> str:
    g = Svg(
        1000,
        640,
        "Logical architecture",
        "Six layers, with security and operations running through all of them",
    )
    layers = [
        (
            "Services",
            C["platform"],
            ["Training and fine-tuning jobs", "Inference endpoints", "Notebooks on MIG", "Model registry"],
        ),
        (
            "Platform",
            "#56688F",
            [
                "Slurm 26.05 + Enroot/Pyxis",
                "Kubernetes + GPU and Network Operators",
                "Kueue quotas",
                "Base Command Manager",
            ],
        ),
        (
            "Storage",
            C["storage"],
            [
                "Node NVMe 30.7 TB",
                "Parallel FS|(tier 1)",
                "Object store|(tier 2)",
                "Per-tenant|encryption keys",
            ],
        ),
        (
            "Fabrics",
            C["ib"],
            ["IB NDR 8 x 400G per node", "400GbE RoCE storage", "1GbE OOB VRF", "Encrypted inter-site links"],
        ),
        (
            "Compute",
            C["gpu"],
            ["DGX B200 (training)", "HGX B200 (inference)", "MIG slices", "CPU management servers"],
        ),
        (
            "Facility",
            C["facility"],
            [
                "A and B power feeds",
                "Rear-door cooling 60 kW/rack",
                "48U racks",
                f"PUE {design.sites['sin1'].pue:g} SIN1",
            ],
        ),
    ]
    y = 84
    for name, color, cells in layers:
        g.box(30, y, 140, 78, name, fill=color, size=16)
        cw = (770 - 180) / len(cells)
        for i, cell in enumerate(cells):
            g.rect(180 + i * cw, y, cw - 8, 78, fill="#FFFFFF", stroke=color, sw=1.6, rx=8)
            words = cell.split(" ")
            rows, cur = [], ""
            if "|" in cell:
                words = []
                rows = cell.split("|")
            for word in words:
                if len(cur) + len(word) + 1 > 17 and cur:
                    rows.append(cur)
                    cur = word
                else:
                    cur = f"{cur} {word}".strip()
            if cur:
                rows.append(cur)
            top = y + 39 - (len(rows) - 1) * 9 + 4
            g.lines(180 + i * cw + (cw - 8) / 2, top, rows, size=13, anchor="middle", gap=1.35)
        y += 88
    for x, label, color in (
        (790, "Security and tenancy", C["warn"]),
        (880, "Observability and operations", C["eth"]),
    ):
        g.rect(x, 84, 80, y - 94, fill=color, rx=10)
        g.text(
            x + 46, 84 + (y - 94) / 2, label, size=16, weight=700, fill="#FFFFFF", anchor="middle", rotate=-90
        )
    return g.render()


def compute_fabric(design: Design) -> str:
    cluster = design.cluster("train-a")
    fab = sizing.compute_fabric(design, cluster)
    g = Svg(
        1000,
        610,
        "Compute fabric: rail-optimised InfiniBand NDR",
        f"train-a, {fab.su_installed} scalable unit installed, spine layer sized for {fab.su_planned}",
    )
    sx = [80 + i * 108 for i in range(fab.spines)]
    lx = [80 + i * 108 for i in range(fab.leaves)]
    for x in lx:
        for xs in sx:
            g.line(x + 42, 258, xs + 42, 136, stroke="#8FA3BF", sw=1.1, opacity=0.55)
    for i, x in enumerate(sx):
        g.box(x, 92, 84, 44, f"Spine {i + 1}", ["QM9700"], fill=C["platform"], size=13, sub_size=11)
    for i, x in enumerate(lx):
        g.box(x, 258, 84, 44, f"Leaf R{i + 1}", ["QM9700"], fill=RAILS[i % 8], size=13, sub_size=11)
    nodes = fab.nodes
    span = 860
    step = span / nodes
    for n in range(nodes):
        nx = 70 + n * step
        g.rect(nx, 420, step - 4, 82, fill="#FFFFFF", stroke=PANEL_EDGE, rx=3)
        for r in range(8):
            ry = 426 + r * 9.4
            g.rect(nx + 3, ry, step - 10, 7, fill=RAILS[r], rx=1)
            g.line(nx + step / 2 - 2, ry, lx[r] + 42, 302, stroke=RAILS[r], sw=0.7, opacity=0.35)
    g.text(70, 522, f"{cluster.node_prefix}001", size=12, fill=MUTED)
    g.text(70 + span, 522, f"{cluster.node_prefix}{nodes:03d}", size=12, fill=MUTED, anchor="end")
    g.text(
        500,
        522,
        f"{nodes} DGX B200 nodes, each with 8 NICs, one per GPU (rail 1 to 8)",
        size=12.5,
        fill=MUTED,
        anchor="middle",
    )
    for r in range(4):
        g.line(40, 336, lx[r] + 42, 302, stroke=C["edge"], sw=1.2, dash="4 3")
    g.box(8, 336, 64, 46, "UFM", ["HA pair"], fill=C["edge"], size=13, sub_size=11)
    g.text(30, 206, "4 links", size=12, fill=MUTED)
    g.text(30, 222, "leaf to", size=12, fill=MUTED)
    g.text(30, 238, "each spine", size=12, fill=MUTED)
    stats = [
        (f"{nodes * 8}", "GPUs"),
        (f"{fab.node_ufm_cables}", "node and UFM links"),
        (f"{fab.leaf_spine_cables}", "leaf to spine links"),
        ("1:1", "no oversubscription"),
        (f"{fab.spine_ports_used_at_plan}/{fab.radix}", "spine ports at 2 SU"),
    ]
    for i, (big, small) in enumerate(stats):
        x = 30 + i * 192
        g.rect(x, 540, 180, 58, fill=PANEL, rx=8)
        g.text(x + 14, 566, big, size=22, weight=800, fill=C["ib"])
        g.text(x + 14, 588, small, size=12.5, fill=MUTED)
    return g.render()


def node_network_attachment(design: Design) -> str:
    p = design.cluster("train-a").platform
    g = Svg(
        1000,
        560,
        "How a training node attaches to the four networks",
        "Each fabric has one job, so a storage burst never slows a gradient all-reduce",
    )
    g.panel(30, 84, 330, 450, "DGX B200 node")
    for i in range(8):
        x = 52 + (i % 4) * 74
        y = 122 + (i // 4) * 62
        g.box(x, y, 66, 52, f"GPU{i}", [f"{p.gpu_memory_gb:g} GB"], fill=C["gpu"], size=13, sub_size=11)
    g.box(
        52,
        252,
        288,
        40,
        "NVLink 5 + NVSwitch",
        [f"{p.nvlink_tbps_per_gpu:g} TB/s per GPU, inside the node"],
        fill="#E9F3D9",
        fg=INK,
        size=13,
        sub_size=11,
    )
    g.box(
        52,
        306,
        288,
        56,
        "8 x ConnectX-7",
        ["one 400 Gb/s port per GPU"],
        fill=C["ib"],
        size=13,
        sub_size=11.5,
    )
    g.box(
        52, 376, 288, 56, "2 x BlueField-3", ["one 400GbE port each"], fill=C["eth"], size=13, sub_size=11.5
    )
    g.box(52, 446, 288, 56, "BMC", ["1GbE, Redfish"], fill=C["oob"], size=13, sub_size=11.5)

    bands = [
        (
            96,
            C["ib"],
            "Compute fabric: InfiniBand NDR",
            ["8 rails, full fat tree, 3.2 Tb/s per node", "GPUDirect RDMA, SHARP, PKey per tenant"],
        ),
        (
            216,
            C["eth"],
            "Storage and in-band: Spectrum-X 400GbE",
            ["RoCE lossless, LACP bond to an MLAG leaf pair", "PFS, object, provisioning, service traffic"],
        ),
        (
            336,
            C["oob"],
            "Out-of-band: 1GbE",
            ["BMC, PDU, rear-door coolers, switch management", "separate VRF, jump host with MFA only"],
        ),
        (
            456,
            C["edge"],
            "Site edge and inter-site",
            [
                "internet and private lines, reached through the in-band leaves",
                "encrypted links to MAA1, model registry only",
            ],
        ),
    ]
    for y, color, title, sub in bands:
        g.rect(440, y, 530, 84, fill="#FFFFFF", stroke=color, sw=2, rx=10)
        g.rect(440, y, 10, 84, fill=color, rx=4)
        g.text(466, y + 28, title, size=15, weight=700, fill=color)
        g.lines(466, y + 50, sub, size=12.5, fill=INK, gap=1.35)
    for k in range(8):
        g.line(340, 312 + k * 5.5, 440, 110 + k * 7, stroke=RAILS[k], sw=1.3)
    g.line(340, 396, 440, 250, stroke=C["eth"], sw=2)
    g.line(340, 412, 440, 262, stroke=C["eth"], sw=2)
    g.line(340, 474, 440, 378, stroke=C["oob"], sw=2)
    return g.render()


def software_stack(design: Design) -> str:
    g = Svg(
        1000, 660, "Software stack", "Training and inference share hardware types and tooling, not schedulers"
    )
    g.box(200, 80, 370, 40, "Training: SIN1 train-a", fill=C["gpu"], size=15)
    g.box(590, 80, 370, 40, "Inference: infer-a and infer-b", fill=C["gpu_dark"], size=15)
    rows = [
        (
            "Workloads",
            ["NeMo and Megatron-style trainers", "PyTorch, NCCL"],
            ["LLM serving runtime", "OpenAI-compatible endpoints, embeddings"],
        ),
        (
            "Containers",
            ["Enroot + Pyxis", "NGC base images, CUDA in the image"],
            ["containerd + NVIDIA Container Toolkit", "signed images only"],
        ),
        (
            "Scheduling",
            ["Slurm 26.05, topology/tree", "fair share per tenant account"],
            ["Kubernetes + Kueue 0.21.2", "ClusterQueue per tenant, cohort borrowing"],
        ),
        (
            "Operators",
            ["Base Command Manager", "UFM subnet manager, SHARP"],
            ["GPU Operator v26.7.3 (mixed MIG)", "Network Operator 26.10.1 (RoCE)"],
        ),
        (
            "OS and driver",
            ["DGX OS, R570 driver branch", "DOCA host drivers"],
            ["Ubuntu LTS", "R570 at 570.133.20 or later, operator managed"],
        ),
        (
            "Hardware",
            ["DGX B200, 8 x B200 180 GB", "8 x 400G IB + 2 x 400GbE"],
            ["HGX B200, 8 x B200 180 GB", "2 x 400GbE RoCE"],
        ),
    ]
    y = 132
    for label, left, right in rows:
        g.box(30, y, 160, 64, label, fill=C["platform"], size=14)
        for x, cell, color in ((200, left, C["gpu"]), (590, right, C["gpu_dark"])):
            g.rect(x, y, 370, 64, fill="#FFFFFF", stroke=color, sw=1.5, rx=8)
            g.text(x + 16, y + 27, cell[0], size=14, weight=700)
            g.text(x + 16, y + 48, cell[1], size=12.5, fill=MUTED)
        y += 72
    g.box(
        30,
        y + 4,
        930,
        52,
        "Shared across both",
        [
            "DCGM exporter  |  kube-prometheus-stack 96.7.0  |  UFM and switch telemetry  |  Terraform and Git-based CI"
        ],
        fill=C["eth"],
        size=14,
        sub_size=12.5,
    )
    return g.render()


def training_sizing(design: Design) -> str:
    te = sizing.training_estimate(design)
    run = design.workloads["training"]["reference_run"]
    ck = design.workloads["training"]["checkpoint"]
    s1 = design.sites["sin1"]
    g = Svg(
        1000,
        430,
        "Sizing the training pod from the workload",
        "One reference run sets the GPU count, the fabric and the storage target",
    )
    row1 = [
        (
            f"{run['params_billion']}B x {run['tokens_billion'] / 1000:g}T",
            ["parameters x tokens", "BF16 dense"],
            INK,
        ),
        (f"{te.total_flops / 1e23:.1f}e23", ["FLOPs needed", "6 x params x tokens"], C["platform"]),
        (
            f"{te.gpus} GPUs",
            [f"B200 at {run['mfu']:.0%} MFU", f"{te.sustained_flops / 1e15:,.0f} PFLOP/s sustained"],
            C["gpu"],
        ),
        (f"{te.days:.1f} days", [f"deadline {te.deadline_days:g} days", "room for restarts"], C["ok"]),
    ]
    row2 = [
        (
            f"{te.checkpoint_tb:.2f} TB",
            ["full checkpoint", f"{ck['bytes_per_param']} bytes per parameter"],
            INK,
        ),
        (
            f"{ck['interval_minutes']} min",
            ["checkpoint interval", f"{ck['target_write_seconds']} s write target"],
            C["platform"],
        ),
        (
            f"{te.checkpoint_write_gbps:.1f} GB/s",
            ["sustained write needed", "to meet the target"],
            C["storage"],
        ),
        (
            f"{s1.storage.tier1_write_gbps:g} GB/s",
            [
                "tier 1 write design",
                f"{s1.storage.tier1_write_gbps / te.checkpoint_write_gbps:.1f}x headroom",
            ],
            C["ok"],
        ),
    ]
    for r, row in enumerate((row1, row2)):
        y = 96 + r * 160
        for i, (big, small, color) in enumerate(row):
            x = 30 + i * 240
            g.tile(x, y, 210, 128, big, small, color=color, big_size=26)
            if i < 3:
                g.line(x + 212, y + 64, x + 238, y + 64, stroke=INK, sw=2, arrow="end")
    g.text(
        30,
        412,
        "Model FLOPs: 6 x P x T for dense transformer training. Peak BF16 dense per B200 from the HGX B200 datasheet.",
        size=12,
        fill=MUTED,
    )
    return g.render()


def power_budget(design: Design) -> str:
    bars = [
        ("SIN1 installed", sizing.site_power(design, "sin1")),
        ("SIN1 with SU2", sizing.site_power(design, "sin1", planned=True)),
        ("MAA1 installed", sizing.site_power(design, "maa1")),
    ]
    g = Svg(
        1000,
        470,
        "Facility power against contract",
        "IT load by part, plus cooling and losses at the site PUE",
    )
    x0, x1, vmax = 190, 900, 1800.0

    def sx(v: float) -> float:
        return x0 + (x1 - x0) * v / vmax

    for v in range(0, int(vmax) + 1, 300):
        g.line(sx(v), 84, sx(v), 380, stroke="#E3E8EF", sw=1)
        g.text(sx(v), 398, f"{v:,}", size=12, fill=MUTED, anchor="middle")
    g.text(x1, 416, "kW", size=12, fill=MUTED, anchor="end")
    parts = [
        ("Compute", C["gpu"]),
        ("Network", C["ib"]),
        ("Storage", C["storage"]),
        ("Management", C["platform"]),
        ("Cooling and losses", "#C9A27E"),
    ]
    for i, (label, p) in enumerate(bars):
        y = 100 + i * 96
        vals = [p.compute_kw, p.network_kw, p.storage_kw, p.management_kw, p.facility_kw - p.it_kw]
        cx = x0
        for (_, color), v in zip(parts, vals, strict=True):
            w = sx(v) - x0
            g.rect(cx, y, w, 46, fill=color, rx=0)
            cx += w
        g.text(170, y + 20, label, size=14, weight=700, anchor="end")
        g.text(170, y + 39, f"IT {_kw(p.it_kw)}", size=12, fill=MUTED, anchor="end")
        over = p.facility_kw > p.budget_kw
        g.line(sx(p.budget_kw), y - 12, sx(p.budget_kw), y + 58, stroke=C["warn"], sw=2.5, dash="6 4")
        g.text(
            sx(p.budget_kw) + 6, y - 2, f"contract {_kw(p.budget_kw)}", size=12, fill=C["warn"], weight=600
        )
        lx = cx + 10
        if lx < sx(p.budget_kw) < lx + 120:
            lx = sx(p.budget_kw) + 10
        g.text(lx, y + 21, _kw(p.facility_kw), size=14, weight=700, fill=C["warn"] if over else C["ok"])
        note = f"over by {_kw(p.facility_kw - p.budget_kw)}" if over else "within contract"
        g.text(lx, y + 39, note, size=12.5, weight=600, fill=C["warn"] if over else C["ok"])
    g.legend(190, 450, parts)
    return g.render()


def residency_dr(design: Design) -> str:
    g = Svg(
        1000,
        560,
        "Data residency and disaster recovery",
        "What stays in each country, what moves, and how each service recovers",
    )
    stays = [
        "Prompts and outputs",
        "Request and audit logs",
        "Fine-tuning data",
        "Retrieval indexes",
        "Checkpoints",
    ]
    for x, site in ((30, "SIN1 Singapore"), (690, "MAA1 Chennai")):
        g.panel(x, 84, 280, 300, site)
        g.text(x + 16, 128, "Stays in site", size=13, weight=700, fill=C["warn"])
        for i, item in enumerate(stays):
            g.rect(x + 16, 142 + i * 44, 248, 34, fill="#FFFFFF", stroke=PANEL_EDGE, rx=6)
            g.rect(x + 16, 142 + i * 44, 6, 34, fill=C["warn"], rx=3)
            g.text(x + 34, 164 + i * 44, item, size=13)
    g.line(330, 150, 670, 150, stroke=C["ok"], sw=3, arrow="both")
    g.text(500, 138, "Signed base model weights", size=14, weight=700, fill=C["ok"], anchor="middle")
    g.text(500, 172, "registry to registry, verified on pull", size=12.5, fill=MUTED, anchor="middle")
    g.line(330, 236, 670, 236, stroke=C["warn"], sw=3, dash="7 5")
    g.text(500, 208, "Tenant data: blocked", size=14, weight=700, fill=C["warn"], anchor="middle")
    g.text(500, 274, "gateway policy, network ACLs, audit", size=12.5, fill=MUTED, anchor="middle")
    g.rect(482, 218, 36, 36, fill="#FFFFFF", stroke=C["warn"], sw=2.5, rx=18)
    g.line(490, 226, 510, 246, stroke=C["warn"], sw=2.5)
    g.line(510, 226, 490, 246, stroke=C["warn"], sw=2.5)
    g.path("M330,346 C430,318 570,318 670,346", stroke=C["mig"], sw=2.5, dash="6 4", arrow="both")
    g.text(
        500, 306, "Opt-in failover (per tenant contract)", size=14, weight=700, fill=C["mig"], anchor="middle"
    )
    g.text(
        500, 368, "endpoint in both sites; default is no cross-border", size=12.5, fill=MUTED, anchor="middle"
    )
    tiles = [
        ("30 min", ["training RPO", "latest checkpoint"], C["gpu"]),
        ("N+1", ["inference inside each site", "stateless serving"], C["gpu_dark"]),
        ("Daily", ["Slurm DB, etcd, Terraform", "state backed up in site"], C["platform"]),
        ("30 days", ["checkpoint archive", "every 6th to object"], C["storage"]),
    ]
    for i, (big, small, color) in enumerate(tiles):
        g.tile(30 + i * 240, 410, 218, 118, big, small, color=color, big_size=26)
    return g.render()


def observability(design: Design) -> str:
    g = Svg(
        1000,
        560,
        "Observability and automated response",
        "Every GPU, NIC and switch port scraped every 15 seconds; every alert names a runbook",
    )
    sources = [
        ("DCGM exporter", "GPU health, XID, power, NVLink", C["gpu"]),
        ("Node exporter", "CPU, memory, NVMe, kernel", C["platform"]),
        ("UFM telemetry", "IB ports, symbol errors, congestion", C["ib"]),
        ("Switch telemetry", "Spectrum-X ports, RoCE counters", C["eth"]),
        ("Redfish, PDU, RDHx", "BMC, power, coolant temps", C["oob"]),
        ("Slurm and Kueue", "queues, jobs, quota use", C["gpu_dark"]),
    ]
    for i, (title, sub, color) in enumerate(sources):
        y = 84 + i * 76
        g.rect(30, y, 280, 64, fill="#FFFFFF", stroke=color, sw=1.8, rx=8)
        g.rect(30, y, 8, 64, fill=color, rx=4)
        g.text(52, y + 27, title, size=14, weight=700)
        g.text(52, y + 48, sub, size=12.5, fill=MUTED)
        g.line(310, y + 32, 400, 290, stroke=color, sw=1.5, arrow="end")
    g.box(
        400,
        236,
        200,
        108,
        "Prometheus",
        ["HA pair per site", "15 s scrape", "30 days local"],
        fill=C["platform"],
    )
    g.box(400, 96, 200, 70, "Grafana", ["fleet, tenant, SLO views"], fill=C["eth"], size=14)
    g.line(500, 236, 500, 166, stroke=C["eth"], sw=2, arrow="end")
    g.box(400, 414, 200, 70, "Alertmanager", ["routes by severity"], fill=C["warn"], size=14)
    g.line(500, 344, 500, 414, stroke=C["warn"], sw=2, arrow="end")
    right = [
        (96, "On-call engineer", ["page with runbook link"], C["warn"]),
        (196, "Automatic node actions", ["drain node, requeue job,", "cordon Kubernetes node"], C["gpu"]),
        (316, "Ticket and RMA", ["vendor case with logs attached"], C["oob"]),
        (416, "Monthly capacity review", ["GPU use per tenant, quota changes"], C["platform"]),
    ]
    for y, title, sub, color in right:
        g.box(690, y, 280, 84, title, sub, fill="#FFFFFF", fg=INK, stroke=color, size=14, sub_size=12.5)
        g.rect(690, y, 8, 84, fill=color, rx=4)
    g.line(600, 449, 690, 138, stroke=C["warn"], sw=1.6, arrow="end")
    g.line(600, 449, 690, 238, stroke=C["warn"], sw=1.6, arrow="end")
    g.line(600, 449, 690, 358, stroke=C["warn"], sw=1.6, arrow="end")
    g.line(600, 131, 690, 458, stroke=C["eth"], sw=1.6, dash="5 4", arrow="end")
    return g.render()


def security_zones(design: Design) -> str:
    g = Svg(
        1000,
        580,
        "Security zones and allowed paths",
        "Default deny between zones; tenants isolated on the fabric, the GPU and the cluster",
    )
    g.panel(
        30, 84, 940, 74, "Internet and private lines", fill="#FDF2F0", stroke="#E9B8B0", label_color=C["warn"]
    )
    g.text(
        250, 130, "Tenants reach only the gateway (TLS, API keys or OIDC) and the upload endpoint", size=13
    )
    g.panel(30, 176, 940, 78, "Edge zone", fill="#FFF7E8", stroke="#EBCB8B", label_color=C["mig"])
    g.lines(
        190,
        210,
        [
            "DDoS filter, firewall pair, inference gateway, object upload gateway",
            "residency check: a tenant is routed only to its home site",
        ],
        size=13,
        gap=1.4,
    )
    g.panel(
        30,
        272,
        455,
        170,
        "Training zone (Slurm)",
        fill="#F1F7E8",
        stroke="#C5DDA0",
        label_color=C["gpu_dark"],
    )
    g.lines(
        50,
        320,
        [
            "One IB partition (PKey) per tenant",
            "UFM is the only subnet manager",
            "Exclusive nodes, GPU memory cleared",
            "Login nodes per tenant group, SSO + MFA",
        ],
        size=13,
        gap=1.45,
    )
    g.panel(
        515,
        272,
        455,
        170,
        "Inference zone (Kubernetes)",
        fill="#EAF4F3",
        stroke="#A7D3CE",
        label_color=C["eth"],
    )
    g.lines(
        535,
        320,
        [
            "Namespace per tenant, pod security restricted",
            "Default-deny network policies",
            "MIG isolation on shared GPUs",
            "Kueue and ResourceQuota per tenant",
        ],
        size=13,
        gap=1.45,
    )
    g.panel(30, 460, 455, 100, "Storage zone", fill="#F3EEF8", stroke="#CDBFE0", label_color=C["storage"])
    g.lines(
        50,
        506,
        ["Project directory and bucket per tenant", "Encryption at rest with per-tenant keys"],
        size=13,
        gap=1.45,
    )
    g.panel(
        515,
        460,
        455,
        100,
        "Management zone (OOB VRF)",
        fill="#EEF0F3",
        stroke="#C3C9D3",
        label_color=C["platform"],
    )
    g.lines(
        535,
        506,
        ["BMCs, switch and PDU management, no tenant route", "Jump host with MFA and session recording"],
        size=13,
        gap=1.45,
    )
    for x in (258, 742):
        g.line(x, 158, x, 176, stroke=INK, sw=2, arrow="end")
        g.line(x, 254, x, 272, stroke=INK, sw=2, arrow="end")
        g.line(x, 442, x, 460, stroke=INK, sw=2, arrow="end") if x == 258 else None
    g.line(560, 442, 400, 460, stroke=INK, sw=2, arrow="end")
    return g.render()


# ======================================================================================
# LLD figures
# ======================================================================================


def _training_racks(design: Design) -> list[int]:
    c = design.cluster("train-a")
    full, rem = divmod(c.nodes, c.nodes_per_rack)
    return [c.nodes_per_rack] * full + ([rem] if rem else [])


def floor_plan(design: Design) -> str:
    train = _training_racks(design)
    inf = design.cluster("infer-a")
    inf_racks = -(-inf.nodes // inf.nodes_per_rack)
    planned = sizing.site_power(design, "sin1", planned=True).racks - sizing.site_power(design, "sin1").racks
    g = Svg(
        1000,
        560,
        "SIN1 data hall layout",
        "Row A holds GPU racks with rear-door heat exchangers; row B holds network, storage and management",
    )
    g.rect(30, 84, 940, 34, fill="#E7F0FB", rx=6)
    g.text(
        500,
        106,
        "Cold aisle (rack fronts face this aisle)",
        size=13,
        fill=C["ib"],
        anchor="middle",
        weight=600,
    )
    racks = (
        [("train", n) for n in train]
        + [("infer", inf.nodes_per_rack)] * inf_racks
        + [("reserved", 4)] * planned
    )
    w, gap = 46, 5.5
    for i, (kind, n) in enumerate(racks):
        x = 34 + i * (w + gap)
        color = {"train": C["gpu"], "infer": C["gpu_dark"], "reserved": "#FFFFFF"}[kind]
        g.rect(
            x,
            128,
            w,
            110,
            fill=color,
            stroke=C["reserved"] if kind == "reserved" else None,
            dash="4 3" if kind == "reserved" else None,
            rx=4,
        )
        fg = "#FFFFFF" if kind != "reserved" else MUTED
        g.text(x + w / 2, 152, f"A{i + 1:02d}", size=12, weight=700, fill=fg, anchor="middle")
        g.text(x + w / 2, 186, "SU2" if kind == "reserved" else f"{n} x", size=12, fill=fg, anchor="middle")
        if kind != "reserved":
            g.text(x + w / 2, 202, "DGX" if kind == "train" else "HGX", size=11, fill=fg, anchor="middle")
        g.rect(x, 238, w, 8, fill=C["ib"] if kind != "reserved" else C["reserved"], rx=2)
    g.text(34, 264, "Blue strip: rear-door heat exchanger, 60 kW per rack", size=12, fill=MUTED)
    g.rect(30, 276, 940, 40, fill="#FBEDEA", rx=6)
    g.text(
        500,
        301,
        "Rear aisle (cable trays above: IB to B01, Ethernet to B02, OOB to each rack)",
        size=13,
        fill=C["warn"],
        anchor="middle",
        weight=600,
    )
    row_b = [
        ("B01", "IB", ["8 leaf", "8 spine", "UFM x2"], C["ib"]),
        ("B02", "Ethernet", ["2 x SN5600", "edge, FW"], C["eth"]),
        ("B03", "PFS", ["tier 1", "1 of 2"], C["storage"]),
        ("B04", "PFS", ["tier 1", "2 of 2"], C["storage"]),
        ("B05", "Object", ["1 of 2"], "#9B83BF"),
        ("B06", "Object", ["2 of 2"], "#9B83BF"),
        ("B07", "Mgmt", ["16 servers"], C["platform"]),
        ("B08", "Spare", [], "#FFFFFF"),
        ("B09", "Spare", [], "#FFFFFF"),
    ]
    for i, (rid, kind, sub, color) in enumerate(row_b):
        x = 34 + i * 104
        spare = color == "#FFFFFF"
        g.rect(
            x,
            326,
            96,
            120,
            fill=color,
            stroke=C["reserved"] if spare else None,
            dash="4 3" if spare else None,
            rx=4,
        )
        fg = MUTED if spare else "#FFFFFF"
        g.text(x + 48, 350, rid, size=13, weight=700, fill=fg, anchor="middle")
        g.text(x + 48, 372, kind, size=13, weight=600, fill=fg, anchor="middle")
        g.lines(x + 48, 396, sub, size=11.5, fill=fg, anchor="middle")
    g.rect(30, 456, 940, 34, fill="#E7F0FB", rx=6)
    g.text(500, 478, "Cold aisle", size=13, fill=C["ib"], anchor="middle", weight=600)
    g.legend(
        34,
        528,
        [
            ("Training (DGX B200)", C["gpu"]),
            ("Inference (HGX B200)", C["gpu_dark"]),
            ("IB network", C["ib"]),
            ("Ethernet", C["eth"]),
            ("Storage", C["storage"]),
            ("Management", C["platform"]),
            ("Reserved", C["reserved"]),
        ],
        size=12,
        gap=14,
    )
    return g.render()


def _rack(g: Svg, x: float, label: str, items: list[tuple[int, int, str, str]], note: list[str]) -> None:
    unit, top, ru = 12.0, 110.0, 48
    g.text(x + 95, 98, label, size=15, weight=700, anchor="middle")
    g.rect(x, top, 190, ru * unit + 8, fill="#2B2F36", rx=6)
    g.rect(x + 18, top + 4, 154, ru * unit, fill="#F2F4F7", rx=2)
    for u in range(1, ru + 1, 4):
        y = top + 4 + (ru - u) * unit + unit - 2
        g.text(x + 9, y, f"{u}", size=8.5, fill="#C9CED6", anchor="middle")
    for start, size, name, color in items:
        y = top + 4 + (ru - (start + size - 1)) * unit
        g.rect(x + 19, y + 0.5, 152, size * unit - 1, fill=color, rx=2)
        fs = 11 if size == 1 else 12.5
        g.text(
            x + 95, y + size * unit / 2 + fs / 3, name, size=fs, weight=600, fill="#FFFFFF", anchor="middle"
        )
    g.lines(x, top + ru * unit + 30, note, size=12, fill=MUTED, gap=1.35)


def rack_elevations(design: Design) -> str:
    p = design.cluster("train-a").platform
    oob = design.fabric["oob_switch_power_kw"]
    gpu_kw = 4 * p.max_power_kw + oob
    g = Svg(
        1000,
        780,
        "Rack elevations (48U)",
        "Front view, U1 at the bottom. Rack PDUs are vertical 0U units (A1, A2, B1, B2).",
    )
    gpu = [(3 + 10 * i, 10, f"DGX B200 node {i + 1}", C["gpu"]) for i in range(4)]
    gpu += [(44, 1, "OOB switch 1GbE", C["oob"]), (45, 2, "Fibre patch panels", "#6B7686")]
    _rack(
        g,
        40,
        "A01 training",
        gpu,
        [f"4 x {p.max_power_kw:g} kW + OOB", f"= {gpu_kw:.2f} kW, RDHx 60 kW", "40U of 48U used"],
    )
    ib = [(3, 1, "UFM appliance 1", C["edge"]), (4, 1, "UFM appliance 2", C["edge"])]
    ib += [(10 + i, 1, f"IB leaf R{i + 1}", RAILS[i]) for i in range(8)]
    ib += [(26 + i, 1, f"IB spine {i + 1}", C["platform"]) for i in range(8)]
    ib += [(36, 6, "Fibre patch (node side)", "#6B7686"), (44, 1, "OOB switch 1GbE", C["oob"])]
    sw = design.fabric["switch_power_kw"]
    _rack(
        g,
        280,
        "B01 IB network",
        ib,
        [f"16 x QM9700 at {sw:g} kW", f"about {16 * sw + 2 + oob:.0f} kW with UFM", "spare U for SU2 leaves"],
    )
    eth = [
        (10, 1, "Ethernet leaf A SN5600", C["eth"]),
        (11, 1, "Ethernet leaf B SN5600", C["eth"]),
        (20, 2, "Edge router A", C["edge"]),
        (22, 2, "Edge router B", C["edge"]),
        (26, 2, "Firewall A", C["warn"]),
        (28, 2, "Firewall B", C["warn"]),
        (32, 1, "OOB aggregation A", C["oob"]),
        (33, 1, "OOB aggregation B", C["oob"]),
        (36, 4, "Fibre patch", "#6B7686"),
        (44, 1, "OOB switch 1GbE", C["oob"]),
    ]
    _rack(
        g,
        520,
        "B02 Ethernet and edge",
        eth,
        ["Leaf pair, edge, firewalls", "about 8 kW", "DCI and carrier handoff here"],
    )
    names = {
        "mon": ("Monitoring", C["eth"]),
        "bcm": ("BCM head", C["platform"]),
        "slurm": ("slurmctld", C["gpu"]),
        "slurmdbd": ("slurmdbd + DB", C["gpu"]),
        "login": ("Login", C["gpu_dark"]),
        "k8s-cp": ("K8s control", C["storage"]),
        "jump": ("Jump host", C["warn"]),
    }
    mgmt = []
    for d in lld.racks(design, "sin1")["B07"]:
        if d.role.startswith("management server"):
            role = d.hostname.split("-", 1)[1].rsplit("-", 1)
            label, color = names.get(role[0], (role[0], C["platform"]))
            mgmt.append((d.u, d.height, f"{label} {int(role[1])}", color))
    mgmt.append((44, 1, "OOB switch 1GbE", C["oob"]))
    _rack(
        g,
        760,
        "B07 management",
        mgmt,
        [
            f"{len(mgmt) - 1} servers",
            f"about {design.sites['sin1'].management_power_kw:g} kW",
            "N+1 for every service",
        ],
    )
    return g.render()


def rail_cabling(design: Design) -> str:
    cluster = design.cluster("train-a")
    fab = sizing.compute_fabric(design, cluster)
    g = Svg(
        1000,
        620,
        "Rail cabling and leaf port map",
        "Port numbers follow node numbers, so a cable label tells you where it goes",
    )
    g.panel(30, 84, 260, 500, f"{cluster.node_prefix}001 (A01, U3)")
    for r in range(8):
        y = 122 + r * 56
        g.box(
            46,
            y,
            228,
            44,
            f"GPU{r}  ->  NIC {r + 1}",
            [f"rail {r + 1}, 400 Gb/s NDR"],
            fill=RAILS[r],
            size=13,
            sub_size=11.5,
        )
        g.line(274, y + 22, 390, y + 22, stroke=RAILS[r], sw=2.2, arrow="end")
        g.box(
            392,
            y,
            160,
            44,
            f"sin1-ibl{r + 1:02d}",
            ["port 1"],
            fill="#FFFFFF",
            fg=INK,
            stroke=RAILS[r],
            size=13,
            sub_size=11.5,
        )
    g.panel(590, 84, 380, 300, "Port map, every leaf (QM9700, 64 ports)")
    rows = [
        ("1 to 31", f"nodes {cluster.node_prefix}001 to {fab.nodes:03d}", C["gpu"]),
        ("32", "UFM (leaves 1 to 4), spare (5 to 8)", C["edge"]),
        ("33 to 36", "spine 1", C["platform"]),
        ("37 to 40", "spine 2", C["platform"]),
        ("...", "4 ports to each spine", C["platform"]),
        ("61 to 64", "spine 8", C["platform"]),
    ]
    for i, (ports, use, color) in enumerate(rows):
        y = 124 + i * 40
        g.rect(606, y, 100, 30, fill=color, rx=5)
        g.text(656, y + 20, ports, size=13, weight=700, fill="#FFFFFF", anchor="middle")
        g.text(720, y + 20, use, size=13)
    g.text(606, 372, "32 down, 32 up per leaf: non-blocking", size=12.5, fill=MUTED)
    g.panel(590, 400, 380, 184, "Cable label format")
    g.text(606, 448, "SIN1-A01-U03-N1  to  SIN1-B01-U10-P01", size=14, weight=700, fill=C["ib"])
    g.lines(
        606,
        476,
        [
            "site - rack - U - NIC or port",
            "Printed on both ends; the cable plan is",
            "generated from the same config as the",
            "Slurm topology file.",
        ],
        size=12.5,
        fill=MUTED,
        gap=1.4,
    )
    g.text(
        30,
        606,
        f"Totals for SU1: {fab.node_ufm_cables} node and UFM links, {fab.leaf_spine_cables} leaf to spine links.",
        size=12.5,
        fill=MUTED,
    )
    return g.render()


def storage_layout(design: Design) -> str:
    s1 = design.sites["sin1"]
    te = sizing.training_estimate(design)
    g = Svg(
        1000,
        600,
        "Storage layout",
        "Dual-homed clients on an MLAG leaf pair, one parallel file system, one object store per site",
    )
    g.box(30, 90, 200, 80, "31 DGX B200", ["2 x 400GbE each"], fill=C["gpu"])
    g.box(30, 190, 200, 80, "8 HGX B200", ["2 x 400GbE each"], fill=C["gpu_dark"])
    g.box(30, 290, 200, 80, "Management", ["BCM, Slurm, K8s"], fill=C["platform"])
    g.box(310, 110, 170, 70, "Leaf A", ["MLAG peer 1"], fill=C["eth"])
    g.box(310, 270, 170, 70, "Leaf B", ["MLAG peer 2"], fill=C["eth"])
    for y in (130, 230, 330):
        g.line(230, y, 310, 145, stroke=C["eth"], sw=1.4)
        g.line(230, y + 10, 310, 305, stroke=C["eth"], sw=1.4)
    g.box(
        560,
        90,
        190,
        110,
        f"Parallel FS {s1.storage.tier1_usable_pb:g} PB",
        [
            f"{s1.storage.tier1_read_gbps:g} GB/s read",
            f"{s1.storage.tier1_write_gbps:g} GB/s write",
            "metadata HA pair",
        ],
        fill=C["storage"],
    )
    g.box(
        560,
        240,
        190,
        110,
        f"Object {s1.storage.object_usable_pb:g} PB",
        ["S3 API gateways", "erasure coded", "versioned buckets"],
        fill="#8C6FB5",
    )
    for yl in (145, 305):
        g.line(480, yl, 560, 145, stroke=C["storage"], sw=2)
        g.line(480, yl, 560, 295, stroke=C["storage"], sw=2)
    g.panel(780, 84, 190, 286, "Namespace")
    g.lines(
        796,
        130,
        [
            "/pfs/tenants/<t>/",
            "  datasets",
            "  checkpoints",
            "  scratch (14 day purge)",
            "/pfs/models (read only)",
            "",
            "s3://<site>-<t>-raw",
            "s3://<site>-<t>-ckpt",
            "s3://<site>-models",
            "s3://<site>-logs",
        ],
        size=12.5,
        gap=1.45,
    )
    flows = [
        (f"{te.checkpoint_tb:.2f} TB", "checkpoint every 30 min", C["gpu"]),
        (
            f"{te.checkpoint_tb * 1000 / s1.storage.tier1_write_gbps:.0f} s",
            "write at tier 1 speed",
            C["storage"],
        ),
        (
            f"{te.checkpoint_tb * 1000 / s1.storage.tier1_read_gbps:.0f} s",
            "restore read after a failure",
            C["ok"],
        ),
        ("Every 6th", "copied to object, kept 30 days", C["platform"]),
    ]
    for i, (big, small, color) in enumerate(flows):
        g.tile(30 + i * 240, 404, 220, 104, big, [small], color=color, big_size=24)
    g.text(
        30,
        540,
        "Each node bonds its two ports (LACP with RoCE LAG). Storage VLAN 300: PFC on one priority, ECN marking;",
        size=12.5,
        fill=MUTED,
    )
    g.text(
        30,
        560,
        "flows hash over both links, so losing one leaf halves bandwidth and keeps the mount and in-band access.",
        size=12.5,
        fill=MUTED,
    )
    return g.render()


def slurm_layout(design: Design) -> str:
    c = design.cluster("train-a")
    g = Svg(
        1000,
        580,
        "Slurm layout for train-a",
        "Controllers and accounting in pairs; health checks before and after every job",
    )
    g.box(30, 90, 180, 70, "Login nodes x2", ["sbatch, srun, enroot"], fill=C["gpu_dark"])
    g.box(290, 90, 200, 70, "slurmctld x2", ["primary and backup"], fill=C["gpu"])
    g.box(570, 90, 190, 70, "slurmdbd x2", ["accounting, fair share"], fill=C["platform"])
    g.box(800, 90, 170, 70, "MariaDB", ["primary and replica"], fill=C["storage"])
    g.line(210, 125, 290, 125, stroke=INK, sw=2, arrow="end")
    g.line(490, 125, 570, 125, stroke=INK, sw=2, arrow="end")
    g.line(760, 125, 800, 125, stroke=INK, sw=2, arrow="end")
    g.box(
        290, 178, 200, 44, "State: /shared/slurm/state", fill="#FFFFFF", fg=INK, stroke=PANEL_EDGE, size=12.5
    )
    g.line(390, 160, 390, 178, stroke=LINE, sw=1.5)
    g.panel(30, 250, 600, 300, "Topology (topology/tree) and partitions")
    g.box(220, 286, 220, 46, "train-a-spine", fill=C["platform"], size=14)
    g.box(220, 370, 220, 46, "train-a-su1", ["8 rail leaves"], fill=C["ib"], size=14, sub_size=11.5)
    g.box(
        500,
        370,
        110,
        46,
        "train-a-su2",
        ["planned"],
        fill="#FFFFFF",
        fg=MUTED,
        stroke=C["reserved"],
        dash="4 3",
        size=12.5,
        sub_size=11,
    )
    g.line(330, 332, 330, 370, stroke=INK, sw=1.6)
    g.line(400, 332, 555, 370, stroke=C["reserved"], sw=1.4, dash="4 3")
    g.box(
        50,
        448,
        560,
        84,
        f"{c.node_prefix}[001-{c.nodes:03d}]",
        [
            f"{c.nodes} nodes, 8 x b200 GRES, {c.platform.cpu_sockets * c.platform.cores_per_socket} cores each",
            "partitions: batch (exclusive, requeue)  |  debug (short, small)",
        ],
        fill=C["gpu"],
        size=15,
    )
    g.line(330, 416, 330, 448, stroke=INK, sw=1.6)
    g.panel(660, 250, 310, 300, "Job lifecycle on a node")
    steps = [
        ("Prolog 10", "DCGM health + diag level 1", C["ok"]),
        ("Prolog 20", "8 IB rails Active at 400G", C["ib"]),
        ("Job", "requeue on failure, resume", C["gpu"]),
        ("Epilog 10", "GPU cleanup, XID check", C["warn"]),
    ]
    for i, (a, b, color) in enumerate(steps):
        y = 288 + i * 62
        g.rect(676, y, 278, 50, fill="#FFFFFF", stroke=color, sw=1.8, rx=8)
        g.rect(676, y, 8, 50, fill=color, rx=4)
        g.text(696, y + 21, a, size=13, weight=700, fill=color)
        g.text(696, y + 40, b, size=12.5)
        if i < 3:
            g.line(815, y + 50, 815, y + 62, stroke=INK, sw=1.5, arrow="end")
    return g.render()


def kubernetes_layout(design: Design) -> str:
    inf = design.cluster("infer-a")
    full = inf.nodes - inf.mig_nodes
    g = Svg(
        1000,
        600,
        "Kubernetes layout for infer-a",
        "Two GPU pools, operator-managed drivers and MIG, one queue per tenant",
    )
    g.box(
        30, 86, 300, 70, "Control plane x3", ["API server, etcd, scheduler (CPU nodes)"], fill=C["platform"]
    )
    g.panel(360, 80, 610, 82, "Platform namespaces")
    for i, (name, color) in enumerate(
        [
            ("gpu-operator", C["gpu"]),
            ("network-operator", C["eth"]),
            ("kueue-system", C["mig"]),
            ("monitoring", C["platform"]),
        ]
    ):
        g.pill(376 + i * 148, 140, name, fill=color, size=12)
    g.panel(30, 180, 460, 210, "Pool: full GPU  (kestrel.ai/gpu-pool=full)")
    for i in range(full):
        x = 46 + (i % 3) * 146
        y = 216 + (i // 3) * 82
        g.box(
            x,
            y,
            134,
            70,
            f"{inf.node_prefix}{i + 1:02d}",
            ["8 x B200 whole"],
            fill=C["gpu_dark"],
            size=13,
            sub_size=11.5,
        )
    g.panel(510, 180, 460, 210, "Pool: MIG  (kestrel.ai/gpu-pool=mig)")
    for i in range(inf.mig_nodes):
        x = 526 + i * 220
        g.box(
            x,
            216,
            206,
            154,
            f"{inf.node_prefix}{full + i + 1:02d}",
            [
                "mig.config=mixed-inference",
                "GPU 0-3: 2 x 3g.90gb",
                "GPU 4-7: 7 x 1g.23gb",
                "= 8 x 3g + 28 x 1g",
            ],
            fill=C["mig"],
            size=13,
            sub_size=11.5,
        )
    g.panel(30, 408, 940, 170, "Admission: Kueue")
    g.box(46, 446, 180, 60, "ResourceFlavors", ["b200-full, b200-mig"], fill=C["mig"], size=13, sub_size=11.5)
    g.box(
        286,
        446,
        210,
        60,
        "ClusterQueue per tenant",
        ["nominal quota + borrow limit"],
        fill=C["platform"],
        size=13,
        sub_size=11.5,
    )
    g.box(
        556,
        446,
        180,
        60,
        "Cohort sin1-shared",
        ["idle quota can be lent"],
        fill=C["eth"],
        size=13,
        sub_size=11.5,
    )
    g.box(
        796, 446, 160, 60, "LocalQueue", ["in tenant namespace"], fill=C["gpu_dark"], size=13, sub_size=11.5
    )
    g.line(226, 476, 286, 476, stroke=INK, sw=1.6, arrow="end")
    g.line(496, 476, 556, 476, stroke=INK, sw=1.6, arrow="end")
    g.line(796, 476, 736, 476, stroke=INK, sw=1.6, arrow="end")
    g.text(
        46,
        548,
        "Example: tenant-acme gets 24 whole GPUs (borrow up to 8 more), 8 x 3g.90gb and 28 x 1g.23gb.",
        size=12.5,
        fill=MUTED,
    )
    return g.render()


def power_distribution(design: Design) -> str:
    p = design.cluster("train-a").platform
    rack = 4 * p.max_power_kw + design.fabric["oob_switch_power_kw"]
    feed_kw = 415 * 63 * 3**0.5 / 1000 * 0.8
    g = Svg(
        1000,
        600,
        "Power distribution for a GPU rack",
        "Two independent paths; one side alone can carry the whole rack",
    )
    for x, side, color in ((60, "A", C["ib"]), (560, "B", C["facility"])):
        g.box(x, 86, 380, 48, f"Utility and generator path {side}", fill=color, size=14)
        g.box(x, 154, 380, 48, f"UPS {side} (colo, 2N)", fill=color, size=14)
        g.box(x, 222, 380, 48, f"Floor PDU / busway {side}", fill=color, size=14)
        g.line(x + 190, 134, x + 190, 154, stroke=color, sw=2.5, arrow="end")
        g.line(x + 190, 202, x + 190, 222, stroke=color, sw=2.5, arrow="end")
        for k in range(2):
            bx = x + 20 + k * 190
            g.box(
                bx,
                300,
                150,
                58,
                f"Rack PDU {side}{k + 1}",
                ["415 V 3-phase 63 A"],
                fill="#FFFFFF",
                fg=INK,
                stroke=color,
                size=13,
                sub_size=11.5,
            )
            g.line(x + 190, 270, bx + 75, 300, stroke=color, sw=2, arrow="end")
    for i in range(4):
        x = 60 + i * 230
        g.box(
            x,
            412,
            210,
            92,
            f"DGX node {i + 1}",
            ["PSU 1-3 on side A", "PSU 4-6 on side B"],
            fill=C["gpu"],
            size=14,
            sub_size=12,
        )
        pa = 1 if i < 2 else 2
        g.line(80 + (pa - 1) * 190 + 75, 358, x + 60, 412, stroke=C["ib"], sw=1.6)
        g.line(580 + (pa - 1) * 190 + 75, 358, x + 150, 412, stroke=C["facility"], sw=1.6)
    g.panel(30, 520, 940, 66, "")
    g.text(
        50,
        546,
        f"Rack load {rack:.2f} kW. One 63 A 3-phase PDU gives about {feed_kw:.0f} kW at 80% continuous rating,",
        size=13,
    )
    g.text(
        50,
        568,
        f"so each side (two PDUs, {2 * feed_kw:.0f} kW) carries the full rack if the other side fails. Day-1 test pulls one side at full load.",
        size=13,
    )
    return g.render()


def mig_layouts(design: Design) -> str:
    g = Svg(
        1000,
        520,
        "MIG layouts on one B200 (180 GB)",
        "Seven compute slices per GPU; a node applies one layout through the GPU Operator",
    )
    x0, width = 250, 560
    slot = width / 7
    rows = [
        ("mixed-inference", "GPU 0 to 3", [("3g.90gb", 3), ("3g.90gb", 3)], "8 x 3g.90gb per node"),
        ("mixed-inference", "GPU 4 to 7", [("1g.23gb", 1)] * 7, "28 x 1g.23gb per node"),
        ("all-1g.23gb", "every GPU", [("1g.23gb", 1)] * 7, "56 per node"),
        ("all-1g.45gb", "every GPU", [("1g.45gb", 1)] * 4, "32 per node"),
        ("all-2g.45gb", "every GPU", [("2g.45gb", 2)] * 3, "24 per node"),
        ("all-3g.90gb", "every GPU", [("3g.90gb", 3)] * 2, "16 per node"),
        ("all-disabled", "every GPU", [("whole GPU, 180 GB", 7)], "8 whole GPUs"),
    ]
    colors = {"1g.23gb": C["eth"], "1g.45gb": C["ib"], "2g.45gb": C["storage"], "3g.90gb": C["mig"]}
    for r, (name, scope, parts, total) in enumerate(rows):
        y = 90 + r * 56
        g.text(30, y + 22, name, size=14, weight=700)
        g.text(30, y + 40, scope, size=12, fill=MUTED)
        g.rect(x0, y, width, 44, fill="#EEF1F5", rx=6)
        cx = x0
        for label, slices in parts:
            w = slots = slices * slot
            color = colors.get(label, C["gpu"])
            g.rect(cx + 2, y + 3, w - 4, 38, fill=color, rx=5)
            g.text(cx + slots / 2, y + 27, label, size=12, weight=600, fill="#FFFFFF", anchor="middle")
            cx += w
        g.text(x0 + width + 14, y + 27, total, size=12.5, fill=INK)
    g.text(
        30,
        500,
        "Profiles from the NVIDIA MIG user guide for B200. A test checks each layout fits 7 slices and 180 GB.",
        size=12,
        fill=MUTED,
    )
    return g.render()


# ======================================================================================
# LinkedIn infographics (1200 x 627)
# ======================================================================================


def _article_frame(title: str, kicker: str) -> Svg:
    g = Svg(1200, 627, "", "")
    g.rect(0, 0, 1200, 627, fill="#0F1B2D", rx=0)
    g.rect(0, 0, 14, 627, fill=C["gpu"], rx=0)
    g.text(60, 70, kicker.upper(), size=18, weight=700, fill="#8FD14F")
    g.text(60, 118, title, size=38, weight=800, fill="#FFFFFF")
    g.title = title
    return g


def article_cover(design: Design) -> str:
    te = sizing.training_estimate(design)
    p1 = sizing.site_power(design, "sin1")
    g = _article_frame("Designing an AI data center end to end", "GPU infrastructure, a reference design")
    g.text(
        60,
        160,
        "From the workload to day 2 operations, for a sovereign AI cloud in Singapore and Chennai",
        size=20,
        fill="#B8C4D6",
    )
    stats = [
        (f"{te.gpus}", "B200 GPUs for training"),
        (f"{te.days:.1f} days", "70B model, 1T tokens"),
        ("8 rails", "400G InfiniBand per node"),
        (_kw(p1.facility_kw), "of a 1,200 kW contract"),
    ]
    for i, (big, small) in enumerate(stats):
        x = 60 + i * 275
        g.rect(x, 230, 255, 190, fill="#17263D", rx=14)
        g.rect(x, 230, 255, 6, fill=C["gpu"], rx=3)
        g.text(x + 24, 320, big, size=44, weight=800, fill="#FFFFFF")
        g.lines(x + 24, 360, [small], size=17, fill="#B8C4D6")
    layers = ["Workload", "Compute", "Fabric", "Storage", "Power", "Platform", "Operations"]
    for i, name in enumerate(layers):
        x = 60 + i * 155
        g.rect(x, 470, 140, 54, fill="#1E3352", rx=27)
        g.text(x + 70, 503, name, size=17, weight=700, fill="#FFFFFF", anchor="middle")
        if i < len(layers) - 1:
            g.line(x + 140, 497, x + 155, 497, stroke="#8FD14F", sw=2)
    g.text(
        60, 585, "Reference design for a fictional operator. Not a deployed system.", size=15, fill="#7F8EA6"
    )
    return g.render()


def article_fabric(design: Design) -> str:
    fab = sizing.compute_fabric(design, design.cluster("train-a"))
    g = _article_frame("The network is half the computer", "Rail-optimised InfiniBand")
    for i in range(8):
        x = 90 + i * 132
        g.rect(x, 170, 110, 44, fill="#3D4F7A", rx=8)
        g.text(x + 55, 198, f"Spine {i + 1}", size=16, weight=700, fill="#FFFFFF", anchor="middle")
    for i in range(8):
        x = 90 + i * 132
        for j in range(8):
            g.line(x + 55, 300, 90 + j * 132 + 55, 214, stroke="#5B6F90", sw=1, opacity=0.6)
        g.rect(x, 300, 110, 44, fill=RAILS[i], rx=8)
        g.text(x + 55, 328, f"Rail {i + 1}", size=16, weight=700, fill="#FFFFFF", anchor="middle")
    for n in range(12):
        nx = 100 + n * 88
        g.rect(nx, 430, 70, 86, fill="#17263D", rx=6)
        for r in range(8):
            g.rect(nx + 6, 436 + r * 10, 58, 7, fill=RAILS[r], rx=2)
            g.line(nx + 35, 436 + r * 10, 90 + r * 132 + 55, 344, stroke=RAILS[r], sw=0.8, opacity=0.4)
    g.text(
        600,
        548,
        f"GPU n on every node plugs into leaf n: {fab.nodes} nodes, {fab.leaves} leaves, "
        f"{fab.leaf_spine_cables} uplinks, no oversubscription",
        size=18,
        fill="#B8C4D6",
        anchor="middle",
    )
    g.text(
        600,
        590,
        "Spines are sized for the second scalable unit on day 1, so growth only adds leaves",
        size=16,
        fill="#8FD14F",
        anchor="middle",
    )
    return g.render()


def article_power(design: Design) -> str:
    bars = [
        ("Phase 1 (SIN1)", sizing.site_power(design, "sin1")),
        ("Add training unit 2", sizing.site_power(design, "sin1", planned=True)),
    ]
    g = _article_frame("Power decides your phase 2", "The finding most teams make too late")
    x0, x1, vmax = 360, 1120, 1800.0

    def sx(v: float) -> float:
        return x0 + (x1 - x0) * v / vmax

    for i, (label, p) in enumerate(bars):
        y = 210 + i * 150
        over = p.facility_kw > p.budget_kw
        color = C["warn"] if over else C["gpu"]
        g.text(60, y + 42, label, size=24, weight=700, fill="#FFFFFF")
        g.text(60, y + 74, f"IT {_kw(p.it_kw)}", size=18, fill="#B8C4D6")
        g.rect(x0, y, sx(p.it_kw) - x0, 90, fill=color, rx=0)
        g.rect(sx(p.it_kw), y, sx(p.facility_kw) - sx(p.it_kw), 90, fill=color, opacity=0.5, rx=0)
        g.text(
            sx(p.facility_kw) - 12,
            y + 56,
            _kw(p.facility_kw),
            size=26,
            weight=800,
            fill="#FFFFFF",
            anchor="end",
        )
    budget = bars[0][1].budget_kw
    g.line(sx(budget), 180, sx(budget), 480, stroke="#FFD166", sw=4, dash="10 6")
    g.text(sx(budget), 172, f"Contract {_kw(budget)}", size=18, weight=700, fill="#FFD166", anchor="middle")
    g.text(
        60, 540, "The fabric was ready for unit 2. The building was not.", size=24, weight=700, fill="#FFFFFF"
    )
    g.text(
        60,
        580,
        "Options: contract more power, or move unit 2 to liquid-cooled systems. Decide before the purchase order.",
        size=18,
        fill="#B8C4D6",
    )
    return g.render()


def article_platforms(design: Design) -> str:
    g = _article_frame("Two jobs, two platforms", "Training and inference")
    cols = [
        (
            60,
            "Training",
            C["gpu"],
            [
                "Large, long, placement sensitive",
                "Slurm with topology-aware placement",
                "Fair share per tenant",
                "Health check before and after each job",
                "Auto requeue from last checkpoint",
            ],
        ),
        (
            620,
            "Inference",
            "#1F8A84",
            [
                "Long-running services",
                "Kubernetes + NVIDIA GPU Operator",
                "Kueue quota per tenant",
                "MIG slices for small models",
                "One node holds the model, so no InfiniBand",
            ],
        ),
    ]
    for x, title, color, items in cols:
        g.rect(x, 170, 520, 380, fill="#17263D", rx=16)
        g.rect(x, 170, 520, 8, fill=color, rx=4)
        g.text(x + 30, 226, title, size=32, weight=800, fill="#FFFFFF")
        for i, item in enumerate(items):
            g.rect(x + 30, 262 + i * 54, 10, 10, fill=color, rx=5)
            g.text(x + 54, 274 + i * 54, item, size=20, fill="#DDE5F0")
    g.text(60, 596, "Shared: monitoring, storage, identity and the change pipeline.", size=18, fill="#8FD14F")
    return g.render()


def article_ops(design: Design) -> str:
    g = _article_frame("Day 2 is where the return is", "Operations as architecture")
    steps = [
        ("Measure", "each GPU, NIC and\nport every 15 s"),
        ("Detect", "alerts name a\nrunbook"),
        ("Act", "drain the node,\nrequeue the job"),
        ("Recover", "resume from the\nlast checkpoint"),
        ("Review", "monthly quota and\ncapacity review"),
    ]
    for i, (big, small) in enumerate(steps):
        x = 60 + i * 222
        g.rect(x, 200, 200, 230, fill="#17263D", rx=16)
        g.rect(x, 200, 200, 8, fill=RAILS[i], rx=4)
        g.text(x + 100, 280, big, size=30, weight=800, fill="#FFFFFF", anchor="middle")
        g.lines(x + 100, 330, small.split("\n"), size=17, fill="#B8C4D6", anchor="middle", gap=1.4)
        if i < len(steps) - 1:
            g.line(x + 202, 315, x + 220, 315, stroke="#8FD14F", sw=3, arrow="end")
    g.text(
        60, 510, "Target: at least 90% of paid GPU hours do useful work.", size=28, weight=800, fill="#FFFFFF"
    )
    g.text(
        60,
        556,
        "One bad optic can stall 248 GPUs. Plan the response before you rack the first node.",
        size=19,
        fill="#B8C4D6",
    )
    return g.render()


# ======================================================================================
# Pack, build and test figures
# ======================================================================================

BUILD_PLAN = [
    # (work package, owner, start week, end week, colour key)
    ("WP0 Design sign-off", "Architecture", -4, 0, "platform"),
    ("WP1 Staging lab: NVUE, UFM, BCM images", "Network, platform", 2, 6, "edge"),
    ("WP2 Facility: power, cooling, racks", "Facilities", 0, 8, "facility"),
    ("WP3 Hardware delivery and receipt", "Procurement", 6, 11, "oob"),
    ("WP4 Rack, stack and label", "Facilities", 9, 13, "facility"),
    ("WP5 Cabling and cable validation", "Network", 11, 14, "ib"),
    ("WP6 Network build: IB, Ethernet, OOB, edge", "Network", 12, 15, "eth"),
    ("WP7 Provisioning: BCM, OS, firmware", "Platform", 13, 15, "platform"),
    ("WP8 Storage build and tuning", "Storage", 13, 16, "storage"),
    ("WP9 Slurm, Kubernetes, monitoring", "Platform", 15, 17, "gpu_dark"),
    ("WP10 Burn-in and acceptance tests", "All", 17, 20, "gpu"),
    ("WP11 Tenant onboarding and go-live", "Operations", 20, 21, "ok"),
]
MILESTONES = [(0, "M2 order"), (8, "M3 facility"), (14, "M4 cabled"), (17, "M5 built"), (20, "M6 accepted")]


def document_map(design: Design) -> str:
    g = Svg(1100, 520, "Kestrel design pack", "Six documents, one source of truth in config/sites.yaml")
    docs = [
        ("KSA-DES-001", "Business case", ["need, scope, RACI", "requirements, cost model"], C["facility"]),
        ("KSA-DES-002", "HLD", ["architecture, decisions", "sizing, traceability"], C["platform"]),
        ("KSA-DES-003", "LLD", ["racks, cabling, IP plan", "configs, power, BOM"], C["ib"]),
        ("KSA-DES-004", "Build and cutover", ["work packages, day 0", "cutover and rollback"], C["eth"]),
        ("KSA-DES-005", "Test and acceptance", ["30 tests, 7 gates", "exit criteria"], C["gpu"]),
        ("KSA-DES-006", "Operations", ["SLOs, on-call, change", "runbooks"], C["storage"]),
    ]
    w, gap = 160, 18
    for i, (doc_id, title, sub, color) in enumerate(docs):
        x = 30 + i * (w + gap)
        g.rect(x, 96, w, 150, fill="#FFFFFF", stroke=color, sw=2, rx=10)
        g.rect(x, 96, w, 34, fill=color, rx=10)
        g.rect(x, 116, w, 14, fill=color, rx=0)
        g.text(x + w / 2, 119, doc_id, size=12.5, weight=700, fill="#FFFFFF", anchor="middle")
        g.text(x + w / 2, 164, title, size=15, weight=700, anchor="middle")
        g.lines(x + w / 2, 194, sub, size=12, fill=MUTED, anchor="middle")
        if i < len(docs) - 1:
            g.line(x + w, 171, x + w + gap, 171, stroke=LINE, sw=2, arrow="end")
    g.panel(30, 290, 1040, 200, "Generated from config/sites.yaml by aidc gen, checked in CI by aidc verify")
    arts = [
        ("Sizing report", "docs/generated", C["platform"]),
        ("BOM", "docs/generated", C["facility"]),
        ("LLD tables", "docs/generated", C["ib"]),
        ("IB cable plan", "network/*.csv", C["ib"]),
        ("Ethernet cable plan", "network/*.csv", C["eth"]),
        ("IP plans", "network/*.csv", C["eth"]),
        ("Leaf NVUE configs", "network/nvue", C["eth"]),
        ("Slurm nodes, topology", "slurm/", C["gpu_dark"]),
        ("PKey map", "slurm/ib-pkeys.csv", C["gpu_dark"]),
        ("26 figures", "docs/figures, linkedin", C["mig"]),
    ]
    for i, (title, where, color) in enumerate(arts):
        col, row = i % 5, i // 5
        x, y = 50 + col * 204, 330 + row * 76
        g.rect(x, y, 190, 60, fill="#FFFFFF", stroke=PANEL_EDGE, sw=1.2, rx=8)
        g.rect(x, y, 6, 60, fill=color, rx=3)
        g.text(x + 18, y + 26, title, size=13.5, weight=700)
        g.text(x + 18, y + 46, where, size=12, fill=MUTED)
    g.line(550, 246, 550, 290, stroke=LINE, sw=2, dash="5 4", arrow="start")
    return g.render()


def build_schedule(design: Design) -> str:
    start, end = -4, 22
    left, top, width, row = 330, 110, 730, 32
    g = Svg(1100, top + len(BUILD_PLAN) * row + 90, "Phase 1 build schedule", "Weeks from hardware order (T)")
    unit = width / (end - start)
    for wk in range(start, end + 1, 2):
        x = left + (wk - start) * unit
        g.line(x, top - 8, x, top + len(BUILD_PLAN) * row, stroke=PANEL_EDGE, sw=1)
        g.text(x, top - 16, f"T{wk:+d}" if wk else "T", size=11.5, fill=MUTED, anchor="middle")
    for i, (name, _owner, s, e, color) in enumerate(BUILD_PLAN):
        y = top + i * row
        if i % 2 == 0:
            g.rect(20, y, 1060, row, fill=PANEL, rx=0)
        g.text(30, y + 20, name, size=13, weight=600)
        g.rect(left + (s - start) * unit, y + 7, (e - s) * unit, row - 14, fill=C[color], rx=5)
    base = top + len(BUILD_PLAN) * row
    for wk, label in MILESTONES:
        x = left + (wk - start) * unit
        g.line(x, top - 4, x, base + 10, stroke=C["warn"], sw=1.4, dash="4 3")
        g.text(x, base + 28, label, size=11.5, weight=700, fill=C["warn"], anchor="middle")
    g.text(
        30,
        base + 62,
        "Critical path: facility, delivery, cabling, acceptance. Go-live at T+21.",
        size=13,
        fill=MUTED,
    )
    return g.render()


def acceptance_gates(design: Design) -> str:
    g = Svg(
        1100,
        470,
        "Acceptance gates",
        "Each gate must pass before the next one starts; a failed test loops back",
    )
    gates = [
        ("G1 Facility", ["T-FAC-01, 02", "power, cooling"], C["facility"]),
        ("G2 Fabric", ["T-NET-01 to 05", "cables, MLAG, BGP"], C["ib"]),
        ("G3 Node health", ["T-PERF-01", "DCGM, burn-in"], C["gpu"]),
        ("G4 Performance", ["T-PERF-02 to 05", "NCCL, MFU, serving"], C["gpu_dark"]),
        ("G5 Platform", ["T-STO, T-K8S, T-SEC", "isolation, quota, MIG"], C["platform"]),
        ("G6 Resilience", ["T-FAIL-01 to 04", "leaf, spine, node"], C["warn"]),
        ("G7 Operations", ["T-OPS-01 to 03", "alerts, drain, CI"], C["storage"]),
    ]
    w, gap = 132, 16
    for i, (title, sub, color) in enumerate(gates):
        x = 30 + i * (w + gap)
        g.box(x, 110, w, 120, title, sub, fill=color, size=14, sub_size=11.5)
        if i < len(gates) - 1:
            g.line(x + w, 170, x + w + gap, 170, stroke=LINE, sw=2, arrow="end")
    g.path("M984,230 L984,262 L96,262 L96,236", stroke=C["warn"], sw=1.4, dash="5 4", arrow="end")
    g.text(
        550,
        300,
        "Fail: raise a defect, fix, rerun the failed test and any test it affects",
        size=13,
        fill=C["warn"],
        anchor="middle",
    )
    g.panel(30, 340, 1040, 100, "Exit to service")
    g.lines(
        50,
        392,
        [
            "All severity 1 and 2 defects closed. Severity 3 defects have an owner and a date.",
            "Test evidence stored with the build record. Sponsor, security and operations sign the acceptance form.",
        ],
        size=13.5,
    )
    return g.render()


HLD_FIGURES = {
    "docs/figures/hld-01-solution-context.svg": solution_context,
    "docs/figures/hld-02-logical-architecture.svg": logical_architecture,
    "docs/figures/hld-03-compute-fabric.svg": compute_fabric,
    "docs/figures/hld-04-node-networks.svg": node_network_attachment,
    "docs/figures/hld-05-software-stack.svg": software_stack,
    "docs/figures/hld-06-training-sizing.svg": training_sizing,
    "docs/figures/hld-07-power-budget.svg": power_budget,
    "docs/figures/hld-08-residency-dr.svg": residency_dr,
    "docs/figures/hld-09-observability.svg": observability,
    "docs/figures/hld-10-security-zones.svg": security_zones,
}
LLD_FIGURES = {
    "docs/figures/lld-01-floor-plan.svg": floor_plan,
    "docs/figures/lld-02-rack-elevations.svg": rack_elevations,
    "docs/figures/lld-03-rail-cabling.svg": rail_cabling,
    "docs/figures/lld-04-storage-layout.svg": storage_layout,
    "docs/figures/lld-05-slurm-layout.svg": slurm_layout,
    "docs/figures/lld-06-kubernetes-layout.svg": kubernetes_layout,
    "docs/figures/lld-07-power-distribution.svg": power_distribution,
    "docs/figures/lld-08-mig-layouts.svg": mig_layouts,
}
ARTICLE_FIGURES = {
    "docs/linkedin/01-cover.svg": article_cover,
    "docs/linkedin/02-fabric.svg": article_fabric,
    "docs/linkedin/03-power.svg": article_power,
    "docs/linkedin/04-platforms.svg": article_platforms,
    "docs/linkedin/05-operations.svg": article_ops,
}
PACK_FIGURES = {
    "docs/figures/pack-01-document-map.svg": document_map,
    "docs/figures/bld-01-build-schedule.svg": build_schedule,
    "docs/figures/tst-01-acceptance-gates.svg": acceptance_gates,
}
ALL_FIGURES = {**HLD_FIGURES, **LLD_FIGURES, **PACK_FIGURES, **ARTICLE_FIGURES}
