# High-Level Design: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-002 High-Level Design (HLD) |
| Version | 2.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Reviewers | Network architecture, platform engineering, facilities, security, finance (review roles) |
| Scope | SIN1 Singapore: one 248-GPU training pod (train-a) and one inference cluster (infer-a). MAA1 Chennai: one inference cluster (infer-b). |
| Source of numbers | `config/sites.yaml`, computed by `aidc` into the [sizing report](generated/sizing-report.md) |
| Related documents | [Design pack index](00-design-pack.md), [Business case](01-business-case-and-requirements.md), [LLD](LLD.md), [Build and cutover](04-build-and-cutover.md), [Test and acceptance](05-test-and-acceptance.md), [Operations](06-operations.md) |

Kestrel is a fictional operator used for this case study. Hardware facts come from public
NVIDIA documentation listed in [sources.md](sources.md). Prices, PUE, power budgets and
per-GPU serving throughput are planning assumptions and are marked as such in the config.

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-12 | First HLD with sizing model and ADRs |
| 2.0 | 2026-12-18 | Full rewrite: numbered figures, MLAG storage fabric, traceability, split LLD |

## Contents

1. [Introduction](#1-introduction)
2. [Business context](#2-business-context)
3. [Requirements](#3-requirements)
4. [Assumptions and constraints](#4-assumptions-and-constraints)
5. [Solution overview](#5-solution-overview)
6. [Sizing](#6-sizing)
7. [Compute](#7-compute)
8. [Software stack](#8-software-stack)
9. [Networks](#9-networks)
10. [Storage](#10-storage)
11. [Power, cooling and racks](#11-power-cooling-and-racks)
12. [Scheduling and platform services](#12-scheduling-and-platform-services)
13. [GPU partitioning with MIG](#13-gpu-partitioning-with-mig)
14. [Observability](#14-observability)
15. [Security and multi-tenancy](#15-security-and-multi-tenancy)
16. [Data residency and disaster recovery](#16-data-residency-and-disaster-recovery)
17. [Operations model](#17-operations-model)
18. [Cost summary](#18-cost-summary)
19. [Risks and open items](#19-risks-and-open-items)
20. [Pinned versions](#20-pinned-versions)
21. [Architecture decisions](#21-architecture-decisions)
22. [Requirements traceability](#22-requirements-traceability)
23. [Glossary](#23-glossary)

---

## 1. Introduction

### 1.1 Purpose

This document describes the target architecture for phase 1 of the Kestrel Sovereign AI Cloud.
It explains what is built, why each major choice was made and how the parts fit together. The
[LLD](LLD.md) turns it into rack positions, ports, addresses and configs. The
[build plan](04-build-and-cutover.md) and the [test plan](05-test-and-acceptance.md) turn it
into work packages and acceptance gates.

### 1.2 Audience

Architects, network and platform engineers, facilities, security, procurement and the
operations team that will run the platform.

### 1.3 Conventions

- Every number comes from `config/sites.yaml` through `aidc`. CI fails if a generated file
  drifts from the config.
- "Assumption" marks a number that must be replaced by a quote or a test before purchase.
- Figures are drawn from the same model, so a change to the config redraws them.

## 2. Business context

Enterprises and public agencies in Singapore and India want to train and serve large language
models without sending data out of the country. Public cloud GPU capacity in-region is scarce
and priced for burst use. Kestrel will sell reserved GPU capacity with data residency built in.
The full business case, stakeholders and cost model are in
[01-business-case-and-requirements.md](01-business-case-and-requirements.md).

Phase 1 delivers three services:

1. **Training as a service** in SIN1. Tenants run multi-node pre-training and fine-tuning on a
   dedicated pod with a non-blocking InfiniBand fabric.
2. **Inference as a service** in SIN1 and MAA1. Tenants deploy models behind an
   OpenAI-compatible gateway, on whole GPUs or MIG slices.
3. **Data residency by design.** Prompts, outputs, logs and retrieval indexes stay in the
   country where the tenant signed up. Only signed model weights move between sites.

Out of scope for phase 1: liquid-cooled racks, a second training scalable unit (designed for,
see section 11.4) and a public self-service portal.

## 3. Requirements

### 3.1 Functional requirements

*Table 1. Functional requirements*

| ID | Requirement |
|---|---|
| F1 | Train a 70B-parameter dense model over 1 trillion tokens in BF16 within 30 days on one pod. |
| F2 | Checkpoint the full training state every 30 minutes and resume automatically after a node failure. |
| F3 | Serve a 70B FP8 model at 40,000 output tokens/s peak in SIN1 and 15,000 in MAA1, with N+1 nodes. |
| F4 | Offer fractional GPUs (MIG) for small models, embeddings and notebooks. |
| F5 | Give each tenant a guaranteed GPU quota, with borrowing of idle quota inside a cohort. |
| F6 | Isolate tenants on the compute fabric, in Kubernetes and on shared GPUs. |

### 3.2 Non-functional requirements

*Table 2. Non-functional requirements*

| ID | Area | Target |
|---|---|---|
| N1 | Inference availability | 99.9% monthly per site for the gateway and model endpoints |
| N2 | Training goodput | At least 90% of allocated GPU-hours do useful work |
| N3 | Failed node | Drained and job requeued within 5 minutes; hardware replaced within 4 business hours |
| N4 | Data residency | Tenant data never leaves its site; enforced by policy, network design and audit |
| N5 | Security | Tenant isolation on IB (PKeys), GPU (MIG), Kubernetes; BMCs on an isolated network |
| N6 | Observability | Every GPU, NIC and switch port scraped at 15 s; every alert names a runbook |
| N7 | Change safety | All changes through Git, CI checks and staged rollout; versions pinned |
| N8 | Network resilience | Loss of one Ethernet leaf, one IB spine or one power feed causes no service outage |

## 4. Assumptions and constraints

*Table 3. Assumptions and constraints*

| ID | Item | Type |
|---|---|---|
| A1 | SIN1 colocation offers 1.2 MW of contracted facility power and rear-door heat exchangers rated at 60 kW per rack | Constraint |
| A2 | MAA1 offers 400 kW and 45 kW per rack | Constraint |
| A3 | The training pod follows the NVIDIA DGX SuperPOD reference architecture for DGX B200 | Decision (ADR-0001) |
| A4 | One HGX B200 node (8 GPUs, 1,440 GB) holds a 70B FP8 model with room for KV cache, so inference needs no compute fabric | Assumption |
| A5 | Serving throughput of 1,500 output tokens/s per GPU at the latency SLO | Assumption, replace with a load test (O2) |
| A6 | PUE 1.35 in SIN1 and 1.45 in MAA1 | Assumption |
| A7 | Hardware and support prices are placeholders | Assumption, replace with quotes |

## 5. Solution overview

### 5.1 Solution context

Figure 1 shows who uses the platform and which external systems it touches.

![Figure 1. Solution context](figures/hld-01-solution-context.svg)

*Figure 1. Solution context: tenants, operators and the two sites*

### 5.2 Logical architecture

The platform has four layers in each site: access (gateway, login, VPN), compute (training
pod and inference clusters), data (parallel file system and object store) and control
(provisioning, schedulers, monitoring, identity). Figure 2 shows the layers and how the two
sites connect.

![Figure 2. Logical architecture](figures/hld-02-logical-architecture.svg)

*Figure 2. Logical architecture across SIN1 and MAA1*

*Table 4. Clusters in phase 1*

| Cluster | Site | Nodes | GPUs | Scheduler | Purpose |
|---|---|---|---|---|---|
| train-a | SIN1 | 31 x DGX B200 | 248 | Slurm 26.05 | Multi-node training and fine-tuning |
| infer-a | SIN1 | 8 x HGX B200 (6 full, 2 MIG) | 64 | Kubernetes with Kueue | Model serving, notebooks |
| infer-b | MAA1 | 4 x HGX B200 (3 full, 1 MIG) | 32 | Kubernetes with Kueue | Model serving for Indian tenants |

## 6. Sizing

All figures come from `aidc`. The full tables are in the
[generated sizing report](generated/sizing-report.md).

![Figure 3. Training sizing](figures/hld-06-training-sizing.svg)

*Figure 3. Training run and checkpoint sizing against the 30-day target*

*Table 5. Sizing answers*

| Question | Answer | Basis |
|---|---|---|
| How long does the reference training run take? | 21.8 days on 248 GPUs | 6 x 70e9 x 1e12 = 4.2e23 FLOPs; 2.25 PF dense BF16 per GPU at 40% MFU |
| How big is a checkpoint and how fast must it write? | 0.98 TB at 10.9 GB/s for a 90 s write | 14 bytes per parameter (BF16 weights, FP32 master, two Adam moments) |
| How long does a checkpoint take on this design? | About 20 s write, 10 s restore | 50 GB/s write and 100 GB/s read on the parallel file system |
| How many inference GPUs does SIN1 need? | 35 GPUs: 5 nodes + 1 spare = 6 full-GPU nodes | 40,000 tok/s x 1.3 headroom / 1,500 tok/s per GPU |
| How many inference GPUs does MAA1 need? | 13 GPUs: 2 nodes + 1 spare = 3 full-GPU nodes | 15,000 x 1.3 / 1,500 |
| What does SIN1 draw? | 690 kW IT, 931 kW facility at PUE 1.35 | Inside the 1.2 MW contract |
| Can SIN1 take the second training SU? | Not on the current contract: 1,569 kW facility | Open item O1 |

## 7. Compute

### 7.1 Training node: NVIDIA DGX B200

*Table 6. DGX B200 specification*

| Component | Specification |
|---|---|
| GPUs | 8 x B200, 180 GB HBM3e each, 1,440 GB per node |
| GPU interconnect | Fifth-generation NVLink through NVSwitch, 1.8 TB/s per GPU, all-to-all inside the node |
| CPUs and memory | 2 x Intel Xeon Platinum 8570 (112 cores), 2 TB |
| Compute network | 8 x ConnectX-7, one 400 Gb/s NDR port per GPU (one rail per GPU) |
| Storage and in-band network | 2 x BlueField-3 DPUs, one 400GbE port to each Ethernet leaf |
| Local cache | 8 x 3.84 TB NVMe for dataset staging and fast local checkpoints |
| Power | 14.3 kW maximum, 6 x 3.3 kW power supplies (three on feed A, three on feed B) |
| Size and cooling | 10 RU, air-cooled |

Each GPU has its own NIC on the same PCIe switch. GPU-to-GPU traffic between nodes uses
GPUDirect RDMA and never crosses the CPU. Inside a node, tensor-parallel traffic stays on
NVLink. Between nodes, data-parallel and pipeline traffic uses the eight IB rails.

### 7.2 Inference node: OEM HGX B200

Same GPU baseboard as DGX B200. It has two 400GbE RoCE ports for storage, model loading and
service traffic in place of eight compute NICs (ADR-0004). Inference never spans nodes in
phase 1: a 70B FP8 model uses 70 GB of weights, well under half of a node's 1,440 GB, which
leaves the rest for KV cache and batching.

## 8. Software stack

![Figure 4. Software stack](figures/hld-05-software-stack.svg)

*Figure 4. Software stack for training and inference*

*Table 7. Software stack by layer*

| Layer | Training (train-a) | Inference (infer-a, infer-b) |
|---|---|---|
| OS and provisioning | DGX OS through NVIDIA Base Command Manager (BCM) | Ubuntu LTS through BCM and Ansible |
| GPU driver | R570 branch from the DGX OS release | GPU Operator managed, R570 at 570.133.20 or later for B200 MIG |
| CUDA | Inside tenant containers (NGC base images); the host carries the driver only | Same |
| Containers | Enroot and Pyxis (`srun --container-image`) | containerd with the NVIDIA Container Toolkit |
| Scheduler | Slurm 26.05 | Kubernetes with Kueue |
| Collectives | NCCL over IB, SHARP in-network reduction through UFM | Not needed (single-node serving) |
| Serving | Not applicable | vLLM or TensorRT-LLM containers behind the Kestrel gateway |

## 9. Networks

Each site has separate networks so that a fault or a load spike on one cannot affect another.

*Table 8. Network summary*

| Network | Technology | Sites | Carries |
|---|---|---|---|
| Compute fabric | InfiniBand NDR 400 Gb/s, rail-optimised fat tree | SIN1 train-a | GPU-to-GPU traffic between nodes (NCCL) |
| Storage and in-band | Spectrum-X 400GbE, MLAG leaf pair, RoCE lossless | Both | Parallel file system, object store, PXE, Slurm, Kubernetes, monitoring |
| Out-of-band | 1GbE per rack, 10GbE aggregation pair | Both | BMCs, switch management, PDUs, heat exchanger controllers |
| Site edge | Redundant routers and a firewall HA pair | Both | Tenant ingress, private lines, inter-site link |

### 9.1 Compute fabric: InfiniBand NDR, rail-optimised

The training pod uses the SuperPOD compute fabric: a full fat tree with no oversubscription
built from QM9700 switches (64 NDR ports each). Rail `n` of every node connects to leaf `n`,
so GPU `n` on any node reaches GPU `n` on any other node through one leaf. Most collective
traffic stays on its rail and never reaches a spine.

![Figure 5. Compute fabric](figures/hld-03-compute-fabric.svg)

*Figure 5. Rail-optimised compute fabric, one scalable unit with spines sized for two*

*Table 9. Compute fabric counts*

| Item | 1 SU installed | At 2 SU |
|---|---|---|
| Nodes | 31 (one slot reserved for UFM) | 63 |
| Leaf switches | 8 | 16 |
| Spine switches | 8 (installed now, ADR-0003) | 8 |
| Leaf-to-spine links | 256 | 512 |
| Node and UFM links | 252 | Added with SU2 leaves |
| Ports used per spine | 32 of 64 | 64 of 64 |

These counts match NVIDIA's published tables for 1, 2 and 4 SU. The tests check this, and
[LLD](LLD.md) section 5 lists every cable.

Fabric management:

- **UFM** runs as a redundant pair and is the only subnet manager. It enables adaptive routing
  and SHARP, so all-reduce can run in the switches.
- **Partition keys (PKeys)** give each training tenant its own IB partition. The slurmctld
  prolog adds a job's nodes to the tenant PKey through the UFM REST API and the epilog removes
  them. NCCL uses the partition through `NCCL_IB_PKEY`. Nodes outside the partition cannot
  reach the job's queue pairs.
- **Telemetry.** UFM exports port counters to Prometheus. A port with rising symbol errors
  raises the link-flap runbook before it fails.

### 9.2 Storage and in-band network: Spectrum-X Ethernet with MLAG

One converged 400GbE fabric per site carries storage, in-band management and service traffic.
SuperPOD allows either IB or Ethernet here. Ethernet is chosen so training and inference share
one storage network and the operations team runs one storage fabric (ADR-0002, ADR-0008).

![Figure 6. Node network attachment](figures/hld-04-node-networks.svg)

*Figure 6. How each node type attaches to the networks*

- **Leaf pair.** Two SN5600 switches form an MLAG pair joined by a 4 x 400G peer link.
- **Dual-homed servers.** Every GPU node, storage server and management server bonds two
  ports with LACP: port A to leaf A, port B to leaf B. Losing a leaf, a cable or a NIC port
  halves bandwidth for the affected servers and drops nothing (N8).
- **VLANs.** VLAN 200 (in-band) is untagged on the bond so PXE works. VLAN 300 (storage) is
  tagged. The leaves are the default gateway for both through VRR anycast addresses.
- **Lossless RoCE.** The storage class runs with PFC on one priority and ECN marking. RoCE LAG
  on the NICs keeps RDMA sessions on one member link and moves them if that link fails.
- **Routing.** Each leaf runs eBGP to both edge routers (BGP unnumbered) and to its peer over
  the peer link. Only the in-band /22 and loopbacks are advertised. The storage VLAN is not
  routed outside the site.
- **Bandwidth.** Each GPU node has 2 x 400 Gb/s (100 GB/s). The single-node read target is
  40 GB/s, so dataset reads never starve the GPUs. Aggregate storage bandwidth is set by the
  checkpoint restore and dataset staging targets in section 10.

### 9.3 Out-of-band network

A 1GbE switch in every rack connects BMCs, PDUs, switch management ports and heat exchanger
controllers. Rack switches uplink to a 10GbE aggregation pair in the network rack. The OOB
network is a separate routing domain with no route to tenant networks. Access is only through
the jump hosts, with MFA and session recording.

### 9.4 Site and inter-site connectivity

- Tenant traffic enters through redundant internet and private-line links, then the firewall
  HA pair, then the inference gateway. Training tenants upload data over private lines or
  encrypted object transfer.
- SIN1 and MAA1 connect through two diverse encrypted links. Only the model registry
  replicates over them. Tenant data and logs never cross (section 16).

### 9.5 IP addressing principles

- Each site owns a /16 (SIN1 10.10.0.0/16, MAA1 10.20.0.0/16). Kubernetes pod and service
  networks have their own /16s.
- Addresses are derived from the device inventory, so a node keeps the same last octet on
  every network. For example `sin1-dgx007` is 10.10.0.7 (BMC), 10.10.8.7 (in-band) and
  10.10.16.7 (storage).
- The full plan, with every device, is generated into `network/*-ip-plan.csv` and summarised in
  [LLD](LLD.md) section 6.

## 10. Storage

*Table 10. Storage tiers*

| Tier | SIN1 | MAA1 | Use |
|---|---|---|---|
| Node-local NVMe | 30.7 TB per DGX | Per OEM spec | Dataset staging, fast local checkpoint copy |
| Parallel file system | 2 PB, 100 GB/s read, 50 GB/s write, 8 servers | 0.5 PB, 40/20 GB/s, 4 servers | Datasets, checkpoints, model cache |
| Object storage (S3 API) | 10 PB, 8 servers | 4 PB, 4 servers | Raw data, checkpoint archive, model registry, logs |

- **Checkpointing.** The trainer writes a full checkpoint (0.98 TB) every 30 minutes. At
  50 GB/s that takes about 20 s, well under the 90 s target. Every sixth checkpoint is copied
  to object storage and kept for 30 days.
- **Model registry.** Signed model artefacts in object storage, versioned and immutable.
  Inference nodes pull from the local registry into a read-only model cache.
- **Quotas and isolation.** One project directory per tenant with quotas, POSIX ownership
  mapped from the tenant's account, and encryption at rest with per-tenant keys.

## 11. Power, cooling and racks

![Figure 7. Power budget](figures/hld-07-power-budget.svg)

*Figure 7. Facility power against contract, installed and with a second SU*

*Table 11. Power by site*

| Site | GPU racks | IT load | Facility load | Budget |
|---|---|---|---|---|
| SIN1 installed | 10 | 690 kW | 931 kW | 1,200 kW |
| SIN1 with second SU | 18 | 1,162 kW | 1,569 kW | 1,200 kW |
| MAA1 | 2 | 103 kW | 149 kW | 400 kW |

### 11.1 Rack density

Four DGX B200 per rack draw up to 57.35 kW, inside the 60 kW rear-door heat exchanger rating
(ADR-0006). MAA1 racks hold two nodes (28.6 kW) to suit its 45 kW limit. Rack positions are
in [LLD](LLD.md) section 4.

### 11.2 Power feeds

Every rack has four 415 V 63 A three-phase PDUs: A1 and A2 on UPS path A, B1 and B2 on UPS
path B. Each DGX has six power supplies: three on side A and three on side B. One side alone
carries the full load. The facility acceptance test pulls one side per rack under full GPU
load (test T-FAC-02).

### 11.3 Cooling

Rear-door heat exchangers remove heat at the rack, so the hall only sees the residual load.
At 57.35 kW per rack, each door removes about 195,700 BTU/h. [LLD](LLD.md) section 11 gives
airflow and chilled water figures.

### 11.4 Second scalable unit

The spine layer is already sized for SU2 and racks A11 to A18 are reserved. The facility load
would reach about 1.57 MW. Before ordering SU2 the program must either contract another
400 kW or move SU2 to a liquid-cooled platform with a lower facility PUE (open item O1).

## 12. Scheduling and platform services

### 12.1 Training: Slurm

Configuration is in [slurm/](../slurm/). Node, partition and topology lines are generated.

![Figure 8. Slurm layout](figures/lld-05-slurm-layout.svg)

*Figure 8. Slurm control plane, partitions and job flow*

- **Placement.** `topology/tree` with one switch domain per SU and a spine above. With one SU
  every job is one hop per rail. At two SUs Slurm packs jobs inside an SU before spreading.
- **Whole nodes.** The `batch` partition is exclusive. GPUs are bound through `gres.conf`
  (`AutoDetect=nvml`), so tasks get the CPU cores and NIC closest to their GPU.
- **Fair share.** One Slurm account per tenant, multifactor priority with fair share dominant,
  QoS for priority and preemptible work.
- **Tenant isolation.** `PrologSlurmctld` joins the job's nodes to the tenant's IB PKey and
  `EpilogSlurmctld` removes them. If removal fails, the nodes drain so they cannot carry the
  next tenant's job.
- **Health gates.** The node prolog runs DCGM health and a level-1 diagnostic and checks all
  eight IB rails are Active at 400G. A failing node drains itself with a reason. The epilog
  drains nodes with leftover GPU processes or new XID errors.
- **Failure recovery.** Jobs run with `--requeue` and a signal 10 minutes before the time
  limit. On a node failure Slurm requeues the job and the trainer resumes from the latest
  checkpoint, which keeps goodput above 90% (N2).

### 12.2 Inference: Kubernetes with the GPU Operator

![Figure 9. Kubernetes layout](figures/lld-06-kubernetes-layout.svg)

*Figure 9. Kubernetes inference cluster layout*

*Table 12. Kubernetes platform components*

| Component | Version | Role |
|---|---|---|
| NVIDIA GPU Operator | v26.7.3 | Driver, container toolkit, device plugin, feature discovery, MIG Manager, DCGM exporter |
| NVIDIA Network Operator | 26.10.1 | DOCA driver, RDMA shared device plugin, secondary networks for RoCE storage |
| Kueue | 0.21.2 | Tenant quotas, borrowing within a cohort, preemption |
| kube-prometheus-stack | 96.7.0 | Prometheus, Alertmanager, Grafana |

These are installed by the Terraform module in
[terraform/modules/k8s-gpu-platform](../terraform/modules/k8s-gpu-platform) with pinned chart
versions and values from [kubernetes/](../kubernetes/).

- Nodes are labelled into two pools: `kestrel.ai/gpu-pool=full` and `kestrel.ai/gpu-pool=mig`.
- Each tenant gets a namespace, a Kueue `ClusterQueue` with a guaranteed GPU quota and a
  borrowing limit, and a `ResourceQuota` that caps the same resources.
- Model servers run with pod anti-affinity across nodes, so the N+1 node absorbs a failure.

## 13. GPU partitioning with MIG

The GPU Operator runs with `mig.strategy: mixed`, so each MIG profile is a separate resource
and Kueue can quota them separately (ADR-0005). Layouts live in a custom mig-parted ConfigMap
and a node picks one with the label `nvidia.com/mig.config=<layout>`.

![Figure 10. MIG layouts](figures/lld-08-mig-layouts.svg)

*Figure 10. MIG layouts available on the MIG pool*

*Table 13. MIG layouts*

| Layout | Per node | Used for |
|---|---|---|
| `mixed-inference` (default) | GPUs 0-3: 2 x 3g.90gb each; GPUs 4-7: 7 x 1g.23gb each | 30B-class models on 3g.90gb, embeddings and small models on 1g.23gb |
| `all-1g.23gb` | 56 x 1g.23gb | Notebooks and development |
| `all-1g.45gb` | 32 x 1g.45gb | Memory-heavy small models |
| `all-2g.45gb`, `all-3g.90gb` | 24 x 2g.45gb or 16 x 3g.90gb | Re-balancing when demand shifts |
| `all-disabled` | 8 whole GPUs | Moving a node back to the full-GPU pool |

A test checks every layout fits one B200 (at most 7 compute slices and 180 GB per GPU).
Changing a node's layout drains its GPU pods first
([mig-reconfigure runbook](runbooks/mig-reconfigure.md)).

## 14. Observability

![Figure 11. Observability](figures/hld-09-observability.svg)

*Figure 11. Telemetry sources, collection and alert routing*

- **GPU.** DCGM exporter on every node at 15 s: utilisation, memory, temperature, power, XID
  errors, row-remap failures, NVLink errors.
- **Fabric.** UFM telemetry for IB ports. Switch telemetry and MLAG state from the Ethernet
  leaves.
- **Facility.** PDU and heat exchanger readings through the OOB network.
- **Alerts.** [kubernetes/monitoring/dcgm-alerts.yaml](../kubernetes/monitoring/dcgm-alerts.yaml).
  Every alert links a runbook and a test checks the runbook exists.
- **Service SLOs.** Gateway availability and time to first token per tenant, with burn-rate
  alerts.
- **Capacity.** A recorded rule for fleet GPU utilisation feeds the monthly quota review.

## 15. Security and multi-tenancy

![Figure 12. Security zones](figures/hld-10-security-zones.svg)

*Figure 12. Security zones and the controls between them*

*Table 14. Security controls by layer*

| Layer | Control |
|---|---|
| Compute fabric | One IB partition (PKey) per training tenant; UFM is the only subnet manager; management keys set |
| GPU | MIG gives each slice its own memory, cache and compute; full GPUs are not shared between tenants at the same time |
| Node | Exclusive nodes for training; GPU memory cleared and DCGM checked between jobs |
| Kubernetes | Namespace per tenant, pod security `restricted`, default-deny network policies, Kueue and ResourceQuota |
| Identity | SSO with MFA for operators; per-tenant service accounts; no shared admin accounts |
| Secrets | Central secrets manager per site; no secrets in Git; UFM credentials in a root-only netrc on the Slurm controllers |
| Management plane | BMCs and switch management on the OOB network; jump hosts with session recording |
| Supply chain | Signed container images and model artefacts; firmware only from vendor bundles with checksum verification |
| Compliance mapping | Singapore PDPA and MTCS for SIN1 tenants; India DPDP Act for MAA1 tenants |

## 16. Data residency and disaster recovery

![Figure 13. Residency and DR](figures/hld-08-residency-dr.svg)

*Figure 13. What stays in each site and what moves*

- **What stays.** Prompts, outputs, request logs, fine-tuning data, retrieval indexes and
  checkpoints stay in the tenant's home site. Each namespace carries a residency label and the
  gateway refuses to route a tenant outside its site.
- **What moves.** Signed base model weights replicate between the two registries.
- **Inference DR.** Serving is stateless. A tenant can opt in to failover. Their endpoint is
  then deployed in both sites and the gateway moves traffic only if the contract allows
  processing in the other country. The default is no cross-border failover.
- **Training DR.** A site loss stops training. Checkpoints in object storage let the job
  resume when capacity returns. RPO is 30 minutes of training; RTO depends on hardware
  recovery.
- **Platform state.** Slurm state and accounting databases, Kubernetes etcd, BCM and UFM
  configuration and Terraform state are backed up daily inside the site.

## 17. Operations model

*Table 15. Lifecycle phases*

| Phase | Activities | Document |
|---|---|---|
| Day 0 | Facility readiness, rack and cable plan, firmware baseline, BCM and UFM install | [Build and cutover](04-build-and-cutover.md) |
| Day 1 | Burn-in, fabric validation, performance and failover tests, acceptance | [Test and acceptance](05-test-and-acceptance.md) |
| Day 2 | Monitoring, incident response, runbooks, monthly firmware window, quarterly capacity review | [Operations](06-operations.md) |

Platform changes go through pull requests. CI runs the sizing checks, drift checks, YAML and
Terraform validation, manifest schema checks and shell linting. Rollouts are staged: one node,
one rack, then the rest, with DCGM and NCCL checks between stages.

## 18. Cost summary

Placeholder prices (USD) give the shape of the business case. The full model is in the
[business case](01-business-case-and-requirements.md) section 7.

*Table 16. Cost summary*

| Site | Capex | Power per year | Support per year | Cost per GPU-hour at 70% utilisation |
|---|---|---|---|---|
| SIN1 | 24.69M | 1.79M | 2.47M | 5.45 |
| MAA1 | 2.86M | 0.29M | 0.29M | 6.57 |

The biggest levers are utilisation (Kueue borrowing and MIG for small workloads) and power
price.

## 19. Risks and open items

*Table 17. Open items*

| ID | Item | Owner | Next step |
|---|---|---|---|
| O1 | SU2 exceeds the SIN1 power contract | Program | Price a 400 kW uplift against a liquid-cooled SU2 |
| O2 | Serving throughput per GPU is assumed | Platform | Load-test the tenant model at the latency SLO and update the config |
| O3 | Network Operator component image versions | Platform | Take them from the 26.10.1 release component matrix at deployment |
| O4 | Lead time for B200 systems and NDR optics | Procurement | Confirm delivery dates; keep B300 as a fallback (ADR-0001) |
| O5 | Cross-border failover terms | Legal | Standard clause for tenants who opt in |
| O6 | NVUE commands marked "check against release" | Network | Validate on the installed Cumulus release in the staging lab |

## 20. Pinned versions

*Table 18. Pinned versions*

| Component | Version |
|---|---|
| Slurm | 26.05 |
| NVIDIA GPU Operator Helm chart | v26.7.3 |
| NVIDIA Network Operator Helm chart | 26.10.1 |
| Kueue Helm chart | 0.21.2 |
| kube-prometheus-stack Helm chart | 96.7.0 |
| B200 GPU driver (minimum for MIG) | R570, 570.133.20 |
| Ethernet leaf OS | Cumulus Linux 5.x (release fixed at build) |
| UFM Enterprise | 6.27 or later (REST API used by the PKey prolog) |

## 21. Architecture decisions

*Table 19. Architecture decision records*

| ADR | Decision |
|---|---|
| [ADR-0001](adr/0001-dgx-b200-superpod-ra.md) | DGX B200 on the SuperPOD reference architecture |
| [ADR-0002](adr/0002-fabrics.md) | InfiniBand for compute, Ethernet RoCE for storage |
| [ADR-0003](adr/0003-spine-built-for-two-su.md) | Build the spine layer for two SUs on day 1 |
| [ADR-0004](adr/0004-slurm-training-kubernetes-inference.md) | Slurm for training, Kubernetes for inference |
| [ADR-0005](adr/0005-mig-mixed-strategy.md) | MIG mixed strategy on a dedicated pool |
| [ADR-0006](adr/0006-rear-door-cooling.md) | Rear-door heat exchangers, four nodes per rack |
| [ADR-0007](adr/0007-data-residency-and-dr.md) | Data residency and opt-in DR |
| [ADR-0008](adr/0008-mlag-storage-leaf-pair.md) | MLAG leaf pair with dual-homed servers for storage and in-band |

## 22. Requirements traceability

*Table 20. Requirements to design, artefact and test*

| Req | Met by (section) | Artefact | Acceptance test |
|---|---|---|---|
| F1 | 6, 7.1, 9.1 | `config/sites.yaml`, sizing report | T-PERF-02 NCCL full pod, T-PERF-04 MFU smoke run |
| F2 | 10, 12.1 | `slurm/jobs/llm-pretrain.sbatch` | T-STO-03 checkpoint write and restore, T-FAIL-03 node loss resume |
| F3 | 6, 7.2, 12.2 | `kubernetes/inference/llm-deployment.yaml` | T-PERF-05 serving load test |
| F4 | 13 | `kubernetes/gpu-operator/mig-parted-config.yaml` | T-K8S-03 MIG layout apply |
| F5 | 12.2 | `kubernetes/kueue/flavors-and-queues.yaml` | T-K8S-04 quota and borrowing |
| F6 | 9.1, 15 | `slurm/ctld.d/ib-pkey.sh`, `slurm/ib-pkeys.csv` | T-SEC-01 PKey isolation |
| N1 | 9.2, 12.2 | Anti-affinity, N+1 nodes | T-FAIL-04 inference node loss |
| N2 | 12.1 | Requeue and resume | T-FAIL-03 |
| N3 | 12.1, 17 | Prolog and epilog drains, RMA runbook | T-OPS-02 drain timing |
| N4 | 16 | Gateway residency label, registry replication policy | T-SEC-04 residency check |
| N5 | 9.3, 15 | OOB design, PKeys, MIG, network policies | T-SEC-01 to T-SEC-03 |
| N6 | 14 | `kubernetes/monitoring/` | T-OPS-01 alert to runbook |
| N7 | 17, 20 | CI workflow, pinned versions | T-OPS-03 CI gate |
| N8 | 9.2, 11.2 | MLAG pair, A and B feeds, 8 spines | T-FAIL-01 leaf loss, T-FAC-02 feed pull, T-FAIL-02 spine loss |

## 23. Glossary

*Table 21. Glossary*

| Term | Meaning |
|---|---|
| BCM | NVIDIA Base Command Manager, cluster provisioning and management |
| DCGM | NVIDIA Data Center GPU Manager, GPU health and telemetry |
| HGX | NVIDIA GPU baseboard used in OEM servers |
| MFU | Model FLOPs utilisation, the share of peak GPU throughput a training job achieves |
| MIG | Multi-Instance GPU, hardware partitioning of one GPU |
| MLAG | Multi-chassis link aggregation: one server bond spread across two switches |
| NCCL | NVIDIA Collective Communications Library |
| PKey | InfiniBand partition key, the IB equivalent of a VLAN |
| RDHx | Rear-door heat exchanger |
| SU | Scalable unit, 31 DGX nodes with their 8 leaf switches |
| UFM | NVIDIA Unified Fabric Manager, the IB subnet manager and telemetry service |
| VRR | Virtual router redundancy, an anycast default gateway shared by both leaves |
