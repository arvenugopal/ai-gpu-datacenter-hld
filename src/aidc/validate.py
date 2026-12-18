"""Check what the fabric reports against the cable plan.

Two inputs are supported:

* InfiniBand: the port report from `ibnetdiscover -p`, run on a node or on UFM.
  Switch node descriptions must carry the switch host name, either alone or in the
  managed-switch form "MF0;<hostname>:<model>/U1". Host ends are matched on host
  name only, because the HCA name for each rail differs by server model.
  For the SU1 plans (su1/network/cable-*.csv) a QM9700 port written "cage/port" is
  checked as its InfiniBand port number, and a DGX rail end that names its RDMA device
  (mlx5_4 and so on) is checked on that device too, so two rails swapped on the same
  node show up as miswired.
* Ethernet: a CSV of LLDP neighbours with the columns
  `device,port,peer_device,peer_port`, collected from each leaf with
  `nv show interface lldp` and flattened by the build script.

Only switch ports are checked as keys, so a host that reports nothing still shows
up as a missing link on the switch side.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

SWITCH = re.compile(r"-(ibl|ibs|ethl)\d+$|^(cl-leaf|cl-spine|st-leaf|st-spine|ib-sw|oob-sw)\d+$")
QM_CAGE = re.compile(r"^(\d+)/([12])$")
RDMA = re.compile(r"\bmlx5_\d+\b")

# SW  2  19 0x0002c90200401234 4x NDR - CA  4  1 0x0002c9030001abcd ( 'sin1-ibl01' - 'sin1-dgx001 mlx5_0' )
IBNET_LINE = re.compile(
    r"^(?:SW|CA)\s+\d+\s+(?P<port>\d+)\s+0x[0-9a-fA-F]+\s+(?P<speed>.*?)\s+-\s+"
    r"(?:SW|CA)\s+\d+\s+(?P<peer_port>\d+)\s+0x[0-9a-fA-F]+\s+"
    r"\(\s*'(?P<name>[^']*)'\s+-\s+'(?P<peer_name>[^']*)'\s*\)"
)


def is_switch(device: str) -> bool:
    return bool(SWITCH.search(device))


def ib_port(device: str, port: str) -> str:
    """QM9700 "cage/port" as the InfiniBand port number ibnetdiscover reports (1/1 = 1, 1/2 = 2)."""
    m = QM_CAGE.match(port)
    if m and device.startswith(("cl-", "st-")):
        return str(2 * (int(m[1]) - 1) + int(m[2]))
    return port


def _rdma(text: str) -> str | None:
    m = RDMA.search(text)
    return m[0] if m else None


def _host(name: str) -> str:
    """Host name from a node description.

    Handles "sin1-dgx001 mlx5_0" (host HCA) and "MF0;sin1-ibl01:MQM9700/U1" (managed switch).
    """
    name = name.strip()
    if ";" in name and ":" in name:
        return name.split(";", 1)[1].split(":", 1)[0]
    return name.split()[0] if name.split() else name


@dataclass(frozen=True)
class End:
    device: str
    port: str | None  # host end: None, or its RDMA device (mlx5_N) when the plan names one

    def matches(self, observed: End) -> bool:
        if self.device != observed.device:
            return False
        if is_switch(self.device) or self.port is not None:
            return self.port == observed.port
        return True


@dataclass
class Result:
    checked: int = 0
    ok: int = 0
    missing: list[str] = field(default_factory=list)
    miswired: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    degraded: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (self.missing or self.miswired or self.unexpected or self.degraded)

    def report(self) -> str:
        lines = [
            f"checked {self.checked} switch ports from the plan: {self.ok} ok, "
            f"{len(self.missing)} missing, {len(self.miswired)} miswired, "
            f"{len(self.unexpected)} not in plan, {len(self.degraded)} degraded"
        ]
        for title, items in (
            ("MISSING", self.missing),
            ("MISWIRED", self.miswired),
            ("NOT IN PLAN", self.unexpected),
            ("DEGRADED", self.degraded),
        ):
            lines += [f"{title}: {item}" for item in items]
        lines.append("PASS" if self.passed else "FAIL")
        return "\n".join(lines)


def load_plan(path: Path) -> dict[tuple[str, str], tuple[End, str]]:
    """Map each switch port in a cable plan to its planned peer and cable id (or a label)."""
    rows = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    expected: dict[tuple[str, str], tuple[End, str]] = {}
    for row in csv.DictReader(rows):
        a = (row["a_device"], ib_port(row["a_device"], row["a_port"]))
        b = (row["b_device"], ib_port(row["b_device"], row["b_port"]))
        label = row.get("cable_id") or f"{row['a_device']} {row['a_port']}"
        for (dev, port), (peer, peer_port) in ((a, b), (b, a)):
            if is_switch(dev):
                end = End(peer, peer_port if is_switch(peer) else _rdma(peer_port))
                expected[(dev, port)] = (end, label)
    return expected


def parse_ibnetdiscover(text: str) -> dict[tuple[str, str], tuple[End, str]]:
    """Switch port to (observed peer, speed) from `ibnetdiscover -p` output."""
    seen: dict[tuple[str, str], tuple[End, str]] = {}
    for line in text.splitlines():
        m = IBNET_LINE.match(line.strip())
        if not m:
            continue
        a_dev, b_dev = _host(m["name"]), _host(m["peer_name"])
        a_port, b_port = m["port"], m["peer_port"]
        a_rdma, b_rdma = _rdma(m["name"]), _rdma(m["peer_name"])
        ends = ((a_dev, a_port, b_dev, b_port, b_rdma), (b_dev, b_port, a_dev, a_port, a_rdma))
        for dev, port, peer, peer_port, peer_rdma in ends:
            if is_switch(dev):
                seen[(dev, port)] = (End(peer, peer_port if is_switch(peer) else peer_rdma), m["speed"])
    return seen


def parse_lldp_csv(text: str) -> dict[tuple[str, str], tuple[End, str]]:
    seen: dict[tuple[str, str], tuple[End, str]] = {}
    for row in csv.DictReader(text.splitlines()):
        dev, peer = row["device"].strip(), _host(row["peer_device"].strip())
        port = row["port"].strip()
        if is_switch(dev):
            peer_port = row["peer_port"].strip() if is_switch(peer) else None
            seen[(dev, port)] = (End(peer, peer_port), "")
    return seen


def compare(
    expected: dict[tuple[str, str], tuple[End, str]],
    seen: dict[tuple[str, str], tuple[End, str]],
    speed: str | None = None,
) -> Result:
    """Compare planned and observed switch ports. `speed` is the expected IB speed text."""
    result = Result()
    for key in sorted(expected):
        planned, cable = expected[key]
        result.checked += 1
        where = f"{key[0]} port {key[1]} ({cable})"
        if key not in seen:
            result.missing.append(f"{where}: expected {_fmt(planned)}, nothing seen")
            continue
        observed, observed_speed = seen[key]
        if not planned.matches(observed):
            result.miswired.append(f"{where}: expected {_fmt(planned)}, saw {_fmt(observed)}")
            continue
        if speed and observed_speed and observed_speed.split() != speed.split():
            result.degraded.append(f"{where}: running at {observed_speed}, expected {speed}")
            continue
        result.ok += 1
    for key in sorted(set(seen) - set(expected)):
        result.unexpected.append(f"{key[0]} port {key[1]}: saw {_fmt(seen[key][0])}")
    return result


def _fmt(end: End) -> str:
    return end.device if end.port is None else f"{end.device} port {end.port}"
