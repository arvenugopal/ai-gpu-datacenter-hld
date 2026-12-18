"""Low-level design data for one DGX SuperPOD B200 scalable unit (HLD v3.1).

Everything the build team needs to rack, power and cable the unit is computed here from a
small set of inputs, so the counts in the LLD, the CSV schedules and the tests cannot drift
apart. Inputs that are design choices or assumptions are named constants with a comment.

    from aidc import su
    su.compute_links()      # 508 rows, one per NDR link
    su.write_all(out_dir)   # CSV schedules for the build team
"""

from __future__ import annotations

import csv
import ipaddress
import math
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------------------------
# Inputs from HLD v3.1
# ---------------------------------------------------------------------------------------------

DGX_COUNT = 31
GPUS_PER_DGX = 8
RAILS = 8
COMPUTE_LEAVES = 8
COMPUTE_SPINES = 4
STORAGE_LEAVES = 2
STORAGE_SPINES = 2
QM9700_PORTS = 64  # 32 OSFP cages, 2 NDR ports each
SN5600_CAGES = 64  # 64 OSFP 800G cages
SN2201_PORTS = 48  # 48 x 1GbE RJ45, plus 4 x 100G

TRAIN_NODES = 27  # D7
INFER_NODES = DGX_COUNT - TRAIN_NODES

# Power, kW at maximum (HLD section 6)
KW = {
    "dgx": 14.3,
    "qm9700": 1.72,
    "sn5600": 2.08,
    "sn2201": 0.098,
    "ufm": 1.0,
    "mgmt": 1.0,
    "svc": 1.0,
    "pfs": 3.0,
    "obj": 1.25,
    "panel": 0.0,
}

# Height in rack units. DGX and switches from datasheets. Servers and storage are vendor
# models not yet quoted: the sizes here are the form factors in the RFQ (assumption A17).
RU = {
    "dgx": 10,
    "qm9700": 1,
    "sn5600": 2,
    "sn2201": 1,
    "ufm": 1,
    "mgmt": 1,
    "svc": 1,
    "pfs": 2,
    "obj": 2,
    "panel": 1,
}

ROW_A = ["A01", "A02", "A03", "A04", "N1", "A05", "A06", "A07", "A08"]
ROW_B = ["B01", "B02", "B03", "B04", "N2", "B05", "B06", "B07", "B08", "M1"]
COMPUTE_RACKS = [r for r in ROW_A + ROW_B if r[0] in "AB"]

# Floor geometry used for fibre lengths (assumption A18, replaced by the hall drawing).
RACK_PITCH_M = 0.6  # rack width
RACK_DEPTH_M = 1.2
HOT_AISLE_M = 1.2
TRAY_RISE_M = 2.4  # from a mid-rack port up to the overhead tray, per end
SLACK_M = 2.0  # service loop, both ends together
FIBRE_BINS_M = (3, 5, 7, 10, 15, 20, 30)


# ---------------------------------------------------------------------------------------------
# Devices and racks
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Device:
    name: str
    kind: str
    rack: str
    u: int  # lowest U occupied
    role: str = ""

    @property
    def height(self) -> int:
        return RU[self.kind]

    @property
    def kw(self) -> float:
        return KW[self.kind]

    @property
    def top(self) -> int:
        return self.u + self.height - 1


def dgx_name(n: int) -> str:
    return f"dgx{n:03d}"


