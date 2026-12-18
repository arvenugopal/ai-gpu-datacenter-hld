# High-Level Design: Kestrel Sovereign AI Cloud, Phase 1

| Item | Value |
|---|---|
| Document type | High-level design, production-grade reference design |
| Status | Reference design for review. Nothing in this repository is deployed. |
| Author | Venugopal A.R. |
| Scope | One 248-GPU training pod and one inference cluster in Singapore (SIN1), one inference cluster in Chennai (MAA1) |
| Source of numbers | `config/sites.yaml`, computed by `aidc` into [the sizing report](generated/sizing-report.md) |

Kestrel is a fictional operator used for this case study. Hardware facts come from public NVIDIA
documentation listed in [sources.md](sources.md). Prices, PUE, power budgets and per-GPU serving
throughput are planning assumptions and are marked as such in the config.

---

## 1. Context and goals

Kestrel sells GPU capacity to enterprises and public-sector agencies in Singapore and India that
must keep their data in-country. Phase 1 delivers:

1. **Training as a service** in SIN1: tenants run multi-node pre-training and fine-tuning jobs on a
   dedicated pod with a non-blocking InfiniBand fabric.
2. **Inference as a service** in SIN1 and MAA1: tenants deploy models behind an OpenAI-compatible
   gateway, on whole GPUs or MIG slices.
3. **Data residency by design**: prompts, outputs, logs and retrieval indexes stay in the country
   where the tenant signed up. Only model weights move between sites.

Out of scope for phase 1: liquid-cooled racks, a second training scalable unit (designed for, see
section 9), and a public self-service portal.

## 2. Requirements

### 2.1 Functional

| ID | Requirement |
|---|---|
| F1 | Run a 70B-parameter dense model over 1 trillion tokens in BF16 within 30 days on one pod. |
| F2 | Checkpoint the full training state every 30 minutes and resume automatically after a node failure. |
| F3 | Serve a 70B FP8 model at 40,000 output tokens/s peak in SIN1 and 15,000 in MAA1, with N+1 nodes. |
| F4 | Offer fractional GPUs (MIG) for small models, embeddings and notebooks. |
| F5 | Give each tenant a guaranteed GPU quota, with borrowing of idle quota inside a cohort. |
| F6 | Isolate tenants on the compute fabric, in Kubernetes and on shared GPUs. |

### 2.2 Non-functional

| ID | Area | Target |
|---|---|---|
| N1 | Inference availability | 99.9% monthly per site for the gateway and model endpoints |
| N2 | Training goodput | At least 90% of allocated GPU-hours do useful work (checkpoint and restart overhead under 10%) |
| N3 | Time to replace a failed node | Node drained and job requeued within 5 minutes; hardware replaced within 4 business hours |
| N4 | Data residency | Tenant data never leaves its site; enforced by policy, network design and audit |
| N5 | Security | Tenant isolation on IB (PKeys), GPU (MIG), Kubernetes (namespaces, policies); BMCs on an isolated network |
| N6 | Observability | Every GPU, NIC and switch port scraped at 15 s; alerts name a runbook |
| N7 | Change safety | All platform changes through Git, CI checks and staged rollout; chart and firmware versions pinned |

## 3. Assumptions and constraints

- Colocation in SIN1 offers 1.2 MW of contracted facility power and rear-door heat exchangers
  rated at 60 kW per rack. MAA1 offers 400 kW and 45 kW per rack.
- The training pod follows NVIDIA's DGX SuperPOD reference architecture for DGX B200, so the
  fabric, cabling and management design inherit a validated layout and vendor support.
- Inference clusters use OEM HGX B200 servers. They need no scale-out compute fabric because one
  node (8 GPUs, 1,440 GB) holds the 70B FP8 model with room for KV cache.
- Serving throughput of 1,500 output tokens/s per GPU at the latency SLO is an assumption to be
  replaced by a load test before purchase.

## 4. Architecture overview

