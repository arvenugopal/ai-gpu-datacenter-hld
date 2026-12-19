# Software stack design: driver to served model, one DGX B200 scalable unit, Singapore

| Item | Value |
|---|---|
| Document | KSA-DES-007, software stack low-level design |
| Version | 1.0, December 2026 |
| Status | Draft for design review |
| Author | Venugopal A.R. |
| Scope | Every software layer on the 31 DGX B200 of SU1, from firmware and the GPU driver to the containers that train and serve models: versions, how each layer is installed and upgraded, tuning, licensing, monitoring, security, and the upgrade and rollback process |
| Builds on | HLD v3.1 (KSA-DES-002) section 10 and 11, infra LLD v1.1 (KSA-DES-003) section 14, App LLD v1.0 (KSA-DES-004) |
| Status of build | Reference design. Nothing is bought or deployed |
| Versions as of | 19 December 2026. Every version has a source in section 15 |

## Contents

1. [Scope and how to use this document](#1-scope-and-how-to-use-this-document)
2. [Findings in the current pins](#2-findings-in-the-current-pins)
3. [Layers and ownership](#3-layers-and-ownership)
4. [Design decisions](#4-design-decisions)
5. [Version and compatibility matrix](#5-version-and-compatibility-matrix)
6. [Where each NVIDIA component fits](#6-where-each-nvidia-component-fits)
7. [How each layer is delivered](#7-how-each-layer-is-delivered)
8. [Performance settings per layer](#8-performance-settings-per-layer)
9. [Licensing and cost](#9-licensing-and-cost)
10. [Monitoring](#10-monitoring)
11. [Security](#11-security)
12. [Upgrade and rollback](#12-upgrade-and-rollback)
13. [Acceptance tests, risks, assumptions and open items](#13-acceptance-tests-risks-assumptions-and-open-items)
14. [Files in this repository](#14-files-in-this-repository)
15. [Sources](#15-sources)

## 1. Scope and how to use this document

The HLD fixes what the cluster is and the AI platform that runs on it. The infra and App LLDs
say where every device, address and service goes. This document fixes the software between the
two: which release of each NVIDIA layer runs on which node, how the layers are kept compatible,
and how they are changed without stopping the training and serving partitions.

It answers four questions a build or operations team will ask:

| Question | Section |
|---|---|
| Which version of every layer do we install, and why that one? | 4, 5 |
| Who installs each layer, with what tool, and how do we prove it worked? | 3, 7, 13 |
| What do we tune, and what do we leave at the default? | 8 |
| How do we upgrade every quarter, and how do we go back? | 12, `docs/runbooks/stack-upgrade.md` |

HLD section 10 and infra LLD section 14 now point here for driver and software versions, and
App LLD section 5.6 for the base model. The machine-readable copy of section 5 is
`su1/stack/stack-matrix.yaml`. CI runs
`aidc stack-check` on every change, which fails when a rule in section 5.2 is broken. A version
changes in that file first and in the files that carry it second.

The trigger for this document was a public overview of NVIDIA's AI software stack (CUDA,
TensorRT-LLM, NIM, Dynamo and NeMo). Section 6 says where each of those five fits on this unit,
which ones are used now, and which wait for a measured need.

## 2. Findings in the current pins

Checking the existing designs and configuration against NVIDIA's published lifecycle and release
notes found seven problems. Each is fixed in this release of the repository.

| # | Finding | Evidence | Fix |
|---|---|---|---|
| F1 | HLD section 10 and LLD section 14 pinned the R570 driver branch. R570 is at end of support | DGX OS 7 release notes (Dec 2026): "570 or earlier, which is now at the end of support". R570 is not in NVIDIA's supported branch table | R620 LTSB, 620.70.10 (S1) |
| F2 | The GPU Operator installs its own driver with automatic upgrades. The 26.7.x chart default is 595.91.07, branch R595, end of life March 2027. An Operator upgrade from 595 to 620 without a reboot leaves GPUs unusable | GPU Operator 26.7.3 release notes; supported drivers table | Driver, toolkit and DCGM come from the node image; the Operator does not install them (S2, S3). `kubernetes/gpu-operator/values.yaml` |
| F3 | GPU alerts use `DCGM_FI_DEV_GPU_UTIL` and the `Hostname` label. DCGM Exporter 4.8.3 renamed `Hostname` to `hostname`, and 4.9.0 (shipped with GPU Operator 26.7.3) renamed utilisation to `DCGM_FI_DEV_GPU_UTIL_RATIO`, a 0 to 1 ratio. `count by (Hostname)` then groups all GPUs together, so the "GPU missing" alert can never fire | DCGM Exporter release notes 4.6.0-4.8.3 and 4.9.0 | Alert files corrected; `aidc stack-check` fails on the old names |
| F4 | The NCCL acceptance and pre-training batch scripts set `NCCL_IB_HCA=mlx5_0` to `mlx5_7`. On DGX B200 the eight compute rails are `mlx5_4, 7, 8, 9, 10, 13, 14, 15` (LLD 6.2) | LLD section 6.2, `su.DGX_RAIL_PORTS` | Both scripts and the new `nccl-b200.env` use the rail list; a check compares every batch script with the LLD |
| F5 | The Network Operator installs DOCA-OFED as a container. On NVLink 5 systems such as DGX B200 the GPU driver's NVLink Subnet Manager holds `ib_umad`, which stops a containerized DOCA-OFED update | GPU Operator 26.7.2 known issues | DOCA-OFED on the host from the node image (S4) |
| F6 | The base model runs on the model-specific Llama 3.1 70B NIM. NVIDIA AI Enterprise lists it as End of Support since July 2026, and Llama 3.3 70B as deprecated from January 2027 | AI Enterprise end of life notices | Base model on the vLLM model-free NIM, weights from the MLflow registry (S8) |
| F7 | The HLD lists NeMo customisation and evaluation among the platform options. NeMo Microservices (Customizer, Evaluator, Data Store and the shared services) reached End of Support on 1 October 2026 | AI Enterprise end of life notices | Not used. Fine-tuning stays in the NeMo Framework container under Slurm; evaluation stays on lm-evaluation-harness (HLD D17) |

## 3. Layers and ownership

![Figure 1. Software stack layers](stack/figures/stack-01-layers.svg)

*Figure 1. Each layer, who delivers it and how often it changes. Tags mark the five components
in the source article*

| Layer | Owner | Tool | Unit of change |
|---|---|---|---|
| Firmware (DGX, ConnectX-7, BlueField-3) | Infrastructure lead | BCM firmware update, NVIDIA firmware bundle | Bundle per node category |
| Node image (DGX OS, driver, Fabric Manager, DOCA, Container Toolkit, DCGM) | Infrastructure lead | BCM software image | Image per stack release |
| Cluster software (Slurm and BCM roles; GPU and Network Operators, Kueue) | Platform lead | BCM roles, Terraform with pinned Helm charts | Chart version in Terraform |
| Framework, training and serving containers | Platform lead, with each team for its own images | Mirror job, `images.lock`, Argo CD | Image digest |
| Models | Model owners and the eval gate (App LLD 8) | MLflow registry alias | Model version |

Each layer is changed only through its own tool. Nothing is installed by hand on a node: a
package installed on a running DGX is lost at the next reboot from the BCM image, which is the
behaviour this design wants.

## 4. Design decisions

| ID | Decision | Reason |
|---|---|---|
| S1 | One driver on all 31 DGX: branch R620, a Long Term Support Branch, release 620.70.10. Fallback R580 LTSB 580.196.11 | R620 is supported to September 2029, R580 to June 2028. With service from September 2027 (A-S1) R580 gives 9 months before a forced branch change; R620 gives 24, so the 4-year asset has one planned branch change, not two. Current NGC images are built on CUDA 13.5 (PyTorch 26.11), whose new features need R620; on R580 they run only under minor-version compatibility. DGX OS 7 offers both branches. Section 5.2, rule R-S1 |
| S2 | The driver, Fabric Manager and Container Toolkit come from the BCM node image. The GPU Operator runs with `driver.enabled=false` and `toolkit.enabled=false` | Training (Slurm) and inference (Kubernetes) nodes then run the same image, so BCM can move a node between partitions by category (HLD D7). It also removes the Operator's default R595 driver and its in-place upgrade (F2) |
| S3 | One DCGM host engine per node, from the image, pinned to DCGM 4.7.0. The Operator's own DCGM is off; DCGM Exporter 4.9.0 connects to the host engine | The Slurm prolog and the exporter must read the same engine. Exporter 4.9.0 is tested with DCGM 4.7.0 and 4.7.1 only, and NVIDIA warns of API mismatches between engine and library versions. DGX OS ships 4.8.0, so the image holds DCGM at 4.7.0 until an exporter tested with 4.8 is released (O-S4) |
| S4 | DOCA-OFED 3.6.1 on the host from the image. The Network Operator keeps its RDMA device plugin and secondary network, without `ofedDriver` | Avoids the NVLink 5 update lock (F5). The host stack is also what the Slurm nodes use |
| S5 | Containers come only from `registry.ai.internal`, pinned by digest. NGC images are copied in by one mirror job that scans them. A built-in Kubernetes ValidatingAdmissionPolicy refuses any pod whose image is not internal and by digest | One place holds the NGC key. A tag on NGC can be moved; a digest cannot. No extra admission product is needed |
| S6 | Training uses the NeMo Framework container (26.06 at this date) with Megatron Core and Transformer Engine FP8, launched by Slurm with pyxis and enroot (HLD D10, D11). A team may use any image on the allowed list, by digest | FP8 is needed to meet R1 (HLD 12). One allowed list means a known CUDA level on every node |
| S7 | TensorRT-LLM is used only inside NIM, where NVIDIA has built and validated the profile. No in-house TensorRT-LLM engine builds in phase 1 | TensorRT-LLM ships as release candidates (Dynamo 1.7.1 pins 1.4.0rc2, 1.8.0 pins 1.4.0rc5), and AI Enterprise Production Branch 6 dropped the Triton TensorRT-LLM backend container. An in-house engine build pipeline is a maintenance cost with no supported release to pin |
| S8 | Every LLM, base and fine-tuned, is served by the vLLM model-free NIM (2.1.7, vLLM 0.33.0) from weights in the MLflow registry. Safety models stay on their model-specific NIMs (1.10.1) | The model-specific 70B NIM is End of Support (F6). With model-free NIM the base model and fine-tunes take one path (registry, eval gate, Git, Argo CD), the model choice is a registry decision rather than a container, and nothing is pulled from NGC at run time. Supported under AI Enterprise on the 32 inference GPUs |
| S9 | NVIDIA Dynamo is not installed at build. It is adopted, on the then-current minor line one behind the newest, when one trigger in section 8.6 fires | On 32 GPUs shared by 3 to 5 models, splitting a model into prefill and decode pools divides an already small pool. Dynamo moves fast (v1.8.0 on 17 December 2026 is its 21st feature release), and its N-2 compatibility window makes staying one line behind safe |
| S10 | MIG is used to put both guardrail models on one GPU (two 3g.90gb slices), after test T-S9. MPS and time-slicing are not used | MIG gives each model its own memory and fault isolation. MPS and time-slicing share memory and fault domains between unrelated services. Frees one B200 for serving (section 9.2) |
| S11 | NVIDIA AI Enterprise only on the 32 inference GPUs (HLD D14). Everything else is open source or covered by DGX support | Unchanged from the HLD. AI Enterprise covers NIM, the NIM Operator and Run:ai |
| S12 | One stack release per quarter, named YY.Q. Each release passes one canary and one gate before it rolls out. A security fix uses the same path with a 24-hour canary | Section 12. Small regular changes are cheaper to test and to undo than yearly jumps |

## 5. Version and compatibility matrix

### 5.1 Release 27.1

| Layer | Component | Version | Delivered by |
|---|---|---|---|
| Firmware | DGX B200 firmware bundle | 26.03.1 | BCM firmware update |
| Node image | DGX OS 7 (Ubuntu 24.04) | Current at Phase 0 | BCM image `dgxos7-b200-r620-27.1` |
| | GPU driver and Fabric Manager | 620.70.10 (R620 LTSB, end of life Sep 2029) | Same image |
| | DOCA OFED | 3.6.1-016000 | Same image |
| | NVIDIA Container Toolkit | 1.20.2 | Same image |
| | DCGM | 4.7.0 (held) | Same image |
| | GDRCopy | 2.7 | Same image |
| Cluster, Slurm | Slurm, enroot, pyxis | 26.05 (HLD 10) | BCM roles |
| Cluster, Kubernetes | GPU Operator | v26.7.3 | Terraform, Helm |
| | Network Operator | 26.10.x (AI Enterprise 9.1 lists 26.10.0) | Terraform, Helm |
| | NIM Operator | 3.1.4 (optional, section 7.2) | Terraform, Helm |
| | DCGM Exporter | 4.9.0 (from the GPU Operator) | GPU Operator |
| | Kueue | 0.21.2 | Terraform, Helm |
| Framework images | PyTorch | 26.11: CUDA 13.5.0, cuDNN 9.28.0.42, NCCL 2.32.6, TensorRT 11.5.0.61, Transformer Engine 2.21 | NGC mirror |
| Training | NeMo Framework | 26.06: CUDA 13.2.1, Megatron Core 0.18.0, Transformer Engine 2.16 | NGC mirror |
| Serving | vLLM model-free NIM | 2.1.7 (vLLM 0.33.0) | NGC mirror |
| | Content safety and jailbreak NIMs | 1.10.1 | NGC mirror |
| Phase 2 | Dynamo | 1.7.1 line (vLLM 0.33.0, minimum driver 580) | Not installed |
| Licence | NVIDIA AI Enterprise | Infra 9.1 component set, 32 GPUs | Subscription |

The GPU Operator 26.7.3, Network Operator 26.10.0, Container Toolkit 1.20.2, NIM Operator 3.1.4
and BCM 11.34.1 are the same in AI Enterprise Infra 7.10 (R580) and 9.1 (R620), so the fallback
in S1 changes only the image, not the Kubernetes layer.

### 5.2 Rules checked in CI

`aidc stack-check` applies these rules to `stack-matrix.yaml` and to every file that installs or
runs software (`kubernetes/`, `su1/`, `terraform/`, `slurm/`).

| Rule | What it checks | Fails today on R580? |
|---|---|---|
| R-S1 | The driver branch is supported at least 24 months after service start | Yes, 9 months |
| R-S2 | No out-of-support branch (R570, R535) appears in an applied file | No |
| R-S3 | Every image's CUDA level is no newer than the driver supports natively. Minor-version compatibility is not relied on in production, because PTX built for a newer CUDA cannot be JIT-compiled on an older driver | Yes, PyTorch 26.11 (13.5) and NeMo 26.06 (13.2) |
| R-S4 | DCGM on the host is a version the pinned exporter is tested with | No |
| R-S5 | No image on the end-of-support list (section 2) is referenced | No |
| R-S6 | Alert files use the DCGM Exporter 4.9 metric and label names | No |
| R-S7 | `NCCL_IB_HCA` in the NCCL defaults and in every batch script is the eight compute rails of LLD 6.2 | No |
| R-S8 | The GPU Operator leaves driver, toolkit and DCGM to the image; Terraform pins the same chart versions as the matrix | No |

A test (`tests/test_stack.py`) runs the R580 fallback through R-S1 and R-S3, so the reason for S1
stays visible when someone proposes the older branch again.

### 5.3 Compatibility notes

| Topic | Rule | Source |
|---|---|---|
| CUDA 13.x and the driver | CUDA 13.x applications run on drivers from R580 under minor-version compatibility; CUDA 13.5 new features need R620 | CUDA 13.5 Update 1 release notes |
| Containers and the host | CUDA is not installed on DGX servers. Each container carries its own CUDA user-mode libraries; only the kernel driver comes from the host | DGX OS 7 release notes |
| NGC framework images | Built monthly. The 26.11 images add Rubin support and are based on CUDA 13.5.0 | PyTorch and CUDA DL 26.11 release notes |
| Dynamo frontend and workers | Supported across the current and two previous release lines in either direction. Prefill-to-decode transfer is not covered, so both pools of one model run the same release | Dynamo compatibility page |
| DCGM Exporter 4.9.0 | Metric names follow DCGM 4.7; 11 metrics also change unit (clocks to hertz, energy to joules, utilisation to a 0 to 1 ratio, memory to bytes, NVLink to bytes per second) | DCGM Exporter 4.9.0 release |

![Figure 3. Driver branch support](stack/figures/stack-03-support-timeline.svg)

*Figure 3. Why R620: the only branch that covers the first two years of service*

## 6. Where each NVIDIA component fits

| Component | What it does | On this unit | When |
|---|---|---|---|
| CUDA and its libraries (cuBLAS, cuDNN, NCCL) | GPU programming model and the maths and communication libraries every framework calls | In every container, from NGC. The host carries only the driver. NCCL is tuned for the eight rails (section 8.1) | Build |
| TensorRT-LLM | Compiles and runs LLMs with fused kernels, FP8 and FP4 quantisation, in-flight batching and paged KV cache | Inside NIM profiles only (S7). Teams do not build engines | Build, through NIM |
| NIM | Packages a model and a tuned runtime as a service with an OpenAI-style API | All LLM serving: model-free NIM for base and fine-tuned models, model-specific NIMs for the two guardrail models (S8) | Build |
| Dynamo | Distributed inference: KV-aware routing, separate prefill and decode workers, a planner that scales them, KV transfer between nodes over NIXL | Not installed. Adopted when a trigger in section 8.6 fires (S9) | Phase 2 |
| NeMo | Framework for training and fine-tuning; Guardrails; Curator for data; Customizer and Evaluator services | Framework container for training and fine-tuning (S6). Guardrails as the open-source server (App LLD 5.3). Curator may run as a Slurm job for data preparation. Customizer and Evaluator services are not used (F7) | Build |

The source article lists these five as complementary, not as a chain every request must pass
through. This unit uses the parts that a 248-GPU, single-organisation cluster needs on day one and
names a measurable trigger for the rest.

## 7. How each layer is delivered

### 7.1 Node image

One BCM software image per stack release, named `dgxos7-b200-r<branch>-<release>`, for example
`dgxos7-b200-r620-27.1`. Training and inference categories (`dgx-b200-train`, `dgx-b200-infer`)
point at the same image. `su1/stack/image/build-image.sh` builds it:

1. Clone the previous release's image in BCM, so every release starts from a known image.
2. Install the driver branch metapackage with Fabric Manager (B200 needs the open kernel modules),
   and DCGM held at 4.7.0, from the DGX OS and CUDA repositories mirrored on the head node.
3. Check the installed versions against `stack-matrix.yaml` and stop on any difference.
4. Write `/etc/ai-stack-release` with the release, driver and DCGM versions. Monitoring reads it
   to find nodes on the wrong release (section 10.3).

The previous image stays in BCM until the next release has passed its gate. A rollback is
setting the category back to it and rebooting (section 12).

### 7.2 Kubernetes operators

| Chart | Settings that matter | File |
|---|---|---|
| GPU Operator v26.7.3 | `driver`, `toolkit` and `dcgm` disabled; CDI enabled; MIG strategy mixed with the custom layouts; DCGM Exporter pointed at the host engine | `kubernetes/gpu-operator/values.yaml` |
| Network Operator 26.10.x | No `ofedDriver`; RDMA shared device plugin and secondary network only | `kubernetes/network-operator/nic-cluster-policy.yaml` |
| NIM Operator 3.1.4 | Optional. Plain Deployments are used at build because the gateway, eval gate and Argo CD already own the model lifecycle. Revisit if model caching across nodes becomes a need | None at build |
| Kueue 0.21.2 | Unchanged (App LLD) | `su1/kubernetes/kueue-quotas.yaml` |

Chart versions are pinned in `terraform/modules/k8s-gpu-platform/variables.tf`. R-S8 checks
that they match the matrix.

### 7.3 Container images

| Step | Who | What |
|---|---|---|
| List | Platform lead | `su1/stack/registry/images.txt` names each NGC image and tag for the release |
| Mirror | Mirror job, the only holder of the NGC key | `mirror-images.sh` resolves each tag to a digest once, scans it (critical findings stop the run unless a waiver is on file), copies it with all architectures and the same digest, and writes `images.lock` |
| Use | Teams, Argo CD | Manifests and batch scripts take the digest from `images.lock`. Slurm jobs use `srun --container-image=registry.ai.internal/nvidia/nemo@sha256:...` |
| Enforce | Kubernetes API server | `su1/stack/policy/registry-digest-policy.yaml` refuses any other image on the inference partition |

### 7.4 Models

Weights do not live in containers. The base model and every fine-tune are MLflow model versions
with their artefacts in the object store (HLD D15, D16). An init container downloads the version
named in the manifest to `/raid/models` on the node and the model-free NIM serves that folder
(`su1/kubernetes/llm-70b-nim.yaml`). Rollback is the Git revert of the version number (R12),
as App LLD section 8 already does for fine-tunes.

## 8. Performance settings per layer

The rule for every layer: set what the topology or the workload needs, leave the rest at the
vendor default, and change a default only when a test shows a gain.

### 8.1 Collective communication (NCCL)

`su1/stack/nccl/nccl-b200.env`, exported into every task by `task-prolog.sh`:

| Variable | Value | Why |
|---|---|---|
| `NCCL_IB_HCA` | `=mlx5_4,mlx5_7,mlx5_8,mlx5_9,mlx5_10,mlx5_13,mlx5_14,mlx5_15` | The eight compute rails (LLD 6.2). The leading `=` makes the names exact, so `mlx5_1` cannot match `mlx5_10` to `mlx5_15` |
| `NCCL_SOCKET_IFNAME` | `bond0` | Bootstrap traffic on the in-band bond (LLD) |
| `NCCL_COLLNET_ENABLE` | `0` | SHARP in-network reduction on the QM9700 fabric stays off until T-S3 shows a gain |
| `NCCL_DEBUG` | `WARN` | Errors in job logs without the cost of INFO |

NVLink and NVSwitch inside a DGX, including NVLink SHARP, are detected by NCCL itself and are
not set. If a job sees UCX errors that mention MLX5, the CUDA DL 26.11 release notes give
`UCX_DC_MLX5_AR_ENABLE=n` as the workaround; it is set per job, not globally.

### 8.2 Training

| Setting | Value | Why |
|---|---|---|
| Precision | FP8 through Transformer Engine, with the block-scaled MXFP8 recipe Blackwell supports | R1 needs FP8 (HLD 12). BF16 doubles the 70B run to about 29 days |
| Parallelism | Tensor parallel inside one DGX (8 GPUs on NVLink), pipeline and data parallel across nodes | Keeps the heaviest traffic on NVLink; the rails carry data-parallel all-reduce |
| Checkpointing | Asynchronous to the parallel file system, kept copies to the object store | HLD 8 and 11.2; R6 |
| Container | NeMo 26.06 by digest, the same image in test and production | D10 |

MFU is measured at G1 and on every release canary (T-S4). A release that lowers MFU by more than
3% on the reference job does not roll out.

### 8.3 Serving

| Setting | Value | Why |
|---|---|---|
| Engine | vLLM 0.33.0 inside the model-free NIM | S8 |
| Tensor parallel | 2 for a 70B model | Fits FP8 weights with a large KV pool (8.4); 16 copies possible on 32 GPUs |
| Weights | FP8, produced from the approved BF16 checkpoint by the platform pipeline with TensorRT Model Optimizer, and registered only if the eval gate passes | Halves weight memory against BF16. The eval gate stops a quantised version that scores below the one serving now |
| KV cache | FP8, set through the profile or backend options the pinned NIM accepts | Doubles KV capacity against BF16 KV. T-S10 reads the real figure from the start log |
| Batching | Engine defaults (continuous batching, chunked prefill) | Tuned by the engine; changed only after a G1 load test shows a gain |

### 8.4 KV cache sizing for the 70B base model

Estimate for one copy on two B200 GPUs. The model has 80 layers and 8 key-value heads of
dimension 128 (Llama 3.3 70B configuration).

| Item | Value | Basis |
|---|---|---|
| GPU memory, 2 x B200 | 360 GB | DGX B200: 1,440 GB across 8 GPUs |
| Usable at 90% | 324 GB | vLLM default memory fraction |
| FP8 weights | about 71 GB | 70.6B parameters x 1 byte |
| Runtime overhead | about 20 GB | A-S2: 10 GB per GPU for activations, CUDA graphs and NCCL buffers |
| KV pool | about 233 GB | 324 - 71 - 20 |
| KV per token, FP8 | 163,840 bytes | 2 (key and value) x 80 layers x 8 heads x 128 x 1 byte |
| Tokens held | about 1.42 million | 233 GB / 163,840 bytes |
| Requests at 8,192 live tokens each | about 173 | A-S4 |

With BF16 weights the KV pool falls to about 163 GB, 30% fewer tokens. The figure the engine
prints at start replaces this estimate at G1 (T-S10); the G1 load test then sets replicas per
team from measured time to first token at the organisation's prompt mix.

### 8.5 Sharing a GPU

| Option | Use on this unit | Reason |
|---|---|---|
| MIG | Guardrail models (layout `safety-pair`) and notebooks (layouts already in `mig-parted-config.yaml`) | Separate memory and fault isolation per slice |
| MPS | Not used | Clients share one fault domain; a crash in one service can stop the others |
| Time-slicing | Not used | No memory isolation; a large model can starve a small one |

The `safety-pair` layout puts the content safety model and the jailbreak model on two 3g.90gb
slices of one GPU. It is applied only after T-S9 shows both still meet their latency target on
a slice.

### 8.6 When to adopt Dynamo

Dynamo is added when one of these is true for a model, measured on the gateway and serving
metrics over 14 days:

| Trigger | Threshold | What Dynamo adds |
|---|---|---|
| Scale | The model needs 4 or more copies (8 GPUs) to meet its time-to-first-token target | KV-aware routing across copies, and a planner that scales prefill and decode separately |
| Long prompts | p95 time to first token above target while prompts average more than 4,000 tokens | Separate prefill workers, so long prompts do not stall token generation for other requests |
| Shared prefixes | More than 30% of prompt tokens repeat across requests (system prompts, retrieval context, agent loops) | Routing that sends a request to the copy that already holds its prefix in KV cache |

When adopted, the first deployment is one model on the vLLM backend (the engine NIM already runs),
on the Dynamo minor line one behind the newest, with prefill and decode on the same release, KV
transfer over the compute rails through NIXL, and the same gateway in front. The adoption test is
the G1 load test run twice, with and without Dynamo, on the same GPUs.

## 9. Licensing and cost

### 9.1 Licences

| Software | Licence or support | Cost basis |
|---|---|---|
| DGX OS, driver, Fabric Manager, DCGM, BCM, UFM | Covered by the mandatory DGX and SuperPOD support (HLD 11.5) | In the HLD hardware support line |
| NIM, NIM Operator, Run:ai | NVIDIA AI Enterprise, per GPU on hosts that run it | 32 inference GPUs (S11) |
| NeMo Framework, Megatron Core, Transformer Engine, NeMo Guardrails, vLLM, Dynamo, TensorRT-LLM | Open source (Apache 2.0) | None |
| NGC framework containers | Free on NGC | None |

### 9.2 Costs

All amounts in USD, from the HLD cost model (section 13) unless marked.

| Item | Amount | Basis |
|---|---|---|
| AI Enterprise, 32 GPUs | 144,000 a year | 32 x 4,500 list (HLD 13.2) |
| AI Enterprise on all 248 GPUs, avoided | 972,000 a year | 216 more GPUs x 4,500 (HLD D14) |
| One B200 GPU, all-in | about 40,900 a year | 10.14M total cost per year / 248 GPUs (HLD 13.3) |
| Freed by the `safety-pair` MIG layout | about 40,900 a year of capacity | One GPU returned to the team serving pool |
| One GPU-hour at 100% use | about 4.67 | 10.14M / (248 x 8,760 h) |
| Capacity lost per quarterly release | about 2,200 | 26 training DGX x 8 GPUs x 2 h (A-S3) plus 3 inference DGX x 8 x 2 h = 464 GPU-hours x 4.67. The canary keeps running real jobs, so it costs nothing extra |
| Per year, 4 releases | about 8,700 | Under 0.1% of the 10.14M yearly cost |
| Separate staging DGX, avoided | about 630,000 capital | All-in cost per DGX (HLD 13.1). The canary node in production replaces it |
| Dynamo, TensorRT-LLM, vLLM | 0 licence | Open source. Cost is GPU time, counted when a trigger fires |

## 10. Monitoring

### 10.1 GPUs

One DCGM host engine per node (S3). On Slurm nodes the prolog and epilog call it with `dcgmi`;
on Kubernetes nodes DCGM Exporter 4.9.0 reads the same engine. Alert rules use the 4.9 names:
`DCGM_FI_DEV_GPU_UTIL_RATIO` (0 to 1), `DCGM_FI_DEV_FB_USED_BYTES`, the `hostname` label and the
`DCGM_FI_SYSTEM_DRIVER_VERSION` label. Every other metric name in the alert files is checked
against the exporter's live output at G1 (T-S6), because the 4.9.0 release renamed 23 default
fields and the full list is in its upgrade checklist.

### 10.2 Serving

`su1/monitoring/serving-alerts.yaml` adds p95 time to first token and end-to-end latency per
model, queue depth, and endpoint health. Both the model-free NIM and vLLM expose vLLM's metrics.
Thresholds are the G1 baselines, the same pattern as the gateway alerts. Metric names are
confirmed on the pinned images at G1 (T-S8).

### 10.3 Version drift

Each node reports the release in `/etc/ai-stack-release` and its driver version
(`DCGM_FI_SYSTEM_DRIVER_VERSION` label). A node whose release differs from its category's image
after a rollout window is drained and reimaged; drift is the first thing checked in any incident.

## 11. Security

| Area | Control |
|---|---|
| Image supply chain | Images enter only through the mirror job: digest resolved once, vulnerability scan, copy with digest preserved. NGC marks its images as signed; the mirror job verifies the signature with NGC's published method (O-S3) |
| Admission | ValidatingAdmissionPolicy: internal registry and digest only, on every namespace not marked exempt |
| Secrets | The NGC API key is held only by the mirror job, in the vault. Nodes and pods never call NGC: model weights come from the object store |
| Container runtime | CDI device injection (Container Toolkit 1.20.2, GPU Operator CDI enabled). Team namespaces run under the restricted Pod Security level (`kubernetes/security/tenant-namespace.yaml`) |
| Driver and CVE patches | NVIDIA publishes CVE fixes as maintenance releases on the same branch (for example 580.196.11 and 595.112.13 in November 2026). A security release uses the normal path with a 24-hour canary (S12) |
| End-of-support components | `aidc stack-check` fails on any image or branch on NVIDIA's end-of-support list (R-S2, R-S5) |

## 12. Upgrade and rollback

![Figure 2. Quarterly release](stack/figures/stack-02-release-train.svg)

*Figure 2. Every release goes through one canary and one gate*

| Step | What | Pass mark | Time |
|---|---|---|---|
| 1. Change | Pull request to `stack-matrix.yaml`, `images.txt` and the charts; CI runs `aidc stack-check` | All rules pass | Days |
| 2. Build | `build-image.sh`, `mirror-images.sh` | Versions match; no unwaived critical finding | Hours |
| 3. Canary | One training DGX (category `dgx-b200-train-canary`) and one inference DGX on the new release | `node-acceptance.sh 3`; 7 days of real jobs with no driver-related fault | 7 days |
| 4. Gate GS | NCCL 2-node test, 70B reference step, inference load test on the canary | NCCL busbw at least 90% of baseline; MFU within 3%; p95 time to first token within 10% | 1 day |
| 5. Roll out | Training DGX in batches of 4 under a Slurm reservation; inference DGX one at a time with `kubectl drain` | `node-acceptance.sh 2` on each node | About 2 hours per batch |

Rollback at any step: set the category back to the previous image and reboot, `helm rollback`
or a Git revert for the charts, and a Git revert of `images.lock` for containers. A driver
branch change (R620 to the next LTSB, expected 2029) follows the same path with a 14-day canary.

The full procedure, with commands, is `docs/runbooks/stack-upgrade.md`.

## 13. Acceptance tests, risks, assumptions and open items

### 13.1 Tests

| ID | Test | Pass mark | When |
|---|---|---|---|
| T-S1 | `aidc stack-check` in CI | All rules pass | Every change |
| T-S2 | `node-acceptance.sh` | Level 3 on canary, level 2 on every rolled node | Every release |
| T-S3 | NCCL all-reduce on 2 and 4 nodes, SHARP off and on | Adopt SHARP only if bus bandwidth rises by 10% or more at 4 nodes with no failed jobs in 7 days | G1 |
| T-S4 | 70B FP8 reference training step on 4 nodes | MFU recorded at G1; later releases within 3% | G1, every release |
| T-S5 | R620 on 2 pilot nodes for 14 days of real jobs | No driver-related XID, no Fabric Manager restart. Fail: fall back to R580 and record the cost of R-S3 | G1 |
| T-S6 | DCGM Exporter reading the host engine | Every metric and label used in the alert files present in `/metrics` | G1 |
| T-S7 | Admission policy | A pod with a tag-only or external image is refused; a digest-pinned internal image starts | G1 |
| T-S8 | Serving metric names | Every metric in `serving-alerts.yaml` present on the pinned NIM and vLLM images | G1 |
| T-S9 | Guardrail models on 3g.90gb slices | p95 added latency through the guardrails within 10% of the whole-GPU baseline | Before `safety-pair` |
| T-S10 | Base model on model-free NIM | KV cache at start at least 1.2 million tokens; eval scores equal to the version it replaces; rollback serving again within 10 minutes (R12) | G2 |
| T-S11 | Rollback rehearsal | Canary DGX back on the previous image and passing T-S2 within 1 hour | G1 |

### 13.2 Risks

| ID | Risk | Mitigation |
|---|---|---|
| K-S1 | R620 is the newest LTSB, with fewer field releases than R580 | T-S5 on pilot nodes; R580 fallback tested by CI rules; maintenance releases follow the normal path |
| K-S2 | AI Enterprise Infra 9.1 is labelled a Production Branch, while the R620 driver is an LTSB | O-S1: NVIDIA's written position on AI Enterprise support for R620 over the LTSB period before G0 |
| K-S3 | DCGM held at 4.7.0 while DGX OS ships 4.8.0 | O-S4; move to the matching pair as soon as an exporter tested with DCGM 4.8 is released |
| K-S4 | Dynamo and TensorRT-LLM change quickly | S7 and S9: neither is pinned in production until a trigger fires; then one line behind the newest |
| K-S5 | Model-free NIM supports only architectures its vLLM release supports | The eval gate refuses a model that does not load; model owners check support before training |

### 13.3 Assumptions

| ID | Assumption | Value used | Replaced by |
|---|---|---|---|
| A-S1 | Service start and end | September 2027 to September 2031 (HLD A12, 4 years) | Build plan dates |
| A-S2 | Runtime memory overhead per GPU for a 70B TP2 copy | 10 GB | Start log at G1 (T-S10) |
| A-S3 | Time a node is out of service in a rollout batch | 2 hours: reimage, reboot, acceptance | Measured at the first release |
| A-S4 | Average live context per request | 8,192 tokens | Gateway logs after G1 |

### 13.4 Open items

| ID | Item | Owner | Gate |
|---|---|---|---|
| O-S1 | NVIDIA's support position for AI Enterprise on R620 for the LTSB period | Platform lead | G0 |
| O-S2 | Host engine bind address for DCGM Exporter (`DCGM_REMOTE_HOSTENGINE_INFO` in the GPU Operator values) | Infrastructure lead | Phase 0 |
| O-S3 | Signature verification method for NGC images in the mirror job | Security lead | Phase 0 |
| O-S4 | DGX support's position on holding DCGM at 4.7.0 | Infrastructure lead | G0 |
| O-S5 | Base 70B checkpoint and its licence, approved by the data owner | Model owner | G1 |

## 14. Files in this repository

| Path | Contents |
|---|---|
| `su1/stack/stack-matrix.yaml` | Section 5 as data; read by `aidc stack-check` |
| `src/aidc/stack.py`, `tests/test_stack.py` | The rules in section 5.2 and their tests |
| `su1/stack/image/build-image.sh` | BCM node image build (7.1) |
| `su1/stack/registry/images.txt`, `mirror-images.sh` | Image list and mirror job (7.3) |
| `su1/stack/policy/registry-digest-policy.yaml` | Admission policy (S5) |
| `su1/stack/nccl/nccl-b200.env`, `task-prolog.sh` | NCCL defaults for Slurm jobs (8.1) |
| `su1/stack/upgrade/node-acceptance.sh` | Node checks after any stack change (12) |
| `kubernetes/gpu-operator/values.yaml`, `mig-parted-config.yaml` | Operator settings (S2, S3) and the `safety-pair` layout (S10) |
| `kubernetes/network-operator/nic-cluster-policy.yaml` | No containerized DOCA-OFED (S4) |
| `su1/kubernetes/llm-70b-nim.yaml` | Base model on model-free NIM (S8) |
| `su1/monitoring/serving-alerts.yaml`, `kubernetes/monitoring/dcgm-alerts.yaml`, `su1/monitoring/alerts.yaml` | Serving alerts and corrected GPU alerts (F3) |
| `docs/runbooks/stack-upgrade.md` | Upgrade and rollback commands |
| `tools/stack_figures.py`, `tools/build_stack.py` | Figures and PDF for this document |

## 15. Sources

All read on 19 December 2026.

| Topic | Source |
|---|---|
| Driver branches and end-of-life dates | [Supported drivers and CUDA toolkit versions](https://docs.nvidia.com/datacenter/tesla/drivers/latest/supported-drivers-and-cuda-toolkit-versions.html) |
| DGX OS 7 current versions, R570 end of support, DGX B200 firmware | [DGX OS 7 release notes](https://docs.nvidia.com/dgx/dgx-os-7-user-guide/release_notes.html) |
| AI Enterprise Infra 7.10 (R580 LTSB) components | [AI Enterprise 7.10 release notes](https://docs.nvidia.com/ai-enterprise/release-7/latest/overview/release-notes-7/7.10.html) |
| AI Enterprise Infra 9.1 (R620) components | [AI Enterprise 9.1 release notes](https://docs.nvidia.com/ai-enterprise/release-9/latest/overview/release-notes-9/9.1.html) |
| AI Enterprise lifecycle and Explorer | [Lifecycle policy](https://docs.nvidia.com/ai-enterprise/lifecycle/latest/index.html) |
| End-of-support NIMs, NeMo Microservices, TensorRT-LLM backend | [AI Enterprise end of life notices](https://docs.nvidia.com/ai-enterprise/lifecycle/latest/eol-notices.html) |
| GPU Operator 26.7.3 components and known issues | [GPU Operator 26.7 release notes](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/26.7/release-notes.html) |
| DCGM Exporter 4.9.0 renames and tested DCGM versions | [DCGM Exporter 4.9.0 release](https://github.com/NVIDIA/dcgm-exporter/releases/tag/4.9.0) |
| DCGM Exporter `Hostname` label rename | [DCGM Exporter release notes](https://docs.nvidia.com/datacenter/dcgm/latest/release-notes/dcgm-exporter.html) |
| CUDA 13 and driver compatibility | [CUDA toolkit release notes](https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html), [minor version compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html) |
| PyTorch 26.11 container | [PyTorch release 26.11](https://docs.nvidia.com/deeplearning/frameworks/pytorch-release-notes/rel-26-11.html) |
| CUDA DL 26.11 libraries and UCX workaround | [CUDA DL release 26.11](https://docs.nvidia.com/deeplearning/frameworks/cuda-dl-release-notes/rel-26-11.html) |
| NeMo Framework 26.06 components | [Megatron Bridge software component versions](https://docs.nvidia.com/nemo/megatron-bridge/latest/releases/software-versions.html) |
| NIM for LLMs 2.1.7 and model-free NIM | [NIM release notes](https://docs.nvidia.com/nim/large-language-models/about-nim-llm/release-notes), [About model-free NIM](https://docs.nvidia.com/nim/large-language-models/deployment/model-free-nim) |
| Dynamo releases, engines, minimum driver, N-2 window | [Dynamo compatibility](https://docs.nvidia.com/dynamo/latest/reference/compatibility) |
| Source article | Gajanan Hatkar, "Understanding NVIDIA's AI Software Stack: From CUDA to Enterprise-Scale Generative AI", LinkedIn, 17 December 2026 |
| Cluster, platform, costs | HLD v3.1, infra LLD v1.1 and App LLD v1.0 in this repository |
