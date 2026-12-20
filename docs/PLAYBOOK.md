# AI data center playbook: from mandate to a served model

| Item | Value |
|---|---|
| Document | KSA-DES-008, architect's playbook |
| Version | 1.0, December 2026 |
| Author | Venugopal A.R. |
| Basis | My own reference design in this repository: [HLD v3.1](HLD.md), [Infra LLD v1.1](LLD.md), [App LLD v1.0](APP-LLD.md) and [Software stack LLD](STACK-LLD.md). One NVIDIA DGX B200 scalable unit, 31 systems, 248 GPUs, one Singapore colocation hall |
| Status | Reference design. Nothing is bought or deployed. Prices are published figures or labelled allowances |

## Who this is for

You have a mandate for a first GPU cluster in the low hundreds of GPUs. You will rent space and
power in a colocation hall. You do not own the building. Someone will ask you for a cost, a date
and a design they can sign.

This playbook is the order I take the decisions in, with the numbers from my own design behind
each one. Every play has the same shape: the decision, what I chose, the numbers, what goes wrong,
and the check that closes it. The full detail is in the design documents linked at each step.

It does not cover building the hall itself (power plant, chillers, 800 VDC distribution, liquid
cooling loops). The colocation provider owns those. Here they appear only as requirements I put
in the contract.

![Figure 1. Twelve plays and three gates](playbook/figures/pbk-01-plays.svg)

*Figure 1. The plays in order. Nothing is ordered before G0, nothing is racked in bulk before G1,
nothing goes into service before G2*

## Contents