```mermaid
flowchart LR
  subgraph SIN1[SIN1 Singapore]
    direction TB
    GW1[Inference gateway<br/>auth, quotas, routing]
    subgraph TRAIN[train-a: 31 x DGX B200, 248 GPUs, Slurm]
      HN[Slurm controllers<br/>BCM head nodes]
      CN[Compute nodes]
    end
    IB[(IB NDR fabric<br/>8 leaf + 8 spine, rail-optimised)]
    subgraph INFA[infer-a: 8 x HGX B200, Kubernetes]
      FULL1[6 full-GPU nodes]
      MIG1[2 MIG nodes]
    end
    ETH1[(Spectrum-X 400GbE<br/>storage and in-band)]
    PFS1[(Parallel FS 2 PB<br/>100/50 GB/s)]
    OBJ1[(Object store 10 PB)]
    CN --- IB
    CN --- ETH1
    FULL1 --- ETH1
    MIG1 --- ETH1
    ETH1 --- PFS1
    ETH1 --- OBJ1
    GW1 --> FULL1
    GW1 --> MIG1
  end
  subgraph MAA1[MAA1 Chennai]
    direction TB
    GW2[Inference gateway]
    subgraph INFB[infer-b: 4 x HGX B200, Kubernetes]
      FULL2[3 full-GPU nodes]
      MIG2[1 MIG node]
    end
    ETH2[(400GbE storage)]
    PFS2[(Parallel FS 0.5 PB)]
    OBJ2[(Object store 4 PB)]
    GW2 --> FULL2
    GW2 --> MIG2
    FULL2 --- ETH2 --- PFS2
    ETH2 --- OBJ2
  end
  OBJ1 <-. model weights only, signed .-> OBJ2
```

Rendered diagrams are in [docs/diagrams](diagrams/).

## 5. Sizing summary

All figures are produced by `aidc` from `config/sites.yaml`; the full tables are in the
[generated sizing report](generated/sizing-report.md). CI fails if the report or the generated
Slurm files fall out of step with the config.

| Question | Answer | Basis |
|---|---|---|
| How long does the reference training run take? | 21.8 days on 248 GPUs | 6 x 70e9 x 1e12 = 4.2e23 FLOPs; 2.25 PF dense BF16 per GPU at 40% MFU |
| How big is a checkpoint and how fast must it write? | 0.98 TB at 10.9 GB/s for a 90 s write | 14 bytes per parameter (BF16 weights, FP32 master, two Adam moments) |
| How many inference GPUs does SIN1 need? | 35 GPUs, so 5 nodes + 1 spare = 6 full-GPU nodes | 40,000 tok/s x 1.3 headroom / 1,500 tok/s per GPU |
| How many inference GPUs does MAA1 need? | 13 GPUs, so 2 nodes + 1 spare = 3 full-GPU nodes | 15,000 x 1.3 / 1,500 |
| What does SIN1 draw? | 690 kW IT, 931 kW facility at PUE 1.35 | Within the 1.2 MW contract |
| Can SIN1 take the second training SU? | Not on the current contract: 1,569 kW facility | Drives the decision in section 9 |

## 6. Compute

### 6.1 Training node: NVIDIA DGX B200

| Component | Specification |
|---|---|
| GPUs | 8 x B200, 180 GB HBM3e each, 1,440 GB per node |
| GPU interconnect | Fifth-generation NVLink through NVSwitch, 1.8 TB/s per GPU, all-to-all inside the node |
| CPUs and memory | 2 x Intel Xeon Platinum 8570 (112 cores), 2 TB |
| Compute network | 8 x ConnectX-7, one 400 Gb/s NDR port per GPU (one rail per GPU) |
| Storage and in-band network | 2 x BlueField-3 DPUs |
| Local cache | 8 x 3.84 TB NVMe, used for dataset staging and fast local checkpoints |
| Power | 14.3 kW maximum, 6 x 3.3 kW power supplies |
| Size and cooling | 10 RU, air-cooled |

Each GPU has its own NIC on the same PCIe switch, so GPU-to-GPU traffic between nodes uses
GPUDirect RDMA and never crosses the CPU. Inside a node, tensor-parallel traffic stays on NVLink;
between nodes, data-parallel and pipeline traffic uses the eight IB rails.

### 6.2 Inference node: OEM HGX B200

Same GPU baseboard as DGX B200. Instead of eight compute NICs it has two 400GbE RoCE ports for
storage, model loading and service traffic (ADR-0004). Inference never spans nodes in phase 1: a
70B FP8 model uses 70 GB of weights, well under half of a node's 1,440 GB, which leaves the rest
for KV cache and batching.

### 6.3 Software stack

