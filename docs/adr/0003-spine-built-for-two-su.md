# ADR-0003: Build the spine layer for two scalable units on day 1

Status: Accepted

## Context

A one-SU SuperPOD needs four spine switches. Adding a second SU later normally means adding four
spines and recabling every leaf uplink, which takes the whole pod out of service.

## Decision

Install eight spines on day 1. Each SU1 leaf spreads its 32 uplinks across eight spines (four per
spine). SU2 adds 8 leaves and 256 cables with no change to SU1.

## Consequences

- Four extra switches and their optics are bought early (about 7 kW more and the switch cost).
- At two SUs each spine uses all 64 ports. A third SU needs a new spine design; this is the limit
  of this layout and is checked by `aidc check`.
- Expansion becomes an additive change that runs while SU1 keeps training.
