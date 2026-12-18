# AI GPU Data Center: High-Level Design and Reference Build

A production-grade reference design for a sovereign AI cloud: a 248-GPU NVIDIA DGX B200 training
pod and inference clusters in Singapore and Chennai. It covers the full stack from rack power and
the InfiniBand fabric up to Slurm, the Kubernetes GPU Operator, MIG and day-2 operations.

Nothing here is deployed. Hardware facts come from public NVIDIA documentation
([docs/sources.md](docs/sources.md)); prices and some facility values are marked assumptions.

## What is in it

| Path | Contents |
|---|---|
| [docs/HLD.md](docs/HLD.md) | The high-level design: requirements, sizing, compute, fabrics, storage, power and cooling, scheduling, MIG, observability, security, DR, operations, cost, risks |
| [docs/adr](docs/adr) | Seven architecture decision records |
| [docs/runbooks](docs/runbooks) | XID errors, IB link flap, node drain and RMA, MIG reconfigure, checkpoint restore, firmware upgrade |
| [docs/generated/sizing-report.md](docs/generated/sizing-report.md) | Every number in the HLD, computed from the config |
| [config/sites.yaml](config/sites.yaml) | Single source of truth for sites, clusters, workloads and prices |
| [src/aidc](src/aidc) | Sizing model and generator for the report, Slurm files and diagrams |
| [slurm](slurm) | slurm.conf, generated node and topology files, DCGM and IB health prolog/epilog, job templates |
| [kubernetes](kubernetes) | GPU Operator (MIG mixed), Network Operator, Kueue quotas, DCGM alerts, tenant isolation, inference example |
| [terraform](terraform) | Module that installs the GPU platform with pinned charts; one environment per site |

## Diagrams

![Compute fabric](docs/diagrams/compute-fabric.svg)

![SIN1 rack row](docs/diagrams/sin1-rack-row.svg)

## Key results

- The 70B, 1T-token reference run takes **21.8 days** on 248 B200 GPUs at 40% MFU.
- The compute fabric matches NVIDIA's published counts: 31 nodes, 8 leaves, 256 leaf-spine
  cables per SU. Spines are built for two SUs on day 1 so growth needs no recabling.
- SIN1 draws **931 kW** of its 1.2 MW contract. A second SU would need **1.57 MW**, so the design
  flags a power uplift or a liquid-cooled SU2 before that order.
- Inference needs 6 full-GPU nodes in SIN1 and 3 in MAA1, each including one spare, plus MIG pools.

## Skill areas covered

| Area | Where |
|---|---|
| NVIDIA GPU architecture, NVLink and NVSwitch | HLD 6.1, ADR-0001 |
| InfiniBand and RDMA | HLD 7.1, ADR-0002, ADR-0003, `slurm/prolog.d/20-ib-links.sh` |
| MIG partitioning | HLD 11, ADR-0005, `kubernetes/gpu-operator/mig-parted-config.yaml` |
| CUDA and the GPU software stack | HLD 6.3 |
| Kubernetes GPU Operator | HLD 10.2, `kubernetes/`, `terraform/` |
| Slurm | HLD 10.1, `slurm/` |
| AI infrastructure operations | HLD 12 and 15, `docs/runbooks/`, `kubernetes/monitoring/` |
| AI data center design and deployment | HLD 5, 7, 8, 9, ADR-0006 |
| Training and inference platforms | HLD 1, 10, 14, ADR-0004, ADR-0007 |

## Use it

```bash
python -m pip install -e ".[dev]"
aidc check          # design rules: deadline, storage, fabric radix, capacity, power, rack density
aidc gen            # regenerate the sizing report, Slurm node/topology files and diagrams
aidc verify         # fail if generated files are out of date
pytest
```

Change `config/sites.yaml` (for example `scalable_units_installed: 2`), run `aidc gen`, and the
report, Slurm topology and diagrams follow.

## Checks in CI

Lint and tests (ruff, pytest), YAML lint, drift check of generated files, Terraform format and
validate for each site, Kubernetes manifest schema validation (kubeconform), and shellcheck on
the Slurm scripts.

## Licence

MIT. See [LICENSE](LICENSE).