| Layer | Training (SIN1 train-a) | Inference (infer-a, infer-b) |
|---|---|---|
| OS and provisioning | DGX OS through NVIDIA Base Command Manager | Ubuntu LTS through PXE and Ansible |
| GPU driver | R570 branch or later from the DGX OS release | Operator-managed (GPU Operator), R570 at 570.133.20 or later for B200 MIG |
| CUDA | Inside tenant containers (NGC base images); the host carries the driver only | Same |
| Containers | Enroot and Pyxis (`srun --container-image`) | containerd with the NVIDIA Container Toolkit |
| Scheduler | Slurm 26.05 | Kubernetes with Kueue |
| Collective library | NCCL over IB, with SHARP in-network reduction where UFM enables it | Not needed (single-node serving) |

## 7. Networks

### 7.1 Compute fabric: InfiniBand NDR, rail-optimised

The training pod uses the SuperPOD compute fabric: a full fat tree with no oversubscription built
from QM9700 switches (64 NDR ports each). Rail `n` of every node connects to leaf `n` of its
scalable unit (SU), so GPU `n` on any node reaches GPU `n` on any other node in the SU through one
leaf. Most collective traffic stays on its rail.

```mermaid
flowchart TB
  subgraph Spines[Spine layer: 8 x QM9700, sized for 2 SU]
    S1[S1] --- S2[S2] --- S3[...] --- S8[S8]
  end
  subgraph SU1[SU1 leaves: one per rail]
    L1[Leaf rail 1] --- L2[Leaf rail 2] --- L3[...] --- L8[Leaf rail 8]
  end
  N1[Node 1: GPU1..GPU8 / NIC1..NIC8]
  N31[Node 31]
  N1 -- rail 1 --> L1
  N1 -- rail 8 --> L8
  N31 -- rail 1 --> L1
  N31 -- rail 8 --> L8
  L1 == 32 uplinks ==> Spines
  L8 == 32 uplinks ==> Spines
```

| Item | 1 SU installed | At 2 SU |
|---|---|---|
| Nodes | 31 (one slot reserved for UFM) | 63 |
| Leaf switches | 8 | 16 |
| Spine switches | 8 (installed now, ADR-0003) | 8 |
| Leaf-to-spine cables | 256 | 512 |
| Node and UFM cables | 252 | Added with SU2 leaves |
| Ports used per spine | 32 of 64 | 64 of 64 |

These counts match NVIDIA's published tables for 1, 2 and 4 SU (31/63/127 nodes, 8/16/32 leaves,
4/8/16 spines when spines are sized for the installed SU count). The tests check this.

Fabric management:

- **UFM** (Unified Fabric Manager) runs as a redundant pair and is the subnet manager. It enables
  adaptive routing and SHARP so all-reduce can run in the switches.
- **Partition keys (PKeys)** give each training tenant its own IB partition. A job's nodes join the
  tenant PKey in the Slurm prolog; NCCL uses it through `NCCL_IB_PKEY`. Nodes outside the
  partition cannot reach the job's queue pairs.
- **Telemetry**: UFM exports port counters (symbol errors, link-down events, congestion) to
  Prometheus. A port with rising symbol errors raises the link-flap runbook before it fails.

### 7.2 Storage and in-band network: Spectrum-X Ethernet (RoCE)

One converged 400GbE fabric per site carries storage, in-band management and service traffic.
SuperPOD allows either IB or Ethernet here; Ethernet is chosen so the training and inference
clusters share one storage network and the operations team runs one storage fabric (ADR-0002).

- Each training node connects through its two BlueField-3 ports; each inference node through two
  400GbE ports. Leaves are deployed in pairs with MLAG-free, L3 BGP unnumbered uplinks.
- RoCE runs with lossless settings for the storage class (PFC on one priority, ECN marking) and
  Spectrum-X adaptive routing.
- Per-node read bandwidth target is above 40 GB/s for training nodes, so dataset reads never
  starve GPUs.

### 7.3 Out-of-band network

A 1GbE switch in every rack connects BMCs, PDUs, switch management ports and the rear-door heat
exchanger controllers. The OOB network is a separate VRF with no route to tenant networks. Access
is only through a jump host with MFA and session recording.

### 7.4 Site and inter-site connectivity

- Tenant traffic enters through redundant internet and private-line links to the inference
  gateways. Training tenants upload data over private lines or encrypted object transfer.
