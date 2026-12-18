"""Device configs for SU1 (aidc.suconfig): committed files match the model, and the model
choices that LLD v1.1 corrected stay corrected."""

from __future__ import annotations

import re
from pathlib import Path

from aidc import su, suconfig

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ROOT / "su1" / "configs"


def test_committed_configs_match_the_model():
    for rel, text in suconfig.files().items():
        path = CONFIGS / rel
        assert path.exists(), f"missing {rel}: run tools/build_lld.py"
        assert path.read_text(encoding="utf-8") == text, f"{rel} is stale: run tools/build_lld.py"


def test_every_host_bond_is_on_a_port_the_cabling_has():
    for sw in ("ib-sw01", "ib-sw02"):
        cabled = {(r["a_device"], r["b_port"]) for r in su.inband_links() if r["b_device"] == sw}
        for _mid, host, port in suconfig.inband_bonds(sw):
            assert (host, port) in cabled


def test_mlag_ids_match_on_both_switches():
    a = [(m, h) for m, h, _p in suconfig.inband_bonds("ib-sw01")]
    b = [(m, h) for m, h, _p in suconfig.inband_bonds("ib-sw02")]
    assert a == b
    assert len({m for m, _h in a}) == len(a)


def test_inference_nodes_carry_the_kubernetes_vlan_and_training_nodes_do_not():
    for n in range(1, su.DGX_COUNT + 1):
        untagged, tagged = suconfig.host_vlans(su.dgx_name(n))
        assert untagged == 20  # PXE on the native VLAN
        assert (30 in tagged) == (su.dgx_role(n) == "infer")


def test_no_8x_breakout_uses_the_cage_above_it():
    eight = {lo for (lo, _hi), _u, bo, _p in su.SN5600_PLAN if bo == "8x100G"}
    used = {int(re.match(r"swp(\d+)", r["b_port"]).group(1)) for r in su.inband_links()}
    for cage in eight:
        assert cage % 2 == 1
        assert cage + 1 not in used


def test_subnet_manager_only_on_the_storage_spines():
    for name in suconfig.QM_SWITCHES:
        text = suconfig.qm9700(name)
        if name.startswith("st-spine"):
            assert "\nib sm\n" in text
        else:
            assert "\nno ib sm\n" in text


def test_nodes_are_full_members_of_the_compute_default_partition():
    compute = su.PKEYS[0]
    assert compute[0] == "0x7fff" and "full member" in compute[2]


def test_storage_ports_have_separate_subnets():
    nets = list(su.IPOIB_STORAGE.values())
    assert len(set(nets)) == 2


def test_rail_ports_follow_the_dgx_b200_guide():
    # Rail k is GPU k-1; port and RDMA device per the DGX B200 user guide.
    names = {rail: (osfp, rdma) for rail, _g, osfp, _i, rdma in su.DGX_RAIL_PORTS}
    assert names[1] == ("OSFP4P2", "mlx5_4")
    assert names[8] == ("OSFP1P1", "mlx5_15")
    assert [g for _r, g, *_ in su.DGX_RAIL_PORTS] == list(range(8))


def test_switch_mgmt_addresses_do_not_clash_with_heads_or_gateways():
    sw = [r["bmc"] for r in su.ip_plan() if r["host"].startswith(("cl-", "st-", "ib-sw", "oob-sw"))]
    heads = suconfig.head_switch_mgmt()
    reserved = {str(suconfig.ip("oob-switch", i)) for i in (1, 2, 3)}
    assert len(set(sw)) == len(sw)
    assert not (set(sw) & set(heads)) and not (set(sw) & reserved)
