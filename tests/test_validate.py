"""The cable validator finds missing, swapped, extra and slow links."""

from __future__ import annotations

import csv

from aidc import cli, validate

IB_PLAN = "network/sin1-ib-cable-plan.csv"
ETH_PLAN = "network/sin1-eth-cable-plan.csv"


def _plan_rows(root, rel):
    lines = [x for x in (root / rel).read_text().splitlines() if not x.startswith("#")]
    return list(csv.DictReader(lines))


def _ib_dump(rows, drop=None, slow=None):
    """Build an `ibnetdiscover -p` style dump that matches the plan, with faults."""
    out = []
    for i, r in enumerate(rows):
        if r["cable_id"] == drop:
            continue
        a_dev, a_port = r["a_device"], r["a_port"]
        b_dev, b_port = r["b_device"], r["b_port"]
        speed = "2x NDR" if r["cable_id"] == slow else "4x NDR"
        if validate.is_switch(a_dev):
            a_kind, a_name = "SW", f"MF0;{a_dev}:MQM9700/U1"
        else:
            a_kind, a_name, a_port = "CA", f"{a_dev} mlx5_{i % 8}", "1"
        b_kind = "SW" if validate.is_switch(b_dev) else "CA"
        out.append(
            f"{a_kind}  {i + 1}  {a_port} 0x{i:016x} {speed} - {b_kind}  {i + 900}  {b_port} "
            f"0x{i + 5000:016x} ( '{a_name}' - '{b_dev}' )"
        )
    return "\n".join(out)


def test_clean_fabric_passes(root):
    rows = _plan_rows(root, IB_PLAN)
    expected = validate.load_plan(root / IB_PLAN)
    result = validate.compare(expected, validate.parse_ibnetdiscover(_ib_dump(rows)), "4x NDR")
    assert result.passed, result.report()
    assert result.checked == len(expected) == 252 + 256 * 2


def test_faults_are_reported(root):
    rows = _plan_rows(root, IB_PLAN)
    expected = validate.load_plan(root / IB_PLAN)
    node_link = next(r for r in rows if r["link"] == "node-leaf")
    spine_link = next(r for r in rows if r["link"] == "leaf-spine")
    dump = _ib_dump(rows, drop=spine_link["cable_id"], slow=rows[10]["cable_id"])
    dump = dump.replace(f"'{node_link['a_device']} mlx5_0'", "'sin1-dgx031 mlx5_0'", 1)
    extra = "SW 1 40 0x00000000000000aa 4x NDR - SW 2 40 0x00000000000000bb"
    dump += f"\n{extra} ( 'sin1-ibs01' - 'sin1-ibs02' )"
    result = validate.compare(expected, validate.parse_ibnetdiscover(dump), "4x NDR")
    assert not result.passed
    assert len(result.missing) == 2  # both ends of the dropped spine cable
    assert any(node_link["cable_id"] in m for m in result.miswired)
    assert any(rows[10]["cable_id"] in d for d in result.degraded)
    assert any("sin1-ibs01 port 40" in u for u in result.unexpected)


def test_lldp_csv_and_cli(root, tmp_path, capsys):
    rows = _plan_rows(root, ETH_PLAN)
    with (tmp_path / "lldp.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["device", "port", "peer_device", "peer_port"])
        for r in rows:
            for dev, port, peer, peer_port in (
                (r["a_device"], r["a_port"], r["b_device"], r["b_port"]),
                (r["b_device"], r["b_port"], r["a_device"], r["a_port"]),
            ):
                if validate.is_switch(dev):
                    w.writerow([dev, port, peer, peer_port])
    args = ["validate-cabling", str(root / ETH_PLAN), "--lldp", str(tmp_path / "lldp.csv")]
    assert cli.main(args) == 0
    assert "PASS" in capsys.readouterr().out


# --- SU1 (DGX B200) plans: cage/port numbering and rail RDMA devices ---------------------------


def _su1_dump(swap_rails_on=None):
    """`ibnetdiscover -p` lines for the SU1 compute plan, optionally with rails 1 and 2 swapped."""
    from aidc import su

    out = []
    for i, r in enumerate(su.compute_links()):
        a, b = r["a_device"], r["b_device"]
        b_port = validate.ib_port(b, r["b_port"])
        if a.startswith("dgx"):
            rdma = validate.RDMA.search(r["a_port"])[0]
            if a == swap_rails_on and rdma in ("mlx5_4", "mlx5_7"):
                rdma = "mlx5_7" if rdma == "mlx5_4" else "mlx5_4"
            a_name, a_port, kind = f"{a} {rdma}", "1", "CA"
        elif a.startswith("ufm"):
            a_name, a_port, kind = f"{a} mlx5_0", "1", "CA"
        else:
            a_name, a_port, kind = f"MF0;{a}:MQM9700/U1", validate.ib_port(a, r["a_port"]), "SW"
        out.append(
            f"{kind}  {i + 1}  {a_port} 0x{i:016x} 4x NDR - SW  {i + 900}  {b_port} "
            f"0x{i + 5000:016x} ( '{a_name}' - 'MF0;{b}:MQM9700/U1' )"
        )
    return "\n".join(out)


def test_su1_compute_plan_passes_when_cabled_as_planned(tmp_path):
    from aidc import su

    plan = tmp_path / "cable-compute.csv"
    su._write(plan, su.compute_links(), su.LINK_FIELDS)
    result = validate.compare(validate.load_plan(plan), validate.parse_ibnetdiscover(_su1_dump()), "4x NDR")
    assert result.passed, result.report()
    assert result.checked == 2 * 252 + 2 * 256 - 252  # node ends once, leaf-spine both ends


def test_su1_rail_swap_on_one_node_is_caught(tmp_path):
    from aidc import su

    plan = tmp_path / "cable-compute.csv"
    su._write(plan, su.compute_links(), su.LINK_FIELDS)
    seen = validate.parse_ibnetdiscover(_su1_dump(swap_rails_on="dgx007"))
    result = validate.compare(validate.load_plan(plan), seen)
    assert len(result.miswired) == 2
    assert all("dgx007" in m for m in result.miswired)
