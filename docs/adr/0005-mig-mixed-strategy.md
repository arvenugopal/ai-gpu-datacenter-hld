# ADR-0005: MIG mixed strategy on a dedicated pool

Status: Accepted

## Context

Many tenant workloads (embeddings, rerankers, 7-30B models, notebooks) need far less than a whole
180 GB B200. Giving each one a full GPU wastes capacity. MIG options in the GPU Operator are
`single` (one profile per node, exposed as `nvidia.com/gpu`) or `mixed` (each profile is its own
resource).

## Decision

- Use `mig.strategy: mixed` with a custom mig-parted ConfigMap.
- Keep MIG on a dedicated pool of nodes (2 in SIN1, 1 in MAA1); full-GPU nodes stay MIG-disabled.
- The default layout splits each MIG node into 8 x 3g.90gb and 28 x 1g.23gb.

## Reasons

- With `mixed`, Kueue and ResourceQuota can quota each profile separately, and tenants ask for
  exactly what they need (`nvidia.com/mig-1g.23gb: 1`).
- A dedicated pool means re-layout never disturbs full-GPU serving. MIG Manager drains only the
  affected node.
- MIG gives hardware isolation of memory and compute between slices, which matters when slices on
  one GPU belong to different tenants.

## Consequences

- Changing the layout needs a drain of that node's GPU pods; the runbook covers it.
- Pool size is reviewed monthly against MIG queue wait time and utilisation.
