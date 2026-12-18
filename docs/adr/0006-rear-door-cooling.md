# ADR-0006: Rear-door heat exchangers with four nodes per rack

Status: Accepted

## Context

DGX B200 is air-cooled and draws up to 14.3 kW. Typical colocation air cooling stops well below
30 kW per rack. Direct liquid cooling to the chip is not available for this system.

## Decision

Use racks with rear-door heat exchangers rated at 60 kW and place four DGX B200 per rack
(57.2 kW at maximum). The training pod takes 8 racks for compute, plus network and management
racks. MAA1 uses two nodes per rack within its 45 kW limit.

## Consequences

- Fewer racks and shorter IB cables than two nodes per rack; the leaf switches sit in the middle
  of the row so most node links stay within copper or short optical reach.
- Little margin (2.8 kW per rack). Rack inlet temperature and door water temperature are
  monitored and alert before GPUs throttle.
- A denser future platform needs facility water; this is part of open item O1.
