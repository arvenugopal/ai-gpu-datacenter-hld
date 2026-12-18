# Low-level design: AI training cluster, one DGX B200 scalable unit, Singapore

| Item | Value |
|---|---|
| Document | KSA-DES-003, low-level design |
| Version | 1.0, December 2026 |
| Built on | HLD KSA-DES-002 v3.1. Every HLD decision (D1 to D17) stands unless section 2 says otherwise |
| Status | Draft for design review |
| Author | Venugopal A.R. |
| Purpose | What the build team racks, powers, cables, addresses and configures, and what operations watches |
| Machine-readable copies | Cable schedules, PDU map, IP plan and elevations as CSV in `su1/network/`. Configs in `su1/`. All generated or checked by `tools/build_lld.py` and `tests/test_su.py` |
| Status of build | Reference design. Nothing is bought or deployed |

## Contents

1. [Scope and how to use this document](#1-scope-and-how-to-use-this-document)
2. [Corrections to the HLD](#2-corrections-to-the-hld)
3. [Naming](#3-naming)
4. [Racks and elevations](#4-racks-and-elevations)
5. [Power](#5-power)
6. [Compute fabric](#6-compute-fabric)
7. [Storage fabric](#7-storage-fabric)
8. [In-band and out-of-band networks](#8-in-band-and-out-of-band-networks)
9. [Addressing, VLANs and partition keys](#9-addressing-vlans-and-partition-keys)
10. [Cluster manager, Slurm and Kubernetes](#10-cluster-manager-slurm-and-kubernetes)
11. [AI platform](#11-ai-platform)
12. [Monitoring and alerts](#12-monitoring-and-alerts)
13. [Spares](#13-spares)
14. [Software release pinning](#14-software-release-pinning)
15. [New assumptions and open items](#15-new-assumptions-and-open-items)
16. [HLD open items closed by this LLD](#16-hld-open-items-closed-by-this-lld)
17. [Sources](#17-sources)

## 1. Scope and how to use this document

This LLD closes the 13 open items in HLD section 18 (map in section 16) and gives the build
team one source for every rack position, PDU outlet, port, cable, address and setting.

Tables that hold counts, ports or addresses are generated from one model of the unit
(`src/aidc/su.py`). The same model writes the CSV schedules and is checked by tests, so a count
in this document, in a CSV and in a test cannot disagree. When the hall drawing or a vendor
quote changes an input, the input is changed in the model and the document is rebuilt.

| File | Rows | Use |
|---|---|---|
| `su1/network/rack-elevations.csv` | Every device | Racking |
| `su1/network/pdu-map.csv` | 186 DGX power supplies | Power-on, phase balance |
| `su1/network/cable-compute.csv` | 508 links | Compute InfiniBand cabling |
| `su1/network/cable-storage.csv` | 130 links | Storage InfiniBand cabling |
| `su1/network/cable-inband.csv` | In-band links | Ethernet cabling, SN5600 breakouts |
| `su1/network/cable-oob.csv` | 105 links | Out-of-band copper |
| `su1/network/ip-plan.csv` | Every host and switch | IPAM import, BCM node records |

Cabling acceptance: UFM and LLDP neighbour tables are exported after cabling and compared
with these CSVs by `aidc validate-cabling`. Any mismatch is fixed before burn-in.

## 2. Corrections to the HLD

Detailed design found five places where the HLD needs a change. None changes the cost model by
more than rounding. They go into HLD v3.2 at the next review.

| # | HLD says | LLD finding | Change |
|---|---|---|---|
| C1 | PDU model from RA Table 7, rating not stated | With 2N power, one PDU must carry the whole rack when the other feed fails. A 400 V 32 A three-phase PDU carries about 17.7 kW at 80% continuous load, below the 28.6 kW of a compute rack | 63 A three-phase feed and PDU in every rack (section 5). Added to the colocation requirement (A1) |
| C2 | 382 switch-side compute transceivers (126 leaf down) | Leaves 5 to 8 have 31 down ports. Port 31 sits in cage 16, which still needs a twin-port transceiver | 384: 128 leaf down, 128 leaf up, 128 spine |
| C3 | 2 UFM-side transceivers | 2 UFM servers with 2 compute links each, single-port optics | 4 |
| C4 | In-band DGX links bonded at 200 Gb/s per node | The RA lists 400G QSFP112 optics on the DGX in-band ports and 2x400G twin-port optics on the SN5600 | Each link at 400GbE, 800 Gb/s per node bonded |
| C5 | Three supplies on each PDU, so one feed can fail | Five of the six 3.3 kW supplies are needed for 14.3 kW. One feed leaves three (9.9 kW) | Confirm with NVIDIA how a DGX behaves on three supplies (A20). Test at G1 under load (section 5) |

## 3. Naming

| Item | Pattern | Example |
|---|---|---|
| DGX | dgxNNN, in rack order A01 to B08, lower position first | dgx001 is A01 U3, dgx002 is A01 U16 |
| Compute leaf, spine | cl-leafNN (NN = rail), cl-spineNN | cl-leaf03 carries rail 3 of every DGX |
| Storage leaf, spine | st-leafNN, st-spineNN | st-leaf01 takes BF3-1 of every DGX |
| In-band | ib-sw01, ib-sw02 (MLAG pair) | |
| Out-of-band | oob-sw01 to oob-sw04 | |
| Servers | head01-02, k8s-cp01-03, svc01-03, ufm01-02 | |
| Storage | pfs01-02 (parallel file system), obj01-04 (object store) | |
| PDU | pdu-rack-feed | pdu-a01-a, pdu-a01-b |
| QM9700 port | cage/port, as the switch CLI shows it | 16/2 is port 32 |
| SN5600 port | swpN, breakouts swpNsM (Cumulus) | swp22s3 |
| DGX compute port | OSFPc/p with its rail | OSFP2/1 (rail 3) |

## 4. Racks and elevations

{{rack_table}}

![Figure 1. Front elevations](lld/figures/lld-01-elevations.svg)

*Figure 1. Front elevations. Generated from the same model as the tables*

Heavy and hot equipment sits low. Object store nodes are at the bottom of M1 for weight. The
leaf switches in N1 each have their rail patch panel directly above, so a rail is patched in
one rack unit pair. Racks use the bottom 42U of the Legrand NVIDPD13. U positions for servers
and storage use the form factors in the request for quotation (A17) and are confirmed against
the quoted models before racking.

### 4.1 Compute rack (A01 to A08, B01 to B07; B08 holds only the lower DGX)

{{elev_compute}}

### 4.2 N1, compute leaves

{{elev_n1}}

### 4.3 N2, spines, storage fabric, in-band, UFM

{{elev_n2}}

### 4.4 M1, management, services and storage

{{elev_m1}}

## 5. Power

Each rack has two PDUs on separate feeds (2N, HLD section 6). Either PDU alone must carry the
whole rack.

{{pdu_table}}

Every rack gets a 400 V three-phase 63 A feed per PDU. N1 alone could use 32 A, but one PDU
model keeps one spare type and lets any rack take compute later. The PDU model in RA Table 7
(Raritan PX3-5878I2R-P1Q2R1A15D5) is ordered only if its rating meets this; otherwise the 63 A
variant of the same family is ordered. Outlets must match the DGX power cords (C19).

Each DGX has six 3.3 kW supplies, five needed for full power (5+1). PSU1 to PSU3 go to PDU A
and PSU4 to PSU6 to PDU B. Within each PDU the three supplies sit on L1, L2 and L3, so every
DGX loads all three phases equally.

With one feed lost, a DGX is left with three supplies, 9.9 kW against 14.3 kW at full load.
The HLD (section 6) says one feed can fail; that holds only if the DGX caps its power and keeps
running on three supplies. This is correction C5 and assumption A20: NVIDIA confirms the
behaviour in writing before G0, and G1 tests it under load. If the node does not stay up, the
G2 failover test becomes "one feed off at idle with no node down", and losing a feed under
training load is added to the HLD risk register with the colocation's feed SLA as the control.

Example from `su1/network/pdu-map.csv`:

{{pdu_sample}}

## 6. Compute fabric

Rail k of every DGX goes to leaf k (HLD D3). Each DGX has four twin-port OSFP cages; each cage
carries two rails, and its two fibres go to two different leaves.

### 6.1 Leaf port plan (same on all 8 leaves)

{{leaf_port_table}}

Spine port for leaf l, uplink j (j = 0 to 7) is 8(l-1)+j+1, so each spine sees leaf 1 on
ports 1 to 8, leaf 2 on ports 9 to 16, and so on. Every leaf has 32 up and at most 32 down:
non-blocking (R4).

### 6.2 One node, all 8 rails

{{compute_sample}}

The full list is `su1/network/cable-compute.csv`. The Linux device name of each rail (mlx5_N)
is read with `ibdev2netdev` on the first DGX at Phase 0 and pinned in the NCCL settings
(`NCCL_IB_HCA`) of the job templates.

### 6.3 Transceivers

{{optics_table}}

### 6.4 Fibre lengths

Run length = rise to the overhead tray at each end (2.4 m each), distance along the row (0.6 m
per rack), the hot aisle and one rack depth when the run crosses rows (2.4 m), and 2 m of slack.
Each run takes the next standard length. The geometry is assumption A18 and is replaced by the
hall drawing; the model recomputes every run.

{{fibre_table}}

The HLD priced every run at 30 m. Ordering by length cuts fibre slack in the trays and keeps
bend radius in the rack managers. Fibre part 980-9I570-00N0xx, where xx is the length.

## 7. Storage fabric

Each DGX connects BF3-1 to st-leaf01 and BF3-2 to st-leaf02, on leaf port n for dgxNNN. Each
storage leaf has 31 down and 24 up (12 to each spine), about 4:3 as in the RA.

{{storage_spine_table}}

Each appliance has 8 front-end NDR ports split across both spines, so either spine can fail
and both appliances stay reachable. The port count is the vendor's to confirm (A17). The BCM
heads connect to the storage fabric so they can mount the parallel file system for software
images and checkpoint housekeeping.

## 8. In-band and out-of-band networks

### 8.1 In-band (SN5600 MLAG pair)

Each DGX bonds its two BlueField-3 Ethernet ports (BF3-1 port 2 to ib-sw01, BF3-2 port 2 to
ib-sw02) in LACP over MLAG. Servers bond one port to each switch the same way. The same cage
plan is used on both switches, so a port on ib-sw01 and the same port on ib-sw02 always belong
to the same host.

{{sn5600_table}}

| Item | Setting |
|---|---|
| MLAG | Peer link swp63 and swp64 as one bond, 1.6 Tb/s. Backup peer over the OOB management address |
| Bonds | LACP, layer3+4 hashing, fast rate |
| MTU | 9216 on switches, 9000 on hosts |
| Site uplink | swp61s0 and swp61s1 on each switch, 4 x 400G in total, routed /31 links to the site core with BGP. Optic type is set by the site team (A9) |
| Gateway | VRR (virtual router) on both switches for every in-band VLAN |
| OOB uplinks | Each SN2201 has one 100G uplink to each SN5600 (swp49 to ib-sw01, swp50 to ib-sw02), in the oob VRF only, as the RA separates the two at the spine |

### 8.2 Out-of-band (SN2201)

{{oob_table}}

Copper runs stay in the rack or the row except row B compute BMC and PDUs, which cross the
hot aisle in the tray to N1. Spare ports on oob-sw03 and oob-sw04 take the colocation's
environmental sensors if the provider offers them.

## 9. Addressing, VLANs and partition keys

The unit asks the site IP plan for 10.40.0.0/16 (A19). All ranges below sit inside it.
Kubernetes pod and service networks use 172.20.0.0/16 and 172.21.0.0/16, which stay inside
the cluster.

{{vlan_table}}

Host addresses use the same last octet on every network, so a host's addresses can be read
from its name: DGX 11 to 41, BCM heads 101 to 102, Kubernetes control plane 111 to 113,
service nodes 121 to 123, object store 131 to 134, UFM 141 to 142. IPoIB uses one /24 per rail
(10.41.k.0/24) and 10.42.0.0/24 for storage.

{{ip_sample}}

### 9.1 Service addresses

{{vip_table}}

### 9.2 InfiniBand partition keys

{{pkey_table}}

UFM holds the partition config. Nodes are limited members of the default partition, so they
cannot talk to each other on it. A team that needs isolation (HLD K7) gets its own key from the
reserved range on the nodes it owns; this is a UFM change, not a recable.

## 10. Cluster manager, Slurm and Kubernetes

### 10.1 BCM node categories

| Category | Nodes | Image | Role |
|---|---|---|---|
| dgx-b200-train | dgx001 to dgx027 | DGX OS 7, pinned at Phase 0 | Slurm client, partitions train and short |
| dgx-b200-infer | dgx028 to dgx031 | Same image | Kubernetes worker (D12). Taint ai.internal/inference |
| k8s-control | k8s-cp01 to k8s-cp03 | Ubuntu LTS image from BCM | Kubernetes control plane, etcd |
| service-node | svc01 to svc03 | Ubuntu LTS image from BCM | Gateway, guardrails, MLflow, PostgreSQL |
| (head) | head01, head02 | BCM | Active and passive BCM head, slurmctld, slurmdbd |

Moving a DGX between training and inference is a change of category and a reboot
(`su1/bcm/categories.cmsh`). The inference nodes are the last four in rack order, so a whole
rack (B07) plus one node each from B06 and B08 can be drained without touching the training
racks.

### 10.2 Slurm

| Setting | Value | Why |
|---|---|---|
| Node | 2 x 56-core Xeon, 2 TB RAM, 8 x B200, RealMemory 1,945,000 MB | About 5% kept for the OS, DCGM and the file system client |
| Partition train | dgx[001-027], exclusive nodes, 14 days maximum | Training owns whole nodes |
| Partition short | Same nodes, 2 nodes and 2 hours at most, scheduled first | Data prep and debug do not wait behind week-long runs |
| Partition infer | dgx[028-031], INACTIVE | K9 fallback only |
| Topology | One switch block for all 31 nodes | Rail-optimised: every node is one hop from every other on each rail |
| Containers | pyxis and enroot (D10) | Jobs name a pinned NGC image digest |
| Health | NHC every 5 minutes, plus prolog GPU and IB checks | A bad node is drained before a job lands on it |
| Limits | QoS normal: one team at most 108 GPUs (half of training). QoS hero: all 216 GPUs, granted per run by the platform lead | Keeps one team from holding the unit without a decision |

Files: `su1/slurm/slurm.conf`, `topology.conf`, `gres.conf`, `qos.sh`.

### 10.3 Kubernetes and Kueue

| Item | Value |
|---|---|
| Nodes | 3 control plane, 4 DGX workers |
| GPU stack | GPU Operator v26.7.3, Network Operator 26.10.1 (HLD section 10) |
| GPU quota | 32 GPUs: 4 for the platform (eval gate and guardrail safety models), 28 shared by teams in one Kueue cohort |
| Team quota | Nominal 8 GPUs per team, may borrow 8 more when idle; the sum of nominal quotas stays at or below 28 |
| Model copy | A 70B model on NIM uses 2 GPUs (NVFP4, TP2). 28 GPUs hold up to 14 copies |
| Model cache | /raid on each DGX, so a restart does not pull weights again |

Files: `su1/kubernetes/kueue-quotas.yaml`, `llm-70b-nim.yaml`. Team names, and the choice of
Kueue or Run:ai, are set at G1 (HLD section 14).

## 11. AI platform

### 11.1 Gateway

| Item | Decision |
|---|---|
| Product | LiteLLM proxy, open-source edition, version pinned at Phase 0 |
| Why | Gives per-team keys, token and request limits, budgets and a request log in PostgreSQL, and serves the OpenAI-style API that NIM and vLLM already speak. No licence cost |
| Where | svc01 and svc02 behind api.ai.internal (keepalived) |
| Path | Application, gateway (key and quota), guardrails server, NIM or vLLM |
| Sign-in | Applications use team keys. People sign in to the admin UI through the company identity provider with oauth2-proxy in front, because single sign-on is in the paid edition |
| Default limits | 200,000 tokens and 300 requests a minute per team key, 32 requests in flight. Replaced at G1 from the load test |
| Fail mode | If PostgreSQL is down, requests are refused, not let through without a key check |
| Security | Master key in the secrets vault, rotated every 90 days. Version kept on supported releases; LiteLLM published a security advisory in October 2026, so new advisories are checked monthly |

Config: `su1/platform/gateway-litellm.yaml`.

### 11.2 Guardrails

| Rail | Direction | Model or tool |
|---|---|---|
| Jailbreak detection | Input | NemoGuard jailbreak detect NIM, platform GPUs |
| Content safety | Input and output | Llama 3.1 NemoGuard 8B content safety NIM, platform GPUs |
| Sensitive data | Input | Presidio masking: email, phone, card number, Singapore NRIC/FIN |

Policies per application start from this default config. An application owner can ask for a
stricter config; a looser one needs the security lead. Block rate and false block rate on the
agreed test set are recorded at G2 (HLD section 15). Config: `su1/platform/guardrails/`.

Request log retention is the data protection officer's decision (HLD K11). This LLD proposes
90 days for prompt and answer text and 1 year for metadata without text, kept in the
gateway-logs bucket in Singapore.

### 11.3 MLflow and PostgreSQL

| Item | Design |
|---|---|
| PostgreSQL | Version 17, Patroni with 3 members on svc01 to svc03, etcd on the same nodes, synchronous replication to one standby |
| Access | HAProxy on each service node, primary on pg.ai.internal |
| MLflow | 2 servers on svc01 and svc02 behind mlflow.ai.internal. Artefacts proxied by MLflow to s3://mlflow-artifacts, so clients never hold object store keys |
| Promotion | Only the eval-gate service account may set the alias "serving" (D17) |
| Backup | pgBackRest: full weekly, differential daily, WAL continuous. Copy 1 on the local object store, copy 2 at a second Singapore site (R3) |
| Targets | Recovery point 5 minutes, recovery time 1 hour. Restore tested monthly |

### 11.4 Service node sizing (closes A16)

| Node | Runs | Fails over to |
|---|---|---|
| svc01 | Gateway, MLflow, PostgreSQL member, etcd | svc02 |
| svc02 | Gateway, MLflow, guardrails server, PostgreSQL member, etcd | svc01, svc03 |
| svc03 | Guardrails server, PostgreSQL member, etcd | svc02 |

Each service runs on two nodes and PostgreSQL and etcd on three, so one service node can be
down for maintenance with nothing lost. The model calls are on the GPUs; the service nodes only
route, check keys and log, so 24 cores and 384 GB each are well above need. The G1 load test
confirms it.

### 11.5 Object store

| Item | Decision |
|---|---|
| Product | IBM Storage Ceph (supported Ceph) with RADOS Gateway for S3 |
| Layout | 4 nodes, about 500 TB raw each. Data pool erasure coded 2+2 with host as the failure domain: any one node can fail. Bucket index pool replicated 3 times |
| Capacity | 2 PB raw, 1 PB usable, kept under 80% full: 800 TB plannable against 500 TB of content (HLD 11.3) |
| Why 2+2 | 4+2 needs at least 6 nodes to survive a node failure. 2+2 gives the 1 PB usable the HLD sized, on the 4 nodes it priced |
| Buckets | raw, curated, ckpt-archive, mlflow-artifacts, models, gateway-logs, pg-backup |
| Access | One S3 user per service account, bucket policies deny all others, no anonymous access, ops log on |
| Protection | Versioning and governance-mode object lock (365 days) on models and mlflow-artifacts, so a served model cannot be deleted by mistake |

Config: `su1/platform/objectstore.yaml`.

### 11.6 Evaluation gate

The suite runs with lm-evaluation-harness on the vLLM backend on the platform GPUs.

| Suite | Tasks |
|---|---|
| General | MMLU, ARC-Challenge, HellaSwag, GSM8K, IFEval, TruthfulQA MC2 |
| Domain | The owning team's held-out set, versioned in Git |
| Safety | The guardrail test set agreed with security |

Pass rule (refines HLD 11.2 step 5, "every metric at or above the version that serves now"):

1. No general metric falls by more than one standard error of the serving version's score, as
   reported by the harness. A drop inside run-to-run noise does not block a release.
2. The mean of the general metrics does not fall.
3. Domain and safety metrics do not fall at all.
4. The first version of a model is compared with the base model it was tuned from.

On a pass the gate moves alias "serving" to the candidate and alias "previous" to the old
version, so rollback is one alias move (R12). The rule is code in `src/aidc/evalgate.py`
with tests, and the suite list is `su1/platform/eval-gate.yaml`.

## 12. Monitoring and alerts

Rules: `su1/monitoring/alerts.yaml`. Page means someone acts now; warn means next working day.

| Alert | Condition | Level | First action |
|---|---|---|---|
| GPU XID | Any new XID error | Page | Drain the node in Slurm or cordon in Kubernetes |
| Uncorrectable ECC | Any new double-bit error | Page | Drain, open an NVIDIA case |
| Row remap failure | Any | Page | GPU replacement under support |
| GPU missing | Fewer than 8 GPUs reported | Page | Drain, check the node |
| GPU hot | Above 85 °C for 10 minutes | Warn | Check rack inlet and airflow |
| Rack over budget | Rack above 28.6 kW for 5 minutes | Warn | Check for a PSU fault or a mis-plugged device |
| PDU above 50% | One PDU above half its rating for 15 minutes | Warn | The rack would not survive losing the other feed |
| Inlet above 27 °C | For 10 minutes | Warn | Raise with the colocation provider under the SLA |
| NCCL below baseline | Nightly 2-node test below 90% of the G1 figure | Warn | Check UFM port counters on the rails used |
| Storage write | Weekly IOR below 62 GB/s | Warn | Raise with the storage vendor (HLD K4) |
| Gateway errors | Above 1% for 5 minutes | Page | Check NIM pods and the guardrails server |
| Gateway slow | p95 latency 50% above the G1 figure for 10 minutes | Warn | Check queue depth and GPU use on the inference nodes |
| Object store | Above 75% raw | Warn | Order expansion before 80% |
| PostgreSQL | No synchronous standby for 5 minutes | Page | Restore the standby; registry writes are at risk |

UFM watches the two InfiniBand fabrics and raises its own alerts for link down, symbol errors
and congestion; these are forwarded to the same on-call route.

## 13. Spares

5% of each optic type and fibre length, at least one of each (HLD K5), plus cold spares for
items whose failure stops a whole fabric or rack. DGX parts are replaced under NVIDIA support;
only supplies are held on site, and only if the support terms allow the site to swap them.

{{spares_table}}

## 14. Software release pinning

The HLD fixes the version line; the exact release is pinned once at Phase 0 and recorded in Git.
Nothing is upgraded in place on the training partition; a new release goes to the pilot nodes,
passes the G1 test set, then rolls through by node category.

| Layer | Rule |
|---|---|
| DGX OS and GPU driver | DGX OS 7 release current at Phase 0, driver on the R570 branch, 570.133.20 or later. One BCM software image per category, named with the date |
| Switch OS | Cumulus Linux release that NVIDIA lists for SN5600 and SN2201 at Phase 0. QM9700 MLNX-OS release paired with UFM 6.27 or later |
| Slurm | 26.05 maintenance release current at Phase 0 |
| Kubernetes stack | Versions in HLD section 10, pinned in Terraform |
| Containers | Training and serving images pinned by digest, never by tag |
| Platform services | LiteLLM, MLflow, NeMo Guardrails, PostgreSQL 17, Patroni, pgBackRest: version pinned in the service node image |

## 15. New assumptions and open items

| ID | Assumption | Value used | Replaced by | Gate |
|---|---|---|---|---|
| A17 | Form factors and ports of quoted equipment | Management and service servers 1U; PFS appliance 2U with 8 NDR front-end ports; object store node 2U, about 500 TB raw; UFM server 1U | Vendor quotes | G0 |
| A18 | Hall geometry for fibre lengths | 0.6 m rack pitch, 1.2 m rack depth, 1.2 m hot aisle, overhead tray 2.4 m above mid-rack | Colocation hall drawing | G0 |
| A19 | Site address block | 10.40.0.0/16 free for the unit | Site IP plan | G0 |
| A20 | DGX stays up on three of six supplies when one feed is lost | To be confirmed | NVIDIA statement, G1 test | G0, G1 |

| Open item | Owner | Gate |
|---|---|---|
| Hall drawing and tray routes, then rebuild the fibre schedule | Facilities lead | G0 |
| PDU rating confirmed at 63 A three-phase, outlets C19 | Facilities lead | G0 |
| Site uplink optic type and BGP details | Network lead with the site team | Phase 0 |
| Team names, Kueue or Run:ai, team quotas | Platform lead | G1 |
| Request log retention | Data protection officer | G2 |

## 16. HLD open items closed by this LLD

| HLD item | Where closed |
|---|---|
| 1. Rack U positions | Section 4, `rack-elevations.csv` |
| 2. Fibre lengths per run | Section 6.4, length on every row of the cable CSVs |
| 3. In-band breakout and transceivers | Section 8.1 |
| 4. IP plan, VLANs, partition keys | Section 9, `ip-plan.csv` |
| 5. BCM node categories | Section 10.1, `su1/bcm/categories.cmsh` |
| 6. Slurm topology and Kueue quotas | Sections 10.2 and 10.3 |
| 7. Spares list | Section 13 |
| 8. Monitoring and alert thresholds | Section 12 |
| 9. Gateway, sign-in, quotas | Section 11.1 |
| 10. MLflow and PostgreSQL HA and backup | Section 11.3 |
| 11. Object store vendor, erasure coding, buckets, access | Section 11.5 |
| 12. Evaluation suite and pass rule | Section 11.6 |
| 13. Guardrail policies and log retention | Section 11.2 (retention proposed, DPO decides) |

## 17. Sources

| Topic | Source | Used for |
|---|---|---|
| Cluster layout and parts | NVIDIA DGX SuperPOD B200 reference architecture, docs.nvidia.com (updated Sep 2026): network fabrics, Table 4; major components, Tables 7 and 8 | Link counts, rail layout, storage ratio, part numbers for optics, fibre, PDUs, OOB and in-band design |
| DGX B200 | DGX B200 user guide | Ports, supplies, power, size |
| Switches | QM9700, SN5600, SN2201 specifications, networking-docs.nvidia.com | Ports, power |
| Slurm | slurm.conf and topology.conf manuals, slurm.schedmd.com | Partitions, topology/tree, QoS |
| Kueue | kueue.sigs.k8s.io, ClusterQueue and cohorts | Quotas and borrowing |
| NIM | NIM for LLMs support matrix | B200 NVFP4 TP2 profile for 70B |
| Gateway | LiteLLM documentation, docs.litellm.ai: virtual keys, budgets and rate limits; enterprise features page | Gateway functions, what needs the paid edition |
| Guardrails | NeMo Guardrails documentation: NIM safety models, jailbreak detection, sensitive data detection | Rail set |
| Registry | MLflow Model Registry documentation | Aliases |
| PostgreSQL HA | Patroni and pgBackRest documentation | Cluster and backup design |
| Object store | Ceph documentation, erasure code profiles and CRUSH failure domains | 2+2 layout on 4 hosts |
| Evaluation | EleutherAI lm-evaluation-harness | Tasks, standard errors, vLLM backend |
