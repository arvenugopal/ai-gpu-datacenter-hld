# Build and Cutover Plan: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-004 Build and cutover plan |
| Version | 1.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Inputs | [HLD](HLD.md), [LLD](LLD.md), generated artefacts in `network/`, `slurm/`, `docs/generated/` |
| Next | [Test and acceptance plan](05-test-and-acceptance.md) |

## Contents

1. [Purpose and approach](#1-purpose-and-approach)
2. [Schedule and work packages](#2-schedule-and-work-packages)
3. [Entry criteria](#3-entry-criteria)
4. [Staging lab](#4-staging-lab)
5. [Facility readiness](#5-facility-readiness)
6. [Receipt, rack and stack](#6-receipt-rack-and-stack)
7. [Cabling and cable validation](#7-cabling-and-cable-validation)
8. [Network build](#8-network-build)
9. [Provisioning](#9-provisioning)
10. [Storage build](#10-storage-build)
11. [Slurm and Kubernetes bring-up](#11-slurm-and-kubernetes-bring-up)
12. [Tenant onboarding](#12-tenant-onboarding)
13. [Cutover and go-live](#13-cutover-and-go-live)
14. [Rollback](#14-rollback)
15. [Build records and handover](#15-build-records-and-handover)

---

## 1. Purpose and approach

This plan takes the design from an approved pack to tenants running on the platform. It is
written for the build team: each step names its input artefact, the command or action, and the
evidence that closes it.

Three rules apply throughout:

- **Build from the repository.** Every switch config, cable label, IP address and Slurm node
  line comes from a generated file in Git. A change found on site goes back into
  `config/sites.yaml`, is regenerated, reviewed and merged before it is applied.
- **Validate before you move on.** Cabling is checked against the plan by `aidc validate-cabling`
  before any switch is configured. Each work package closes with evidence in the build record.
- **Prove it in the lab first.** NVUE, UFM and image changes run in the staging lab before they
  touch production hardware.

## 2. Schedule and work packages

![Figure 1. Phase 1 build schedule](figures/bld-01-build-schedule.svg)

*Figure 1. Phase 1 build schedule in weeks from hardware order (T)*

*Table 1. Work packages*

| WP | Work package | Owner | Weeks | Inputs | Closes with |
|---|---|---|---|---|---|
| WP0 | Design sign-off | Architecture | T-4 to T | This pack | Signed review record |
| WP1 | Staging lab | Network, platform | T+2 to T+6 | `network/nvue/`, BCM images, UFM | B1, B2 closed (LLD 15) |
| WP2 | Facility readiness | Facilities | T to T+8 | LLD 3, LLD 12 | T-FAC-01, T-FAC-02 passed |
| WP3 | Hardware delivery and receipt | Procurement | T+6 to T+11 | `docs/generated/bom.md` | Asset register with serials |
| WP4 | Rack, stack and label | Facilities | T+9 to T+13 | LLD 4, rack elevations | Photo record per rack |
| WP5 | Cabling and cable validation | Network | T+11 to T+14 | `network/*-cable-plan.csv` | Clean validator report |
| WP6 | Network build | Network | T+12 to T+15 | `network/nvue/`, `slurm/ib-pkeys.csv` | T-NET-01 to T-NET-05 passed |
| WP7 | Provisioning | Platform | T+13 to T+15 | `network/*-ip-plan.csv`, BCM | All nodes booted on the pinned image |
| WP8 | Storage build | Storage | T+13 to T+16 | LLD 9 | T-STO-01, T-STO-02 passed |
| WP9 | Slurm, Kubernetes, monitoring | Platform | T+15 to T+17 | `slurm/`, `kubernetes/`, `terraform/` | Services up, alerts flowing |
| WP10 | Burn-in and acceptance | All | T+17 to T+20 | Test plan | Signed acceptance form |
| WP11 | Tenant onboarding and go-live | Operations | T+20 to T+21 | Section 12 | First tenant job runs |

The critical path runs through facility readiness, hardware delivery, cabling and acceptance.
The staging lab runs in parallel so that switch and image changes are ready before racks are.

## 3. Entry criteria

*Table 2. Entry criteria by work package*

| Before | Must be true |
|---|---|
| WP3 receipt | Loading dock, storage space and asset tags booked; BOM matches the purchase order line by line |
| WP4 rack and stack | WP2 closed; floor loading confirmed for 10U DGX racks; PDUs installed and labelled |
| WP5 cabling | All devices racked; cable labels printed from the cable plan CSVs; spare optics on site (2% of each type) |
| WP6 network build | Validator report clean for the fabric being built; WP1 NVUE validation closed (B1) |
| WP7 provisioning | Ethernet MLAG pair and OOB up; DHCP scopes loaded from the IP plan |
| WP9 Slurm and Kubernetes | UFM running with partitions loaded; storage mounted on all nodes |
| WP10 acceptance | All nodes in the pinned image, firmware and driver versions (HLD 20) |

## 4. Staging lab

The staging lab is one QM9700, two SN5600, one UFM appliance, two HGX nodes and one storage
server, cabled as a small copy of one rail and one MLAG pair.

*Table 3. Staging lab tasks*

| ID | Task | Evidence |
|---|---|---|
| L1 | Apply `network/nvue/sin1-ethl01.nvue` and `sin1-ethl02.nvue` with ports trimmed to the lab. Record every command the installed Cumulus release rejects or changes. | Corrected generator merged (closes B1) |
| L2 | Run the MLAG, VRR and bond failure tests of section 7.5 of the LLD on the lab pair. | T-FAIL-01 method proven |
| L3 | Load the PKeys from `slurm/ib-pkeys.csv` through UFM. Run `slurm/ctld.d/ib-pkey.sh` by hand for one job and check membership in UFM. | B2 closed |
| L4 | Build the BCM node image: OS, driver R570, DOCA OFED, DCGM, Slurm client, container runtime. | Image checksum in the build record |
| L5 | Confirm the bond NIC names on each server model and the storage client mount options over the bond. | B3, B6 closed |
| L6 | Run `aidc validate-cabling` against the lab fabric with one cable deliberately swapped. | Validator flags the swap |

## 5. Facility readiness

Inputs: LLD 3 floor plan, LLD 12 power and cooling.

1. Confirm floor positions, row ends and cold aisle containment against the floor plan.
2. Install four PDUs per occupied rack (A1, A2 on UPS path A; B1, B2 on UPS path B). Label each
   with its address from the facility VLAN (102) in the IP plan.
3. Commission rear-door heat exchangers on training racks A01 to A08. Check flow at about
   137 L/min per rack at 6 °C supply.
4. Load bank each training rack position at 57.35 kW for 4 hours. Record supply and return
   temperatures.
5. Run T-FAC-01 (power and cooling at load) and T-FAC-02 (pull feed A, then feed B) from the
   [test plan](05-test-and-acceptance.md).

## 6. Receipt, rack and stack

1. Check each delivery against `docs/generated/bom.md`. Record serial numbers, MAC addresses of
   BMC and in-band ports, and IB port GUIDs in the asset register.
2. Rack devices in the U positions of LLD 4. DGX B200 at U03, U13, U23 and U33 of A01 to A08.
3. Fit power cords: DGX PSUs 1 to 3 to side A PDUs, 4 to 6 to side B PDUs (B4 confirms the
   exact mapping against the DGX site guide).
4. Apply device labels `{SITE}-{RACK}-U{nn}` and take a front and rear photo of every rack.

## 7. Cabling and cable validation

### 7.1 Cable install

- Print both-end labels from the `a_label` and `b_label` columns of
  `network/sin1-ib-cable-plan.csv`, `network/sin1-eth-cable-plan.csv` and the MAA1 Ethernet plan.
- Install by cable ID in plan order: node to leaf rail by rail, then UFM, then leaf to spine.
- Lengths are taken from the `length_m` column; LLD 5.5 has totals per length.
- Inspect and clean every optic before insertion. Record any optic replaced.

### 7.2 InfiniBand validation

With the switches powered and UFM running (before any tenant partition is loaded):

```bash
# 1. Make sure managed switches report their host names in the node description.
#    On each QM9700, set the hostname to the name in the cable plan.

# 2. Discover the fabric from the UFM appliance or any node.
ibnetdiscover -p > sin1-ibnet-$(date +%F).txt

# 3. Compare with the plan. Exit code 0 means every planned port is up, correct and at 4x NDR.
PYTHONPATH=src python3 -m aidc.cli validate-cabling network/sin1-ib-cable-plan.csv \
    --ibnetdiscover sin1-ibnet-$(date +%F).txt --speed "4x NDR"
```

The report lists MISSING (planned, nothing seen), MISWIRED (wrong peer), NOT IN PLAN (a
switch port connected that the plan leaves empty, for example spine ports 33 to 64 that are
kept for SU2) and DEGRADED (link up at a lower width or speed, usually a dirty or damaged optic).
Fix and rerun until it prints PASS. Attach the final report to the build record.

### 7.3 Ethernet validation

```bash
# On each leaf: export LLDP neighbours, then flatten to device,port,peer_device,peer_port.
sudo lldpctl -f json > sin1-ethl01-lldp.json
# The build script flattens both leaves into one CSV.
PYTHONPATH=src python3 -m aidc.cli validate-cabling network/sin1-eth-cable-plan.csv \
    --lldp sin1-eth-lldp.csv
```

Hosts must have LLDP enabled (lldpd in the BCM image) for host ports to show.

## 8. Network build

### 8.1 Out-of-band first

1. Configure the OOB aggregation pair at `.4.61` and `.4.62` and the rack OOB switches at
   `.4.(100+r)`. Load VLANs 100, 101 and 102.
2. Confirm every BMC, switch management port and PDU answers on its planned address.

### 8.2 Ethernet MLAG pair

```bash
# On each SN5600, from factory config, with the file reviewed in the change record.
bash network/nvue/sin1-ethl01.nvue # the file ends with `nv config apply`
nv show mlag                       # peer alive, backup active, roles as planned
nv show vrf default router bgp neighbor   # sessions to the edge pair established
```

Apply leaf A, check, then leaf B. Then bring up the edge pair and firewalls, and check that only
the in-band /22 and the loopbacks are advertised to the edge.

### 8.3 InfiniBand fabric

1. Set QM9700 hostnames and management addresses (`.4.(10+l)` leaves, `.4.(20+s)` spines).
2. Bring up UFM HA on `sin1-ufm01` and `02`. The subnet manager runs on UFM only; switch SMs off.
3. Set routing to the engine in LLD 5.4 and confirm one master SM.
4. Run the IB validation of section 7.2 again after any optic change.
5. Load tenant partitions only from `slurm/ib-pkeys.csv` (orchid 0x0101, merlion 0x0102,
   tamarind 0x0103). The default partition 0x7fff stays limited for compute ports.

## 9. Provisioning

1. Install BCM on `sin1-bcm-01` and `02` (HA). Import DHCP and DNS records from
   `network/sin1-ip-plan.csv`. MAA1 uses `network/maa1-ip-plan.csv`.
2. Map each MAC from the asset register to its hostname and addresses.
3. PXE boot all nodes on VLAN 200 (untagged, LACP bypass on the leaf) into the image from L4.
4. Apply host networking: bond0 on VLAN 200 and bond0.300 for storage, as in
   `network/host/netplan-sin1-inf001.yaml`.
5. Update firmware to the pinned set: GPU, NVSwitch, CX-7, BF-3, BMC, BIOS.
6. Check each node: `nvidia-smi` shows 8 GPUs, `ibstat` shows 8 active ports at NDR, the bond
   shows both members up.

## 10. Storage build

1. Build the parallel file system servers in B03 and B04 and the object servers in B05 and B06
   per the storage vendor's guide, on VLAN 300 over the MLAG pair.
2. Create the namespace of LLD 9: `/pfs/tenants/<tenant>/{datasets,checkpoints,scratch}` and
   `/pfs/models` (read-only to tenants). Set quotas per tenant.
3. Create object buckets `s3://sin1-<tenant>-raw`, `s3://sin1-<tenant>-ckpt`, `s3://sin1-models`
   and `s3://sin1-logs`.
4. Mount on all training and inference nodes. Enable the 14-day scratch purge.
5. Run T-STO-01 and T-STO-02.

## 11. Slurm and Kubernetes bring-up

### 11.1 Slurm (SIN1 train-a)

1. Copy `slurm/slurm.conf`, `nodes.conf`, `topology.conf`, `gres.conf`, `cgroup.conf` and
   `ib-pkeys.csv` to `/etc/slurm/` on controllers and nodes. Install `prolog.d/`, `epilog.d/`,
   `ctld.d/` and `task.d/` scripts as root-owned, mode 0755.
2. Put UFM credentials for `ctld.d/ib-pkey.sh` in a root-only netrc on the controllers.
3. Start slurmdbd (primary and backup), then slurmctld (primary and backup), then slurmd.
4. `sinfo` shows 31 nodes idle; `scontrol show topology` shows the planned switch tree.
5. Run `slurm/jobs/nccl-tests.sbatch` on two nodes, then on all 31.

### 11.2 Kubernetes (SIN1 infer-a, MAA1 infer-b)

1. Build the control plane on the three `k8s-cp` servers behind the API VIP (`.10.200`).
2. Apply platform components with pinned chart versions: GPU Operator v26.7.3 with
   `kubernetes/gpu-operator/`, Network Operator 26.10.1 with `kubernetes/network-operator/`,
   Kueue 0.21.2 with `kubernetes/kueue/`, kube-prometheus-stack 96.7.0 with
   `kubernetes/monitoring/`.
3. Label the MIG pool (`kestrel.ai/gpu-pool=mig`: the two MIG nodes in rack A10 and one infer-b
   node in MAA1) and set `nvidia.com/mig.config=mixed-inference`. Wait for
   `nvidia.com/mig.config.state=success`.
4. Deploy `kubernetes/inference/llm-deployment.yaml` with the reference model for T-PERF-05.

## 12. Tenant onboarding

*Table 4. Tenant onboarding checklist*

| Step | Training tenant (Slurm) | Inference tenant (Kubernetes) |
|---|---|---|
| 1 | Contract and residency site confirmed | Same |
| 2 | Slurm account and QoS; PKey row in `slurm/ib-pkeys.csv` (merged by PR) | Namespace from `kubernetes/security/tenant-namespace.yaml` |
| 3 | `/pfs/tenants/<tenant>` with quota; buckets created | Kueue LocalQueue and quota |
| 4 | Login access through SSO; keys in the secrets manager | Gateway key; residency label set |
| 5 | Tenant runs NCCL test job; isolation check T-SEC-01 for the new PKey | Tenant runs a smoke request; T-SEC-03 for the namespace |
| 6 | Tenant signs the onboarding record | Same |

## 13. Cutover and go-live

Phase 1 is a new platform, so cutover means moving tenant workloads from their current
capacity (rented in-region cloud GPUs, option A in the business case) onto Kestrel.

*Table 5. Cutover runbook for one tenant*

| Step | When | Action | Go or no-go check |
|---|---|---|---|
| C1 | Go-live minus 5 days | Copy datasets and model weights to `/pfs/tenants/<tenant>` and the tenant buckets. Verify checksums. | All checksums match |
| C2 | Minus 3 days | Tenant runs a short job on Kestrel and on the old capacity with the same inputs. Compare loss curve or output. | Results within the tenant's tolerance |
| C3 | Minus 1 day | Go or no-go meeting: test evidence, open defects, on-call rota, rollback path. | Sponsor, operations and tenant say go |
| C4 | Day 0 | Training: tenant stops the old job at a checkpoint and copies it across. Inference: gateway weight 10% to Kestrel. | Checkpoint restores; error rate unchanged |
| C5 | Day 0 plus 4 hours | Training: job resumes on Kestrel from the checkpoint. Inference: weight 50%. | Throughput and latency inside SLO |
| C6 | Day 1 | Inference: weight 100%. Old capacity kept warm. | 24 hours inside SLO |
| C7 | Day 7 | Release old capacity. Close the cutover record. | No rollback in 7 days |

## 14. Rollback

*Table 6. Rollback triggers and actions*

| Trigger | Action | Time to roll back |
|---|---|---|
| Training job cannot restore the checkpoint on Kestrel | Resume on old capacity from the same checkpoint (kept until C7) | Under 2 hours |
| Inference error rate or latency outside SLO for 15 minutes | Set gateway weight to 0% on Kestrel | Under 5 minutes |
| A severity 1 platform defect during the first 7 days | Move the tenant back by the same path; keep Kestrel running for diagnosis | Under 2 hours |
| A switch config change breaks the fabric | `nv config apply` of the previous revision from Git (Ethernet); restore the UFM config backup (IB) | Under 30 minutes |

Rollback of the platform itself is not planned. Faults found after go-live are fixed forward
through the change process in the [operations guide](06-operations.md).

## 15. Build records and handover

*Table 7. Build record contents*

| Record | Source |
|---|---|
| Asset register with serials, MACs and GUIDs | WP3 |
| Rack photos front and rear | WP4 |
| Final cable validator reports, IB and Ethernet | WP5 |
| Applied switch configs as Git revisions | WP6 |
| Image checksum and firmware versions per node | WP7 |
| Storage tuning record | WP8 |
| Acceptance test evidence and signed form | WP10 |
| Tenant onboarding and cutover records | WP11 |

Handover to operations needs the build record complete, all acceptance tests passed, the
on-call rota live and every runbook in `docs/runbooks/` walked through once with the on-call team.
