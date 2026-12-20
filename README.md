# AI GPU Data Center: Design Pack and Reference Build

## Description

A production-grade reference design for a sovereign AI cloud, end to end: business case,
high-level design, low-level design, build and cutover plan, test and acceptance plan, and
operations guide. It covers a 248-GPU NVIDIA DGX B200 training pod and inference clusters in
Singapore and Chennai, from rack power and the InfiniBand fabric up to Slurm, the Kubernetes
GPU Operator, MIG and day-2 operations.

Nothing here is deployed. The scenario (Kestrel Sovereign AI Cloud) is fictional. Hardware facts
come from public NVIDIA documentation ([docs/sources.md](docs/sources.md)); prices are
placeholders.

## Objective

Give a build team, a finance reviewer and an operations team one consistent design they can
order, build, accept and run from: every count, port, address, version and cost traceable to a
source or a numbered assumption, and every config file checked in CI against the design.

![Design pack](docs/figures/pack-01-document-map.svg)

## Start here

| Document | Contents | PDF |
|---|---|---|
| [00 Design pack index](docs/00-design-pack.md) | Document register, figure list, artefact register | |
| [01 Business case and requirements](docs/01-business-case-and-requirements.md) | Need, scope, RACI, requirements, cost model, payback, delivery plan | [PDF](docs/pack/01-business-case-and-requirements.pdf) |
| [02 High-level design](docs/HLD.md) | v3.1: one DGX B200 SU in Singapore and the AI platform on it (data, training, registry, eval gate, serving, gateway, guardrails). BOM with part numbers, racks, power, fabrics, storage, cost per GPU-hour, phases, acceptance, risks | [PDF](docs/pack/02-hld.pdf) |
| [03 Low-level design](docs/LLD.md) | Racks, U positions, IB port rules, cable plan, IP and VLAN plan, MLAG, NVUE, storage, Slurm, Kubernetes, power and cooling, BOM | [PDF](docs/pack/03-lld.pdf) |
| [04 Build and cutover](docs/04-build-and-cutover.md) | 12 work packages, schedule, staging lab, cable validation, bring-up, tenant cutover, rollback | [PDF](docs/pack/04-build-and-cutover.pdf) |
| [05 Test and acceptance](docs/05-test-and-acceptance.md) | 30 tests in 7 gates with pass marks and requirement coverage | [PDF](docs/pack/05-test-and-acceptance.pdf) |
| [06 Operations](docs/06-operations.md) | SLOs, RACI, alerting, incident and change process, runbook index | [PDF](docs/pack/06-operations.pdf) |
| [KSA-DES-004 App LLD](docs/APP-LLD.md) | AI platform services: gateway, guardrails, registry, object store, model serving | [PDF](docs/pack/04-app-lld.pdf) |
| [KSA-DES-007 Software stack LLD](docs/STACK-LLD.md) | Driver to served model: version matrix and rules, how each layer is installed, tuning, licensing, monitoring, security, quarterly upgrade and rollback | [PDF](docs/pack/07-stack-lld.pdf) |
| [KSA-DES-008 Playbook](docs/PLAYBOOK.md) | Twelve plays from mandate to a served model: build or rent, sizing, power per feed, cooling, networks, storage, stack lifecycle, support terms, the AI platform, cost, gates, and a checklist before the purchase order | [PDF](docs/pack/08-playbook.pdf) |
| [LinkedIn post: the playbook](docs/linkedin/playbook/README.md) | Post text and images | |
| [Article: NVIDIA's AI software stack in practice](docs/linkedin/nvidia-stack/README.md) | The stack design told layer by layer, CUDA to NeMo, following Gajanan Hatkar's article (credited) | |
| Full pack | All six documents in one file | [PDF](docs/pack/kestrel-design-pack.pdf) |

## Implementation artefacts

| Path | Contents |
|---|---|
| [config/sites.yaml](config/sites.yaml) | Single source of truth for sites, clusters, racks, addressing, workloads and prices |
| [network/](network) | Generated IB and Ethernet cable plans with both-end labels, IP plans, leaf NVUE configs, host netplan example |
| [slurm/](slurm) | slurm.conf, generated node and topology files, health prolog and epilog, UFM PKey scripts per job, job templates |
| [kubernetes/](kubernetes) | GPU Operator (MIG mixed), Network Operator, Kueue quotas, DCGM alerts with runbooks, tenant isolation, inference example |
| [terraform/](terraform) | Module that installs the GPU platform with pinned charts; one environment per site |
| [docs/generated/](docs/generated) | Sizing report, bill of materials, LLD tables |
| [docs/adr/](docs/adr) | Eight architecture decision records |
| [docs/runbooks/](docs/runbooks) | XID errors, IB link flap, IB partition cleanup, Ethernet leaf and MLAG, node drain and RMA, MIG reconfigure, checkpoint restore, firmware upgrade |
| [su1/stack/](su1/stack) | Software stack matrix, node image build, NGC mirror, admission policy, NCCL defaults, node acceptance checks |
| [src/aidc/](src/aidc) | Sizing model, generators for every artefact and figure, the cable checker and the stack rules (`aidc stack-check`) |

## Key results

Figures from HLD v3.1 and LLD v1.1 (one DGX B200 SU in Singapore):

- The 70B, 1T-token reference run takes about **14.3 days** at FP8 on the 27-system training
  partition at 35% MFU (about 12.4 days on all 31). At BF16 it takes about 29 days, so FP8 is a
  requirement.
- The compute fabric matches NVIDIA's published counts for one SU: 31 nodes, 8 leaves, 4 spines,
  508 links, non-blocking.
- IT load is **496.4 kW** at maximum against a 500 kW contract: 19 racks, 28.6 kW per compute
  rack, 2N power with a 63 A three-phase feed per PDU.
- Cost per GPU-hour is **USD 6.67** at 70% utilisation from published prices. Owning beats the
  cheapest on-demand B200 price (USD 6.25) only above about 75% sustained utilisation.
- 845 links in SU1 (508 compute, 130 storage, 100 in-band, 107 out-of-band), each with a cable ID
  and both-end labels.

![Compute fabric](docs/figures/hld-03-compute-fabric.svg)

![Rack elevations](docs/figures/lld-02-rack-elevations.svg)

## Use it

```bash
python -m pip install -e ".[dev]"
aidc check            # design rules: deadline, storage, fabric radix, capacity, power, rack density
aidc gen              # regenerate every generated file and figure from config/sites.yaml
aidc verify           # fail if generated files are out of date
aidc validate-cabling network/sin1-ib-cable-plan.csv --ibnetdiscover ibnet.txt
aidc stack-check      # software versions, lifecycle and the files that carry them (KSA-DES-007)
pytest
```

Change `config/sites.yaml` (for example `scalable_units_installed: 2`), run `aidc gen`, and the
report, cable plans, IP plans, Slurm topology and figures follow.

## Skill areas covered

| Area | Where |
|---|---|
| NVIDIA GPU architecture, NVLink and NVSwitch | HLD 7, ADR-0001 |
| InfiniBand and RDMA | HLD 9.1, LLD 5, ADR-0002, ADR-0003, `slurm/ctld.d/`, `slurm/task.d/` |
| Ethernet storage fabric (Spectrum-X, MLAG, RoCE) | HLD 9.2, LLD 7, ADR-0008, `network/nvue/` |
| MIG partitioning | HLD 13, ADR-0005, `kubernetes/gpu-operator/mig-parted-config.yaml` |
| CUDA and the GPU software stack | HLD 10, KSA-DES-007, `su1/stack/` |
| Kubernetes GPU Operator | HLD 12.2, LLD 11, `kubernetes/`, `terraform/` |
| Slurm | HLD 12.1, LLD 10, `slurm/` |
| AI infrastructure operations | HLD 14 and 17, operations guide, `docs/runbooks/` |
| AI data center design and deployment | HLD 9 to 11, LLD 3, 4 and 12, build plan |
| Training and inference platforms | HLD 6, 12 and 16, ADR-0004, ADR-0007 |

## Checks in CI

Lint and tests (ruff, pytest), YAML lint, drift check of generated files, software stack rules, Terraform format and
validate for each site, Kubernetes manifest schema validation (kubeconform), and shellcheck on
the Slurm scripts.

## Licence

MIT. See [LICENSE](LICENSE).
