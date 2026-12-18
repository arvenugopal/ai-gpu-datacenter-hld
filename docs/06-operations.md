# Operations Guide: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-006 Operations guide |
| Version | 1.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Inputs | [HLD](HLD.md) sections 14, 17 and 20, [runbooks](runbooks/) |

## Contents

1. [Operating model](#1-operating-model)
2. [Service levels](#2-service-levels)
3. [Roles and responsibilities](#3-roles-and-responsibilities)
4. [Monitoring and alerting](#4-monitoring-and-alerting)
5. [Incident management](#5-incident-management)
6. [Change management](#6-change-management)
7. [Routine operations](#7-routine-operations)
8. [Capacity management](#8-capacity-management)
9. [Runbook index](#9-runbook-index)
10. [Reporting](#10-reporting)

---

## 1. Operating model

One platform team runs both sites, with a 24x7 on-call rota and remote hands from the
colocation provider for physical work. Tenants never get access to switches, BMCs or UFM; they
work through Slurm, Kubernetes, the gateway and storage.

![Figure 1. Observability and automated response](figures/hld-09-observability.svg)

*Figure 1. Telemetry, alerting and automated response*

## 2. Service levels

*Table 1. Service level objectives*

| Service | SLO | Measured by | Error budget per month |
|---|---|---|---|
| Inference gateway availability, per site | 99.9% of requests succeed | Gateway success ratio | 43 minutes |
| Inference latency | Time to first token p95 under the tenant's agreed figure | Gateway histogram | 0.1% of 5-minute windows |
| Training goodput | 90% of allocated GPU-hours do useful work | Slurm accounting minus requeued time | 10% of GPU-hours |
| Failed node handling | Drained and job requeued within 5 minutes | Prolog and alert timestamps | 1 breach |
| Node replacement | Parts on site within 4 business hours | RMA tickets | 1 breach |
| Storage availability | 99.9% of mount time | Client mount checks | 43 minutes |

Burn-rate alerts page at a 2% budget burn in 1 hour and open a ticket at 5% in 6 hours.

## 3. Roles and responsibilities

*Table 2. RACI for operations*

| Activity | Platform on-call | Network | Storage | Facilities and remote hands | Tenant success |
|---|---|---|---|---|---|
| First response to any page | R, A | C | C | I | I |
| GPU node fault and RMA | R, A | I | I | R (physical swap) | I |
| IB or Ethernet fault | R | A | I | R (optics and cables) | I |
| Storage fault | R | I | A | I | I |
| Power or cooling alarm | R | I | I | A | I |
| Tenant notice of impact | C | C | C | I | A, R |
| Change approval | R | R | R | C | I |

## 4. Monitoring and alerting

- Prometheus HA pair per site scrapes DCGM, node exporter, UFM, switch telemetry, Redfish,
  PDUs, rear-door heat exchangers, Slurm and Kueue every 15 seconds.
- Every alert carries a `runbook` label pointing to a file in `docs/runbooks/`. Alerts without a
  runbook fail CI (test T-OPS-01 proves the path end to end).
- Automatic actions: a failed health check in the Slurm prolog drains the node and requeues
  the job; Kubernetes cordons a node with an unhealthy GPU.

*Table 3. Alert severities*

| Severity | Meaning | Response |
|---|---|---|
| P1 | Tenant-facing outage or data exposure | Page now; acknowledge in 5 minutes; incident lead assigned |
| P2 | Redundancy lost or SLO budget burning fast | Page in hours; next business day out of hours |
| P3 | Degraded part with redundancy in place | Ticket; fix within 5 business days |
| P4 | Housekeeping | Ticket; fix in the next maintenance window |

## 5. Incident management

1. **Detect**: alert or tenant report.
2. **Triage**: set severity, open the incident channel, name an incident lead for P1 and P2.
3. **Mitigate**: follow the runbook; protect tenant data and isolation before anything else.
4. **Tell tenants**: tenant success sends the first notice within 30 minutes for P1, then hourly.
5. **Resolve and review**: blameless review within 5 business days for P1 and P2, with actions
   tracked to closure.

Two rules never bend: a node that may still be in another tenant's IB partition stays drained,
and a suspected cross-tenant data path is always P1.

## 6. Change management

*Table 4. Change types*

| Type | Examples | Approval | Window |
|---|---|---|---|
| Standard | Drain and resume a node, replace an optic, add a tenant from the checklist | Pre-approved runbook | Any time |
| Normal | Switch config from a merged pull request, firmware on one rack, Slurm config | Change board | Weekly window, Tuesday 22:00 to 02:00 local |
| Major | Driver or OS image across a cluster, UFM upgrade, SU2 expansion | Change board and sponsor | Planned window with tenant notice of 10 business days |
| Emergency | Fix for a P1 | Incident lead and one approver | Immediately; review after |

Every normal and major change:

- comes from Git (config, generated files, pinned versions in HLD section 20),
- passes CI (`aidc verify`, `aidc check`, tests, linters),
- is staged: staging lab, then one rack or one node, then the rest, with DCGM and NCCL checks
  between stages (see [firmware upgrade](runbooks/firmware-upgrade.md)),
- has a written rollback.

## 7. Routine operations

*Table 5. Routine tasks*

| Frequency | Task |
|---|---|
| Daily | Review overnight drains and requeues; check UFM health report; check storage capacity |
| Weekly | NCCL bandwidth check on idle nodes against the baseline; review open P3 tickets; change window |
| Monthly | DCGM level 3 on each node in a rolling drain; SLO and error budget report; capacity review |
| Quarterly | Failover drills (one of T-FAIL-01 to 04 each quarter); restore test from object storage; access review |
| Yearly | Full feed-pull test with facilities; runbook review; disaster recovery review with opt-in tenants |

## 8. Capacity management

- **GPU use**: monthly report of allocated and used GPU-hours per tenant and pool. The business
  case assumes 70% utilisation; below 60% for two months triggers a pricing or quota review.
- **Quota**: Kueue nominal quotas follow contracts. Borrowing limits are reviewed monthly.
- **Storage**: alert at 75% of parallel file system capacity; plan expansion at 80%.
- **Power**: SIN1 runs at 931 kW of 1,200 kW. The second training SU needs about 1,569 kW of
  facility power, so the uplift or liquid cooling decision (open item O1) must be made before
  the SU2 order.

## 9. Runbook index

*Table 6. Runbooks*

| Runbook | Use when |
|---|---|
| [GPU XID errors](runbooks/gpu-xid-errors.md) | XID alert, GPU temperature alert |
| [Node drain and RMA](runbooks/node-drain-and-rma.md) | Row remap failure, missing GPU, failed DCGM level 3, PSU or fan fault |
| [IB link flap](runbooks/ib-link-flap.md) | UFM link-down or symbol errors, prolog drain for IB rails |
| [IB partition cleanup](runbooks/ib-partition-cleanup.md) | Node drained after a failed PKey removal |
| [Ethernet leaf and MLAG](runbooks/ethernet-leaf-mlag.md) | Leaf, peerlink or bond member down |
| [Checkpoint restore](runbooks/checkpoint-restore.md) | Training job cannot restart from its checkpoint |
| [MIG reconfigure](runbooks/mig-reconfigure.md) | Changing the MIG layout of a node |
| [Firmware upgrade](runbooks/firmware-upgrade.md) | Planned firmware or driver change |

## 10. Reporting

*Table 7. Reports*

| Report | Audience | Frequency | Contents |
|---|---|---|---|
| Operations summary | Platform lead | Weekly | Incidents, changes, drains, open defects |
| SLO report | Sponsor, tenants | Monthly | SLOs against target, budget used, actions |
| Capacity report | Sponsor, sales | Monthly | Utilisation per tenant and pool, cost per GPU-hour against the business case |
| Security report | Security and compliance | Quarterly | Access review, isolation drills, residency evidence |
