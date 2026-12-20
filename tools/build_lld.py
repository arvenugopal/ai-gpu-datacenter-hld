"""Build the LLD for one DGX B200 scalable unit.

    python tools/build_lld.py            # CSV schedules, figure, docs/LLD.md
    python tools/build_lld.py --pdf      # also docs/pack/03-lld.pdf (needs the [pack] extra)

Every table in docs/LLD.md that holds a count, a port or an address is generated from
src/aidc/su.py, so the document, the CSV schedules and the tests always agree. The prose is in
docs/lld/LLD.template.md; tokens like {{rack_table}} are replaced here.
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aidc import su, suconfig  # noqa: E402

DOCS = ROOT / "docs"
TEMPLATE = DOCS / "lld" / "LLD.template.md"
FIG = DOCS / "lld" / "figures"
NET = ROOT / "su1" / "network"
CONF = ROOT / "su1" / "configs"


def table(headers: list[str], rows: list[list[object]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------------------------


def rack_table() -> str:
    kw = su.rack_kw()
    rows = []
    for r, ds in su.racks().items():
        kinds = Counter(d.kind for d in ds if d.kind != "panel")
        names = {
            "dgx": "DGX B200",
            "qm9700": "QM9700",
            "sn5600": "SN5600",
            "sn2201": "SN2201",
            "ufm": "UFM server",
            "mgmt": "management server",
            "svc": "service node",
            "pfs": "PFS appliance",
            "obj": "object store node",
        }
        content = ", ".join(f"{n} x {names[k]}" for k, n in kinds.items())
        used = sum(d.height for d in ds)
        rows.append([r, content, used, f"{kw[r]:.1f}"])
    rows.append(["**Total**", "", sum(r[2] for r in rows), f"**{sum(kw.values()):.1f}**"])
    return table(["Rack", "Equipment", "U used", "kW max"], rows)


def elevation(rack: str) -> str:
    rows = [
        [f"U{d.u}" if d.height == 1 else f"U{d.u} to U{d.top}", d.name, d.role, f"{d.kw:g}"]
        for d in su.racks()[rack]
    ]
    rows.reverse()
    return table(["U", "Device", "Role", "kW"], rows)


def pdu_table() -> str:
    rows = []
    for amps in (32, 63):
        cap = su.pdu_kw_capacity(amps)
        fits = [r for r, k in su.rack_kw().items() if k <= cap]
        rows.append(
            [
                f"400 V three-phase, {amps} A",
                f"{cap}",
                "All 19 racks" if len(fits) == 19 else f"Only {', '.join(fits)}",
            ]
        )
    return table(["PDU feed", "kW one PDU can carry (80% continuous)", "Racks it can carry alone"], rows)


def pdu_sample() -> str:
    rows = [
        [r["device"], r["psu"], r["pdu"], r["outlet"], r["phase"]]
        for r in su.pdu_map()
        if r["device"] in ("dgx001", "dgx002")
    ]
    return table(["DGX", "PSU", "PDU", "Outlet", "Phase"], rows)


def compute_sample() -> str:
    rows = [
        [r["a_device"], r["a_port"], r["b_device"], r["b_port"], r["bin_m"]]
        for r in su.compute_links()
        if r["a_device"] in ("dgx001",)
    ]
    return table(["Node", "Node port", "Leaf", "Leaf port", "Fibre m"], rows)


def leaf_port_table() -> str:
    rows = [
        ["1/1 to 16/1", "dgx001 to dgx031, port n = node n", "Down"],
        ["16/2", "UFM on leaves 1 to 4 (ufm01 p1, p2; ufm02 p1, p2). Empty on leaves 5 to 8", "Down"],
        ["17/1 to 20/2", "cl-spine01, leaf ports 33 to 40", "Up"],
        ["21/1 to 24/2", "cl-spine02, leaf ports 41 to 48", "Up"],
        ["25/1 to 28/2", "cl-spine03, leaf ports 49 to 56", "Up"],
        ["29/1 to 32/2", "cl-spine04, leaf ports 57 to 64", "Up"],
    ]
    return table(["Leaf port (cage/port)", "Connects to", "Direction"], rows)


def optics_table() -> str:
    rows = [
        [k, v, s]
        for k, v, s, _w in [(p, q, su.spare(q), w) for p, q in su.compute_optics().items() for w in [""]]
    ]
    return table(["Part", "Qty", "Spares (5%)"], rows)


def fibre_table() -> str:
    rows = []
    for name, links in (
        ("Compute", su.compute_links()),
        ("Storage", su.storage_links()),
        ("In-band (MMF)", [r for r in su.inband_links() if r["media"] == su.MMF]),
    ):
        b = su.fibre_by_bin(links)
        rows.append(
            [name, len(links) if name != "In-band (MMF)" else sum(b.values())]
            + [b.get(x, 0) for x in (7, 10, 15)]
        )
    tot = [sum(r[i] for r in rows) for i in range(1, 5)]
    rows.append(["**Total**"] + tot)
    return table(["Fabric", "Fibres", "7 m", "10 m", "15 m"], rows)


def storage_spine_table() -> str:
    rows = [
        ["1/1 to 6/2", "st-leaf01 uplinks (12)"],
        ["7/1 to 12/2", "st-leaf02 uplinks (12)"],
        ["13/1 to 14/2", "pfs01, 4 of its 8 ports"],
        ["15/1 to 16/2", "pfs02, 4 of its 8 ports"],
        ["21/1 and 21/2", "head01 and head02, one port each"],
        ["17/1 to 20/2, 22/1 to 32/2", "Free: 30 ports for storage growth"],
    ]
    return table(["Spine port", "Connects to"], rows)


def sn5600_table() -> str:
    rows = []
    for (lo, hi), use, bo, part in su.SN5600_PLAN:
        cages = f"swp{lo}" if lo == hi else f"swp{lo} to swp{hi}"
        rows.append([cages, use, bo, part])
    used = {c for (lo, hi), *_ in su.SN5600_PLAN for c in range(lo, hi + 1)}
    free = [c for c in range(1, 65) if c not in used]
    runs, start = [], free[0]
    for a, b in zip(free, free[1:] + [None], strict=True):
        if b != a + 1:
            runs.append(f"swp{start}" if start == a else f"swp{start} to swp{a}")
            start = b
    rows.append([", ".join(runs), f"Free: {len(free)} cages", "", ""])
    return table(["Cage", "Use", "Breakout", "Switch-side optic"], rows)


def oob_table() -> str:
    by = Counter(r["b_device"] for r in su.oob_links())
    where = {d.name: d.rack for d in su.devices()}
    what = {
        "oob-sw01": "Row A DGX BMC, N1 leaf switches, row A and N1 PDUs",
        "oob-sw02": "Row B DGX BMC, row B compute PDUs",
        "oob-sw03": "N2 switches and UFM, N2 PDUs",
        "oob-sw04": "M1 servers, storage controllers, M1 PDUs",
    }
    rows = [[sw, where[sw], what[sw], by[sw], su.SN2201_PORTS - by[sw]] for sw in sorted(by)]
    rows.append(["**Total**", "", "", sum(by.values()), 4 * su.SN2201_PORTS - sum(by.values())])
    return table(["Switch", "Rack", "Serves", "Ports used", "Free"], rows)


def vlan_table() -> str:
    return table(["Network", "VLAN", "Subnet", "Use"], [[n, v, c, p] for n, v, c, p in su.NETWORKS])


def pkey_table() -> str:
    return table(["P_Key", "Partition", "Members"], [list(p) for p in su.PKEYS])


def vip_table() -> str:
    return table(["Name", "Address", "Service"], [list(v) for v in su.SERVICE_VIPS])


def ip_sample() -> str:
    pick = {"dgx001", "dgx028", "head01", "k8s-cp01", "svc01", "obj01", "ufm01"}
    rows = [
        [
            r["host"],
            r["bmc"],
            r["inband"],
            r["k8s"] or "-",
            r["ipoib_compute"] or "-",
            r["ipoib_storage"] or "-",
        ]
        for r in su.ip_plan()
        if r["host"] in pick
    ]
    return table(["Host", "BMC", "In-band", "Kubernetes", "IPoIB compute", "IPoIB storage"], rows)


def spares_table() -> str:
    return table(["Item", "Installed", "Spares", "Note"], [list(r) for r in su.spares()])


# ---------------------------------------------------------------------------------------------
# Interfaces and configuration samples (generated by aidc.suconfig)
# ---------------------------------------------------------------------------------------------


def rail_table() -> str:
    rows = [
        [rail, gpu, osfp, ifname, rdma, f"cl-leaf0{rail}", su.IPOIB_COMPUTE.format(rail=rail)]
        for rail, gpu, osfp, ifname, rdma in su.DGX_RAIL_PORTS
    ]
    return table(["Rail", "GPU", "DGX port", "Linux interface", "RDMA device", "Leaf", "IPoIB subnet"], rows)


def nccl_hca() -> str:
    return ",".join(r[4] for r in su.DGX_RAIL_PORTS)


def bf3_table() -> str:
    rows = []
    for card, (slot, pci, p1, p1r, p2, p2r) in su.DGX_BF3.items():
        rows.append(
            [f"BF3-{card}", slot, pci, "P1 InfiniBand", p1, p1r, f"st-leaf0{card}", su.IPOIB_STORAGE[card]]
        )
        rows.append(["", "", "", "P2 Ethernet", p2, p2r, f"ib-sw0{card}", "bond0 member, VLAN 20"])
    return table(["Card", "Slot", "PCI", "Port", "Linux interface", "RDMA device", "Switch", "Network"], rows)


def bond_table() -> str:
    bonds = suconfig.inband_bonds("ib-sw01")
    groups: dict[tuple, list] = {}
    for mid, host, _port in bonds:
        kind = "".join(c for c in host if not c.isdigit()).rstrip("-")
        untagged, tagged = suconfig.host_vlans(host)
        groups.setdefault((kind, untagged, tuple(tagged)), []).append((mid, host))
    rows = []
    for (_kind, untagged, tagged), members in groups.items():
        first, last = members[0], members[-1]
        hosts = first[1] if first == last else f"{first[1]} to {last[1]}"
        ids = f"bond{first[0]}" if first == last else f"bond{first[0]} to bond{last[0]}"
        vlans = (
            f"access {untagged}" if not tagged else f"native {untagged}, tagged {','.join(map(str, tagged))}"
        )
        rows.append([hosts, ids, vlans])
    rows.append(
        ["oob-sw01 to oob-sw04", "bond201 to bond204 (swp29s0 to swp29s3)", "tagged 10,11, untagged none"]
    )
    return table(["Hosts", "Bond and MLAG id (same on both switches)", "VLANs on the bond"], rows)


def mgmt_table() -> str:
    names = ["ib-sw01", "ib-sw02"] + suconfig.SN2201_SWITCHES + suconfig.QM_SWITCHES
    rows = [
        [n, suconfig.mgmt_ip(n), "eth0, vrf mgmt" if n.startswith(("ib-", "oob-")) else "mgmt0"]
        for n in names
    ]
    rows += [
        [h, a, "eno1, VLAN 11 (NTP, syslog for the switches)"]
        for h, a in zip(suconfig.HEADS, suconfig.head_switch_mgmt(), strict=True)
    ]
    return table(["Device", "Management address", "Port"], rows)


def _conf(rel: str) -> str:
    return suconfig.files()[rel]


def _grab(rel: str, *patterns: str, head: int = 0) -> str:
    lines = _conf(rel).splitlines()
    out = lines[:head]
    for ln in lines[head:]:
        if any(pat in ln for pat in patterns) and ln not in out:
            out.append(ln)
    return "```sh\n" + "\n".join(out) + "\n```"


def cfg_sn5600_system() -> str:
    lines = _conf("sn5600/ib-sw01.nvue.sh").splitlines()
    end = next(i for i, ln in enumerate(lines) if ln.startswith("# --- Bridge"))
    body = [
        ln for ln in lines[:end] if "link breakout 2x  # DGX" not in ln or "swp1 " in ln or "swp16 " in ln
    ]
    return "```sh\n" + "\n".join(body).rstrip() + "\n```"


def cfg_sn5600_bonds() -> str:
    text = _conf("sn5600/ib-sw01.nvue.sh")
    keep = []
    for b in ("bond1 ", "bond28 ", "bond201 "):
        keep += [ln for ln in text.splitlines() if ln.startswith(f"nv set interface {b}")]
    return "```sh\n" + "\n".join(keep) + "\n```"


def cfg_sn5600_l3() -> str:
    lines = _conf("sn5600/ib-sw01.nvue.sh").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("# --- Gateways"))
    out = [
        ln
        for ln in lines[start:]
        if not ln.startswith("nv set interface swp1s0,") and "Every split port" not in ln
    ]
    out = [ln for ln in out if not any(f"vlan{v} " in ln for v in (30, 40, 50))]
    return (
        "```sh\n"
        + "\n".join(out).rstrip()
        + "\n# VLANs 30, 40 and 50 follow the same pattern as VLAN 20.\n```"
    )


def cfg_sn2201() -> str:
    lines = _conf("sn2201/oob-sw04.nvue.sh").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln == "# Access ports")
    return (
        "```sh\n"
        + "\n".join(lines[: start + 1] + lines[start + 17 : start + 25])
        + "\n# ... one pair of lines per cabled port\n```"
    )


def cfg_qm_leaf() -> str:
    return "```text\n" + _conf("qm9700/cl-leaf01.mlnxos.txt").rstrip() + "\n```"


def cfg_qm_spine() -> str:
    lines = _conf("qm9700/st-spine01.mlnxos.txt").splitlines()
    i = next(i for i, ln in enumerate(lines) if ln.startswith("## Storage fabric"))
    return "```text\n" + "\n".join(lines[i:]) + "\n```"


def cfg_ufm() -> str:
    return "```text\n" + _conf("ufm/partitions.conf.user_ext").rstrip() + "\n```"


def cfg_bcm() -> str:
    lines = _conf("bcm/networks-interfaces.cmsh").splitlines()
    head = lines[:4]
    net = lines[lines.index("add su1-inband") : lines.index("add su1-inband") + 6]
    rail = lines[lines.index("add ibrail1") : lines.index("add ibrail1") + 5]
    dev = lines[lines.index("use dgx001") - 1 : lines.index("use dgx002") - 1]
    out = (
        head
        + ["network"]
        + net
        + rail
        + ["# ... su1-bmc, su1-k8s, ibrail2-8, ibstor1-2 the same way", "exit", ""]
        + dev
    )
    return "```sh\n" + "\n".join(out) + "\n```"


def config_files() -> str:
    rows = []
    groups = Counter(rel.split("/")[0] for rel in suconfig.files())
    what = {
        "sn5600": ("Cumulus Linux 5.19 NVUE", "sh <file>, then nv config diff and nv config apply -y"),
        "sn2201": ("Cumulus Linux 5.19 NVUE", "Same as SN5600"),
        "qm9700": ("MLNX-OS 3.11 CLI", "First-boot wizard, then paste in config mode"),
        "ufm": ("UFM partitions file", "sync_partitions_conf.sh on ufm01"),
        "bcm": ("BCM 11 cmsh", "cmsh -f <file> on the active head"),
        "ansible": ("Ansible inventory", "Used by su1/automation/push-nvue.yml"),
    }
    for g, n in groups.items():
        rows.append([f"su1/configs/{g}/", n, what[g][0], what[g][1]])
    return table(["Folder", "Files", "Format", "How it is applied"], rows)


TOKENS = {
    "rack_table": rack_table,
    "elev_compute": lambda: elevation("A01"),
    "elev_n1": lambda: elevation("N1"),
    "elev_n2": lambda: elevation("N2"),
    "elev_m1": lambda: elevation("M1"),
    "pdu_table": pdu_table,
    "pdu_sample": pdu_sample,
    "compute_sample": compute_sample,
    "leaf_port_table": leaf_port_table,
    "optics_table": optics_table,
    "fibre_table": fibre_table,
    "storage_spine_table": storage_spine_table,
    "sn5600_table": sn5600_table,
    "oob_table": oob_table,
    "vlan_table": vlan_table,
    "pkey_table": pkey_table,
    "vip_table": vip_table,
    "ip_sample": ip_sample,
    "spares_table": spares_table,
    "rail_table": rail_table,
    "nccl_hca": nccl_hca,
    "bf3_table": bf3_table,
    "bond_table": bond_table,
    "mgmt_table": mgmt_table,
    "cfg_sn5600_system": cfg_sn5600_system,
    "cfg_sn5600_bonds": cfg_sn5600_bonds,
    "cfg_sn5600_l3": cfg_sn5600_l3,
    "cfg_sn2201": cfg_sn2201,
    "cfg_qm_leaf": cfg_qm_leaf,
    "cfg_qm_spine": cfg_qm_spine,
    "cfg_ufm": cfg_ufm,
    "cfg_bcm": cfg_bcm,
    "config_files": config_files,
}


# ---------------------------------------------------------------------------------------------
# Figure: front elevations of the three network and management racks and one compute rack
# ---------------------------------------------------------------------------------------------

COLORS = {
    "dgx": "#76B900",
    "qm9700": "#2F6DB5",
    "sn5600": "#8E5CC4",
    "sn2201": "#9FB3CC",
    "ufm": "#E08A00",
    "mgmt": "#1B2A41",
    "svc": "#3C5A80",
    "pfs": "#C0392B",
    "obj": "#D35400",
    "panel": "#D5DCE6",
}


def elevations_svg() -> str:
    racks = ["A01", "N1", "N2", "M1"]
    uh, w, gap, x0, y0 = 13, 220, 60, 60, 70
    h = 42 * uh
    parts = [
        "<svg xmlns='http://www.w3.org/2000/svg' "
        f"width='{x0 * 2 + len(racks) * (w + gap)}' height='{y0 + h + 60}' "
        "font-family='Inter, DejaVu Sans, sans-serif'>",
        "<rect width='100%' height='100%' fill='#FFFFFF'/>",
        "<text x='20' y='30' font-size='18' font-weight='700' fill='#1B2A41'>Front elevations, 42U</text>",
        "<text x='20' y='52' font-size='12' fill='#66748A'>"
        "Compute rack A01 (all 16 compute racks are the same), "
        "network racks N1 and N2, management rack M1</text>",
    ]
    for i, r in enumerate(racks):
        x = x0 + i * (w + gap)
        parts.append(f"<rect x='{x}' y='{y0}' width='{w}' height='{h}' fill='#F4F6F9' stroke='#66748A'/>")
        parts.append(
            f"<text x='{x + w / 2}' y='{y0 + h + 22}' font-size='14' font-weight='700' "
            "text-anchor='middle' fill='#1B2A41'>"
            f"{r} &#183; {su.rack_kw()[r]:.1f} kW</text>"
        )
        for u in (1, 10, 20, 30, 40):
            yy = y0 + h - u * uh + uh / 2 + 4
            parts.append(
                f"<text x='{x - 6}' y='{yy}' font-size='9' text-anchor='end' fill='#66748A'>U{u}</text>"
            )
        for d in su.racks()[r]:
            y = y0 + h - (d.top) * uh
            hh = d.height * uh
            fill = COLORS[d.kind]
            ink = "#1B2A41" if d.kind in ("panel", "sn2201") else "#FFFFFF"
            parts.append(
                f"<rect x='{x + 3}' y='{y + 1}' width='{w - 6}' height='{hh - 2}' fill='{fill}' rx='2'/>"
            )
            label = d.name if d.kind != "dgx" else f"{d.name} DGX B200"
            fs = 10 if d.height == 1 else 13
            parts.append(
                f"<text x='{x + w / 2}' y='{y + hh / 2 + fs / 3}' font-size='{fs}' "
                f"text-anchor='middle' fill='{ink}'>{label}</text>"
            )
    parts.append("</svg>")
    return "\n".join(parts)


# ---------------------------------------------------------------------------------------------


def build_md() -> Path:
    text = TEMPLATE.read_text(encoding="utf-8")
    for key, fn in TOKENS.items():
        text = text.replace("{{" + key + "}}", fn())
    if "{{" in text:
        raise SystemExit("unreplaced token in template")
    out = DOCS / "LLD.md"
    out.write_text(text, encoding="utf-8")
    return out


def build_pdf() -> Path:
    from weasyprint import HTML

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_pack

    css = build_pack.CSS.replace(
        '"Kestrel Sovereign AI Cloud. Reference design, nothing deployed."',
        '"AI training cluster, one DGX B200 SU, Singapore. Reference design, nothing deployed."',
    )
    cover = (
        "<section class='cover'><div class='band'></div><div class='inner'>"
        "<div class='kicker'>KSA-DES-003 &middot; Low-level design</div>"
        "<h1>AI training cluster and AI platform<br>One DGX B200 scalable unit</h1>"
        "<div class='sub'>Racks, power, port maps, cable schedule, addressing<br>"
        "Slurm, Kubernetes and AI platform configuration, monitoring, spares<br>"
        "Built on HLD KSA-DES-002 v3.1. Reference design. Nothing is bought or deployed.</div>"
        "</div><div class='meta'>Venugopal A.R. &middot; Version 1.1 &middot; December 2026</div></section>"
    )
    body = build_pack._single_links(build_pack._render((DOCS / "LLD.md").read_text(encoding="utf-8")))
    page = cover + build_pack._doc_html("LLD.md", "KSA-DES-003", "Low-level design", body, "lld")
    html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{page}</body></html>"
    pdf = build_pack.OUT / "03-lld.pdf"
    HTML(string=html, base_url=str(DOCS)).write_pdf(pdf)
    return pdf


def main() -> None:
    for p in su.write_all(NET) + suconfig.write_all(CONF):
        print(f"wrote {p.relative_to(ROOT)}")
    FIG.mkdir(parents=True, exist_ok=True)
    (FIG / "lld-01-elevations.svg").write_text(elevations_svg(), encoding="utf-8")
    print(f"wrote {build_md().relative_to(ROOT)}")
    if "--pdf" in sys.argv:
        print(f"wrote {build_pdf().relative_to(ROOT)}")


if __name__ == "__main__":
    main()