- SIN1 and MAA1 connect through two diverse encrypted links. Only the model registry replicates
  over them (signed model artefacts); tenant data and logs never cross (section 14).

## 8. Storage

| Tier | SIN1 | MAA1 | Use |
|---|---|---|---|
| Node-local NVMe | 30.7 TB per DGX | per OEM spec | Dataset staging, fast local checkpoint copy |
| Parallel file system | 2 PB, 100 GB/s read, 50 GB/s write | 0.5 PB, 40/20 GB/s | Datasets, checkpoints, model cache |
| Object storage (S3 API) | 10 PB | 4 PB | Raw data, checkpoint archive, model registry, logs |

- **Checkpointing**: the trainer writes a full checkpoint (0.98 TB) to the parallel file system
  every 30 minutes; at 50 GB/s that takes about 20 s, well under the 90 s target. Every sixth
  checkpoint is copied to object storage and kept for 30 days.
- **Model registry**: signed model artefacts in object storage, versioned and immutable. Inference
  nodes pull from the local site's registry into a read-only model cache volume.
- **Quotas and isolation**: one project directory per tenant with quotas, POSIX ownership mapped
  from the tenant's Slurm account, and encryption at rest with per-tenant keys.

## 9. Power, cooling and racks

| Site | GPU racks | IT load | Facility load | Budget |
|---|---|---|---|---|
| SIN1 installed | 10 | 690 kW | 931 kW | 1,200 kW |
| SIN1 with second SU | 18 | 1,162 kW | 1,569 kW | 1,200 kW |
| MAA1 | 2 | 103 kW | 149 kW | 400 kW |

- **Rack density**: four DGX B200 per rack draw up to 57.2 kW, inside the 60 kW rear-door heat
  exchanger rating (ADR-0006). MAA1 racks hold two nodes (28.6 kW) to suit its 45 kW limit.
- **Power feeds**: every rack has A and B feeds from separate UPS paths, with each node's power
  supplies split across both. The day-1 facility test pulls one feed per rack under full GPU load
  to confirm the nodes keep running.
- **Second SU**: the spine layer is already sized for it, but the facility load would reach about
  1.57 MW. Before ordering SU2 the program must either contract another 400 kW or move SU2 to a
  liquid-cooled platform (for example GB200 or B300 class) with a lower facility PUE. This is open
  item O1.

## 10. Scheduling and platform services

### 10.1 Training: Slurm

Configuration is in [slurm/](../slurm/). Node, partition and topology lines are generated.

- **Placement**: `topology/tree` with one switch domain per SU and a spine above. With one SU every
  job is one hop per rail; at two SUs Slurm packs jobs inside an SU before spreading.
- **Whole nodes**: the `batch` partition is exclusive. GPUs are bound through `gres.conf`
  (`AutoDetect=nvml`), so tasks get the CPU cores and NIC closest to their GPU.
- **Fair share**: one Slurm account per tenant, multifactor priority with fair share dominant,
  QoS for priority and preemptible work.
- **Health gates**: the prolog runs DCGM health and a level-1 diagnostic and checks all eight IB
  rails are Active at 400G; a failing node drains itself with a reason. The epilog drains nodes
  with leftover GPU processes or XID errors logged during the job.
- **Failure recovery**: jobs run with `--requeue` and a USR1 signal 10 minutes before the time
  limit. On a node failure Slurm requeues the job and the trainer resumes from the latest
  checkpoint (`--resume-latest`), which keeps goodput above the 90% target.
- **Acceptance**: `slurm/jobs/nccl-tests.sbatch` measures all-reduce bus bandwidth between node
  pairs at handover and after any fabric change.

### 10.2 Inference: Kubernetes with the GPU Operator

| Component | Version | Role |
|---|---|---|
| NVIDIA GPU Operator | v26.7.3 | Driver, container toolkit, device plugin, GPU feature discovery, MIG Manager, DCGM exporter |
| NVIDIA Network Operator | 26.10.1 | DOCA driver, RDMA shared device plugin and secondary networks for RoCE storage |
| Kueue | 0.21.2 | Tenant quotas, borrowing within a cohort, preemption |
| kube-prometheus-stack | 96.7.0 | Prometheus, Alertmanager, Grafana |