def dgx_rack(n: int) -> tuple[str, int]:
    """Node n (1 based) to rack and lowest U. Two per rack at U3 and U16 (HLD figure 2)."""
    rack = COMPUTE_RACKS[(n - 1) // 2]
    return rack, (3 if n % 2 == 1 else 16)


def dgx_role(n: int) -> str:
    return "train" if n <= TRAIN_NODES else "infer"


def devices() -> list[Device]:
    out: list[Device] = []
    for n in range(1, DGX_COUNT + 1):
        rack, u = dgx_rack(n)
        out.append(Device(dgx_name(n), "dgx", rack, u, dgx_role(n)))
    for r in COMPUTE_RACKS:
        out.append(Device(f"pp-{r.lower()}", "panel", r, 42, "fibre patch panel"))

    # N1: compute leaves with a rail patch panel above each, 2 OOB switches
    for i in range(1, COMPUTE_LEAVES + 1):
        out.append(Device(f"cl-leaf{i:02d}", "qm9700", "N1", 2 * i + 8, f"compute leaf, rail {i}"))
        out.append(Device(f"pp-rail{i}", "panel", "N1", 2 * i + 9, f"rail {i} patch panel"))
    out.append(Device("oob-sw01", "sn2201", "N1", 30, "OOB, row A"))
    out.append(Device("oob-sw02", "sn2201", "N1", 31, "OOB, row B compute"))

    # N2: compute spines, storage leaves and spines, in-band pair, UFM, OOB
    for i in range(1, COMPUTE_SPINES + 1):
        out.append(Device(f"cl-spine{i:02d}", "qm9700", "N2", 9 + i, "compute spine"))
    for i in range(1, STORAGE_LEAVES + 1):
        out.append(Device(f"st-leaf{i:02d}", "qm9700", "N2", 15 + i, "storage leaf"))
    for i in range(1, STORAGE_SPINES + 1):
        out.append(Device(f"st-spine{i:02d}", "qm9700", "N2", 18 + i, "storage spine"))
    out.append(Device("ib-sw01", "sn5600", "N2", 23, "in-band, MLAG A"))
    out.append(Device("ib-sw02", "sn5600", "N2", 26, "in-band, MLAG B"))
    out.append(Device("ufm01", "ufm", "N2", 30, "UFM active"))
    out.append(Device("ufm02", "ufm", "N2", 31, "UFM standby"))
    out.append(Device("oob-sw03", "sn2201", "N2", 34, "OOB, rack N2"))
    for i in (1, 2, 3):
        out.append(Device(f"pp-n2-{i}", "panel", "N2", 37 + i, "patch panel"))

    # M1: object store at the bottom (heaviest), storage, servers, OOB
    for i in range(1, 5):
        out.append(Device(f"obj{i:02d}", "obj", "M1", 1 + 2 * (i - 1) + 2, "object store node"))
    for i in range(1, 3):
        out.append(Device(f"pfs{i:02d}", "pfs", "M1", 12 + 2 * (i - 1), "parallel file system appliance"))
    for i in range(1, 3):
        out.append(Device(f"head{i:02d}", "mgmt", "M1", 17 + i, "BCM head node"))
    for i in range(1, 4):
        out.append(Device(f"k8s-cp{i:02d}", "mgmt", "M1", 20 + i, "Kubernetes control plane"))
    for i in range(1, 4):
        out.append(Device(f"svc{i:02d}", "svc", "M1", 25 + i, "service node"))
    out.append(Device("oob-sw04", "sn2201", "M1", 34, "OOB, rack M1"))
    for i in (1, 2):
        out.append(Device(f"pp-m1-{i}", "panel", "M1", 39 + i, "patch panel"))
    return out


def by_name() -> dict[str, Device]:
    return {d.name: d for d in devices()}


def racks() -> dict[str, list[Device]]:
    out: dict[str, list[Device]] = {r: [] for r in ROW_A + ROW_B}
    for d in devices():
        out[d.rack].append(d)
    for r in out:
        out[r].sort(key=lambda d: d.u)
    return out


def rack_kw() -> dict[str, float]:
    return {r: round(sum(d.kw for d in ds), 2) for r, ds in racks().items()}


def u_clashes() -> list[str]:
    """Return a message for every U that two devices share (should be empty)."""
    msgs = []
    for r, ds in racks().items():
        used: dict[int, str] = {}
        for d in ds:
            for u in range(d.u, d.top + 1):
                if u in used:
                    msgs.append(f"{r} U{u}: {used[u]} and {d.name}")
                used[u] = d.name
    return msgs


# ---------------------------------------------------------------------------------------------
# Power
# ---------------------------------------------------------------------------------------------

PDU_VOLTS = 400  # Singapore three-phase, line to line
PDU_CONTINUOUS = 0.8  # load a breaker to 80% continuous


def pdu_kw_capacity(amps: int) -> float:
    return round(math.sqrt(3) * PDU_VOLTS * amps * PDU_CONTINUOUS / 1000, 1)


def pdu_map() -> list[dict[str, str]]:
    """Every DGX PSU to a PDU outlet and phase. PSU 1-3 on feed A, 4-6 on feed B (5+1)."""
    rows = []
    outlet: dict[str, int] = {}
    for d in devices():
        if d.kind != "dgx":
            continue
        for psu in range(1, 7):
            feed = "A" if psu <= 3 else "B"
            pdu = f"pdu-{d.rack.lower()}-{feed.lower()}"
            outlet[pdu] = outlet.get(pdu, 0) + 1
            phase = f"L{(psu - 1) % 3 + 1}"
            rows.append(
                {
                    "device": d.name,
                    "rack": d.rack,
                    "psu": f"PSU{psu}",
                    "pdu": pdu,
                    "outlet": str(outlet[pdu]),
                    "phase": phase,
                    "feed": feed,
                }
            )
    return rows


# ---------------------------------------------------------------------------------------------
# Fibre lengths
# ---------------------------------------------------------------------------------------------


def _position(rack: str) -> tuple[str, int]:
    if rack in ROW_A:
        return "A", ROW_A.index(rack)
    return "B", ROW_B.index(rack)


def run_length_m(rack_a: str, rack_b: str) -> float:
    """Route length: up to the tray, along the row, across the hot aisle if needed, down."""
    ra, pa = _position(rack_a)
    rb, pb = _position(rack_b)
    along = abs(pa - pb) * RACK_PITCH_M
    across = (HOT_AISLE_M + RACK_DEPTH_M) if ra != rb else 0.0
    return round(2 * TRAY_RISE_M + along + across + SLACK_M, 1)


def fibre_bin(length_m: float) -> int:
    for b in FIBRE_BINS_M:
        if length_m <= b:
            return b
    raise ValueError(f"run of {length_m} m is longer than the longest bin")


# ---------------------------------------------------------------------------------------------
# Port naming
# ---------------------------------------------------------------------------------------------


def qm_port(n: int) -> str:
    """QM9700 port n (1..64) as cage/port, the way the switch CLI names it."""
    return f"{(n - 1) // 2 + 1}/{(n - 1) % 2 + 1}"


def _link(a: str, ap: str, b: str, bp: str, fabric: str, media: str, part: str) -> dict[str, str]:
    dev = by_name()
    ra, rb = dev[a].rack, dev[b].rack
    length = run_length_m(ra, rb)
    return {
        "fabric": fabric,
        "a_device": a,
        "a_rack": ra,
        "a_port": ap,
        "b_device": b,
        "b_rack": rb,
        "b_port": bp,
        "media": media,
        "length_m": f"{length}",
        "bin_m": f"{fibre_bin(length)}" if media.startswith("MMF") or media.startswith("SMF") else "",
        "part": part,
    }


NDR_FIBRE = "980-9I570-00N0xx (xx = length in m)"
MMF = "MMF MPO-12/APC"


# ---------------------------------------------------------------------------------------------
# Compute fabric (RA Table 4: 252 node and UFM links, 256 leaf-spine links)
# ---------------------------------------------------------------------------------------------

UFM_LEAF_PORTS = [("ufm01", "p1", 1), ("ufm01", "p2", 2), ("ufm02", "p1", 3), ("ufm02", "p2", 4)]

# DGX B200 user guide, Network Ports and Network Modules tables. Rail k is GPU k-1.
# (rail, gpu, OSFP port, Linux interface, RDMA device)
DGX_RAIL_PORTS = [
    (1, 0, "OSFP4P2", "ibp24s0", "mlx5_4"),
    (2, 1, "OSFP3P2", "ibp64s0", "mlx5_7"),
    (3, 2, "OSFP3P1", "ibp79s0", "mlx5_8"),
    (4, 3, "OSFP4P1", "ibp94s0", "mlx5_9"),
    (5, 4, "OSFP1P2", "ibp154s0", "mlx5_10"),
    (6, 5, "OSFP2P2", "ibp192s0", "mlx5_13"),
    (7, 6, "OSFP2P1", "ibp206s0", "mlx5_14"),
    (8, 7, "OSFP1P1", "ibp220s0", "mlx5_15"),
]

# BlueField-3 cards. Port 1 is InfiniBand (storage), port 2 Ethernet (in-band bond).
# card: (slot, PCI, port-1 IB name, port-1 RDMA, port-2 Ethernet name, port-2 RDMA)
DGX_BF3 = {
    1: ("Slot1", "aa:00.0", "ibp170s0f0", "mlx5_11", "enp170s0f1np1", "mlx5_12"),
    2: ("Slot2", "29:00.0", "ibp41s0f0", "mlx5_5", "enp41s0f1np1", "mlx5_6"),
}


def compute_links() -> list[dict[str, str]]:
    rows = []
    for n in range(1, DGX_COUNT + 1):
        for rail, _gpu, osfp, ifname, rdma in DGX_RAIL_PORTS:
            rows.append(
                _link(
                    dgx_name(n),
                    f"{osfp} {ifname} {rdma} (rail {rail})",
                    f"cl-leaf{rail:02d}",
                    qm_port(n),
                    "compute",
                    MMF,
                    NDR_FIBRE,
                )
            )
    for ufm, port, leaf in UFM_LEAF_PORTS:
        rows.append(_link(ufm, port, f"cl-leaf{leaf:02d}", qm_port(32), "compute", MMF, NDR_FIBRE))
    per_spine = 32 // COMPUTE_SPINES
    for leaf in range(1, COMPUTE_LEAVES + 1):
        for spine in range(1, COMPUTE_SPINES + 1):
            for j in range(per_spine):
                up = 33 + (spine - 1) * per_spine + j
                down = (leaf - 1) * per_spine + j + 1
                rows.append(
                    _link(
                        f"cl-leaf{leaf:02d}",
                        qm_port(up),
                        f"cl-spine{spine:02d}",
                        qm_port(down),
                        "compute",
                        MMF,
                        NDR_FIBRE,
                    )
                )
    return rows


# ---------------------------------------------------------------------------------------------
# Storage fabric (HLD section 8): 2 leaf, 2 spine. 31 down and 24 up per leaf
# ---------------------------------------------------------------------------------------------

PFS_PORTS_PER_APPLIANCE = 8  # front-end NDR ports per appliance, confirmed by the vendor (A17)
HEAD_STORAGE_PORTS = 2


def storage_links() -> list[dict[str, str]]:
    rows = []
    for n in range(1, DGX_COUNT + 1):
        for bf in (1, 2):
            rows.append(
                _link(
                    dgx_name(n),
                    f"{DGX_BF3[bf][0]} P1 {DGX_BF3[bf][2]}",
                    f"st-leaf{bf:02d}",
                    qm_port(n),
                    "storage",
                    MMF,
                    NDR_FIBRE,
                )
            )
    uplinks = 24
    for leaf in range(1, STORAGE_LEAVES + 1):
        for spine in range(1, STORAGE_SPINES + 1):
            for j in range(uplinks // STORAGE_SPINES):
                up = 33 + (spine - 1) * (uplinks // STORAGE_SPINES) + j
                down = (leaf - 1) * (uplinks // STORAGE_SPINES) + j + 1
                rows.append(
                    _link(
                        f"st-leaf{leaf:02d}",
                        qm_port(up),
                        f"st-spine{spine:02d}",
                        qm_port(down),
                        "storage",
                        MMF,
                        NDR_FIBRE,
                    )
                )
    for a in (1, 2):
        for p in range(1, PFS_PORTS_PER_APPLIANCE + 1):
            spine = (p - 1) % STORAGE_SPINES + 1
            port = 25 + (a - 1) * (PFS_PORTS_PER_APPLIANCE // 2) + (p - 1) // 2
            rows.append(
                _link(
                    f"pfs{a:02d}", f"ib{p}", f"st-spine{spine:02d}", qm_port(port), "storage", MMF, NDR_FIBRE
                )
            )
    for h in (1, 2):
        for p in range(1, HEAD_STORAGE_PORTS + 1):
            rows.append(
                _link(
                    f"head{h:02d}",
                    f"ib{p}",
                    f"st-spine{p:02d}",
                    qm_port(40 + h),
                    "storage",
                    MMF,
                    NDR_FIBRE,
                )
            )
    return rows


# ---------------------------------------------------------------------------------------------
# In-band Ethernet: SN5600 MLAG pair. Breakout plan per OSFP cage (open item 3)
# ---------------------------------------------------------------------------------------------

SR8 = "980-9I510-F4NS00 (2x400G SR8, MMF)"
DR4 = "980-9I30H-F4NM00 (2x400G DR4, SMF) + 4x100G DR1 splitter"
QSFP112 = "980-9I693-00NS00 (400G, MMF)"

# cage range, use, breakout, transceiver. Same plan on ib-sw01 and ib-sw02.
SN5600_PLAN = [
    ((1, 16), "DGX BF3 in-band ports, 2 DGX per cage", "2x400G", SR8),
    ((17, 19), "BCM heads and Kubernetes control plane, 1 port each", "2x400G", SR8),
    ((20, 21), "Service nodes, 1 port each", "2x400G", SR8),
    ((25, 25), "Object store nodes, 1 x 100G each. 4 x 100G spare", "8x100G", DR4),
    ((26, 26), "Disabled: neighbour of an 8x breakout", "disabled", "None"),
    ((27, 27), "UFM servers, 1 x 100G each. 6 x 100G spare", "8x100G", DR4),
    ((28, 28), "Disabled: neighbour of an 8x breakout", "disabled", "None"),
    ((29, 29), "OOB switches, 1 x 100G uplink each. 4 x 100G spare", "8x100G", DR4),
    ((30, 30), "Disabled: neighbour of an 8x breakout", "disabled", "None"),
    ((61, 61), "Site uplinks to the core (A9)", "2x400G", "Per site team (SMF)"),
    ((63, 64), "MLAG peer link", "800G", "980-9IA0Q passive copper, 0.5 to 1.5 m"),
]


def inband_links() -> list[dict[str, str]]:
    rows = []
    for sw_i, sw in ((1, "ib-sw01"), (2, "ib-sw02")):
        for n in range(1, DGX_COUNT + 1):
            cage = (n - 1) // 2 + 1
            rows.append(
                _link(
                    dgx_name(n),
                    f"{DGX_BF3[sw_i][0]} P2 {DGX_BF3[sw_i][4]}",
                    sw,
                    f"swp{cage}s{(n - 1) % 2}",
                    "in-band",
                    MMF,
                    QSFP112,
                )
            )
        servers = ["head01", "head02", "k8s-cp01", "k8s-cp02", "k8s-cp03"]
        for i, s in enumerate(servers):
            rows.append(
                _link(
                    s,
                    f"eth{sw_i}",
                    sw,
                    f"swp{17 + i // 2}s{i % 2}",
                    "in-band",
                    MMF,
                    "980-9I51S-F4NS00 (400G OSFP, MMF)",
                )
            )
        for i, s in enumerate(["svc01", "svc02", "svc03"]):
            rows.append(
                _link(
                    s,
                    f"eth{sw_i}",
                    sw,
                    f"swp{20 + i // 2}s{i % 2}",
                    "in-band",
                    MMF,
                    "980-9I51S-F4NS00 (400G OSFP, MMF)",
                )
            )
        for i in range(4):
            rows.append(
                _link(
                    f"obj{i + 1:02d}", f"eth{sw_i}", sw, f"swp25s{i}", "in-band", "SMF DR1", "100G QSFP28 DR1"
                )
            )
        for i, s in enumerate(["ufm01", "ufm02"]):
            rows.append(_link(s, f"eth{sw_i}", sw, f"swp27s{i}", "in-band", "SMF DR1", "100G QSFP28 DR1"))
        for i in range(4):
            rows.append(
                _link(
                    f"oob-sw{i + 1:02d}",
                    f"swp{48 + sw_i}",
                    sw,
                    f"swp29s{i}",
                    "oob-uplink",
                    "SMF DR1",
                    "100G QSFP28 DR1",
                )
            )
    for p in (63, 64):
        rows.append(
            _link("ib-sw01", f"swp{p}", "ib-sw02", f"swp{p}", "mlag-peer", "DAC", "800G passive copper")
        )
    return rows


def sn5600_transceivers() -> dict[str, int]:
    """Switch-side optics per type, both switches."""
    count: dict[str, int] = {}
    for (lo, hi), _use, _bo, part in SN5600_PLAN:
        if "copper" in part or part == "None":
            continue
        count[part] = count.get(part, 0) + 2 * (hi - lo + 1)
    return count


# ---------------------------------------------------------------------------------------------
# Out-of-band: SN2201, 1GbE copper, rack-local where possible
# ---------------------------------------------------------------------------------------------


def oob_links() -> list[dict[str, str]]:
    dev = by_name()
    assign: dict[str, list[tuple[str, str]]] = {f"oob-sw{i:02d}": [] for i in range(1, 5)}
    for d in devices():
        if d.kind == "panel" or d.name.startswith("oob-sw"):
            continue
        port = "BMC" if d.kind in ("dgx", "mgmt", "svc", "obj", "ufm") else "mgmt0"
        if d.rack in ROW_A or d.rack == "N1":
            sw = "oob-sw01"
        elif d.rack in COMPUTE_RACKS:
            sw = "oob-sw02"
        elif d.rack == "N2":
            sw = "oob-sw03"
        else:
            sw = "oob-sw04"
        assign[sw].append((d.name, port))
        if d.kind == "pfs":
            assign[sw].append((d.name, "mgmt1"))
        if d.name.startswith("head"):
            # OS port on the switch management VLAN 11: heads serve NTP, syslog and
            # Cumulus/MLNX-OS provisioning to switch mgmt ports without a routed hop.
            assign[sw].append((d.name, "eno1 (VLAN 11)"))
    for r in ROW_A + ROW_B:
        for feed in ("a", "b"):
            pdu = f"pdu-{r.lower()}-{feed}"
            sw = (
                "oob-sw01"
                if r in ROW_A or r == "N1"
                else "oob-sw02"
                if r in COMPUTE_RACKS
                else "oob-sw03"
                if r == "N2"
                else "oob-sw04"
            )
            assign[sw].append((pdu, "eth0"))
    rows = []
    for sw, items in assign.items():
        for i, (name, port) in enumerate(items, start=1):
            rack = dev[name].rack if name in dev else name.split("-")[1].upper()
            length = run_length_m(rack, dev[sw].rack)
            rows.append(
                {
                    "fabric": "oob",
                    "a_device": name,
                    "a_rack": rack,
                    "a_port": port,
                    "b_device": sw,
                    "b_rack": dev[sw].rack,
                    "b_port": f"swp{i}",
                    "media": "Cat6",
                    "length_m": f"{length}",
                    "bin_m": "",
                    "part": "Cat6 patch, length to fit",
                }
            )
    return rows


# ---------------------------------------------------------------------------------------------
# IP plan, VLANs and partition keys (open item 4)
# ---------------------------------------------------------------------------------------------

SITE_BLOCK = ipaddress.ip_network("10.40.0.0/16")  # requested from the site IPAM (A19)

NETWORKS = [
    # name, vlan, cidr, purpose
    ("oob-bmc", 10, "10.40.0.0/23", "BMC of DGX and servers, PDUs, storage management"),
    ("oob-switch", 11, "10.40.2.0/24", "Switch management ports"),
    ("inband", 20, "10.40.8.0/22", "BCM provisioning, Slurm, SSH, NFS home. Bond0 on every node"),
    ("k8s-nodes", 30, "10.40.12.0/24", "Kubernetes node network, inference nodes and control plane"),
    ("services", 40, "10.40.16.0/24", "Gateway, MLflow, guardrails, PostgreSQL, S3 endpoint VIPs"),
    ("objstore", 50, "10.40.17.0/24", "Object store data, S3 traffic"),
    ("transit", 100, "10.40.255.0/28", "Point-to-point /31 to the site core"),
]
K8S_POD_CIDR = "172.20.0.0/16"
K8S_SERVICE_CIDR = "172.21.0.0/16"

# IPoIB: one /24 per rail on the compute fabric, one for storage.
IPOIB_COMPUTE = "10.41.{rail}.0/24"
# Storage: one /24 per BF3 port so each port has its own subnet and no ARP flux.
IPOIB_STORAGE = {1: "10.42.1.0/24", 2: "10.42.2.0/24"}

PKEYS = [
    (
        "0x7fff",
        "Compute fabric default partition, IPoIB, MTU 4096",
        "Every port full member. NCCL uses pkey index 0, so nodes must be full members here",
    ),
    (
        "0x7fff",
        "Storage fabric default partition (separate subnet, SM on st-spine01/02)",
        "Every port full member. The fabric is physically separate from compute",
    ),
    (
        "0x0100-0x01ff",
        "Reserved for an isolated team partition on compute (HLD K7)",
        "Unused at build. Adding one needs NCCL_IB_PKEY on that team's jobs",
    ),
]


def host_index(name: str) -> int:
    """Last octet. DGX 11..41, heads 101.., k8s 111.., svc 121.., obj 131.., UFM 141.., PFS 151.."""
    if name.startswith("dgx"):
        return 10 + int(name[3:])
    bases = {"head": 100, "k8s-cp": 110, "svc": 120, "obj": 130, "ufm": 140, "pfs": 150}
    for prefix, base in bases.items():
        if name.startswith(prefix):
            return base + int(name[len(prefix) :])
    raise KeyError(name)


def ip_plan() -> list[dict[str, str]]:
    nets = {n: ipaddress.ip_network(c) for n, _v, c, _p in NETWORKS}
    rows = []
    for d in devices():
        if d.kind in ("panel", "qm9700", "sn5600", "sn2201"):
            continue
        idx = host_index(d.name)
        row = {
            "host": d.name,
            "role": d.role,
            "bmc": str(nets["oob-bmc"].network_address + idx),
            "inband": str(nets["inband"].network_address + idx),
            "k8s": "",
            "services": "",
            "objstore": "",
            "ipoib_compute": "",
            "ipoib_storage": "",
            "switch_mgmt": "",
        }
        if d.name.startswith("svc"):
            row["services"] = str(nets["services"].network_address + idx)
        if d.name.startswith("head"):
            row["switch_mgmt"] = str(nets["oob-switch"].network_address + idx)
        if d.kind == "dgx":
            row["ipoib_compute"] = f"10.41.1-8.{idx}"
            row["ipoib_storage"] = " / ".join(
                str(ipaddress.ip_network(IPOIB_STORAGE[c]).network_address + idx) for c in (1, 2)
            )
            if d.role == "infer":
                row["k8s"] = str(nets["k8s-nodes"].network_address + idx)
        if d.name.startswith("k8s-cp"):
            row["k8s"] = str(nets["k8s-nodes"].network_address + idx)
        if d.name.startswith("obj"):
            row["objstore"] = str(nets["objstore"].network_address + idx)
        rows.append(row)
    sw_net = nets["oob-switch"]
    for i, d in enumerate([d for d in devices() if d.kind in ("qm9700", "sn5600", "sn2201")], start=11):
        rows.append(
            {
                "host": d.name,
                "role": d.role,
                "bmc": str(sw_net.network_address + i),
                "inband": "",
                "k8s": "",
                "services": "",
                "objstore": "",
                "ipoib_compute": "",
                "ipoib_storage": "",
                "switch_mgmt": "",
            }
        )
    return rows


SERVICE_VIPS = [
    ("api.ai.internal", "10.40.16.10", "Gateway VIP (keepalived, svc01 and svc02)"),
    ("mlflow.ai.internal", "10.40.16.20", "MLflow tracking and registry VIP"),
    ("pg.ai.internal", "10.40.16.30", "PostgreSQL primary VIP (Patroni via HAProxy)"),
    ("rails.ai.internal", "10.40.16.40", "NeMo Guardrails VIP"),
    ("s3.ai.internal", "10.40.17.10", "Object store S3 endpoint VIP"),
    ("k8s-api.ai.internal", "10.40.12.10", "Kubernetes API VIP"),
    ("bcm.ai.internal", "10.40.8.10", "BCM head VIP"),
]


# ---------------------------------------------------------------------------------------------
# Bill of optics and fibre from the schedules
# ---------------------------------------------------------------------------------------------


def fibre_by_bin(rows: list[dict[str, str]]) -> dict[int, int]:
    out: dict[int, int] = {}
    for r in rows:
        if r["bin_m"]:
            b = int(r["bin_m"])
            out[b] = out.get(b, 0) + 1
    return dict(sorted(out.items()))


def switch_cages(rows: list[dict[str, str]], prefix: str) -> int:
    """Number of OSFP cages that hold a transceiver on switches whose name starts with prefix."""
    cages = set()
    for r in rows:
        for side in ("a", "b"):
            dev, port = r[f"{side}_device"], r[f"{side}_port"]
            if dev.startswith(prefix):
                cages.add((dev, port.split("/")[0]))
    return len(cages)


def compute_optics() -> dict[str, int]:
    links = compute_links()
    down = [r for r in links if r["b_device"].startswith("cl-leaf")]
    up = [r for r in links if r["a_device"].startswith("cl-leaf")]
    return {
        "980-9I51A-00NS00 DGX twin-port, flat top": DGX_COUNT * RAILS // 2,
        "980-9I51S-00NS00 UFM single-port": len(UFM_LEAF_PORTS),
        "980-9I510-00NS00 twin-port, finned, leaf down": switch_cages(down, "cl-leaf"),
        "980-9I510-00NS00 twin-port, finned, leaf up": switch_cages(up, "cl-leaf"),
        "980-9I510-00NS00 twin-port, finned, spine": switch_cages(up, "cl-spine"),
    }


def storage_optics() -> dict[str, int]:
    links = storage_links()
    return {
        "980-9I510-00NS00 twin-port, finned, storage leaf": switch_cages(links, "st-leaf"),
        "980-9I510-00NS00 twin-port, finned, storage spine": switch_cages(links, "st-spine"),
    }


# ---------------------------------------------------------------------------------------------
# Spares (open item 7): 5% of each optic and fibre bin, at least one of each (HLD K5)
# ---------------------------------------------------------------------------------------------

SPARE_RATE = 0.05


def spare(qty: int) -> int:
    return max(1, math.ceil(qty * SPARE_RATE))


def spares() -> list[tuple[str, int, int, str]]:
    rows: list[tuple[str, int, int, str]] = []
    for part, qty in compute_optics().items():
        rows.append((part, qty, spare(qty), "Compute fabric"))
    st = storage_links()
    rows.append(("980-9I693-00NS00 QSFP112, DGX BF3 (storage and in-band)", 124, spare(124), "DGX"))
    for part, qty in storage_optics().items():
        rows.append((part, qty, spare(qty), "Storage fabric"))
    for part, qty in sn5600_transceivers().items():
        rows.append((part, qty, spare(qty), "In-band"))
    allf = compute_links() + st + [r for r in inband_links() if r["media"] == MMF]
    for b, qty in fibre_by_bin(allf).items():
        rows.append((f"MMF MPO-12/APC fibre, {b} m", qty, spare(qty), "All fabrics"))
    rows += [
        ("QM9700 switch, cold spare", 16, 1, "Shared by compute and storage fabrics"),
        ("SN2201 switch, cold spare", 4, 1, "OOB"),
        ("PDU, cold spare (same model as installed)", 38, 1, "Power"),
        ("DGX power supply 3.3 kW", 186, 2, "Only if the support contract allows on-site swap"),
    ]
    return rows


# ---------------------------------------------------------------------------------------------
# CSV output
# ---------------------------------------------------------------------------------------------

LINK_FIELDS = [
    "fabric",
    "a_device",
    "a_rack",
    "a_port",
    "b_device",
    "b_rack",
    "b_port",
    "media",
    "length_m",
    "bin_m",
    "part",
]


def _write(path: Path, rows: list[dict[str, str]], fields: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def write_all(out: Path) -> list[Path]:
    written = [
        _write(out / "cable-compute.csv", compute_links(), LINK_FIELDS),
        _write(out / "cable-storage.csv", storage_links(), LINK_FIELDS),
        _write(out / "cable-inband.csv", inband_links(), LINK_FIELDS),
        _write(out / "cable-oob.csv", oob_links(), LINK_FIELDS),
        _write(out / "pdu-map.csv", pdu_map(), ["device", "rack", "psu", "pdu", "outlet", "phase", "feed"]),
        _write(out / "ip-plan.csv", ip_plan(), list(ip_plan()[0].keys())),
    ]
    elev = [
        {
            "rack": d.rack,
            "u_low": str(d.u),
            "u_high": str(d.top),
            "device": d.name,
            "role": d.role,
            "kw": f"{d.kw}",
        }
        for ds in racks().values()
        for d in ds
    ]
    written.append(
        _write(out / "rack-elevations.csv", elev, ["rack", "u_low", "u_high", "device", "role", "kw"])
    )
    return written
