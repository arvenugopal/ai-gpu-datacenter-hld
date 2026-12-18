# Kestrel Sovereign AI Cloud: Design Pack

| Document control | |
|---|---|
| Pack | KSA-DES Phase 1 design pack |
| Version | 1.0 |
| Status | Production-grade reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |

Kestrel is a fictional sovereign AI cloud with a 248-GPU training pod in Singapore (SIN1) and
inference clusters in Singapore and Chennai (MAA1). This pack takes it from business need to
day-2 operations. Every number, cable, address and config line comes from one file,
`config/sites.yaml`, and CI fails if any generated artefact drifts from it.

![Figure 1. Kestrel design pack](figures/pack-01-document-map.svg)

*Figure 1. The documents and the generated artefacts behind them*

## 1. Document register

*Table 1. Documents*

| ID | Document | What it answers | Read it if you are |
|---|---|---|---|
| KSA-DES-001 | [Business case and requirements](01-business-case-and-requirements.md) | Why build it, for whom, at what cost, and what it must do | Sponsor, finance, sales |
| KSA-DES-002 | [High-level design](HLD.md) | What the platform is, how it is sized and why each choice was made | Architect, reviewer |
| KSA-DES-003 | [Low-level design](LLD.md) | Exactly where every device, cable, address and config goes | Build and network engineers |
| KSA-DES-004 | [Build and cutover plan](04-build-and-cutover.md) | In what order to build it, how to prove each step, how to move tenants on | Project manager, build team |
| KSA-DES-005 | [Test and acceptance plan](05-test-and-acceptance.md) | How to prove every requirement before go-live | Test lead, security, tenants |
| KSA-DES-006 | [Operations guide](06-operations.md) | How to run it: SLOs, on-call, change, runbooks | Operations team |

Supporting documents: [architecture decision records](adr/) (ADR-0001 to ADR-0008),
[runbooks](runbooks/), [sources](sources.md).

## 2. Figures

*Table 2. Figures*

| Figure | Shows | Used in |
|---|---|---|
| [hld-01](figures/hld-01-solution-context.svg) | Solution context | HLD |
| [hld-02](figures/hld-02-logical-architecture.svg) | Logical architecture | HLD |
| [hld-03](figures/hld-03-compute-fabric.svg) | Rail-optimised IB compute fabric | HLD |
| [hld-04](figures/hld-04-node-networks.svg) | Networks attached to each node | HLD |
| [hld-05](figures/hld-05-software-stack.svg) | Software stack | HLD |
| [hld-06](figures/hld-06-training-sizing.svg) | Training sizing | HLD |
| [hld-07](figures/hld-07-power-budget.svg) | Power budget per site | HLD |
| [hld-08](figures/hld-08-residency-dr.svg) | Data residency and DR | HLD |
| [hld-09](figures/hld-09-observability.svg) | Observability and automated response | HLD, operations |
| [hld-10](figures/hld-10-security-zones.svg) | Security zones | HLD |
| [lld-01](figures/lld-01-floor-plan.svg) | SIN1 floor plan | LLD |
| [lld-02](figures/lld-02-rack-elevations.svg) | Rack elevations | LLD |
| [lld-03](figures/lld-03-rail-cabling.svg) | Rail cabling | LLD |
| [lld-04](figures/lld-04-storage-layout.svg) | Storage layout | LLD |
| [lld-05](figures/lld-05-slurm-layout.svg) | Slurm layout | HLD |
| [lld-06](figures/lld-06-kubernetes-layout.svg) | Kubernetes layout | HLD |
| [lld-07](figures/lld-07-power-distribution.svg) | Power distribution per rack | LLD |
| [lld-08](figures/lld-08-mig-layouts.svg) | MIG layouts | HLD |
| [pack-01](figures/pack-01-document-map.svg) | This pack | Index |
| [bld-01](figures/bld-01-build-schedule.svg) | Build schedule | Build plan |
| [tst-01](figures/tst-01-acceptance-gates.svg) | Acceptance gates | Test plan |

## 3. Implementation artefacts

*Table 3. Artefacts*

| Artefact | Path | Generated | Used in |
|---|---|---|---|
| Design source | `config/sites.yaml` | Source | Everything |
| Sizing report | `docs/generated/sizing-report.md` | Yes | HLD 6 |
| Bill of materials | `docs/generated/bom.md` | Yes | LLD 13, procurement |
| LLD tables | `docs/generated/lld-tables.md` | Yes | LLD |
| IB cable plan, SIN1 | `network/sin1-ib-cable-plan.csv` | Yes | Build WP5, test T-NET-01 |
| Ethernet cable plans | `network/sin1-eth-cable-plan.csv`, `network/maa1-eth-cable-plan.csv` | Yes | Build WP5, test T-NET-02 |
| IP plans | `network/sin1-ip-plan.csv`, `network/maa1-ip-plan.csv` | Yes | Build WP7 (DHCP and DNS import) |
| Leaf configs | `network/nvue/*.nvue` | Yes | Build WP6 |
| Host network example | `network/host/netplan-sin1-inf001.yaml` | No | Build WP7 |
| Slurm configs | `slurm/*.conf`, `slurm/ib-pkeys.csv` | Partly | Build WP9 |
| Slurm scripts | `slurm/prolog.d/`, `epilog.d/`, `ctld.d/`, `task.d/` | No | Build WP9 |
| Slurm jobs | `slurm/jobs/*.sbatch` | No | Tests T-PERF-02, T-PERF-04, T-STO-03 |
| Kubernetes manifests | `kubernetes/` | No | Build WP9 |
| Cloud control plane | `terraform/` | No | Build WP9 |
| Cable checker | `aidc validate-cabling` | Tool | Build WP5, tests T-NET-01, T-NET-02 |

## 4. How to use the pack

```bash
pip install -e .[dev]
aidc check            # design rules: power, cooling, fabric, checkpoint, quota
aidc gen              # regenerate every generated file from config/sites.yaml
aidc verify           # fail if any generated file is out of date
aidc validate-cabling network/sin1-ib-cable-plan.csv --ibnetdiscover ibnet.txt
pytest
```

A change to the design is a change to `config/sites.yaml`, followed by `aidc gen`, a review of
the regenerated files and a pull request. CI runs the checks above, the linters and the
manifest validators.

## 5. Disclaimer

Kestrel, its sites and its tenants are fictional. Product facts come from public vendor
documentation listed in [sources](sources.md). Prices are placeholders. Switch and UFM
commands marked "check against release" must be validated in a staging lab before use.
