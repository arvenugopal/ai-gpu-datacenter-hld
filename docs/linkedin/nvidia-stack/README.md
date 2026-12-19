# NVIDIA’s AI Software Stack in Practice: From CUDA to a Served Model

Venugopal A.R. · 19 December 2026

Seven of the versions in my own GPU design were out of support or broken. I found them by following one good article layer by layer.

The article was Gajanan Hatkar’s overview of NVIDIA’s AI software stack, from CUDA up to TensorRT-LLM, NIM, Dynamo and NeMo. It is a clear map of what each part does. I used it as a checklist against my reference design: one DGX B200 scalable unit, 31 systems and 248 GPUs, in a Singapore colocation hall.

I checked every layer against NVIDIA’s own lifecycle pages and release notes. Below I follow the same order as the original article. For each part I add what changes when an architect has to install it, keep it supported and upgrade it.

## 1. CUDA: start with the driver under it

CUDA is the base of everything, and the article explains it well: the runtime, cuBLAS for matrix maths, cuDNN for deep learning primitives and NCCL for GPU to GPU traffic. In practice the first decision sits one level lower. It is the GPU driver branch.

On a DGX server, CUDA lives inside each container. The host carries only the kernel driver. So the driver branch decides which containers you can run and for how long.

My design had pinned the R570 branch. NVIDIA now lists R570 as end of support. The choice for a system going into service in 2027 is between two long term branches:

| Branch | Supported until | Months of support after a September 2027 start |
| --- | --- | --- |
| R580 | June 2028 | 9 |
| R620 | September 2029 | 24 |

I moved the design to R620. It also runs the current NGC containers, built on CUDA 13.5, without relying on compatibility mode. On R580 those same containers run only under minor version compatibility.

NCCL needed one fix of its own. My test scripts listed the wrong network cards. They named mlx5\_0 to mlx5\_7. On a DGX B200 the eight compute rails are mlx5\_4, 7, 8, 9, 10, 13, 14 and 15. A wrong list does not fail loudly. It just gives you slow training.

## 2. TensorRT-LLM: use it through NIM

TensorRT-LLM gives the best inference speed on NVIDIA GPUs. It brings FP8 and FP4 quantisation, in-flight batching and a paged KV cache. The question for an architect is who builds and supports the engines.

I decided my team would not build TensorRT-LLM engines in the first phase. We use it only inside NIM, where NVIDIA has already built and tested the profile. Two facts drove this. TensorRT-LLM ships as release candidates, and even Dynamo 1.7.1 pins version 1.4.0rc2. NVIDIA AI Enterprise also dropped the Triton TensorRT-LLM backend container from Production Branch 6.

The article’s example of a 70B model is the right one to size. Here is the arithmetic for one copy on two B200 GPUs:

| Item | Value |
| --- | --- |
| GPU memory, 2 x B200 | 360 GB |
| Usable at 90% | 324 GB |
| FP8 weights | about 71 GB |
| Runtime overhead (my assumption) | about 20 GB |
| Left for KV cache | about 233 GB |
| KV cache per token at FP8 | 160 KB (80 layers x 8 KV heads x 128 x 2) |
| Tokens held | about 1.42 million |
| Requests at 8,000 live tokens each | about 173 |

With BF16 weights the KV pool falls by about 30%. The engine prints the real figure at start, and that number replaces mine at the pilot.

## 3. NIM: check the lifecycle of each model container

NIM turns a model into a service with an OpenAI style API, and the article’s point is a good one. Application teams call an endpoint and never touch the GPU runtime.

What I learned is that a model specific NIM has its own end date. My design served the base model on the Llama 3.1 70B NIM. NVIDIA AI Enterprise lists that container as End of Support since July 2026. Llama 3.3 70B is marked as deprecated from January 2027.

So I moved every LLM to the model-free NIM, version 2.1.7 with vLLM 0.33. The weights come from my own model registry. The base model and every fine-tune now follow one path: registry version, evaluation gate, Git change, deployment. Choosing a model becomes a registry decision, and nothing is pulled from NGC at run time.

The two guardrail models stay on their model specific NIMs, because they are small and still supported. NIM is licensed through AI Enterprise, so I license only the 32 inference GPUs, at USD 4,500 per GPU per year list. That is USD 144,000 a year. Licensing all 248 GPUs would add about USD 972,000 a year for software the training nodes do not run.

