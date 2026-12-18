"""Sizing calculations. Every number in the HLD's sizing section comes from here."""

from __future__ import annotations

import math
from dataclasses import dataclass

from aidc.config import Cluster, Design, Site

SECONDS_PER_DAY = 86_400
HOURS_PER_YEAR = 8_760


# --------------------------------------------------------------------------- training


@dataclass(frozen=True)
class TrainingEstimate:
    total_flops: float
    gpus: int
    sustained_flops: float
    days: float
    deadline_days: float
    checkpoint_tb: float
    checkpoint_write_gbps: float
    tier1_write_gbps: float

    @property
    def meets_deadline(self) -> bool:
        return self.days <= self.deadline_days

    @property
    def checkpoint_fits_storage(self) -> bool:
        return self.checkpoint_write_gbps <= self.tier1_write_gbps


def training_estimate(design: Design, cluster_name: str = "train-a") -> TrainingEstimate:
    run = design.workloads["training"]["reference_run"]
    ckpt = design.workloads["training"]["checkpoint"]
    cluster = design.cluster(cluster_name)
    params = run["params_billion"] * 1e9
    tokens = run["tokens_billion"] * 1e9
    # Dense transformer training needs about 6 FLOPs per parameter per token
    # (2 forward, 4 backward).
    total = 6 * params * tokens
    per_gpu = cluster.platform.bf16_dense_tflops_per_gpu * 1e12
    sustained = cluster.gpus * per_gpu * run["mfu"]
    days = total / sustained / SECONDS_PER_DAY
    ckpt_bytes = params * ckpt["bytes_per_param"]
    site = design.sites[cluster.site]
    return TrainingEstimate(
        total_flops=total,
        gpus=cluster.gpus,
        sustained_flops=sustained,
        days=days,
        deadline_days=run["deadline_days"],
        checkpoint_tb=ckpt_bytes / 1e12,
        checkpoint_write_gbps=ckpt_bytes / 1e9 / ckpt["target_write_seconds"],
        tier1_write_gbps=site.storage.tier1_write_gbps,
    )


# --------------------------------------------------------------------------- fabric


@dataclass(frozen=True)
class ComputeFabric:
    su_installed: int
    su_planned: int
    nodes: int
    leaves: int
    spines: int
    spine_ports_used_at_plan: int
    leaf_spine_cables: int
    node_ufm_cables: int
    radix: int

    @property
    def spine_fits_radix(self) -> bool:
        return self.spine_ports_used_at_plan <= self.radix

    @property
    def switches(self) -> int:
        return self.leaves + self.spines


def compute_fabric(design: Design, cluster: Cluster) -> ComputeFabric:
    """Rail-optimised, non-blocking fat tree as in NVIDIA's DGX SuperPOD RA.

    Each SU has one leaf per rail (8 rails). Half of each leaf's ports go down to
    nodes, half go up to spines. Spines are sized for the planned SU count so a
    later SU only adds leaves and cables (ADR-0003).
    """
    radix = int(design.fabric["ib_switch_radix"])
    rails = cluster.platform.compute_nics
    leaves = rails * cluster.scalable_units_installed
    spines_per_su = rails // 2
    spines = spines_per_su * cluster.scalable_units_planned
    uplinks_per_leaf = radix // 2
    leaves_at_plan = rails * cluster.scalable_units_planned
    return ComputeFabric(
        su_installed=cluster.scalable_units_installed,
        su_planned=cluster.scalable_units_planned,
        nodes=cluster.nodes,
        leaves=leaves,
        spines=spines,
        spine_ports_used_at_plan=leaves_at_plan * uplinks_per_leaf // spines,
        leaf_spine_cables=leaves * uplinks_per_leaf,
        node_ufm_cables=cluster.nodes * rails
        + int(design.fabric["ufm_cables_per_su"]) * cluster.scalable_units_installed,
        radix=radix,
    )


