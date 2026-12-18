# Test and Acceptance Plan: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-005 Test and acceptance plan |
| Version | 1.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Inputs | [HLD](HLD.md) requirements and traceability (section 22), [LLD](LLD.md), [build plan](04-build-and-cutover.md) |

## Contents

1. [Scope and approach](#1-scope-and-approach)
2. [Acceptance gates](#2-acceptance-gates)
3. [Test environment and tools](#3-test-environment-and-tools)
4. [G1 Facility tests](#4-g1-facility-tests)
5. [G2 Fabric tests](#5-g2-fabric-tests)
6. [G3 and G4 Node and performance tests](#6-g3-and-g4-node-and-performance-tests)
7. [G5 Platform tests](#7-g5-platform-tests)
8. [G6 Resilience tests](#8-g6-resilience-tests)
9. [G7 Operations tests](#9-g7-operations-tests)
10. [Requirement coverage](#10-requirement-coverage)
11. [Defects and exit criteria](#11-defects-and-exit-criteria)
12. [Acceptance sign-off](#12-acceptance-sign-off)

---

## 1. Scope and approach

The plan holds 30 tests in seven gates. Each test has an ID, the requirement it proves, a
method that the build team can run, and a pass mark. Tests run in gate order, because a later
gate is meaningless on a fabric or node that failed an earlier one.

Pass marks come from the requirements in the HLD. Where a mark depends on a vendor figure
that is not yet confirmed (NCCL bandwidth, serving throughput), the plan sets a relative mark
against a baseline measured on site, and the absolute vendor figure is added when it is agreed
in the purchase contract.

## 2. Acceptance gates

![Figure 1. Acceptance gates](figures/tst-01-acceptance-gates.svg)

*Figure 1. Acceptance gates and the defect loop*

*Table 1. Gates*

| Gate | Tests | Runs in | Must pass before |
|---|---|---|---|
| G1 Facility | T-FAC-01, T-FAC-02 | WP2 | Racking (WP4) |
| G2 Fabric | T-NET-01 to T-NET-05 | WP5, WP6 | Provisioning at scale (WP7) |
| G3 Node health | T-PERF-01 | WP10 | Performance tests |
| G4 Performance | T-PERF-02 to T-PERF-05 | WP10 | Platform tests |
| G5 Platform | T-STO-01 to 03, T-K8S-01 to 04, T-SEC-01 to 04 | WP8 to WP10 | Resilience tests |
| G6 Resilience | T-FAIL-01 to T-FAIL-04 | WP10 | Operations tests |
| G7 Operations | T-OPS-01 to T-OPS-03 | WP10 | Sign-off |

## 3. Test environment and tools

*Table 2. Tools*

| Tool | Used for |
|---|---|
| `aidc validate-cabling` | IB and Ethernet cable checks against the plan CSVs |
| `ibnetdiscover`, `ibdiagnet`, UFM health reports | Fabric discovery, error counters, SM state |
| DCGM (`dcgmi diag -r 3`) | GPU health and burn-in |
| `slurm/jobs/nccl-tests.sbatch` | NCCL bandwidth, pairwise and full pod |
| `slurm/jobs/llm-pretrain.sbatch` | MFU smoke run and checkpoint tests |
| fio or the storage vendor's benchmark | Storage throughput and metadata |
| An LLM load generator against the gateway | Serving throughput and latency |
| Prometheus, Alertmanager, Grafana | Evidence for alert and SLO tests |

Every test stores its raw output with the build record under `acceptance/<test-id>/`.

## 4. G1 Facility tests

*Table 3. Facility tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-FAC-01 | Racks can carry their design load | Load bank each training rack at 57.35 kW for 4 hours. Log PDU current per phase, rear-door supply and return temperatures, inlet temperature. | No breaker trip; each PDU under 80% of rating; inlet temperature inside the colocation SLA for the full run |
| T-FAC-02 | Loss of one feed does not drop a rack (N8) | With racks under load, open feed A at the UPS for 10 minutes, restore, then feed B. Repeat with live DGX nodes in WP10. | No device loses power; DGX reports PSU loss only; no Slurm node goes down |

## 5. G2 Fabric tests

*Table 4. Fabric tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-NET-01 | IB cabling matches the plan | `ibnetdiscover -p`, then `aidc validate-cabling network/sin1-ib-cable-plan.csv --ibnetdiscover <file> --speed "4x NDR"` | Validator prints PASS and the soak keeps error counters at zero (note 1) |
| T-NET-02 | Ethernet cabling matches the plan | LLDP export from both leaves, then `aidc validate-cabling network/<site>-eth-cable-plan.csv --lldp <file>` for SIN1 and MAA1 | PASS with no missing, miswired or extra ports |
| T-NET-03 | Bonds and MLAG work as designed | `nv show mlag` on both leaves; on every server check bond0 has both members in the same LACP aggregator; ping the VRR gateways `.11.254` and `.19.254` | MLAG peer alive and backup active; every bond has 2 active members; zero packet loss over 10,000 pings |
| T-NET-04 | Routing to the edge advertises only what it should | `nv show vrf default router bgp neighbor` and the received routes on the edge pair | BGP established on both uplinks of both leaves; edge receives only the in-band /22 and the leaf loopbacks; storage /22 not present |
| T-NET-05 | OOB is reachable and isolated | Scan BMC, switch management and facility addresses from a jump host and from a tenant login node | All planned addresses answer from the jump hosts; none answer from a login node or a GPU node |

Note 1 for T-NET-01: the plan has 252 node and UFM links and 256 leaf-spine links. The validator
checks every switch-port end in the plan (252 + 2 x 256 = 764). The pass mark is a PASS line:
no missing, miswired, extra or degraded port. Then run `ibdiagnet` and accept only if symbol
error and link-down counters stay at zero over a 2-hour NCCL soak (run with T-PERF-02).

## 6. G3 and G4 Node and performance tests

*Table 5. Node and performance tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-PERF-01 | Every GPU node is healthy | `dcgmi diag -r 3` on every node, then a 12-hour burn-in (GPU stress plus NCCL loop inside the node). Check XID and row remap counters after. | All diagnostics pass; no XID 48, 63, 64, 74, 79 or 94; no row remap failures; nodes that fail go through the RMA runbook and are retested |
| T-PERF-02 | The fabric delivers the bandwidth F1 assumes | NCCL `all_reduce_perf` from 8 B to 8 GiB: first each node paired with two fixed reference nodes, then all 31 nodes (248 GPUs) | Pairs: every node within 5% of the median bus bandwidth. Full pod: bus bandwidth at 8 GiB at least 90% of the two-node baseline, and not below the figure in the purchase contract |
| T-PERF-03 | Storage feeds training at the design rate | Parallel read from all 31 nodes, 1 MiB blocks, files larger than node memory; then a single-node read | Aggregate read at least 100 GB/s in SIN1 (40 GB/s in MAA1); single node at least 40 GB/s |
| T-PERF-04 | A real training job reaches the MFU that the 21.8-day estimate assumes (F1) | `llm-pretrain.sbatch` with the reference 70B configuration on 248 GPUs for 2 hours; compute MFU from tokens per second | MFU at least 40% averaged over the last hour; projected run time 30 days or less |
| T-PERF-05 | Inference meets F3 | Load generator against the gateway with the reference 70B FP8 model; step load up to the target | SIN1 40,000 and MAA1 15,000 output tokens/s with one node out of service; time to first token p95 under 1 s and inter-token latency p95 under 50 ms (example SLO, confirm with tenants). Update A5 in the HLD with the measured tokens/s per GPU (closes O2) |

## 7. G5 Platform tests

*Table 6. Storage tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-STO-01 | Namespace, quotas and mounts are correct | Check `/pfs/tenants/<tenant>` permissions and quotas for each tenant; write past the quota; check `/pfs/models` is read-only to tenants | Tenant A cannot list or read tenant B; quota write fails at the limit; models read-only |
| T-STO-02 | Metadata performance supports many small files | Create, stat and delete 1 million small files from 16 nodes | Rates inside the storage vendor's figure for this configuration; no client errors |
| T-STO-03 | Checkpoints meet F2 | Write a 0.98 TB checkpoint from the 248-GPU job, kill the job, restore and resume | Write 90 s or less (design about 20 s); restore 30 s or less (design about 10 s); loss continues from the checkpoint step |

*Table 7. Kubernetes tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-K8S-01 | GPU Operator is healthy | Check every operator pod, driver and DCGM exporter on all inference nodes | All pods running; `nvidia.com/gpu` capacity 8 per full node |
| T-K8S-02 | RDMA storage path works from pods | Network Operator components ready; a test pod reads from the parallel file system | Read at least 80% of the node figure from T-PERF-03 |
| T-K8S-03 | MIG layouts apply cleanly (F4) | Set `nvidia.com/mig.config=mixed-inference` on a MIG node; then back to `all-disabled` | State reaches `success` both ways; MIG devices match the layout; no other node affected |
| T-K8S-04 | Quotas and borrowing work (F5) | Fill tenant A's quota, submit more; leave tenant B idle; then tenant B submits | Tenant A borrows idle capacity; when tenant B submits, A's borrowed workloads are preempted within 5 minutes and B gets its guaranteed quota |

*Table 8. Security tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-SEC-01 | Tenants are isolated on the IB fabric (F6) | Start a job in partition orchid (0x0101) and a job in merlion (0x0102). From a merlion node, try RDMA reads and IPoIB to the orchid nodes. Check that the TaskProlog set `NCCL_IB_PKEY` to the right index on every node. | All cross-partition attempts fail; NCCL in each job runs only inside its partition; job end removes the nodes from the partition |
| T-SEC-02 | Shared GPUs are isolated (MIG) | Two tenant pods on MIG instances of the same GPU; each tries to read the other's memory and see the other's processes | No access; `nvidia-smi` in each pod shows only its own instance |
| T-SEC-03 | Network policies hold | From a pod in tenant A's namespace, try to reach pods and services in tenant B and the node BMC addresses | All blocked by default-deny; only the gateway path allowed |
| T-SEC-04 | Data stays in-country (N4) | Send requests tagged for each residency site; inspect gateway logs and object storage replication rules; try to replicate a tenant bucket to the other site | Requests served only in their site; replication of tenant data refused unless the tenant has signed the opt-in DR clause |

## 8. G6 Resilience tests

Run with a live training job and live inference load. Each test records what the tenant saw.

*Table 9. Resilience tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-FAIL-01 | Loss of one Ethernet leaf or its peerlink is not an outage (N8) | Power off leaf A; restore. Then pull all four peerlink cables; restore. | Storage and in-band traffic continue through leaf B; bonds drop to one member; no job fails; on peerlink loss the secondary shuts its bond ports as designed and traffic continues on the primary |
| T-FAIL-02 | Loss of one spine is not an outage (N8) | Power off one QM9700 spine during the NCCL soak | UFM reroutes; NCCL job continues; bandwidth drops by no more than one eighth of spine capacity |
| T-FAIL-03 | A node failure costs minutes, not the run (N2, N3) | Power off one DGX during the MFU run | Job fails, requeues and resumes from the last checkpoint with a spare or 30 nodes within 15 minutes; failed node drained with a reason |
| T-FAIL-04 | Inference survives a node loss (N1) | Power off one full-GPU inference node at target load | Gateway error rate under 0.1% during the event; replicas rescheduled; throughput back to target within 10 minutes |

## 9. G7 Operations tests

*Table 10. Operations tests*

| ID | Proves | Method | Pass mark |
|---|---|---|---|
| T-OPS-01 | Every alert reaches on-call with a runbook (N6) | Trigger each alert in `kubernetes/monitoring/dcgm-alerts.yaml` with a test rule or a fault | Page arrives within 5 minutes with a runbook link that opens; Grafana shows the event |
| T-OPS-02 | A bad node is drained automatically (N3) | Inject a DCGM failure on one node (test mode) and run a job on it | Prolog fails, node drained with the reason within 5 minutes, job requeued on another node |
| T-OPS-03 | Changes go through CI (N7) | Open a pull request that breaks a generated file and one that changes a pinned version | CI blocks the first (`aidc verify` fails); the second needs a reviewer and passes only with the docs updated |

## 10. Requirement coverage

*Table 11. Requirement to test coverage*

| Requirement | Tests |
|---|---|
| F1 Training in 30 days | T-PERF-02, T-PERF-04 |
| F2 Checkpoint and resume | T-STO-03, T-FAIL-03 |
| F3 Serving throughput | T-PERF-05 |
| F4 MIG | T-K8S-03, T-SEC-02 |
| F5 Quota and borrowing | T-K8S-04 |
| F6 Tenant isolation | T-SEC-01 to T-SEC-03 |
| N1 Inference availability | T-FAIL-04 |
| N2 Training goodput | T-FAIL-03 |
| N3 Failed node handling | T-OPS-02, T-FAIL-03 |
| N4 Residency | T-SEC-04 |
| N5 Security | T-SEC-01 to T-SEC-03, T-NET-05 |
| N6 Observability | T-OPS-01 |
| N7 Change safety | T-OPS-03 |
| N8 Network resilience | T-FAIL-01, T-FAIL-02, T-FAC-02 |

Every requirement has at least one test, and every test proves at least one requirement or a
build step that a requirement depends on.

## 11. Defects and exit criteria

*Table 12. Defect severity*

| Severity | Meaning | Example | Blocks acceptance |
|---|---|---|---|
| 1 | A requirement fails or data is exposed | Cross-tenant RDMA read succeeds | Yes |
| 2 | A requirement passes only with a workaround | NCCL full-pod bandwidth passes only after a manual reroute | Yes |
| 3 | Minor gap with a clear fix | A runbook link points to the wrong section | No, needs an owner and a date |
| 4 | Cosmetic | Grafana panel title wrong | No |

Exit criteria:

- All 30 tests passed, with raw evidence stored.
- No open severity 1 or 2 defect. Each severity 3 defect has an owner and a date.
- Open items O2 (serving throughput) and O6 (NVUE validation) closed with measured values.
- HLD and LLD updated with any change made during the build, and `aidc verify` clean.

## 12. Acceptance sign-off

*Table 13. Sign-off*

| Role | Signs for |
|---|---|
| Executive sponsor | Business objectives B2, B6 ready to be met |
| Chief architect | Design built as approved, deviations recorded |
| Security and compliance | T-SEC tests and residency |
| Operations lead | T-OPS tests, runbooks, on-call ready |
| Anchor tenant representative | Tenant acceptance runs (T-PERF-04, T-PERF-05 on their workloads) |
