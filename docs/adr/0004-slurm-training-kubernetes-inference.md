# ADR-0004: Slurm for training, Kubernetes for inference

Status: Accepted

## Context

Training jobs are large, gang-scheduled, topology-sensitive and long-running. Inference services
are long-lived, scale with traffic, need rolling upgrades and sit behind an API gateway.

## Decision

- The training pod runs Slurm 26.05 with topology-aware placement, fair share and requeue.
- Inference clusters run Kubernetes with the NVIDIA GPU Operator, Network Operator and Kueue.
- Inference nodes have no scale-out compute fabric; one node serves one model replica.

## Reasons

- Slurm already does gang scheduling, topology placement, backfill and accounting, and is what
  training teams expect. NVIDIA's reference architecture ships with it.
- Kubernetes gives inference rolling deployments, health checks, autoscaling and a clean tenant
  model (namespaces, policies), and the GPU Operator manages drivers and MIG across the fleet.
- A 70B FP8 model fits one node with room for KV cache, so inference does not need InfiniBand.

## Consequences

- Two schedulers to run. Shared pieces (DCGM, Prometheus, storage, identity) are common to both.
- If multi-node inference becomes necessary (much larger models), those replicas move to nodes
  with a compute fabric, or to the training pod through a Slurm reservation.
