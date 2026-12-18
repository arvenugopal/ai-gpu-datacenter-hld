# ADR-0002: InfiniBand for the compute fabric, Ethernet RoCE for storage and in-band

Status: Accepted

## Context

Multi-node training is limited by all-reduce bandwidth and tail latency between GPUs. Storage and
in-band traffic must reach both the training pod and the inference clusters.

## Decision

- Compute fabric: InfiniBand NDR (400 Gb/s per GPU), rail-optimised full fat tree, as in the
  SuperPOD reference architecture, managed by UFM with adaptive routing and SHARP.
- Storage and in-band fabric: Spectrum-X 400GbE with RoCE, shared by training and inference,
  built as an MLAG leaf pair with dual-homed servers (ADR-0008).

## Reasons

- IB gives credit-based lossless transport, mature adaptive routing, in-network reduction (SHARP)
  and partition keys for tenant isolation with no extra tuning.
- Rail optimisation keeps most collective traffic one switch hop away within an SU.
- Running storage on Ethernet lets the inference clusters, which have no IB, share the same
  parallel file system and object store, and gives operations one storage fabric to run.

## Consequences

- Two fabrics to operate, each with its own telemetry. UFM and the Ethernet fabric controller both
  feed Prometheus.
- RoCE needs lossless configuration (PFC on one priority, ECN) kept consistent; this is in the
  switch configuration baseline and checked at acceptance.
- If a future pod uses Spectrum-X for the compute fabric, the Slurm and NCCL settings change
  (`NCCL_IB_GID_INDEX` and traffic class) but the scheduler design does not.
