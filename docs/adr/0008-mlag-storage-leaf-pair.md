# ADR-0008: MLAG leaf pair with dual-homed servers for storage and in-band

Status: Accepted

## Context

Each site has one pair of SN5600 leaves for storage, in-band management and service traffic.
Every server has two 400GbE ports (GPU nodes, storage servers) or two 100GbE ports (management
servers). Two common designs exist for a single leaf pair:

1. Each port on its own routed subnet, one subnet per leaf, with no bonding. The host or the
   storage client picks a path.
2. An MLAG pair. Each server bonds its two ports with LACP, one member on each leaf, and the
   leaves share an anycast default gateway (VRR).

## Decision

Use an MLAG pair with VRR anycast gateways. Every server is dual-homed with an LACP bond.
VLAN 200 (in-band) is native on the bond so PXE works with LACP bypass. VLAN 300 (storage) is
tagged and lossless. The leaves peer with eBGP to both edge routers over BGP unnumbered and to
each other over the peer link.

## Reasons

- PXE, BCM provisioning and the Kubernetes control plane need one stable address per server.
  A bond gives that without host routing.
- Loss of a leaf, a cable or a NIC port removes half the bandwidth of the affected servers and
  breaks no session. With per-leaf subnets, half the storage clients' mounts would need
  multipath support in every client.
- RoCE LAG on ConnectX and BlueField NICs keeps each RDMA queue pair on one member link and
  moves it on failure, so lossless storage traffic works over the bond.
- One pair per site is small enough that MLAG state is simple to operate and test.

## Consequences

- The peer link must carry the full traffic of a failed leaf's single-attached ports. It is
  4 x 400G, and no server is single-attached by design.
- MLAG adds a failure mode (split brain). The backup heartbeat runs over the management
  network and the acceptance plan tests peer link loss (T-FAIL-01).
- Growth beyond one pair per site moves to a routed spine with EVPN multihoming. That change
  is outside phase 1.
