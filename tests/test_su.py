"""Checks on the LLD for one DGX B200 scalable unit (aidc.su)."""

from __future__ import annotations

from collections import Counter

from aidc import evalgate, su


def test_counts_match_reference_architecture():
    links = su.compute_links()
    node = [r for r in links if r["b_device"].startswith("cl-leaf")]
    spine = [r for r in links if r["b_device"].startswith("cl-spine")]
    assert len(node) == 252  # RA Table 4, 1 SU: compute and UFM
    assert len(spine) == 256  # RA Table 4, 1 SU: leaf to spine


def test_rail_k_lands_on_leaf_k():
    for r in su.compute_links():
        if r["a_device"].startswith("dgx"):
            rail = int(r["a_port"].split("rail ")[1].rstrip(")"))
            assert r["b_device"] == f"cl-leaf{rail:02d}"


def test_no_switch_port_used_twice():
    rows = su.compute_links() + su.storage_links() + su.inband_links() + su.oob_links()
    ends = Counter()
    for r in rows:
        ends[(r["a_device"], r["a_port"])] += 1
        ends[(r["b_device"], r["b_port"])] += 1
    assert [k for k, v in ends.items() if v > 1] == []


def test_switch_ports_within_hardware():
    for r in su.compute_links() + su.storage_links():
        for side in ("a", "b"):
            dev, port = r[f"{side}_device"], r[f"{side}_port"]
            if dev.startswith(("cl-", "st-")):
                cage, half = (int(x) for x in port.split("/"))
                assert 1 <= cage <= 32 and half in (1, 2)
    oob = Counter(r["b_device"] for r in su.oob_links())
    assert max(oob.values()) <= su.SN2201_PORTS


def test_leaf_is_non_blocking_and_storage_ratio():
    links = su.compute_links()
    for leaf in range(1, 9):
        name = f"cl-leaf{leaf:02d}"
        down = sum(1 for r in links if r["b_device"] == name)
        up = sum(1 for r in links if r["a_device"] == name)
        assert up == 32 and down <= up
    st = su.storage_links()
    for leaf in ("st-leaf01", "st-leaf02"):
        assert sum(1 for r in st if r["b_device"] == leaf) == 31
        assert sum(1 for r in st if r["a_device"] == leaf) == 24


def test_racks_power_and_space():
    assert su.u_clashes() == []
    kw = su.rack_kw()
    assert len(kw) == 19
    assert abs(sum(kw.values()) - 496.4) < 0.1  # HLD section 6
    assert max(kw.values()) <= 30  # facility limit per rack (R7)
    for r, ds in su.racks().items():
        assert all(d.u >= 1 and d.top <= 42 for d in ds), r


def test_one_pdu_carries_the_rack():
    # 2N: either PDU alone must carry the whole rack at 80% continuous load
    assert su.pdu_kw_capacity(63) >= max(su.rack_kw().values())
    assert su.pdu_kw_capacity(32) < 28.6
    feeds = Counter((r["device"], r["feed"]) for r in su.pdu_map())
    assert set(feeds.values()) == {3}  # three PSUs on each feed, one per phase
    phases = Counter((r["device"], r["phase"]) for r in su.pdu_map())
    assert set(phases.values()) == {2}


def test_fibre_runs_fit_a_bin():
    for r in su.compute_links() + su.storage_links():
        assert float(r["length_m"]) <= int(r["bin_m"])


def test_optics_counts():
    opt = su.compute_optics()
    assert opt["980-9I51A-00NS00 DGX twin-port, flat top"] == 124
    switch_side = sum(v for k, v in opt.items() if "finned" in k)
    assert switch_side == 384  # 128 leaf down (half-used cages count), 128 leaf up, 128 spine


def test_ip_plan_unique_and_inside_site_block():
    rows = su.ip_plan()
    for col in ("bmc", "inband", "k8s", "services", "objstore"):
        vals = [r[col] for r in rows if r[col]]
        assert len(vals) == len(set(vals)), col
    import ipaddress

    for _n, _v, cidr, _p in su.NETWORKS:
        assert ipaddress.ip_network(cidr).subnet_of(su.SITE_BLOCK)


def test_eval_gate():
    serving = {
        "mmlu": {"value": 0.80, "stderr": 0.01},
        "gsm8k": {"value": 0.70, "stderr": 0.02},
        "domain": {"value": 0.9},
    }
    ok = {
        "mmlu": {"value": 0.795, "stderr": 0.01},
        "gsm8k": {"value": 0.72, "stderr": 0.02},
        "domain": {"value": 0.9},
    }
    assert evalgate.decide(serving, ok, ["mmlu", "gsm8k"], ["domain"]).passed
    worse_domain = dict(ok, domain={"value": 0.89})
    assert not evalgate.decide(serving, worse_domain, ["mmlu", "gsm8k"], ["domain"]).passed
    big_drop = dict(ok, mmlu={"value": 0.75, "stderr": 0.01})
    assert not evalgate.decide(serving, big_drop, ["mmlu", "gsm8k"], ["domain"]).passed
    missing = {k: v for k, v in ok.items() if k != "gsm8k"}
    assert not evalgate.decide(serving, missing, ["mmlu", "gsm8k"], ["domain"]).passed


def test_service_nodes_have_vip_vlan_addresses():
    rows = {r["host"]: r for r in su.ip_plan()}
    assert [rows[f"svc0{i}"]["services"] for i in (1, 2, 3)] == [
        "10.40.16.121",
        "10.40.16.122",
        "10.40.16.123",
    ]
    assert rows["obj01"]["objstore"] == "10.40.17.131"
