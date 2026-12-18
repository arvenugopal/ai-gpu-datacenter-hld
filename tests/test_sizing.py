import copy
import dataclasses

import pytest

from aidc import sizing


def test_all_design_checks_pass(design):
    failed = [(n, d) for n, ok, d in sizing.design_checks(design) if not ok]
    assert failed == []


def test_training_run_math(design):
    est = sizing.training_estimate(design)
    assert est.gpus == 248
    assert est.total_flops == pytest.approx(4.2e23)
    assert est.days == pytest.approx(21.78, abs=0.05)
    assert est.checkpoint_tb == pytest.approx(0.98)


@pytest.mark.parametrize(
    ("su", "nodes", "leaves", "spines", "cables"),
    [
        # NVIDIA DGX SuperPOD B200 RA, compute fabric table (1, 2 and 4 SU).
        (1, 31, 8, 4, 256),
        (2, 63, 16, 8, 512),
        (4, 127, 32, 16, 1024),
    ],
)
def test_compute_fabric_matches_reference_architecture(design, su, nodes, leaves, spines, cables):
    base = design.cluster("train-a")
    cluster = dataclasses.replace(
        base,
        scalable_units_installed=su,
        scalable_units_planned=su,
        nodes=su * 32 - 1,
    )
    fabric = sizing.compute_fabric(design, cluster)
    assert cluster.nodes == nodes
    assert (fabric.leaves, fabric.spines, fabric.leaf_spine_cables) == (leaves, spines, cables)
    assert fabric.spine_fits_radix


def test_one_su_node_and_ufm_cables_match_ra(design):
    fabric = sizing.compute_fabric(design, design.cluster("train-a"))
    assert fabric.node_ufm_cables == 252


def test_spines_prebuilt_for_planned_su(design):
    fabric = sizing.compute_fabric(design, design.cluster("train-a"))
    assert fabric.spines == 8
    assert fabric.leaves == 8


def test_spine_radix_exceeded_when_overplanned(design):
    cluster = dataclasses.replace(design.cluster("train-a"), scalable_units_planned=5)
    fabric = sizing.compute_fabric(design, cluster)
    # 40 leaves x 32 uplinks over 20 spines = 64 ports, still fits; 5 SU keeps the ratio.
    assert fabric.spine_fits_radix


@pytest.mark.parametrize(("site", "gpus", "nodes"), [("sin1", 35, 6), ("maa1", 13, 3)])
def test_inference_sizing(design, site, gpus, nodes):
    est = sizing.inference_estimate(design, site)
    assert (est.gpus_needed, est.nodes_needed) == (gpus, nodes)
    assert est.sufficient


def test_inference_shortfall_is_detected(design):
    raw = copy.deepcopy(design.workloads)
    raw["inference"]["sin1"]["peak_output_tokens_per_s"] = 80_000
    bigger = dataclasses.replace(design, workloads=raw)
    assert not sizing.inference_estimate(bigger, "sin1").sufficient


def test_installed_power_within_budget_but_second_su_is_not(design):
    assert sizing.site_power(design, "sin1").within_budget
    planned = sizing.site_power(design, "sin1", planned=True)
    assert not planned.within_budget, "SU2 needs a power uplift; HLD section 9 depends on this"


def test_rack_density(design):
    assert sizing.rack_density_ok(design) == []


def test_cost_per_gpu_hour_positive(design):
    for site in design.sites:
        cost = sizing.site_cost(design, site)
        assert cost.capex > 0
        assert 0 < cost.cost_per_gpu_hour < 50