These are installed by the Terraform module in [terraform/modules/k8s-gpu-platform](../terraform/modules/k8s-gpu-platform)
with pinned chart versions and values from [kubernetes/](../kubernetes/).

- Nodes are labelled into two pools: `kestrel.ai/gpu-pool=full` and `kestrel.ai/gpu-pool=mig`.
- Each tenant gets a namespace, a Kueue `ClusterQueue` with a guaranteed GPU quota and a borrowing
  limit, and a `ResourceQuota` that caps the same resources.
- Model servers run with pod anti-affinity across nodes, so the N+1 node absorbs a failure.

## 11. MIG strategy

The GPU Operator runs with `mig.strategy: mixed`, so each MIG profile is a separate resource
(`nvidia.com/mig-3g.90gb`, `nvidia.com/mig-1g.23gb`) and Kueue can quota them separately
(ADR-0005). Layouts live in a custom mig-parted ConfigMap and a node picks one with the label
`nvidia.com/mig.config=<layout>`.

| Layout | Per node | Used for |
|---|---|---|
| `mixed-inference` (default for the MIG pool) | GPUs 0-3: 2 x 3g.90gb each; GPUs 4-7: 7 x 1g.23gb each | 30B-class models on 3g.90gb, embeddings and small models on 1g.23gb |
| `all-1g.23gb` | 56 x 1g.23gb | Notebooks and development |
| `all-1g.45gb` | 32 x 1g.45gb | Memory-heavy small models |
| `all-2g.45gb`, `all-3g.90gb` | 24 x 2g.45gb or 16 x 3g.90gb | Re-balancing when demand shifts |
| `all-disabled` | 8 whole GPUs | Moving a node back to the full-GPU pool |

B200 profiles used here come from NVIDIA's MIG user guide. A test checks every layout fits one
B200 (at most 7 compute slices and 180 GB per GPU). Changing a node's layout drains its GPU pods
first; the runbook is [mig-reconfigure.md](runbooks/mig-reconfigure.md).

## 12. Observability

- **GPU**: DCGM exporter on every node (Kubernetes through the GPU Operator; Slurm nodes as a
  systemd service) at 15 s: utilisation, memory, temperature, power, XID errors, row-remap
  failures, NVLink errors.
- **Fabric**: UFM telemetry for IB ports; switch telemetry from the Spectrum-X fabric.
- **Facility**: PDU and rear-door heat exchanger readings through the OOB network.
- **Alerts**: [kubernetes/monitoring/dcgm-alerts.yaml](../kubernetes/monitoring/dcgm-alerts.yaml);
  every alert links a runbook and a test checks the runbook exists.
- **Service SLOs**: gateway availability and time-to-first-token per tenant, with burn-rate alerts.
- **Capacity**: recorded rule for fleet GPU utilisation feeds the monthly quota review.

## 13. Security and multi-tenancy

| Layer | Control |
|---|---|
| Compute fabric | One IB partition (PKey) per training tenant; UFM is the only subnet manager; management keys set |
| GPU | MIG gives each slice its own memory, cache and compute; full-GPU pools are not shared between tenants at the same time |
| Node | Exclusive nodes for training; GPU memory cleared and DCGM checked between jobs |
| Kubernetes | Namespace per tenant, pod security `restricted`, default-deny network policies, Kueue and ResourceQuota |
| Identity | SSO with MFA for operators; per-tenant service accounts; no shared admin accounts |
| Secrets | Central secrets manager per site; no secrets in Git; kubeconfigs injected by the pipeline |
| Management plane | BMCs and switch management on the OOB VRF; jump host with session recording |
| Supply chain | Signed container images and model artefacts; firmware only from vendor bundles with checksum verification |
| Compliance mapping | Singapore PDPA and MTCS for SIN1 tenants; India DPDP Act for MAA1 tenants |

## 14. Data residency and disaster recovery

- **What stays**: prompts, outputs, request logs, fine-tuning data, retrieval indexes and
  checkpoints stay in the tenant's home site. Each namespace carries a residency label and the
  gateway refuses to route a tenant outside its site.
- **What moves**: signed base model weights replicate between the two registries.
- **Inference DR**: serving is stateless. A tenant can opt in to failover; their endpoint is then
  deployed in both sites and the gateway moves traffic only if the tenant's contract allows the
  data to be processed in the other country. Default is no cross-border failover.