## 4. Dynamo: adopt it on a trigger

Dynamo is the most exciting part of the stack. KV-aware routing, separate prefill and decode workers and a planner that scales them can lift GPU use a lot at scale. The article explains disaggregated serving clearly.

On my unit I did not install it at build. The inference partition has 32 GPUs shared by three to five models. Splitting one model into prefill and decode pools divides an already small pool. Dynamo also moves fast. Version 1.8.0 came out on 17 December 2026 and is its 21st feature release.

Instead I wrote down when to add it. Any one of these, measured over 14 days, is the trigger:

| Trigger | Threshold |
| --- | --- |
| Scale | A model needs 4 or more copies to meet its time to first token target |
| Long prompts | p95 time to first token is above target while prompts average over 4,000 tokens |
| Shared prefixes | More than 30% of prompt tokens repeat across requests, from system prompts, retrieval or agent loops |

When a trigger fires, I start with one model on the vLLM backend, which NIM already runs. I stay one release line behind the newest. Dynamo supports mixed versions across three release lines, so that is a safe place to stand.

## 5. NeMo: keep the framework, check the services

The article lists the NeMo family: Framework, Curator, Customizer, Evaluator, Retriever, Guardrails and the Agent Toolkit. On my unit they split into two groups.

The NeMo Framework container is the training stack. Version 26.06 carries Megatron Core 0.18 and Transformer Engine 2.16. FP8 training is not optional in my design. A 70B model on one trillion tokens takes about 14 days on 27 DGX B200 at FP8 and about 29 days at BF16, which misses the three week target. NeMo Guardrails runs as the open source server in front of every model.

The hosted services need a check first. NVIDIA ended support for NeMo Microservices, including Customizer and Evaluator, on 1 October 2026. So fine-tuning stays in the Framework container under Slurm, and the evaluation gate stays on lm-evaluation-harness. No model is served until it scores at or above the version serving now.

## 6. Putting it together: one owner per layer

The article closes its tour with an end to end flow. I drew the same stack as layers, because each layer needs one owner and one tool to change it.

**Every layer has one owner and one way to change it** (release 27.1, one DGX B200 unit)

```mermaid
flowchart TB
    L8["<b>Serving</b> · article: NIM<br/>Model-free NIM 2.1.7 and two guardrail NIMs<br/><i>Git digest, Argo CD</i>"]
    L7["<b>Distributed inference</b> · article: Dynamo<br/>Dynamo 1.7.x, added when a trigger fires<br/><i>Not at build</i>"]
    L6["<b>Engines</b> · article: TensorRT-LLM<br/>vLLM 0.33 in NIM; TensorRT-LLM in NIM profiles<br/><i>Inside NIM</i>"]
    L5["<b>Training</b> · article: NeMo<br/>NeMo 26.06: Megatron Core 0.18, FP8<br/><i>Slurm, by digest</i>"]
    L4["<b>Libraries</b> · article: CUDA<br/>CUDA 13.5, cuBLAS, cuDNN 9.28, NCCL 2.32<br/><i>NGC mirror</i>"]
    L3["<b>Cluster</b><br/>Slurm 26.05; GPU Operator 26.7.3, Kueue<br/><i>Terraform, BCM</i>"]
    L2["<b>Node image</b><br/>DGX OS 7, driver R620 620.70.10, DOCA, DCGM 4.7<br/><i>BCM image</i>"]
    L1["<b>Firmware</b><br/>DGX B200 26.03.1, ConnectX-7, BlueField-3<br/><i>BCM bundle</i>"]
    L8 --- L7 --- L6 --- L5 --- L4 --- L3 --- L2 --- L1
    classDef guard fill:#E3EEFB,stroke:#1F6FD1,stroke-width:2px
    class L2 guard
```

Each box shows the layer, what runs in it, and how it is delivered.

The node image is the layer I would guard most. It holds the driver, and every container above depends on it. A package installed by hand on a running node is gone at the next reboot from the image, which is what I want. Each quarter the whole stack moves as one release: build the image, run a canary for 7 days, pass a gate, then roll out in batches of 4 nodes.

## 7. Skills the team needs

The article lists the right languages: Python, C++ and CUDA, Rust inside Dynamo, YAML, Helm and Kubernetes, Linux and Bash. From building this design, I would add four skills that decide whether the platform stays healthy.