def ethernet_switches(design: Design, site: Site) -> tuple[int, int]:
    """Converged storage + in-band Ethernet: (leaves, spines). Leaves always in pairs."""
    ports = sum(c.nodes * c.platform.storage_inband_ports for c in site.clusters)
    downlinks = int(design.fabric["eth_leaf_downlinks"])
    leaves = max(2, 2 * math.ceil(ports / (2 * downlinks)))
    spines = 2 if leaves > 2 else 0
    return leaves, spines


# --------------------------------------------------------------------------- inference


@dataclass(frozen=True)
class InferenceEstimate:
    site: str
    gpus_needed: int
    nodes_needed: int
    full_gpu_nodes: int
    mig_nodes: int

    @property
    def sufficient(self) -> bool:
        return self.full_gpu_nodes >= self.nodes_needed


def inference_estimate(design: Design, site_name: str) -> InferenceEstimate:
    spec = design.workloads["inference"][site_name]
    site = design.sites[site_name]
    cluster = next(c for c in site.clusters if c.role == "inference")
    demand = spec["peak_output_tokens_per_s"] * (1 + spec["headroom"])
    gpus = math.ceil(demand / spec["tokens_per_s_per_gpu"])
    nodes = math.ceil(gpus / cluster.platform.gpus_per_node) + spec["redundancy_nodes"]
    return InferenceEstimate(
        site=site_name,
        gpus_needed=gpus,
        nodes_needed=nodes,
        full_gpu_nodes=cluster.nodes - cluster.mig_nodes,
        mig_nodes=cluster.mig_nodes,
    )


def model_fits_node(design: Design, site_name: str) -> bool:
    spec = design.workloads["inference"][site_name]
    cluster = next(c for c in design.sites[site_name].clusters if c.role == "inference")
    weights_gb = spec["model_params_billion"] * spec["bytes_per_param"]
    node_gb = cluster.platform.gpu_memory_gb * cluster.platform.gpus_per_node
    # Leave at least half the node's memory for KV cache and activations.
    return weights_gb <= node_gb * 0.5


# --------------------------------------------------------------------------- power and racks


@dataclass(frozen=True)
class SitePower:
    site: str
    compute_kw: float
    network_kw: float
    storage_kw: float
    management_kw: float
    racks: int
    pue: float
    budget_kw: float

    @property
    def it_kw(self) -> float:
        return self.compute_kw + self.network_kw + self.storage_kw + self.management_kw

    @property
    def facility_kw(self) -> float:
        return self.it_kw * self.pue

    @property
    def within_budget(self) -> bool:
        return self.facility_kw <= self.budget_kw


def _cluster_nodes(design: Design, cluster: Cluster, planned: bool) -> int:
    if cluster.role == "training" and planned:
        per_su = int(design.fabric["nodes_per_su"])
        return cluster.scalable_units_planned * per_su - int(design.fabric["ufm_slots_per_su"])
    return cluster.nodes


def site_power(design: Design, site_name: str, planned: bool = False) -> SitePower:
    site = design.sites[site_name]
    switch_kw = float(design.fabric["switch_power_kw"])
    compute_kw = 0.0
    ib_switches = 0
    racks = 0
    for cluster in site.clusters:
        nodes = _cluster_nodes(design, cluster, planned)
        compute_kw += nodes * cluster.platform.max_power_kw
        racks += math.ceil(nodes / cluster.nodes_per_rack)
        if cluster.role == "training":
            fabric = compute_fabric(design, cluster)
            leaves = cluster.platform.compute_nics * (
                cluster.scalable_units_planned if planned else cluster.scalable_units_installed
            )
            ib_switches += leaves + fabric.spines
    eth_leaves, eth_spines = ethernet_switches(design, site)
    network_kw = (ib_switches + eth_leaves + eth_spines) * switch_kw
    network_kw += racks * float(design.fabric["oob_switch_power_kw"])
    return SitePower(
        site=site_name,
        compute_kw=compute_kw,
        network_kw=network_kw,
        storage_kw=site.storage.tier1_power_kw + site.storage.object_power_kw,
        management_kw=site.management_power_kw,
        racks=racks,
        pue=site.pue,
        budget_kw=site.power_budget_kw,
    )


