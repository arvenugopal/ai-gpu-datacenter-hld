# Sources

Public documents read for this design (December 2026). Facts taken from them are marked
`basis: datasheet` in `config/sites.yaml`. No text or code is copied from them.

| Topic | Source | Used for |
|---|---|---|
| Training pod layout | NVIDIA DGX SuperPOD Reference Architecture, DGX B200 (docs.nvidia.com) | SU size, node count per SU, leaf and spine counts and cabling for 1, 2 and 4 SU, rail-optimised fabric, storage and in-band fabric options, management networks |
| Training node | NVIDIA DGX B200 User Guide (docs.nvidia.com) | GPUs and memory, CPUs, NICs and DPUs, power, size, cooling |
| GPU performance | NVIDIA HGX platform page, B200 and B300 (nvidia.com) | BF16 and FP8 throughput, NVLink bandwidth, networking bandwidth |
| MIG | NVIDIA Multi-Instance GPU User Guide (docs.nvidia.com) | B200 MIG profiles and counts, minimum driver |
| Kubernetes GPU stack | NVIDIA GPU Operator documentation, v26.7.3 (docs.nvidia.com) | MIG strategies, MIG Manager labels and states, custom mig-parted configuration |
| Kubernetes networking | NVIDIA Network Operator documentation and NGC catalogue | Current release 26.10.1, NicClusterPolicy components |
| Quotas | Kueue documentation (kueue.sigs.k8s.io) | ClusterQueue, ResourceFlavor, cohorts, current chart 0.21.2 |
| Monitoring | kube-prometheus-stack on Artifact Hub | Current chart 96.7.0 |
| Slurm topology | Slurm topology guide (slurm.schedmd.com) | topology/tree, topology/block and the ring plugin in 26.05 |
| Switch power and ports | QM9700, SN5000 and SN2201 hardware specifications (networking-docs.nvidia.com) | Rack power budget in HLD v3.0 section 6 |
| Storage appliance | DDN AI400X3 announcement (dig.watch, Jul 2025) | Read throughput per appliance |
| DGX and cloud prices | Glamdring Research, B200 rental price by provider (Sep 2026) | DGX B200 price range, cloud B200 on-demand prices |
| Colocation rent | TechInfraHub colocation pricing comparison (Sep 2026), citing the coloprice.com Q3 2026 index | Singapore wholesale rent per kW per month |
| Power tariff | SP Group tariff information, Q4 2026 (spgroup.com.sg) | Energy cost per kWh |
| Exchange rate | dollarfx.org (Dec 2026) | USD to SGD |

Training compute uses the common estimate of 6 FLOPs per parameter per token for dense
transformers. Checkpoint size uses the standard mixed-precision layout of 14 bytes per parameter.