- **Reading lifecycle pages.** Five of my seven problems were written in NVIDIA’s own end of support notices and release notes.
- **Node image management.** Base Command Manager images hold the driver, Fabric Manager, DOCA and DCGM. One image for training and inference lets a node move between Slurm and Kubernetes.
- **Metric hygiene.** DCGM Exporter 4.9 renamed GPU utilisation to a 0 to 1 ratio, and an earlier release renamed the Hostname label. My “GPU missing” alert grouped on the old label, so it could never fire.
- **Writing the rules as code.** A CI check now reads one version matrix and fails on an out of support driver, a retired image, an old metric name or a wrong network card list.

## 8. What architects should focus on

The article names six areas: performance, scalability, infrastructure, security, operations and cost. I agree with all six. This is what each one became in my design.

| Area | What I put in the design |
| --- | --- |
| Performance | Time to first token, inter-token latency and MFU measured at the pilot and used as baselines. Defaults stay until a test shows a gain |
| Scalability | Nodes move between training and inference by changing their image category. Dynamo waits for a measured trigger |
| Infrastructure | One driver on all 31 systems. DOCA networking on the host, because a containerised update can lock on NVLink 5 systems |
| Security | Pods run only images from the internal registry, pinned by digest. Only the mirror job holds the NGC key |
| Operations | One stack release per quarter: a 7 day canary, then a gate, then batches of 4 nodes. Rollback is the previous image and a reboot |
| Cost | USD 6.67 per GPU-hour at 70% use. A quarterly release costs about USD 2,200 in lost GPU time |

Two cost choices matter beyond the licence. The canary runs on a production node, so I avoided a separate staging DGX of about USD 630,000. Putting both guardrail models on one GPU with MIG, once a latency test passes, frees a B200 worth about USD 40,900 a year of capacity.

## Final thoughts

The original article ends on a line I agree with: the goal is to make every GPU deliver business value. My addition is that value lasts only as long as each layer stays supported.

CUDA needs a driver branch that outlives your first two years. TensorRT-LLM is easiest to run inside NIM. NIM needs a check on each model container’s end date. Dynamo earns its place once the numbers ask for it. NeMo’s framework is the training stack, while its hosted services have ended.

Which layer has caught you out in production: the driver, the containers, the serving runtime or the monitoring?

The full design, with the version matrix, configs, CI checks and the upgrade runbook, is public in my GitHub repo [ai-gpu-datacenter-hld](https://github.com/arvenugopal/ai-gpu-datacenter-hld). In this repo, start with the [software stack design](../../STACK-LLD.md) and the [upgrade runbook](../../runbooks/stack-upgrade.md).

**Credit.** This post follows the structure of [Understanding NVIDIA’s AI Software Stack: From CUDA to Enterprise-Scale Generative AI](https://www.linkedin.com/pulse/understanding-nvidias-ai-software-stack-from-cuda-gajanan-hatkar-oz8rc/) by Gajanan Hatkar. The design work, numbers and opinions are mine.

## Sources

Versions and dates as published by NVIDIA in December 2026:

- [Supported drivers and CUDA toolkit versions](https://docs.nvidia.com/datacenter/tesla/drivers/latest/supported-drivers-and-cuda-toolkit-versions.html)
- [DGX OS 7 release notes](https://docs.nvidia.com/dgx/dgx-os-7-user-guide/release_notes.html)
- [NVIDIA AI Enterprise end of life notices](https://docs.nvidia.com/ai-enterprise/lifecycle/latest/eol-notices.html)
- [GPU Operator 26.7 release notes](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/26.7/release-notes.html)
- [DCGM Exporter 4.9.0 release](https://github.com/NVIDIA/dcgm-exporter/releases/tag/4.9.0)
- [About model-free NIM](https://docs.nvidia.com/nim/large-language-models/deployment/model-free-nim)
- [Dynamo compatibility](https://docs.nvidia.com/dynamo/latest/reference/compatibility)
- [NeMo Framework software component versions](https://docs.nvidia.com/nemo/megatron-bridge/latest/releases/software-versions.html)

\#NVIDIA #AIInfrastructure #AIArchitecture #GPU #DGX #CUDA #NIM #NVIDIADynamo #NeMo #Kubernetes #CloudArchitecture