def rack_density_ok(design: Design) -> list[str]:
    problems = []
    for site in design.sites.values():
        for cluster in site.clusters:
            kw = cluster.nodes_per_rack * cluster.platform.max_power_kw
            if kw > site.rack_max_kw:
                problems.append(f"{cluster.name}: {kw:.1f} kW per rack exceeds {site.rack_max_kw:.0f} kW")
    return problems


# --------------------------------------------------------------------------- cost


@dataclass(frozen=True)
class SiteCost:
    site: str
    compute_capex: float
    network_capex: float
    storage_capex: float
    annual_power: float
    annual_support: float
    gpus: int
    years: int
    utilisation: float

    @property
    def capex(self) -> float:
        return self.compute_capex + self.network_capex + self.storage_capex

    @property
    def annual_cost(self) -> float:
        return self.capex / self.years + self.annual_power + self.annual_support

    @property
    def cost_per_gpu_hour(self) -> float:
        return self.annual_cost / (self.gpus * HOURS_PER_YEAR * self.utilisation)


def site_cost(design: Design, site_name: str) -> SiteCost:
    cost = design.cost
    site = design.sites[site_name]
    compute = sum(c.nodes * cost["node_price"][c.platform.name] for c in site.clusters)
    network = compute * cost["network_share_of_compute"]
    storage = (
        site.storage.tier1_usable_pb * cost["storage_price_per_pb_tier1"]
        + site.storage.object_usable_pb * cost["storage_price_per_pb_object"]
    )
    power = site_power(design, site_name)
    annual_power = power.facility_kw * HOURS_PER_YEAR * cost["electricity_per_kwh"]
    capex = compute + network + storage
    return SiteCost(
        site=site_name,
        compute_capex=compute,
        network_capex=network,
        storage_capex=storage,
        annual_power=annual_power,
        annual_support=capex * cost["support_share_per_year"],
        gpus=sum(c.gpus for c in site.clusters),
        years=int(cost["amortisation_years"]),
        utilisation=float(cost["target_utilisation"]),
    )


# --------------------------------------------------------------------------- checks


def design_checks(design: Design) -> list[tuple[str, bool, str]]:
    """Return (name, passed, detail) for every design rule."""
    results: list[tuple[str, bool, str]] = []
    train = training_estimate(design)
    results.append(
        (
            "training run meets deadline",
            train.meets_deadline,
            f"{train.days:.1f} days vs {train.deadline_days} day deadline",
        )
    )
    results.append(
        (
            "checkpoint write fits tier-1 storage",
            train.checkpoint_fits_storage,
            f"{train.checkpoint_write_gbps:.1f} GB/s needed vs {train.tier1_write_gbps:.0f} GB/s",
        )
    )
    for cluster in design.clusters():
        if cluster.role != "training":
            continue
        fabric = compute_fabric(design, cluster)
        results.append(
            (
                f"{cluster.name} spine ports fit switch radix at planned size",
                fabric.spine_fits_radix,
                f"{fabric.spine_ports_used_at_plan} of {fabric.radix} ports per spine",
            )
        )
    for site_name in design.workloads["inference"]:
        inf = inference_estimate(design, site_name)
        results.append(
            (
                f"{site_name} inference capacity covers peak with N+1",
                inf.sufficient,
                f"{inf.full_gpu_nodes} full-GPU nodes vs {inf.nodes_needed} needed",
            )
        )
        results.append(
            (
                f"{site_name} model fits one node with KV-cache headroom",
                model_fits_node(design, site_name),
                "weights use at most half of node GPU memory",
            )
        )
    for site_name in design.sites:
        power = site_power(design, site_name)
        results.append(
            (
                f"{site_name} facility power within budget (installed)",
                power.within_budget,
                f"{power.facility_kw:.0f} kW vs {power.budget_kw:.0f} kW",
            )
        )
    problems = rack_density_ok(design)
    results.append(("rack density within cooling rating", not problems, "; ".join(problems) or "ok"))
    return results
