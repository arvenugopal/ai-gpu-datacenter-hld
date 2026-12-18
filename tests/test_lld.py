"""Checks on the low-level design artefacts: cabling, ports and addressing."""

from __future__ import annotations

import ipaddress
from collections import Counter

import pytest

from aidc import lld, sizing


def test_ib_cable_counts_match_sizing(design):
    cluster = design.cluster("train-a")
    fab = sizing.compute_fabric(design, cluster)
    plan = lld.ib_cable_plan(design, "sin1")
    links = Counter(c["link"] for c in plan)
    assert links["node-leaf"] + links["ufm-leaf"] == fab.node_ufm_cables == 252
    assert links["leaf-spine"] == fab.leaf_spine_cables == 256


def test_no_ib_port_used_twice_and_ports_fit_radix(design):
    radix = int(design.fabric["ib_switch_radix"])
    seen: set[tuple[str, str]] = set()
    for c in lld.ib_cable_plan(design, "sin1"):
        for dev, port in ((c["a_device"], c["a_port"]), (c["b_device"], c["b_port"])):
            key = (dev, str(port))
            assert key not in seen, key
            seen.add(key)
            if "-ib" in dev:
                assert 1 <= int(port) <= radix


def test_every_node_reaches_every_rail_leaf(design):
    plan = lld.ib_cable_plan(design, "sin1")
    by_node: dict[str, set[str]] = {}
    for c in plan:
        if c["link"] == "node-leaf":
            by_node.setdefault(c["a_device"], set()).add(c["b_device"])
    assert len(by_node) == design.cluster("train-a").nodes
    assert all(len(leaves) == 8 for leaves in by_node.values())


def test_leaf_port_equals_node_number(design):
    for c in lld.ib_cable_plan(design, "sin1"):
        if c["link"] == "node-leaf":
            assert int(c["a_device"][-3:]) == c["b_port"]


@pytest.mark.parametrize("site", ["sin1", "maa1"])
def test_ips_unique_and_inside_their_subnets(design, site):
    plan = lld.plan_for(design, site)
    subnets = plan.subnets()
    columns = {
        "oob_bmc_v100": "oob-bmc",
        "oob_mgmt_v101": "oob-switch",
        "oob_facility_v102": "oob-facility",
        "inband_v200": "inband",
        "storage_v300": "storage",
        "loopback": "loopback",
    }
    seen: set[str] = set()
    for row in lld.ip_plan_rows(design, site):
        for col, net in columns.items():
            ip = row.get(col)
            if not ip:
                continue
            assert ip not in seen, (row["hostname"], ip)
            seen.add(ip)
            addr = ipaddress.ip_address(ip)
            assert addr in subnets[net], (row["hostname"], ip, net)
            assert addr not in (subnets[net].network_address, subnets[net].broadcast_address)


@pytest.mark.parametrize("site", ["sin1", "maa1"])
def test_hostnames_unique_and_rack_units_do_not_overlap(design, site):
    inv = lld.inventory(design, site)
    names = [d.hostname for d in inv]
    assert len(names) == len(set(names))
    for rack, devices in lld.racks(design, site).items():
        used: set[int] = set()
        for d in devices:
            for u in range(d.u, d.u + d.height) if d.u else ():
                assert 1 <= u <= 48, (rack, d.hostname)
                assert u not in used, (rack, d.hostname, u)
                used.add(u)


@pytest.mark.parametrize("site", ["sin1", "maa1"])
def test_eth_ports_unique_and_every_server_dual_homed(design, site):
    ports = lld.eth_port_map(design, site)
    names = [p.port for p in ports]
    assert len(names) == len(set(names))
    servers = [d.hostname for d in lld.inventory(design, site) if d.eth_index]
    attached = Counter(c["a_device"] for c in lld.eth_cable_plan(design, site))
    assert all(attached[s] == 2 for s in servers)


def test_pkeys_valid_and_unique(design):
    lines = [x for x in lld.pkey_map(design).splitlines() if x and not x.startswith("#")]
    keys = [int(x.split(",")[1], 16) for x in lines]
    assert keys and len(keys) == len(set(keys))
    assert all(0 < k < 0x7FFF for k in keys)


def test_nvue_has_one_bond_per_server(design):
    text = lld.nvue_config(design, "sin1", 1)
    bonds = {line.split()[3] for line in text.splitlines() if " bond mlag id " in line}
    servers = [d for d in lld.inventory(design, "sin1") if d.eth_index]
    assert len(bonds) == len(servers)
    assert "nv set qos roce mode lossless" in text
    assert text.rstrip().endswith("nv config apply")