1. [Decide whether to build at all](#play-1-decide-whether-to-build-at-all)
2. [Size from the workload backwards](#play-2-size-from-the-workload-backwards)
3. [Buy a reference unit, not a parts list](#play-3-buy-a-reference-unit-not-a-parts-list)
4. [Fit the hall: power per rack and per feed](#play-4-fit-the-hall-power-per-rack-and-per-feed)
5. [Fit the hall: cooling and floor](#play-5-fit-the-hall-cooling-and-floor)
6. [Build four networks and count every cable](#play-6-build-four-networks-and-count-every-cable)
7. [Size storage from the checkpoint](#play-7-size-storage-from-the-checkpoint)
8. [Pin the software stack against end-of-support dates](#play-8-pin-the-software-stack-against-end-of-support-dates)
9. [Get the support terms in writing](#play-9-get-the-support-terms-in-writing)
10. [Build one path from data to a served model](#play-10-build-one-path-from-data-to-a-served-model)
11. [Put the cost on one page](#play-11-put-the-cost-on-one-page)
12. [Phase the spend behind gates and run it from day one](#play-12-phase-the-spend-behind-gates-and-run-it-from-day-one)
13. [What my own reviews caught](#what-my-own-reviews-caught)
14. [Before you sign the purchase order](#before-you-sign-the-purchase-order)
15. [The numbers on one page](#the-numbers-on-one-page)
16. [Sources and credit](#sources-and-credit)

## Play 1. Decide whether to build at all

**The decision.** Own the GPUs, or rent them from a cloud provider.

**What I chose.** Build only if the organisation can keep the GPUs busy above the break-even
utilisation for four years, or if data residency rules out a provider. Otherwise rent. This is
decided at gate G0, with real quotes, before anything else in this playbook is spent on.

**The numbers.**

| Item | Value | Basis |
|---|---|---|
| Total cost per year, own build (4-year depreciation plus running cost) | USD 10.14M | [HLD 13.3](HLD.md#133-cost-per-gpu-hour-and-build-or-rent) |
| Cost per GPU-hour at 50%, 70%, 85% utilisation | USD 9.34, 6.67, 5.49 | Derived |
| Cloud B200 on demand, per GPU-hour (Sep 2026) | 6.25 to 8.60 | Published prices, [HLD 13.3](HLD.md#133-cost-per-gpu-hour-and-build-or-rent) |
| Break-even against the cheapest on-demand price | About 75% sustained utilisation | Derived |

![Figure 2. Cost per GPU-hour](playbook/figures/pbk-02-cost-per-gpu-hour.svg)

*Figure 2. Own build at three utilisation levels against published on-demand B200 prices*

**What goes wrong.** The comparison is made against on-demand prices only. Committed-term prices
are lower and not published. If a 3-year reserved quote comes in below the own-build cost at the
utilisation the business can commit to, renting wins. Cost of capital also moves the break-even
up, at any interest rate.

**The check.** Two 3-year reserved quotes for the same GPU count in a Singapore region, and a
committed workload plan signed by the teams that will use the cluster. Both are G0 inputs.

## Play 2. Size from the workload backwards

**The decision.** How many GPUs, and why that number.

**What I chose.** Start from the largest run the business must finish and the deadline for it.
In my design that is a 70B dense model on 1T tokens in under three weeks
([HLD R1](HLD.md#2-requirements)).

**The numbers.** Training work is about 6 x parameters x tokens floating point operations
(Kaplan et al.).

| Step | Value |
|---|---|
| Work for 70B parameters and 1T tokens | 6 x 70e9 x 1e12 = 4.2e23 FLOPs |
| Peak dense FP8, 27 DGX training partition | 972 PF |
| Model FLOPs utilisation assumed | 35%, replaced by a pilot measurement |
| Time at FP8 | 4.2e23 / (972e15 x 0.35) = about 14.3 days |
| Time at BF16 | About 29 days. Misses the deadline |

**What goes wrong.** The size quietly depends on a number format. At BF16 the same cluster misses
the deadline, so FP8 training becomes a requirement on the software stack and a test in the pilot.
The 35% utilisation is also an assumption until a real training step runs on the hardware.

**The check.** A 70B FP8 training step on the pilot nodes at gate G1, with the measured
utilisation written back into the sizing.

## Play 3. Buy a reference unit, not a parts list

**The decision.** Design the cluster yourself, or adopt the vendor's reference architecture.

**What I chose.** One scalable unit (SU) of the NVIDIA DGX SuperPOD B200 reference architecture,
with leaf, spine and cable counts copied from it. Changes to the reference are labelled as design
choices.

**The numbers.**

| Item | Value | Source |
|---|---|---|
| DGX B200 systems | 31 (one SU position goes to the UFM servers) | RA Table 4 |
| GPUs | 248 | Derived |
| GPU memory | 44.6 TB HBM3e | DGX datasheet |
| Compute fabric | 8 leaf, 4 spine QM9700, 508 links | RA Table 4 |
| Split | 27 DGX training, 4 DGX inference, moved by node category | Design choice |

**What goes wrong.** My first version did not follow the reference closely enough. It had four
DGX per rack, twice the spine count one SU needs, and a multi-tenant cloud the reference does not
support. All three were rejected in review. A reference unit also brings support terms with it,
which [play 9](#play-9-get-the-support-terms-in-writing) covers.

**The check.** Every count in the bill of materials traces to a reference table, a labelled design
choice or a numbered assumption. In this repository `aidc check` and the tests enforce that.

## Play 4. Fit the hall: power per rack and per feed

**The decision.** How much power to ask the colocation provider for, per rack and per feed.

**What I chose.** Two DGX per rack, 30 kW per rack, 500 kW IT for 19 racks, 2N power with two
feeds per rack, and a 400 V three-phase 63 A feed for each PDU.

**The numbers.**

| Item | Value | Basis |
|---|---|---|
| DGX B200 maximum power | 14.3 kW | DGX user guide |
| Compute rack, 2 DGX | 28.6 kW | Derived |
| Total IT load at maximum | 496.4 kW | [HLD 6](HLD.md#6-power-and-cooling) |
| One 400 V 32 A three-phase PDU at 80% continuous | About 17.7 kW | [LLD](LLD.md) |
| One 400 V 63 A three-phase PDU | About 34.9 kW | [LLD](LLD.md) |
| DGX power supplies | 6 x 3.3 kW, five needed at full load | DGX user guide |

![Figure 3. One rack on one feed](playbook/figures/pbk-03-rack-feed.svg)

*Figure 3. With 2N power one PDU must carry the whole rack when the other feed is lost*

**What goes wrong.** Two things I found only in the LLD review. First, 2N means one PDU must carry
the whole rack alone. A 32 A PDU carries about 17.7 kW, well below 28.6 kW, so every rack needs a
63 A feed. Second, three supplies sit on each feed. When one feed is lost a DGX has three of six
supplies, 9.9 kW against 14.3 kW at full load. The claim that "one feed can fail" holds only if
the DGX caps its power and stays up. That needs a written statement from NVIDIA and a test.

**The check.** The 63 A feed per PDU is in the colocation contract at G0. At G1 one feed is
switched off at idle and then under load, and the result decides the G2 failover test.

## Play 5. Fit the hall: cooling and floor

**The decision.** Air cooling or liquid, and what to do if the hall cannot cool the rack.

**What I chose.** Air cooling, contained hot aisle, 30 kW per rack. DGX B200 is an air-cooled
system, and the provider confirms 30 kW per rack by air in the contract (A1). Two fallbacks are
decided before the contract is signed: rear-door heat exchangers from the provider, or one DGX per
rack, which needs 15 more racks of floor.

**The numbers.**

| Item | Value | Basis |
|---|---|---|
| Heat per compute rack | 28.6 kW, about 97,600 BTU/hr | DGX user guide |
| Airflow per compute rack | 3,100 CFM | DGX user guide |
| DGX inlet range | 10 to 35 °C. The colocation SLA is tighter | DGX user guide |
| Compute weight per rack | 285 kg for 2 DGX, before rack, PDUs and cabling | DGX user guide |
| PUE used in the running cost | 1.3 | Assumption A6, metered in the pilot |

**What goes wrong.** The next generation of rack-scale systems is liquid cooled, so a hall chosen
only for this unit may not take the second one. A second SU doubles the power ask, and the
contract for this one covers 500 kW, so the growth plan is settled at G0. In Singapore the
government's stated aim is for every data centre to reach a PUE of 1.3 or better within ten
years, so the hall's measured PUE belongs in the contract.

**The check.** Racks A01 and A02 hold 28.6 kW for 24 hours at G1 with inlet temperature inside the
SLA and no thermal throttling. Floor loading is confirmed in the contract.

## Play 6. Build four networks and count every cable

**The decision.** How many networks, and how to keep them right during the build.

**What I chose.** Four separate networks, each with a job.

| Network | Build | Job |
|---|---|---|
| Compute | InfiniBand NDR, rail-optimised, 8 leaf and 4 spine QM9700, non-blocking | GPU to GPU traffic for training |
| Storage | InfiniBand, 2 leaf and 2 spine QM9700, on the BlueField-3 ports | Parallel file system traffic, kept off the compute fabric |
| In-band | 2 x SN5600 as an MLAG pair | Provisioning, Slurm and Kubernetes traffic, user access, inference ingress |
| Out-of-band | 4 x SN2201 | BMC, switch and PDU management. About 107 of 192 ports used |

**The numbers.** 252 node links and 256 leaf to spine links in the compute fabric. Rail k of every
DGX lands on leaf k. Each DGX has 8 x 400 Gb/s compute ports, one per GPU.

**What goes wrong.** A wrong cable does not fail loudly. It gives a slow job. The same is true of
software: my first NCCL scripts named network cards mlx5_0 to mlx5_7, but on a DGX B200 the eight
compute rails are mlx5_4, 7, 8, 9, 10, 13, 14 and 15. Both mistakes look like a healthy cluster
with poor training speed.

**The check.** Every cable has an ID and a label at both ends. `aidc validate-cabling` compares
the generated cable plan with `ibnetdiscover` output before burn-in. NCCL all-reduce on all 8
rails is recorded at G1 and must reach 90% of that per-node figure across 31 nodes at G2.

## Play 7. Size storage from the checkpoint

**The decision.** How fast and how large the storage must be.

**What I chose.** Two tiers. A parallel file system sized for speed, and a 1 PB usable
S3-compatible object store sized for everything kept.

**The numbers.**

| Step | Value | Basis |
|---|---|---|
| Bytes per parameter in a checkpoint (weights and Adam states) | 14 | ZeRO paper |
| 70B checkpoint | 0.98 TB | Derived |
| Write target, 1 SU | 62 GB/s, so about 16 s per checkpoint | RA Table 6 |
| Read target, 1 SU | 125 GB/s, so about 8 s to restart | RA Table 6 |
| Content kept in the object store | 500 TB (raw and curated data, dataset versions, 50 checkpoints, model artefacts) | [HLD 11.3](HLD.md#113-object-store-sizing) |

**What goes wrong.** Vendors publish read throughput and often not write. Checkpoints are writes.
The fast tier is also too expensive to hold every dataset and checkpoint for four years, which is
why the object store exists.

**The check.** The write figure is in the storage contract with a remedy. At G2 two appliances
reach 125 GB/s read and 62 GB/s write under IOR, and a 70B checkpoint writes in under 20 seconds.

## Play 8. Pin the software stack against end-of-support dates

**The decision.** Which versions to run, and for how long they stay supported.

**What I chose.** Slurm with enroot and pyxis for training, running NGC containers. Kubernetes
only on the 4-node inference partition. One GPU driver branch on all 31 systems: R620, a Long Term
Support Branch, supported until September 2029.

**The numbers.**

| Driver branch | Supported until | Months of support after a September 2027 start |
|---|---|---|
| R580 | June 2028 | 9 |
| R620 | September 2029 | 24 |

With R620 the four-year asset has one planned branch change, not two. Full matrix and upgrade
process in the [software stack LLD](STACK-LLD.md).

**What goes wrong.** A version can be current when the design is written and out of support by
the time the cluster goes live. My own review found the driver branch I had pinned (R570) already
at end of support, the model-specific Llama 3.1 70B NIM at end of support, and NeMo Microservices
at end of support. None of them would have failed a test on day one.

**The check.** Every pinned version has a lifecycle date next to it. `aidc stack-check` fails the
build when a pin is past its date. The stack is upgraded once a quarter with a rollback image.

## Play 9. Get the support terms in writing

**The decision.** What the vendor will support, and what it will cost.

**What I chose.** Standard three-year support for each system and a Premium TAM for the
deployment, as NVIDIA makes them mandatory for a SuperPOD. NVIDIA AI Enterprise licensed on the
32 inference GPUs only, since it is licensed per GPU on hosts that run its software.

**The numbers.**

| Item | Value | Basis |
|---|---|---|
| AI Enterprise list price | USD 4,500 per GPU per year | NVIDIA pricing (Nov 2026) |
| 32 inference GPUs | USD 0.14M a year | Derived |
| All 248 GPUs | USD 1.12M a year | Derived |
| Saving | About USD 0.97M a year | Derived |

**What goes wrong.** NVIDIA states that replacing Slurm with Kubernetes moves the system to
BasePOD support terms, and that a SuperPOD is not designed for multi-tenant use. An architect who
puts Kubernetes across the whole cluster, or sells it as a multi-tenant cloud, changes the support
contract without meaning to.

**The check.** NVIDIA's written support position on Kubernetes for the inference partition, and
the licence count and bundling in the quote, both before G0. Fallback if the position is weak:
serve the same containers under Slurm.

## Play 10. Build one path from data to a served model

**The decision.** What runs on the cluster after it is built.

**What I chose.** One path, eight steps, a record at each step. MLflow is the registry. A registry
alias decides which version serves, and only the evaluation job can move it. Every application
reaches every model through one gateway with team keys, quotas and a request log.

![Figure 4. Data to served model](hld/figures/hld3-06-ai-platform.svg)

*Figure 4. Components and the path a model takes ([HLD 11](HLD.md#11-ai-platform-from-data-to-a-served-model))*

| Step | Check before the next step |
|---|---|
| Intake | Right to use the data confirmed; personal data reviewed under the PDPA |
| Curate | Row and token counts match the run plan |
| Train or fine-tune | Loss and throughput in range; image digest and code commit recorded |
| Checkpoint | Checksum on copy to the object store |
| Evaluate | Every metric at or above the version serving now |
| Promote | Only the eval job moves the alias |
| Serve | Health check and smoke prompts pass |
| Monitor | Alerts on the G1 baseline; logs kept in Singapore |

**The numbers.** On the NIM B200 profile for a 70B model at NVFP4 with tensor parallel size 2, the
32 inference GPUs hold up to 16 copies. Tokens per second and latency are not stated in the
design. They depend on the prompt mix, so they are measured at G1.

**What goes wrong.** Teams build their own serving stacks, models reach production with no record
of the data behind them, and a bad version needs a redeploy to undo.

**The check.** At G2 a sample fine-tune goes the whole path and the served version traces back to
its dataset version, image digest, code commit, checkpoint and eval result. Rollback by moving the
alias back has the previous version serving again within 10 minutes.

## Play 11. Put the cost on one page

**The decision.** What finance signs.

**What I chose.** Low, base and high capital cost from published prices, a running cost with each
line sourced, and cost per GPU-hour at three utilisation levels. Allowances are labelled and owned.

| Item | USD |
|---|---|
| Capital, low / base / high | 18.05M / 19.65M / 21.25M |
| All-in per DGX at base | About 0.63M |
| Colocation rent, 500 kW at USD 403 per kW per month | 2.42M a year |
| Energy, 4.24 GWh at the SP Group tariff | About 0.94M a year |
| Hardware support and Premium TAM | 0.95M a year |
| AI Enterprise, 32 GPUs | 0.14M a year |
| Operations, 5 FTE | About 0.78M a year |
| Running cost | 5.23M a year |

**What goes wrong.** Rent is the largest running cost, and Singapore is the most expensive market
in the region. Power tariffs change every quarter. Public DGX B200 prices range from USD 450k to
550k per system, which is the gap between the low and high capital cost.

**The check.** Every allowance is replaced by a vendor quote before G0. Tariff modelled at plus or
minus 20%. A quote from a Johor, Malaysia site with a low-latency link to Singapore, if residency
rules allow it.

## Play 12. Phase the spend behind gates and run it from day one

**The decision.** How to spend 20 million dollars without finding the problem at the end.

**What I chose.** A pilot of 4 DGX with the full network, storage, object store and platform
built around it. The remaining 27 DGX are ordered at G0 to hold the delivery slot and racked only
after the pilot passes G1.

| Gate | Passes when |
|---|---|
| G0, investment | Quotes in for every allowance, reserved cloud quotes compared, colocation contract for 19 racks at 30 kW, written support position |
| G1, pilot | 28.6 kW racks hold for 24 hours, NCCL and storage baselines recorded, utilisation measured, inference baseline on the real prompt mix |
| G2, service | The acceptance tests in [HLD 15](HLD.md#15-acceptance-criteria) pass, runbooks and on-call in place, security review closed, log retention agreed |

**Running it.** Five people: four infrastructure, one ML platform. Runbooks for XID errors, link
flaps, node drain and RMA, MIG changes, checkpoint restore and firmware upgrade are in
[docs/runbooks](runbooks). A capacity review at six months decides whether nodes move from
training to inference. Details in the [operations guide](06-operations.md).

**What goes wrong.** Building the network in two stages means recabling a live fabric. Racking all
the compute before power and cooling are proven puts the whole order at risk on one hall.

**The check.** Phase 1 adds compute without touching the fabric.

## What my own reviews caught

This design went through three versions. Each review found things that would have cost money or
time after the order. I keep them here because the same mistakes are easy to repeat.

| Found in | Mistake | Fix |
|---|---|---|
| HLD v2.0 | Two-country multi-tenant cloud on a platform that does not support multitenancy | One site, one organisation, teams separated by accounts and namespaces |
| HLD v2.0 | 4 DGX per rack, about 57 kW | 2 per rack, 28.6 kW, the reference rack |
| HLD v2.0 | 8 spines for one SU | 4, from the reference table |
| HLD v2.0 | Placeholder prices | Published prices, ranges and an assumptions register with owners |
| LLD v1.0 | 32 A PDU cannot carry a rack on one feed | 63 A three-phase feed per PDU |
| LLD v1.0 | "One feed can fail" assumed for the DGX | Vendor statement and a load test at G1 |
| Stack review | R570 driver branch at end of support | R620 LTSB |
| Stack review | Model-specific 70B NIM at end of support | Model-free NIM with weights from the registry |
| Stack review | NCCL scripts named the wrong network cards | Rail list taken from the DGX B200 hardware |

## Before you sign the purchase order

1. Is there a committed workload plan above the break-even utilisation, signed by the teams?
2. Are two 3-year reserved cloud quotes in, and is the own build still cheaper?
3. Does the largest required run finish in time at the measured, not assumed, utilisation?
4. Does every count in the bill of materials trace to a reference table or a labelled choice?
5. Does the colocation contract give 30 kW per rack, 500 kW IT, 2N and 63 A per PDU?
6. Has the vendor stated in writing how a system behaves on one feed?
7. Are both cooling fallbacks priced and is one chosen?
8. Is floor loading for two systems per rack confirmed?
9. Is the storage write throughput in the contract with a remedy?
10. Does every pinned software version have a support date beyond the first two years of service?
11. Is the vendor's support position on Kubernetes, and on how teams share the cluster, in writing?
12. Is the software licence count and bundling in the quote?
13. Are transceivers and fibre ordered with the switches, with spares?
14. Is every allowance in the cost model replaced by a quote?
15. Is the request log retention period agreed with the data protection officer?
16. Are the operations team and on-call funded from the first day of the pilot?

## The numbers on one page

| Item | Value |
|---|---|
| Systems and GPUs | 31 DGX B200, 248 B200 GPUs |
| Peak dense FP8 | 1,116 PF (972 PF on the 27-system training partition) |
| 70B, 1T-token run at FP8, 35% utilisation | About 14.3 days on 27 DGX |
| Racks | 19: 16 compute, 2 network, 1 management |
| Power | 28.6 kW per compute rack, 496.4 kW IT at maximum, 500 kW contracted |
| Compute fabric | 12 QM9700, 508 links, non-blocking |
| Storage | 125 GB/s read, 62 GB/s write, 1 PB usable object store |
| Capital cost | USD 19.65M base (18.05M to 21.25M) |
| Running cost | USD 5.23M a year |
| Cost per GPU-hour at 70% | USD 6.67 |
| Break-even against on-demand cloud | About 75% utilisation |

## Sources and credit

Every number here comes from the design documents in this repository, where each one is traced to
its source ([HLD 19](HLD.md#19-sources) and [sources.md](sources.md)): the NVIDIA DGX SuperPOD B200
reference architecture and FAQ, the DGX B200 user guide, NVIDIA switch specifications, NVIDIA AI
Enterprise licensing and lifecycle pages, published cloud and colocation prices, the SP Group
tariff, the ZeRO paper and Kaplan et al. The Singapore efficiency aim is from the Green Data Centre
Roadmap launched in May 2024, as reported by w.media (November 2024).

Credit: the idea of writing this as a playbook came from Aung Tun's *AI Data Center Playbook,
Strategic Engineering Edition*. His book covers the facility and the wider market: power
distribution, cooling plant, controls, compliance and market data. This playbook covers the other
side of the same project, the architect who rents the hall and must turn a mandate into an order,
a build and a working service. No text, figures or tables are taken from his book.
