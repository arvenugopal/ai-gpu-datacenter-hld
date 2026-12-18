"""Load and validate the design configuration (config/sites.yaml)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "sites.yaml"


class ConfigError(ValueError):
    """Raised when the design configuration is inconsistent."""


@dataclass(frozen=True)
class Platform:
    name: str
    gpus_per_node: int
    gpu_model: str
    gpu_memory_gb: float
    bf16_dense_tflops_per_gpu: float
    fp8_dense_tflops_per_gpu: float
    nvlink_tbps_per_gpu: float
    compute_nics: int
    compute_nic_gbps: int
    storage_inband_ports: int
    max_power_kw: float
    rack_units: int
    cpu_sockets: int
    cores_per_socket: int
    threads_per_core: int
    memory_gb: int


@dataclass(frozen=True)
class Cluster:
    name: str
    site: str
    role: str
    scheduler: str
    platform: Platform
    nodes_per_rack: int
    node_prefix: str
    nodes: int
    mig_nodes: int = 0
    scalable_units_installed: int = 0
    scalable_units_planned: int = 0

    @property
    def gpus(self) -> int:
        return self.nodes * self.platform.gpus_per_node


@dataclass(frozen=True)
class Storage:
    tier1_usable_pb: float
    tier1_read_gbps: float
    tier1_write_gbps: float
    tier1_power_kw: float
    object_usable_pb: float
    object_power_kw: float


@dataclass(frozen=True)
class Site:
    name: str
    country: str
    city: str
    power_budget_kw: float
    pue: float
    rack_max_kw: float
    clusters: tuple[Cluster, ...]
    storage: Storage
    management_power_kw: float


@dataclass(frozen=True)
class Design:
    raw: dict[str, Any]
    platforms: dict[str, Platform]
    sites: dict[str, Site]
    fabric: dict[str, Any]
    workloads: dict[str, Any]
    cost: dict[str, Any]
    program: dict[str, Any] = field(default_factory=dict)

    def cluster(self, name: str) -> Cluster:
        for site in self.sites.values():
            for cluster in site.clusters:
                if cluster.name == name:
                    return cluster
        raise KeyError(name)

    def clusters(self) -> list[Cluster]:
        return [c for s in self.sites.values() for c in s.clusters]


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        raise ConfigError(f"missing '{key}' in {where}")
    return mapping[key]


def _training_nodes(spec: dict[str, Any], fabric: dict[str, Any], where: str) -> int:
    su = int(_require(spec, "scalable_units_installed", where))
    planned = int(_require(spec, "scalable_units_planned", where))
    if su < 1:
        raise ConfigError(f"{where}: scalable_units_installed must be at least 1")
    if planned < su:
        raise ConfigError(f"{where}: scalable_units_planned ({planned}) < installed ({su})")
    per_su = int(fabric["nodes_per_su"])
    ufm = int(fabric["ufm_slots_per_su"])
    # NVIDIA's RA removes one node from the first SU only (UFM ports), e.g. 31, 63, 95, 127.
    return su * per_su - ufm


def load(path: Path | str = DEFAULT_CONFIG) -> Design:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError("configuration root must be a mapping")

    platforms: dict[str, Platform] = {}
    for name, spec in _require(data, "platforms", "root").items():
        platforms[name] = Platform(name=name, **spec)

    fabric = _require(data, "fabric_defaults", "root")
    sites: dict[str, Site] = {}
    for site_name, site_spec in _require(data, "sites", "root").items():
        clusters = []
        for cname, cspec in _require(site_spec, "clusters", f"sites.{site_name}").items():
            where = f"sites.{site_name}.clusters.{cname}"
            pname = _require(cspec, "platform", where)
            if pname not in platforms:
                raise ConfigError(f"{where}: unknown platform '{pname}'")
            role = _require(cspec, "role", where)
            if role == "training":
                nodes = _training_nodes(cspec, fabric, where)
            elif role == "inference":
                nodes = int(_require(cspec, "nodes", where))
            else:
                raise ConfigError(f"{where}: role must be training or inference, got '{role}'")
            mig_nodes = int(cspec.get("mig_nodes", 0))
            if mig_nodes > nodes:
                raise ConfigError(f"{where}: mig_nodes ({mig_nodes}) exceeds nodes ({nodes})")
            clusters.append(
                Cluster(
                    name=cname,
                    site=site_name,
                    role=role,
                    scheduler=_require(cspec, "scheduler", where),
                    platform=platforms[pname],
                    nodes_per_rack=int(_require(cspec, "nodes_per_rack", where)),
                    node_prefix=_require(cspec, "node_prefix", where),
                    nodes=nodes,
                    mig_nodes=mig_nodes,
                    scalable_units_installed=int(cspec.get("scalable_units_installed", 0)),
                    scalable_units_planned=int(cspec.get("scalable_units_planned", 0)),
                )
            )
        sites[site_name] = Site(
            name=site_name,
            country=site_spec["country"],
            city=site_spec["city"],
            power_budget_kw=float(site_spec["power_budget_kw"]),
            pue=float(site_spec["pue"]),
            rack_max_kw=float(site_spec["rack_max_kw"]),
            clusters=tuple(clusters),
            storage=Storage(**site_spec["storage"]),
            management_power_kw=float(site_spec["management_power_kw"]),
        )

    return Design(
        raw=data,
        platforms=platforms,
        sites=sites,
        fabric=fabric,
        workloads=_require(data, "workloads", "root"),
        cost=_require(data, "cost", "root"),
        program=data.get("program", {}),
    )
