# ADR-0007: Data residency first, opt-in cross-border DR

Status: Accepted

## Context

Tenants in Singapore and India sign up for in-country processing. A classic active-active design
would replicate requests, logs and indexes between sites, which breaks that promise.

## Decision

- Tenant data (prompts, outputs, logs, fine-tuning data, retrieval indexes, checkpoints) stays in
  its home site.
- Only signed model weights replicate between the site model registries.
- Cross-border inference failover is off by default and enabled per tenant when their contract
  allows it.

## Consequences

- A full site loss means downtime for tenants who did not opt in. Each site is built N+1 to keep
  ordinary failures inside the site.
- The gateway enforces residency by tenant label, and audit logs show every routing decision.
- Training has no cross-site DR; checkpoints in object storage make resumption fast once capacity
  returns.
