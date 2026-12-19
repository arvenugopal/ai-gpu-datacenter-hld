# High-level design: AI training cluster, one DGX B200 scalable unit, Singapore

| Item | Value |
|---|---|
| Document | KSA-DES-002, high-level design |
| Version | 3.1, December 2026. Adds the AI platform (section 11) to v3.0 |
| Status | Draft for design review |
| Author | Venugopal A.R. |
| Scope | One NVIDIA DGX SuperPOD scalable unit (31 x DGX B200, 248 GPUs) in one Singapore colocation hall, and the AI platform that takes data to a served model |
| Basis | NVIDIA DGX SuperPOD B200 reference architecture (RA), vendor datasheets, published 2026 prices. Every figure is sourced, a labelled design choice, or a numbered assumption |
| Status of build | Reference design. Nothing is bought or deployed |

## Contents

1. [Scope and what changed from v2.0](#1-scope-and-what-changed-from-v20)
2. [Requirements](#2-requirements)
3. [Design decisions](#3-design-decisions)
4. [Bill of materials](#4-bill-of-materials)
5. [Floor layout and racks](#5-floor-layout-and-racks)
6. [Power and cooling](#6-power-and-cooling)
7. [Compute fabric](#7-compute-fabric)
8. [Storage fabric and storage sizing](#8-storage-fabric-and-storage-sizing)
9. [In-band and out-of-band networks](#9-in-band-and-out-of-band-networks)
10. [Software stack and versions](#10-software-stack-and-versions)
11. [AI platform: from data to a served model](#11-ai-platform-from-data-to-a-served-model)
12. [What the cluster delivers](#12-what-the-cluster-delivers)
13. [Cost model](#13-cost-model)
14. [Rollout, phases and gates](#14-rollout-phases-and-gates)
15. [Acceptance criteria](#15-acceptance-criteria)
16. [Risks](#16-risks)
17. [Assumptions register](#17-assumptions-register)
18. [Open items for the LLD](#18-open-items-for-the-lld)
19. [Sources](#19-sources)

## 1. Scope and what changed from v2.0

This HLD is for one training cluster that a build team can order, rack, cable and accept. It
covers one scalable unit (SU) of the NVIDIA DGX SuperPOD B200 RA, built in one colocation hall in
Singapore, for one organisation with several internal teams.

In scope: compute, compute fabric, storage fabric and storage, in-band and out-of-band networks,
rack and floor layout, power and cooling requirements on the facility, software stack, the AI
platform from data intake to a served and monitored model, cost, rollout and acceptance.

Out of scope: the building itself (the colocation provider owns power, cooling and fire
suppression), WAN design beyond the hand-off ports, the models themselves, and the applications
that call them.

v3.1 adds the AI platform (section 11). It also replaces the software and support allowance with
NVIDIA's published AI Enterprise price, adds the support terms NVIDIA makes mandatory for a
SuperPOD, and records NVIDIA's support position on Kubernetes.

v2.0 was rejected as not practical. The review findings and the fix for each:

| v2.0 problem | Why it is not practical | v3.0 fix |
|---|---|---|
| Two-country, multi-tenant sovereign cloud | The RA states SuperPOD supports multiple teams through Base Command Manager and does not support multitenancy | One site, one organisation, teams separated by Slurm accounts and Kubernetes namespaces |
| 4 DGX per rack (about 57 kW) | The RA rack holds 2 DGX B200. 57 kW air-cooled racks are hard to source in colocation | 2 DGX per rack, 28.6 kW maximum, facility asked for 30 kW per rack |
| Spine count did not match the RA | 1 SU needs 4 spines, not 8 | Leaf, spine and cable counts copied from RA Table 4 |
| Placeholder prices and invented throughput numbers | A finance or build team cannot plan on them | Published prices with sources, ranges where prices vary, and an assumptions register with an owner for each gap |
| Tutorial and course content | Not part of a design deliverable | Removed |

## 2. Requirements

| ID | Requirement | Source |
|---|---|---|
| R1 | Train dense models up to 70B parameters on one cluster, with a 1T-token run finishing in under 3 weeks | Business requirement |
| R2 | Serve fine-tuned models from the same cluster on a separate partition | Business requirement |
| R3 | Data stays in Singapore | Business requirement |
| R4 | Non-blocking compute fabric across all GPUs in the cluster | RA |
| R5 | Storage read at least 40 GB/s per DGX; aggregate 125 GB/s read and 62 GB/s write for 1 SU (enhanced tier) | RA Table 6 |
| R6 | Write a 70B checkpoint in under 20 seconds | Derived from R1 and R5 |
| R7 | Facility: 30 kW per rack air cooling, 500 kW IT for 19 racks, contained hot aisle | Section 6 |
| R8 | Build cost and run cost known before the purchase order, with a comparison to renting the same GPUs | Business requirement |
| R9 | Phased build: a pilot proves power, cooling, fabric and storage before the bulk of the spend is racked | Business requirement |
| R10 | Every served model can be traced to its dataset version, code version, checkpoint and evaluation result | Business requirement |
| R11 | Applications reach models through one authenticated API, with quotas per team, request logs kept in Singapore, and input and output guardrails | Business requirement |
| R12 | A bad model version can be rolled back in minutes without a redeploy | Business requirement |

## 3. Design decisions

| ID | Decision | Reason |
|---|---|---|
| D1 | One SU: 31 DGX B200, 248 GPUs | RA building block. One DGX position goes to the UFM servers (RA Table 4). 1,116 PF dense FP8 meets R1 (section 12) |
| D2 | 2 DGX per rack | RA rack design. Keeps each rack at 28.6 kW, which air-cooled colocation halls can supply |
| D3 | InfiniBand NDR compute fabric, rail-optimised, 8 leaf and 4 spine QM9700 | RA for 1 SU. Non-blocking (R4) |
| D4 | Separate InfiniBand storage fabric, 2 leaf and 2 spine QM9700 | RA keeps storage traffic off the compute fabric. Uses the DGX BlueField-3 InfiniBand ports |
| D5 | Two parallel file system appliances, sized by the vendor to R5 | Enhanced tier for checkpoint-heavy LLM training. Vendor commits to the numbers in the contract |
| D6 | Slurm on Base Command Manager for training; Kubernetes for inference | Slurm is the SuperPOD scheduler. Kubernetes on the inference partition depends on NVIDIA's support position (D12). Teams are separated by Slurm accounts and Kubernetes namespaces |
| D7 | Default split 27 DGX training, 4 DGX inference, changed in BCM by node category | Meets R2 without a second cluster |
| D8 | Singapore wholesale colocation, not an owned building | 500 kW is too small for an own build. Colocation is priced per kW (section 13) |
| D9 | No separate inference hardware in this phase | Inference partition on the same DGX nodes. Revisit at the 6-month capacity review |
| D10 | Training jobs run as NGC containers through Slurm with pyxis and enroot | The container path NVIDIA supports on SuperPOD (SuperPOD FAQ). The same image runs in test and production |
| D11 | Training stack is NeMo Framework (Megatron-Core, Transformer Engine) | FP8 training is needed for R1 (section 12). Open source, so the training partition needs no per-GPU software licence |
| D12 | Kubernetes only on the 4-node inference partition, with NVIDIA's written support position before G0 | NVIDIA states that replacing Slurm with Kubernetes moves the system to BasePOD support terms. Fallback: serve the same containers under Slurm (K9) |
| D13 | Serve with NVIDIA NIM where a tuned B200 profile exists, vLLM otherwise, behind one gateway on the OpenAI-style chat completions API | Applications do not change when the engine changes |
| D14 | NVIDIA AI Enterprise licensed for the 32 inference GPUs only | Licensed per GPU on hosts that run its software. Saves about 0.97M a year against licensing all 248 GPUs (section 13.2) |
| D15 | MLflow for experiment tracking and the model registry. A registry alias decides which version serves | Gives R10 lineage. Rollback is moving the alias back (R12) |
| D16 | 1 PB usable S3-compatible object store for raw data, curated data, checkpoint archive and model artefacts | The parallel file system is sized for speed, not to hold every dataset and checkpoint for four years |
| D17 | No model is served until it passes a fixed evaluation suite | The eval gate is the only way a registry alias moves |

## 4. Bill of materials

Part numbers are from RA Table 7 (4 SU list), scaled to 1 SU by this design. Quantities include
no spares; the LLD adds a spares list.

| Item | Part number | Qty | Where | Source for qty |
|---|---|---|---|---|
| DGX B200 (8 x B200, 1,440 GB HBM3e, 2 TB RAM) | Per NVIDIA quote | 31 | A01 to B08 | RA Table 4, 1 SU |
| QM9700 NDR switch, compute fabric | 920-9B210-00FN-0M0 | 12 (8 leaf, 4 spine) | N1, N2 | RA Table 4, 1 SU |
| QM9700 NDR switch, storage fabric | 920-9B210-00FN-0M0 | 4 (2 leaf, 2 spine) | N2 | Design (D4) |
| SN5600 Ethernet switch, in-band | 920-9N42F-00RI-7C0 | 2 | N2 | Design, MLAG pair |
| SN2201 Ethernet switch, out-of-band | 920-9N110-00F1-0C0 | 4 | N1 (2), N2, M1 | Design, port count section 9 |
| UFM server | Per NVIDIA quote | 2 | N2 | RA (one DGX position) |
| Management server (2 socket x86, 24+ cores, 384 GB, 2 x 480 GB RAID 1, 7.68 TB NVMe, 4 x NDR, TPM) | Per quote | 5 | M1 | RA spec; count is a design choice (2 BCM head, 3 Kubernetes control plane) |
| Parallel file system appliance | Per storage vendor | 2 | M1 | D5 |
| Service node (same spec as management server) | Per quote | 3 | M1 | Design: gateway, MLflow, guardrails (A16) |
| Object store node, about 2 PB raw across 4 nodes, 1 PB usable after erasure coding | Per storage vendor | 4 | M1 | D16, A14 |
| Rack | Legrand NVIDPD13 | 19 | All | RA rack model |
| PDU | Raritan PX3-5878I2R-P1Q2R1A15D5 or PX3-5747V-V2 | 2 per rack (38) | All | RA Table 7 models; LLD picks per rack |
| DGX-side transceiver, compute (2 x 400G, flat top) | 980-9I51A-00NS00 | 124 | DGX | 4 per DGX |
| Switch-side transceiver, compute (2 x 400G, finned) | 980-9I510-00NS00 | 382 | Leaf and spine | 126 leaf down, 128 leaf up, 128 spine down |
| UFM-side transceiver | 980-9I51S-00NS00 | 2 | UFM | RA part |
| NDR multimode fibre, 30 m | 980-9I570-00N030 | 508 links (lengths set in LLD) | Compute fabric | RA Table 4: 252 + 256 |
| DGX BlueField-3 transceiver, 400G QSFP112 | 980-9I693-00NS00 | 124 (62 storage, 62 in-band) | DGX | 2 BF-3 per DGX, 2 ports each |
| Switch-side transceiver, storage fabric | 980-9I510-00NS00 | 80 plus storage appliance ports | Storage leaf and spine | Section 8 |
| 800G DR8 transceiver, in-band | 980-9I510-F4NS00 | Set in LLD | SN5600 | Breakout plan in LLD |

All fabric cabling is multimode fibre, as in the RA.

## 5. Floor layout and racks

![Figure 1. Floor layout](hld/figures/hld3-01-floor-layout.svg)

*Figure 1. 19 racks in two rows around a contained hot aisle*

| Rack | Contents | Max kW |
|---|---|---|
| A01 to A08, B01 to B07 | 2 x DGX B200 each, fibre patch panel | 28.6 each |
| B08 | 1 x DGX B200 (the 31st node) | 14.3 |
| N1 | 8 compute leaf QM9700, 8 rail patch panels, 2 SN2201 | 14.0 |
| N2 | 4 compute spine, 4 storage QM9700, 2 SN5600, 2 UFM, 1 SN2201 | 20.0 |
| M1 | 5 management servers, 3 service nodes, 2 storage appliances, 4 object store nodes, 1 SN2201 | 19.1 |

The network racks sit in the middle of each row. That keeps every DGX within four racks of its
leaf switch, so the 30 m fibre in the BOM covers every run with slack.

![Figure 2. Rack elevations](hld/figures/hld3-02-rack-elevations.svg)

*Figure 2. Front elevations. DGX at U3 to U12 and U16 to U25*

Each DGX B200 is 10U and weighs 142.4 kg. Two per rack is 285 kg of compute before rack, PDUs and
cabling. The colocation floor loading is confirmed in the contract (A1).

## 6. Power and cooling

Figures are nameplate maximum. The facility is sized to maximum. Running cost
in section 13 uses an average.

| Device | Max power | Source |
|---|---|---|
| DGX B200 | 14.3 kW | DGX B200 user guide |
| QM9700 | 1.72 kW with active cables (747 W typical, passive) | QM9700 specifications |
| SN5600 | 2.08 kW with 64 optics (SN5610 figure, same ASIC, used as proxy) | SN5000 specifications |
| SN2201 | 98 W typical | SN2201 specifications |
| UFM server | 1.0 kW allowance | A8 |
| Management server | 1.0 kW allowance | A8 |
| Storage appliance | 3.0 kW allowance | A8 |
| Service node | 1.0 kW allowance | A8 |
| Object store node | 1.25 kW allowance | A8 |

![Figure 3. Power per rack](hld/figures/hld3-05-rack-power.svg)

*Figure 3. Power per rack at maximum load*

| Item | Value |
|---|---|
| Total IT load at maximum | 496.4 kW |
| Facility requirement | 30 kW per rack, 500 kW IT for the hall, 2N power to every rack (two PDUs on separate feeds) |
| Heat to remove per compute rack | 28.6 kW, about 97,600 BTU/hr (2 x 48,794 BTU/hr, DGX user guide) |
| DGX inlet range | 10 to 35 °C (DGX user guide). The colocation SLA is expected to be tighter |
| DGX airflow | 1,550 CFM each, 3,100 CFM per compute rack |
| DGX power supplies | 6 x 3.3 kW, 5+1. Three PSUs on each PDU, so one feed can fail |

The RA example shows more than 25 kW per rack and allows the layout to change to local power.
If the hall cannot supply 30 kW per rack by air, the fallbacks are rear-door heat exchangers
(provided by the colocation) or 1 DGX per rack, which needs 15 more racks of floor. Either is
decided before the colocation contract is signed (gate G0).

## 7. Compute fabric

![Figure 4. Compute fabric](hld/figures/hld3-03-compute-fabric.svg)

*Figure 4. Rail-optimised fat tree. Rail k of every DGX lands on leaf k*

| Item | Count | Source |
|---|---|---|
| Compute ports per DGX | 8 x NDR 400 Gb/s (ConnectX-7, one per GPU) | DGX user guide |
| Leaf switches | 8 QM9700 | RA Table 4, 1 SU |
| Spine switches | 4 QM9700 | RA Table 4, 1 SU |
| Node and UFM links | 252 (248 DGX + 4 UFM) | RA Table 4 |
| Leaf to spine links | 256 (32 per leaf, 8 to each spine) | RA Table 4 |
| Ports per leaf | 32 down, 32 up. Non-blocking | Derived |
| Subnet manager | UFM, 2 servers, active and standby | RA |

GPUs on the same rail in different DGX talk through one leaf switch. Traffic between rails goes
through the spine. NCCL uses all 8 rails; the job scripts set every HCA.

## 8. Storage fabric and storage sizing

| Item | Value | Basis |
|---|---|---|
| DGX storage ports | 2 per DGX (InfiniBand port of each BlueField-3), 62 in total | DGX user guide |
| Storage leaf switches | 2 QM9700, 31 ports down and 24 up each | Design. Up to down ratio about 4:3 |
| Storage spine switches | 2 QM9700, 24 ports from leaves, 40 left for storage and management servers | Design |
| Line rate per DGX | 2 x 400 Gb/s = 100 GB/s | Above the 40 GB/s RA minimum |
| Aggregate target | 125 GB/s read, 62 GB/s write | RA Table 6, 1 SU enhanced tier |
| Appliances | 2. Vendor sizes to the target and commits to it in the contract | D5 |

The 4:3 oversubscription at the storage leaf still gives each DGX far more than the 40 GB/s
minimum. The appliances set the aggregate limit before the fabric does.

Checkpoint check for R6:

| Step | Value | Source |
|---|---|---|
| Bytes per parameter in a checkpoint (weights and Adam states, no gradients) | 14 | ZeRO paper |
| 70B checkpoint size | 70e9 x 14 = 0.98 TB | Derived |
| Write time at 62 GB/s | about 16 s | Derived. Meets R6 |
| Read time at 125 GB/s (restart) | about 8 s | Derived |

One appliance of the candidate class is published at up to 140 GB/s read (DDN AI400X3, July
2025). No write figure is published, so write is the number the vendor must commit to (A5).

User home directories use NFS at 100 Gb/s or more, per the RA. An existing NFS service can be
reused.

## 9. In-band and out-of-band networks

| Network | Switches | Ports used | Purpose |
|---|---|---|---|
| In-band | 2 x SN5600, MLAG pair | 62 DGX ports (2 per DGX, bonded at 200 Gb/s per node, per the RA), management and service nodes, storage front end, object store nodes (2 x 100GbE each), 2 x 400G uplinks per switch to the site network (A9) | Provisioning, Slurm and Kubernetes traffic, user access, data intake to the object store, inference ingress through the gateway |
| Out-of-band | 4 x SN2201 (48 x 1GbE, 4 x 100G each) | About 107 of 192: 31 DGX BMC, 16 QM9700, 2 SN5600, 38 PDUs, 12 server BMC (management, service, object store), 2 UFM, storage management | BMC, switch and PDU management |

The DGX 10GbE host port is not used. Provisioning runs over in-band, as in the RA.

## 10. Software stack and versions

| Layer | Component | Version | Note |
|---|---|---|---|
| Node OS | DGX OS | Release current at Phase 0 | Pinned in the LLD |
| GPU driver | R620 Long Term Support Branch | 620.70.10 | Changed from R570, now at end of support. Reasons and full version matrix in the software stack LLD (KSA-DES-007) |
| Cluster manager | NVIDIA Base Command Manager | Release current at Phase 0 | RA. Provisions all nodes and switches |
| Fabric manager | UFM | 6.27 or later | RA |
| Training scheduler | Slurm | 26.05 | topology/tree matched to the rails |
| Containers on Slurm | enroot and pyxis | Release current at Phase 0 | SuperPOD FAQ. Jobs name an NGC image in the batch script |
| Kubernetes GPU stack | NVIDIA GPU Operator | v26.7.3 | Pinned in Terraform |
| Kubernetes networking | NVIDIA Network Operator | 26.10.1 | Pinned in Terraform |
| Kubernetes queueing | Kueue | 0.21.2 | Pinned in Terraform. Quotas per team |
| Monitoring | kube-prometheus-stack | 96.7.0 | Pinned in Terraform. DCGM exporter for GPU metrics |
| Switch OS | Cumulus Linux (SN5600, SN2201) | 5.x | LLD pins the release |
| Software subscription | NVIDIA AI Enterprise | Current release at Phase 0 | 32 inference GPUs (D14, A15) |

Run:ai is included in the NVIDIA AI Enterprise licence. It is an alternative to Kueue for the
inference partition, decided at gate G1. The AI platform components are in section 11.

## 11. AI platform: from data to a served model

Sections 4 to 10 give the cluster. This section gives what runs on it, so that a team can take
data in, train or fine-tune a model, check it, serve it to applications and watch it in use.

![Figure 5. AI platform](hld/figures/hld3-06-ai-platform.svg)

*Figure 5. Components, where they run, and the one path a model takes to reach an application*

### 11.1 Components

| Layer | Component | Runs on | Licence | Basis |
|---|---|---|---|---|
| Data store | S3-compatible object store, 1 PB usable. Buckets for raw, curated, checkpoint archive and model artefacts | 4 object store nodes, M1 | Vendor quote | D16 |
| Data preparation | Clean, deduplicate and tokenise as Slurm jobs. Output to the parallel file system | Training partition | Open source | D10 |
| Training and fine-tuning | NeMo Framework container from NGC (Megatron-Core, Transformer Engine FP8), launched by Slurm with pyxis | Training partition, 27 DGX | Open source | D10, D11 |
| Hot storage | Parallel file system: training reads, live checkpoints | 2 appliances | Section 8 | D5 |
| Tracking and registry | MLflow tracking server and model registry. PostgreSQL backend. Artefacts in the object store | Service nodes | Open source | D15 |
| Evaluation | EleutherAI lm-evaluation-harness with the vLLM backend, plus each team's own task tests | Inference partition | Open source | D17 |
| Serving | NVIDIA NIM for LLMs where the support matrix lists a B200 profile; vLLM otherwise. Both expose /v1/chat/completions | Inference partition, 4 DGX, Kubernetes | NIM under AI Enterprise; vLLM open source | D13, D14 |
| Gateway | One API gateway: team keys, quotas, rate limits, request log. Product chosen in the LLD | Service nodes | LLD | R11 |
| Guardrails | NeMo Guardrails input and output rails, called by the gateway. Rails that need a model call a small model on the inference partition | Service nodes, inference partition | Open source | R11 |
| Queueing | Kueue quotas per team, or Run:ai (G1 decision) | Inference partition | Open source or AI Enterprise | Section 10 |
| Monitoring | DCGM exporter and Prometheus for GPUs; serving metrics from NIM and vLLM; gateway request log | Kubernetes control plane, service nodes | Open source | Section 10 |

### 11.2 The path a model takes

| Step | What happens | Check before the next step | Record kept |
|---|---|---|---|
| 1. Intake | A dataset lands in the raw bucket | Data owner confirms the right to use it; personal data reviewed under the PDPA | Dataset register entry: source, licence, owner, review date |
| 2. Curate | Clean, deduplicate, tokenise | Row counts and token counts match the run plan | Dataset version in the curated bucket |
| 3. Train or fine-tune | Slurm job with a pinned NGC image | Loss curve and throughput in range | MLflow run: image digest, code commit, dataset version, parameters |
| 4. Checkpoint | Live checkpoints on the parallel file system, kept ones copied to the object store | Checksum on copy | Checkpoint path linked to the MLflow run |
| 5. Evaluate | Fixed suite runs on the candidate | Every metric at or above the version that serves now | Eval results attached to the model version |
| 6. Promote | Registry alias moves to the new version | Only the eval job can move the alias | Alias history in MLflow |
| 7. Serve | NIM or vLLM loads the aliased version behind the gateway | Health check and a smoke prompt set | Deployment record with model version |
| 8. Monitor | Metrics, guardrail blocks and request logs | Alert thresholds from the G1 baseline | Prometheus and gateway logs, kept in Singapore |

Rollback (R12) moves the alias back to the previous version. Serving reloads it. Nothing is
rebuilt.

### 11.3 Object store sizing

| Content | Size | Basis |
|---|---|---|
| Raw and curated text | 400 TB | Allowance A14. A 1T-token dataset is about 4 TB tokenised at 4 bytes per token; raw sources before filtering are many times larger |
| Tokenised dataset versions | 25 TB | About 6 versions of a 4 TB set |
| Checkpoint archive | 50 TB | 50 kept checkpoints of 0.98 TB (section 8) |
| Model artefacts and eval results | 25 TB | 70B model is 140 GB in BF16; versions, adapters, logs |
| **Total** | **500 TB** | 1 PB usable gives two times headroom |

### 11.4 Inference capacity

The NIM support matrix lists a B200 profile for Llama 3.1 70B Instruct at NVFP4 with tensor
parallel size 2. On that profile the 32 inference GPUs hold up to 16 copies of a 70B model.
Smaller models can share a GPU through MIG (section 10).

Tokens per second and latency depend on prompt and answer length, so this HLD does not state
them. They are measured at G1 on one DGX with the organisation's own prompt mix and become the
sizing baseline. If demand outgrows 4 DGX, BCM moves nodes from training to inference (D7) and
AI Enterprise licences are added for those GPUs.

### 11.5 Licensing and support

| Item | Position | Source |
|---|---|---|
| NVIDIA AI Enterprise | USD 4,500 per GPU per year list, or USD 18,000 per GPU for 4 or 5 years. Licensed per GPU on every host that runs its software. Includes Run:ai | NVIDIA AI Enterprise licensing guide, pricing (Nov 2026) |
| AI Enterprise with DGX B200 | Not confirmed whether the DGX purchase includes a subscription. List price is used until the quote says otherwise | A15 |
| NIM | Free for development to NVIDIA Developer Program members. Production use is under AI Enterprise | NVIDIA technical blog (Jul 2024); A15 |
| SuperPOD support | Standard three-year Enterprise Support Services are mandatory for each system, and a Premium TAM for each deployment | DGX SuperPOD FAQ |
| Kubernetes on SuperPOD | NVIDIA states that changing the software stack, for example Kubernetes in place of Slurm, moves support to DGX BasePOD terms | DGX SuperPOD FAQ. D12, K9 |
| Multitenancy | SuperPOD is not designed for multi-tenant use. Teams share through accounts, namespaces and quotas | DGX SuperPOD FAQ and RA. K7 |

### 11.6 Data protection

Training data and request logs stay in Singapore (R3), including backups. A dataset with personal
data enters the curated bucket only after review under the Personal Data Protection Act. Request
logs hold prompts, so their retention period is set with the data protection officer before G2
(K11).

## 12. What the cluster delivers

| Item | Value | Basis |
|---|---|---|
| GPUs | 248 B200 | D1 |
| GPU memory | 31 x 1,440 GB = 44.6 TB HBM3e | DGX datasheet |
| Peak dense FP8 | 31 x 36 PF = 1,116 PF | DGX datasheet: 72 PF sparse, dense is half |
| Peak dense FP8, training partition (27 DGX) | 972 PF | D7 |
| Inference partition (4 DGX, 32 GPUs) | Up to 16 copies of a 70B model at NVFP4 | Section 11.4 |

Training time for R1, using 6 x parameters x tokens FLOPs (Kaplan et al.):

| Step | Value |
|---|---|
| Work for 70B parameters and 1T tokens | 6 x 70e9 x 1e12 = 4.2e23 FLOPs |
| Model FLOPs utilisation | 35% (A4, measured in the pilot) |
| Time on 27 DGX at FP8 | 4.2e23 / (972e15 x 0.35) = 1.23e6 s, about 14.3 days |
| Time on all 31 DGX at FP8 | about 12.4 days |

Both meet R1. At BF16 the time doubles, to about 29 days on 27 DGX, which misses R1. FP8 training
is therefore a requirement on the training stack, tested in the pilot.

## 13. Cost model

All amounts in USD unless marked. Prices exclude GST and import duty. SGD converted at
1 USD = 1.29 SGD (A13).

### 13.1 Capital cost

| Item | Low | Base | High | Basis |
|---|---|---|---|---|
| 31 x DGX B200 | 13.95M | 15.50M | 17.05M | USD 450k to 550k per 8-GPU system (Thunder Compute estimate, via Glamdring Research, Sep 2026). A European reseller lists DGX B200 at EUR 455k to 628k |
| Network: 16 QM9700, 2 SN5600, 4 SN2201, 2 UFM, about 700 transceivers, fibre | 1.87M | 1.87M | 1.87M | Allowance A8, replaced by quote |
| Storage, 2 appliances | 1.00M | 1.00M | 1.00M | Allowance A8 |
| Management servers, 5 | 0.13M | 0.13M | 0.13M | Allowance A8 |
| Racks and PDUs, 19 racks | 0.21M | 0.21M | 0.21M | Allowance A8 |
| Service nodes, 3 | 0.08M | 0.08M | 0.08M | Allowance A8 |
| Object store, 1 PB usable | 0.30M | 0.30M | 0.30M | Allowance A14, USD 300 per usable TB |
| Integration and installation, 3% | 0.53M | 0.57M | 0.62M | Allowance A8 |
| **Total capital** | **18.05M** | **19.65M** | **21.25M** | |

All-in cost per DGX at base: 19.65M / 31 = about 0.63M. A full compute rack (2 DGX with its share
of network, storage, platform and installation) is about 1.27M.

### 13.2 Running cost per year, base case

| Item | Calculation | Per year | Basis |
|---|---|---|---|
| Colocation rent | 500 kW x USD 403 per kW per month x 12 | 2.42M | Singapore wholesale benchmark USD 403, range 330 to 475 (coloprice.com Q3 2026 index, via TechInfraHub). Range gives 1.98M to 2.85M |
| Energy | 496.4 kW x 75% average (A3) x PUE 1.3 (A6) x 8,760 h = 4.24 GWh, at SGD 0.2859 per kWh | SGD 1.21M, about 0.94M | SP Group tariff Q4 2026, before GST. A colocation contract may pass power through at its own rate (A2) |
| Hardware support and Premium TAM | 5% of hardware cost. The three-year term is mandatory and bought with the systems | 0.95M | Allowance A7. Mandatory terms from the SuperPOD FAQ |
| NVIDIA AI Enterprise | 32 inference GPUs x USD 4,500 | 0.14M | NVIDIA list price (A15) |
| Operations staff | 4 infrastructure FTE and 1 ML platform FTE x SGD 200k loaded | SGD 1.00M, about 0.78M | Allowance A10 |
| **Total running cost** | | **5.23M** | |

Licensing AI Enterprise on all 248 GPUs would cost 1.12M a year, 0.97M more than D14.

Rent is the largest running cost. In Singapore it is the highest in the region (Hong Kong USD 295,
Tokyo USD 280 in the same index). A Johor, Malaysia site with a low-latency link to Singapore is
worth a quote if R3 allows it.

### 13.3 Cost per GPU-hour and build or rent

| Item | Value |
|---|---|
| Depreciation, 4 years straight line (A12) | 4.91M per year |
| Total cost per year (depreciation + running) | 10.14M |
| Cost per GPU-hour at 50% utilisation | 9.34 |
| Cost per GPU-hour at 70% utilisation (A11) | 6.67 |
| Cost per GPU-hour at 85% utilisation | 5.49 |
| Cloud B200 on demand, per GPU-hour (Sep 2026) | Modal 6.25, Lambda 6.69, RunPod 6.79, CoreWeave 8.60 |
| Break-even against the cheapest on-demand price | about 75% sustained utilisation (about 82% if AI Enterprise covers all 248 GPUs) |

Cost of capital is not included; at any interest rate it raises the break-even.

The build only beats renting if the organisation keeps the GPUs busy above about 75% for four
years, or if R3 rules out a cloud provider. The cloud prices are for bare GPUs; the platform in
section 11 is needed in either case. Committed-term cloud prices are lower than on-demand
and are not published, so gate G0 needs two 3-year reserved quotes for 248 B200 GPUs in a
Singapore region. If a reserved quote is below the own-build cost at the expected utilisation,
renting is the recommendation.

## 14. Rollout, phases and gates

![Figure 6. Phases and gates](hld/figures/hld3-04-phases.svg)

*Figure 6. Each phase starts only when the gate before it passes*

| Phase | Work | Depends on |
|---|---|---|
| G0, investment decision | Cost model with vendor quotes, reserved cloud quotes, colocation contract for 19 racks at 30 kW and 500 kW IT. NVIDIA's written support position for Kubernetes on the inference partition | Quotes for A1, A2, A7, A8, A14, A15 |
| Phase 0, pilot | Hall ready for 19 racks. Build N1, N2 and M1 in full. 4 DGX in A01 and A02. 1 storage appliance. Object store, service nodes, MLflow and gateway. BCM, UFM, Slurm on the pilot nodes | G0. Network and storage lead times |
| G1 | Racks A01 and A02 hold 28.6 kW with inlet in range. Pilot benchmarks recorded, including inference on 1 DGX. A3 to A6 replaced with measured values. Kueue or Run:ai chosen | Phase 0 |
| Phase 1, full unit | 27 more DGX in 14 racks. Second storage appliance. Full fabric burn-in. Slurm and Kubernetes partitions live. First model served end to end | G1. DGX delivery |
| G2 | Acceptance in section 15 passed. Runbooks and on-call in place. Security review closed. Request log retention agreed | Phase 1 |
| Phase 2, service | Training and inference partitions in service. Capacity review at 6 months | G2 |

The full network is built in Phase 0 so that Phase 1 adds compute without touching the fabric.
Phase 1 DGX are ordered at G0 to hold the delivery slot, and racked only after G1. Durations come
from vendor lead times at order and are tracked in the build plan.

## 15. Acceptance criteria

| Gate | Test | Pass mark |
|---|---|---|
| G1 | Full load on 4 DGX for 24 hours | Rack power at or below 28.6 kW, inlet inside the colocation SLA, no thermal throttling |
| G1 | NCCL all-reduce, 4 nodes, all 8 rails | Bus bandwidth recorded as the baseline for G2 |
| G1 | Storage, 1 appliance, IOR read and write | Recorded and checked against the vendor commitment, pro rata |
| G1 | 70B FP8 training step on 4 nodes | MFU measured; A4 updated |
| G1 | Inference load test, 1 DGX, NIM or vLLM, the organisation's prompt mix, with and without guardrails | Tokens per second, time to first token and p95 latency recorded as the sizing baseline |
| G1 | Object store, 10 TB written and read from pilot nodes | Throughput recorded; checksums match |
| G2 | Burn-in of all 31 DGX, 72 hours | No hardware faults open |
| G2 | NCCL all-reduce, 31 nodes | At least 90% of the G1 per-node baseline |
| G2 | Storage, 2 appliances, IOR | 125 GB/s read and 62 GB/s write or better |
| G2 | 70B checkpoint write | Under 20 s (R6) |
| G2 | Failover | UFM standby takes over; one PDU feed off with no node down; one SN5600 off with no loss of access |
| G2 | Data to endpoint: fine-tune a model on a sample dataset, evaluate, promote, serve through the gateway | The served version traces back to its dataset version, image digest, code commit, checkpoint and eval result (R10) |
| G2 | Rollback | Previous version serving again within 10 minutes of the alias moving back (R12) |
| G2 | Guardrails, fixed test prompt set agreed with security | Block rate and false block rate recorded and accepted by the security lead |
| G2 | Gateway | A request without a team key is refused; a team over quota is throttled; every request is in the log |

## 16. Risks

| ID | Risk | Impact | Mitigation | Owner |
|---|---|---|---|---|
| K1 | Hall cannot cool 30 kW per rack by air | Racks run hot or cannot be filled | Confirm at G0 in the contract. Fallback rear-door heat exchangers or 1 DGX per rack | Facilities lead |
| K2 | GPU utilisation stays below 75% | Own build costs more than renting | Reserved cloud quotes at G0. Commit workloads before purchase | Finance and platform lead |
| K3 | DGX delivery late | Phase 1 slips | Order Phase 1 at G0. Pilot proves the rest meanwhile | Procurement |
| K4 | Storage write below 62 GB/s | Checkpoints slow training | Write figure in the storage contract with a remedy | Storage vendor |
| K5 | Optics short or wrong type | Fabric not complete | Order transceivers and fibre with the switches, plus 5% spares | Network lead |
| K6 | Power tariff changes each quarter | Running cost moves | SP tariff is revised quarterly. Model plus or minus 20%. Fix rate in the colocation contract where possible | Finance |
| K7 | Demand for strict tenant isolation | RA does not support multitenancy | Separate cluster or a dedicated partition with its own fabric partition key, decided case by case | Platform lead |
| K8 | FP8 training not stable for a model | R1 missed at BF16 | Test FP8 in the pilot. Fall back to all 31 DGX for that run | ML platform lead |
| K9 | Kubernetes on the inference partition moves NVIDIA support to BasePOD terms | Weaker support for the whole cluster | Written support position at G0. Fallback: serve the same NIM and vLLM containers under Slurm and keep Kubernetes off the SuperPOD | Platform lead |
| K10 | AI Enterprise licence count grows, or the DGX quote bundles it differently | Software cost moves from 0.14M up to 1.12M a year | Licence terms and count in the G0 quote. Section 13.2 shows both cases | Procurement |
| K11 | Training data or prompts hold personal data or data without usage rights | PDPA exposure, model withdrawn | Intake review and dataset register (section 11.2). Log retention set with the data protection officer | Data protection officer |
| K12 | Guardrails add latency or block valid requests | Applications slow or unusable | Measure at G1 with and without rails. Tune rails per application | ML platform lead |

## 17. Assumptions register

Each assumption is replaced by a measured or quoted value before the gate shown.

| ID | Assumption | Value used | Replaced by | Gate |
|---|---|---|---|---|
| A1 | Colocation provides 30 kW per rack air cooling, 500 kW IT, contained hot aisle, floor loading for 2 DGX per rack | As stated | Colocation contract | G0 |
| A2 | Colocation rent excludes metered energy | Rent and energy counted separately | Colocation quote | G0 |
| A3 | Average IT draw during training | 75% of maximum | Pilot metering | G1 |
| A4 | Model FLOPs utilisation, 70B dense, FP8 | 35% | Pilot training run | G1 |
| A5 | Two appliances meet 125 GB/s read and 62 GB/s write | Met | Pilot IOR and vendor contract | G1 |
| A6 | PUE | 1.3, in line with Singapore's green data centre target | Colocation meter in the pilot | G1 |
| A7 | Hardware support and Premium TAM per year | 5% of hardware | NVIDIA and vendor quotes | G0 |
| A8 | Network, storage, server, rack and installation prices; UFM, server, storage and object store power | Allowances in section 13.1 and section 6 | Vendor quotes | G0 |
| A9 | Uplinks to the site network | 2 x 400G per SN5600 | Network design with the site team | LLD |
| A10 | Operations team | 5 FTE (4 infrastructure, 1 ML platform) at SGD 200k loaded | HR plan | G0 |
| A11 | Sustained GPU utilisation | 70% | Committed workload plan | G0 |
| A12 | Depreciation period | 4 years | Finance policy | G0 |
| A13 | Exchange rate | 1 USD = 1.29 SGD | Rate on the purchase date | G0 |
| A14 | Object store: 500 TB of content (section 11.3), 1 PB usable at USD 300 per usable TB including software | As stated | Data plan from the data lead and storage quote | G0 |
| A15 | AI Enterprise not bundled with DGX B200; list price; NIM production use covered by it | USD 4,500 per GPU per year, 32 GPUs | NVIDIA quote and licence terms | G0 |
| A16 | 3 service nodes carry the gateway, MLflow, PostgreSQL and guardrails | As stated | LLD sizing from the G1 load test | LLD |

## 18. Open items for the LLD

1. Rack U positions for the storage appliances and management servers, from the vendor models.
2. Fibre lengths per run from the hall drawing.
3. In-band breakout plan and transceiver count on the SN5600.
4. IP plan, VLANs and InfiniBand partition keys.
5. BCM node categories for the training and inference partitions.
6. Slurm topology file matched to the rails, and Kueue quotas per team.
7. Spares list.
8. Monitoring and alert thresholds from the G1 baseline.
9. Gateway product, team sign-in through the company identity provider, quota values.
10. MLflow and PostgreSQL high availability and backup.
11. Object store vendor, erasure coding layout, bucket and access policy.
12. Evaluation suite per model family and the pass rule.
13. Guardrail policies per application and request log retention.

## 19. Sources

| Topic | Source | Used for |
|---|---|---|
| Cluster layout | NVIDIA DGX SuperPOD B200 reference architecture, docs.nvidia.com (updated Sep 2026): components, network fabrics (Table 4), storage architecture (Table 6), bill of materials (Table 7) | SU size, switch and cable counts, part numbers, storage targets, rack model, multitenancy limit |
| Compute node | NVIDIA DGX B200 user guide and product page | Power, size, weight, airflow, heat, ports, FP8 throughput |
| QM9700 | networking-docs.nvidia.com/qm97x0hw/specifications | Power, ports |
| SN5600 and SN5610 | networking-docs.nvidia.com/sn5000hw/specifications | Power, ports |
| SN2201 | networking-docs.nvidia.com/sn2201hw/specifications | Power, ports |
| Storage appliance | DDN AI400X3 announcement, dig.watch (Jul 2025) | Read throughput per appliance |
| DGX price | Glamdring Research, B200 rental price by provider (Sep 2026) | DGX B200 price range, cloud B200 prices |
| Colocation rent | TechInfraHub colocation pricing comparison (Sep 2026), citing the coloprice.com Q3 2026 index | Singapore wholesale USD 403 per kW per month, range 330 to 475 |
| Power tariff | SP Group tariff information, Q4 2026 | 28.59 cents per kWh before GST |
| Exchange rate | dollarfx.org, December 2026 | USD to SGD |
| Checkpoint size | Rajbhandari et al., ZeRO, arXiv:1910.02054 | 14 bytes per parameter |
| Training compute | Kaplan et al., arXiv:2001.08361 | 6 x parameters x tokens |
| Support and software stack | NVIDIA DGX SuperPOD FAQ, docs.nvidia.com/dgx-superpod/faq | Slurm with enroot and pyxis, Kubernetes moves support to BasePOD terms, mandatory three-year support and Premium TAM, not multi-tenant |
| Containers on Slurm | github.com/NVIDIA/pyxis | Slurm plugin for container jobs |
| Software licence | NVIDIA AI Enterprise licensing guide, pricing page (Nov 2026) | Price per GPU, licence rule, Run:ai included |
| NIM | NIM for LLMs support matrix and API reference, docs.nvidia.com/nim | B200 profiles, /v1/chat/completions endpoint |
| NIM licence | NVIDIA technical blog, NIM free to Developer Program members (Jul 2024) | Development use |
| Registry | MLflow Model Registry documentation, mlflow.org | Lineage, versions, aliases |
| Guardrails | NeMo Guardrails documentation, docs.nvidia.com/nemo/guardrails | Input and output rails |
| Evaluation | github.com/EleutherAI/lm-evaluation-harness | Evaluation suite, vLLM backend |
