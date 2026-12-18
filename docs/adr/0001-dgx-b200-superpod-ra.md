# ADR-0001: DGX B200 on the SuperPOD reference architecture for the training pod

Status: Accepted

## Context

The training pod must finish a 70B, 1T-token run inside 30 days, go live in a colocation hall with
air cooling and rear-door heat exchangers, and be supportable by a small operations team.
Options considered:

1. DGX B200 following NVIDIA's published DGX SuperPOD reference architecture.
2. HGX B300 class systems (higher networking bandwidth per node, 1.6 TB/s).
3. Rack-scale liquid-cooled systems (GB200 NVL72 or the Vera Rubin generation now ramping).

## Decision

Use DGX B200 and the SuperPOD reference architecture for phase 1.

## Reasons

- The reference architecture fixes the fabric, cabling, management and storage interfaces, and
  NVIDIA supports the whole pod. That shortens design and acceptance.
- The system is air-cooled at 14.3 kW per node, which fits the hall's 60 kW rear-door racks with
  four nodes per rack. Rack-scale liquid systems need facility water the hall does not have yet.
- B200 MIG profiles are documented and supported by the GPU Operator, so the same GPU serves the
  inference and MIG pools.
- 248 GPUs finish the reference run in about 22 days, inside the deadline with margin for restarts.

## Consequences

- Phase 2 growth beyond two SUs, or any SU2 that exceeds the power contract (HLD section 9),
  points to a liquid-cooled platform. B300 and Rubin-generation systems are re-evaluated at that
  point and are the fallback if B200 lead times slip.
