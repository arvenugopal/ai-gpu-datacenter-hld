# Business Case and Requirements: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-001 Business case and requirements |
| Version | 1.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Reviewers | Sponsor, finance, sales, legal, architecture (review roles) |
| Related documents | [Design pack index](00-design-pack.md), [HLD](HLD.md), [LLD](LLD.md) |

Kestrel and its tenants are fictional. Prices are placeholders from `config/sites.yaml` and
must be replaced with quotes before any decision.

## Contents

1. [Executive summary](#1-executive-summary)
2. [Business need](#2-business-need)
3. [Objectives and success measures](#3-objectives-and-success-measures)
4. [Scope](#4-scope)
5. [Stakeholders](#5-stakeholders)
6. [Requirements](#6-requirements)
7. [Cost model](#7-cost-model)
8. [Options considered](#8-options-considered)
9. [Delivery plan](#9-delivery-plan)
10. [Business risks](#10-business-risks)
11. [Decisions requested](#11-decisions-requested)

---

## 1. Executive summary

Kestrel will build a sovereign AI cloud in Singapore (SIN1) and Chennai (MAA1). Phase 1 gives
tenants a 248-GPU training pod in Singapore and inference clusters in both countries, with
prompts, outputs and training data kept in-country by design.

![Figure 1. Kestrel at a glance](linkedin/01-cover.svg)

*Figure 1. Phase 1 at a glance*

*Table 1. Phase 1 in numbers*

| Measure | SIN1 | MAA1 |
|---|---|---|
| GPUs | 312 (248 training, 64 inference) | 32 inference |
| Capex (placeholder) | USD 24.69M | USD 2.86M |
| Facility power | 931 kW of 1,200 kW | 149 kW of 400 kW |
| Cost per GPU-hour at 70% utilisation | USD 5.45 | USD 6.57 |
| Reference training run (70B, 1T tokens) | 21.8 days, inside the 30-day target | Not applicable |

## 2. Business need

- **Residency.** Regulated tenants in Singapore (finance, health) and India (government) must
  keep personal and sensitive data in-country under PDPA, MTCS and the DPDP Act. Many cannot
  use GPU capacity in another country, even from a global cloud provider.
- **Capacity.** In-region GPU capacity for multi-node training is scarce and sold on short
  terms. Tenants planning a 30-day training run need reserved capacity with a non-blocking
  fabric.
- **Cost.** Tenants that run inference all day pay a premium for on-demand capacity. Reserved
  capacity at high utilisation lowers their cost per token.
- **Control.** Tenants want isolation they can audit: their own IB partition, their own
  namespace, their own encryption keys.

## 3. Objectives and success measures

*Table 2. Objectives*

| ID | Objective | Measure | Target |
|---|---|---|---|
| B1 | Win anchor tenants | Signed reserved-capacity contracts before hardware order | 3 in SIN1, 1 in MAA1 |
| B2 | Run a full training job on time | Reference 70B run finishes on one pod | Within 30 days |
| B3 | Keep data in-country | Audit findings on cross-border data flow | Zero |
| B4 | Run the platform efficiently | Fleet GPU utilisation, measured monthly | 70% or higher from month 6 |
| B5 | Pay back the investment | Payback period at the assumed price | Under 3 years for SIN1 |
| B6 | Meet the inference SLA | Monthly availability per site | 99.9% |

## 4. Scope

*Table 3. Scope*

| In scope | Out of scope (phase 1) |
|---|---|
| SIN1 training pod, one SU of 31 DGX B200 on the SuperPOD reference architecture | Second training SU (designed for, see HLD 11.4) |
| SIN1 and MAA1 inference clusters on HGX B200 | Liquid-cooled racks |
| Storage, Ethernet, out-of-band and edge networks in both sites | Public self-service portal and billing system |
| Slurm, Kubernetes, MIG, quotas, monitoring, runbooks | Managed fine-tuning service on top of the platform |
| Inter-site link for model weights | Cross-border tenant data replication |

## 5. Stakeholders

*Table 4. Stakeholders and RACI for phase 1 decisions*

| Stakeholder | Interest | Design | Build | Acceptance | Run |
|---|---|---|---|---|---|
| Executive sponsor | Business case, funding | I | I | A | I |
| Chief architect (author) | End-to-end design | A, R | C | R | C |
| Network engineering | IB, Ethernet, OOB, edge | R | R | R | R |
| Platform engineering | Slurm, Kubernetes, storage, observability | R | R | R | R |
| Facilities and colocation provider | Power, cooling, racks | C | R | R | C |
| Security and compliance | Isolation, residency, audit | C | C | A for security tests | C |
| Procurement | Quotes, lead times | C | R | I | I |
| Operations (NOC and SRE) | Runbooks, on-call | C | C | C | A, R |
| Anchor tenants | Capacity, isolation, SLA | C | I | C (tenant tests) | I |

R responsible, A accountable, C consulted, I informed.

## 6. Requirements

Requirements are owned by this document and traced to design and tests in
[HLD section 22](HLD.md#22-requirements-traceability).

*Table 5. Functional requirements*

| ID | Requirement | Business driver |
|---|---|---|
| F1 | Train a 70B dense model over 1 trillion tokens in BF16 within 30 days on one pod | B2 |
| F2 | Checkpoint every 30 minutes and resume automatically after a node failure | B2 |
| F3 | Serve a 70B FP8 model at 40,000 output tokens/s in SIN1 and 15,000 in MAA1, N+1 | B6 |
| F4 | Offer fractional GPUs (MIG) for small models, embeddings and notebooks | B4 |
| F5 | Guaranteed GPU quota per tenant with borrowing of idle quota | B1, B4 |
| F6 | Isolate tenants on the compute fabric, in Kubernetes and on shared GPUs | B1, B3 |

*Table 6. Non-functional requirements*

| ID | Area | Target | Business driver |
|---|---|---|---|
| N1 | Inference availability | 99.9% monthly per site | B6 |
| N2 | Training goodput | 90% of allocated GPU-hours useful | B2, B4 |
| N3 | Failed node | Drained and requeued in 5 minutes; replaced in 4 business hours | B2 |
| N4 | Data residency | Tenant data never leaves its site | B3 |
| N5 | Security | Isolation on IB, GPU and Kubernetes; BMCs isolated | B1, B3 |
| N6 | Observability | 15 s telemetry; every alert names a runbook | B6 |
| N7 | Change safety | Git, CI and staged rollout; versions pinned | B6 |
| N8 | Network resilience | One leaf, spine or power feed lost with no outage | B6 |

## 7. Cost model

### 7.1 Capital and running costs

*Table 7. Cost model (USD, placeholder prices from `config/sites.yaml`)*

| Site | Compute capex | Network capex | Storage capex | Total capex | Power per year | Support per year |
|---|---|---|---|---|---|---|
| SIN1 | 18.86M | 2.83M | 3.00M | 24.69M | 1.79M | 2.47M |
| MAA1 | 1.68M | 0.25M | 0.93M | 2.86M | 0.29M | 0.29M |

Basis: DGX B200 at 500,000 and HGX B200 at 420,000 per node; network at 15% of compute;
parallel file system at 900,000 per PB and object storage at 120,000 per PB; electricity at
0.22 per kWh on facility load; support at 10% of capex per year; 4-year straight-line
amortisation.

### 7.2 Cost per GPU-hour

Annual cost = capex / 4 + power + support. Cost per GPU-hour = annual cost / (GPUs x 8,760 x
utilisation).

*Table 8. Cost per GPU-hour by utilisation*

| Utilisation | SIN1 (312 GPUs) | MAA1 (32 GPUs) |
|---|---|---|
| 50% | 7.63 | 9.24 |
| 60% | 6.36 | 7.70 |
| 70% (plan) | 5.45 | 6.60 |
| 85% | 4.49 | 5.43 |

Utilisation moves cost more than any price in the model. That is why the design spends effort
on Kueue borrowing, MIG for small workloads and fast node recovery.

### 7.3 Payback

The payback figures use an illustrative blended price of USD 8.50 per GPU-hour. Sales must
replace it with contracted prices.

*Table 9. Payback at USD 8.50 per GPU-hour (illustrative)*

| Utilisation | SIN1 contribution per year | SIN1 payback | MAA1 contribution per year | MAA1 payback |
|---|---|---|---|---|
| 50% | 7.36M | 3.4 years | 0.61M | 4.7 years |
| 70% | 12.00M | 2.1 years | 1.09M | 2.6 years |
| 85% | 15.49M | 1.6 years | 1.45M | 2.0 years |

Contribution = revenue minus power and support. MAA1 pays back more slowly because a small
cluster carries a larger share of fixed storage and network cost.

## 8. Options considered

*Table 10. Options*

| Option | Summary | Result |
|---|---|---|
| A. Rent public cloud GPUs in-region | No capex, but limited multi-node capacity, short terms and data in a third party's control | Rejected for training; kept as burst for inference |
| B. Build on the DGX SuperPOD reference architecture (chosen) | Validated fabric and cabling, vendor support for the full pod, fastest path to a working training cluster | Chosen (ADR-0001) |
| C. Custom OEM HGX training cluster | Lower node price, but Kestrel owns fabric design and validation risk | Kept as a fallback for SU2 |
| D. Wait for liquid-cooled systems | Higher density, but the colocation sites do not offer direct liquid cooling in phase 1 | Revisit for SU2 (open item O1) |

## 9. Delivery plan

*Table 11. Phase 1 milestones (indicative, from order date T)*

| Milestone | Target | Exit criteria |
|---|---|---|
| M1 Design approved | T - 4 weeks | This pack signed off by the reviewers |
| M2 Hardware order | T | Anchor contracts signed (B1), quotes replace placeholders |
| M3 Facility ready | T + 8 weeks | Power, cooling and racks accepted (T-FAC tests) |
| M4 Hardware installed and cabled | T + 14 weeks | Cable validation clean against the cable plan |
| M5 Platform built | T + 17 weeks | Slurm, Kubernetes, storage and monitoring up |
| M6 Acceptance complete | T + 20 weeks | All acceptance tests passed ([test plan](05-test-and-acceptance.md)) |
| M7 First tenants live | T + 21 weeks | Tenant onboarding checklist complete ([build plan](04-build-and-cutover.md)) |

## 10. Business risks

*Table 12. Business risks*

| Risk | Impact | Mitigation |
|---|---|---|
| Hardware lead time slips | Revenue starts later | Order with anchor contracts in hand; keep B300 as a fallback |
| Utilisation below 60% | Cost per GPU-hour above 6.36 in SIN1 | Kueue borrowing, MIG pool, preemptible QoS at a lower price |
| Power price rises | Running cost rises | Fixed-price power in the colocation contract |
| Regulation changes | Residency design must change | Residency enforced in one place (gateway and labels), so policy changes are cheap |
| SU2 needs more power than contracted | Growth blocked | Decide on uplift or liquid cooling before SU2 order (O1) |

## 11. Decisions requested

1. Approve the phase 1 design in this pack.
2. Approve the hardware order once anchor contracts are signed and quotes replace the
   placeholder prices.
3. Start the power uplift or liquid-cooling study for SU2 (open item O1).