- **Training DR**: a site loss stops training. Checkpoints in object storage (with an in-country
  copy on a second storage system) let the job resume when capacity returns. RPO 30 minutes of
  training; RTO depends on hardware recovery.
- **Platform state**: Slurm state and accounting databases, Kubernetes etcd and Terraform state are
  backed up daily inside the site.

## 15. Operations

### 15.1 Lifecycle

| Phase | Activities |
|---|---|
| Day 0 | Facility survey, rack and cable plan from the generated counts, firmware baseline, BCM and UFM install |
| Day 1 | Burn-in: DCGM diagnostic level 3 on every node, NCCL all-reduce on node pairs and the full pod, storage throughput test, IB cable validation |
| Day 2 | Monitoring, runbooks, monthly firmware window, quarterly capacity review |

### 15.2 Runbooks

| Runbook | Trigger |
|---|---|
| [GPU XID errors](runbooks/gpu-xid-errors.md) | `GpuXidError`, epilog drain |
| [IB link flap](runbooks/ib-link-flap.md) | UFM link-down or symbol-error alarms, prolog rail check |
| [Node drain and RMA](runbooks/node-drain-and-rma.md) | Row-remap failure, missing GPU, repeated XID |
| [MIG reconfigure](runbooks/mig-reconfigure.md) | Quota review changes MIG demand |
| [Checkpoint restore](runbooks/checkpoint-restore.md) | Job fails to resume, corrupt checkpoint |
| [Firmware upgrade](runbooks/firmware-upgrade.md) | Monthly window, security advisory |

### 15.3 Change management

Platform changes go through pull requests. CI runs the sizing checks, drift checks, YAML and
Terraform validation, manifest schema checks and shell linting. Rollouts are staged: one node, one
rack, then the rest, with DCGM and NCCL checks between stages.

## 16. Cost

Placeholder prices (USD) give the shape of the business case; replace them with quotes before use.

| Site | Capex | Power per year | Support per year | Cost per GPU-hour at 70% utilisation |
|---|---|---|---|---|
| SIN1 | 24.69M | 1.79M | 2.47M | 5.45 |
| MAA1 | 2.86M | 0.29M | 0.29M | 6.57 |

The biggest levers are utilisation (Kueue borrowing and MIG for small workloads) and power price.

## 17. Risks and open items

| ID | Item | Owner | Next step |
|---|---|---|---|
| O1 | SU2 exceeds the SIN1 power contract | Program | Price a 400 kW uplift against a liquid-cooled SU2 |
| O2 | Serving throughput per GPU is assumed | Platform | Load-test the tenant model at the latency SLO and update the config |
| O3 | Network Operator component image versions | Platform | Take them from the 26.10.1 release component matrix at deployment |
| O4 | Lead time for B200 systems and NDR optics | Procurement | Confirm delivery dates; keep B300 as a fallback (ADR-0001) |
| O5 | Cross-border failover terms | Legal | Standard clause for tenants who opt in |

## 18. Pinned versions

| Component | Version |
|---|---|
| Slurm | 26.05 |
| NVIDIA GPU Operator Helm chart | v26.7.3 |
| NVIDIA Network Operator Helm chart | 26.10.1 |
| Kueue Helm chart | 0.21.2 |
| kube-prometheus-stack Helm chart | 96.7.0 |
| B200 GPU driver (minimum for MIG) | R570, 570.133.20 |

## 19. Decisions

See [docs/adr](adr/):

1. [ADR-0001](adr/0001-dgx-b200-superpod-ra.md): DGX B200 on the SuperPOD reference architecture
2. [ADR-0002](adr/0002-fabrics.md): InfiniBand for compute, Ethernet RoCE for storage
3. [ADR-0003](adr/0003-spine-built-for-two-su.md): build the spine layer for two SUs on day 1
4. [ADR-0004](adr/0004-slurm-training-kubernetes-inference.md): Slurm for training, Kubernetes for inference
5. [ADR-0005](adr/0005-mig-mixed-strategy.md): MIG mixed strategy on a dedicated pool
6. [ADR-0006](adr/0006-rear-door-cooling.md): rear-door heat exchangers, four nodes per rack
7. [ADR-0007](adr/0007-data-residency-and-dr.md): data residency and opt-in DR
