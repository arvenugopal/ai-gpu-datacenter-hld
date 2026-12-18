# Low-Level Design: Kestrel Sovereign AI Cloud, Phase 1

| Document control | |
|---|---|
| Document | KSA-DES-003 Low-Level Design (LLD) |
| Version | 1.0 |
| Status | Reference design for review. Nothing in this pack is deployed. |
| Author | Venugopal A.R. |
| Reviewers | Network engineering, platform engineering, facilities, data centre operations (review roles) |
| Parent document | [HLD](HLD.md) KSA-DES-002 v2.0 |
| Generated inputs | [LLD tables](generated/lld-tables.md), [BOM](generated/bom.md), `network/*.csv`, `network/nvue/*.nvue`, `slurm/ib-pkeys.csv` |

This document gives the build detail for every rack, port, cable, address and config file in
phase 1. Tables marked "generated" come from `config/sites.yaml` through `aidc gen`. CI fails
if a committed copy differs from the config, so the LLD, the cable plans and the switch
configs cannot drift apart.

## Contents

1. [Scope and conventions](#1-scope-and-conventions)
2. [Naming and labelling](#2-naming-and-labelling)
3. [Floor plan](#3-floor-plan)
4. [Rack elevations](#4-rack-elevations)
5. [InfiniBand compute fabric](#5-infiniband-compute-fabric)
6. [IP addressing and VLANs](#6-ip-addressing-and-vlans)
7. [Ethernet storage and in-band fabric](#7-ethernet-storage-and-in-band-fabric)
8. [Out-of-band network](#8-out-of-band-network)
9. [Storage layout](#9-storage-layout)
10. [Slurm configuration](#10-slurm-configuration)
11. [Kubernetes configuration](#11-kubernetes-configuration)
12. [Power and cooling calculations](#12-power-and-cooling-calculations)
13. [Bill of materials](#13-bill-of-materials)
14. [Configuration artefact register](#14-configuration-artefact-register)
15. [Items to confirm at build](#15-items-to-confirm-at-build)

---

## 1. Scope and conventions

*Table 1. LLD scope*

| Site | Racks | Mounted devices | Logical links |
|---|---|---|---|
| SIN1 Singapore | 17 occupied (A01 to A10, B01 to B07), 8 reserved (A11 to A18) | 192 addressable devices | 508 IB, 154 Ethernet |
| MAA1 Chennai | 6 occupied (A01, A02, B01 to B04) | 61 addressable devices | 50 Ethernet |

Conventions:

- Racks are 48U, 600 x 1200 mm. U1 is at the bottom. Positions give the lowest U.
- Cable lengths are worked out from rack positions and rounded up to a stock length
  (section 5.5).
- "Check at build" marks a command or value that must be confirmed against the installed
  software release in the staging lab (section 15).

## 2. Naming and labelling

*Table 2. Hostname scheme*

| Pattern | Example | Device |
|---|---|---|
| `{site}-dgx{NNN}` | sin1-dgx007 | DGX B200 training node |
| `{site}-inf{NNN}` | maa1-inf004 | HGX B200 inference node |
| `{site}-ibl{NN}`, `{site}-ibs{NN}` | sin1-ibl03, sin1-ibs08 | IB leaf (rail number), IB spine |
| `{site}-ufm{NN}` | sin1-ufm01 | UFM Enterprise appliance |
| `{site}-ethl{NN}` | sin1-ethl02 | Ethernet leaf (01 is leaf A, 02 is leaf B) |
| `{site}-edge{NN}`, `{site}-fw{NN}` | sin1-edge01 | Edge router, firewall |
| `{site}-pfs{NN}`, `{site}-obj{NN}` | sin1-obj05 | Parallel file system and object storage servers |
| `{site}-{role}-{NN}` | sin1-slurm-01, sin1-k8s-cp-03 | Management servers |
| `{site}-{rack}-oob`, `{site}-{rack}-pdu-{a1,a2,b1,b2}` | sin1-a04-pdu-b2 | Rack OOB switch, rack PDUs |

Cable labels name both ends as `SITE-RACK-UNN-PORT`. For example cable SIN1-IB-0001 carries
`SIN1-A01-U03-N1` at the node and `SIN1-B01-U10-P01` at the leaf. Every cable plan row
includes both labels, so the labels are printed straight from the CSV.

## 3. Floor plan

![Figure 1. SIN1 floor plan](figures/lld-01-floor-plan.svg)

*Figure 1. SIN1 floor plan: row A for GPU racks, row B for network, storage and management*

- Row A holds GPU racks. A01 to A08 are training (four DGX each, A08 holds three), A09 and A10
  are inference, A11 to A18 are reserved for the second SU.
- Row B holds B01 (IB switches and UFM), B02 (Ethernet leaves, edge, firewalls, OOB
  aggregation), B03 and B04 (parallel file system), B05 and B06 (object store) and B07
  (management servers).
- Rows face each other across a cold aisle. Rear doors with heat exchangers close the hot aisle
  side.
- MAA1 uses the same pattern on a smaller scale: A01 and A02 for inference (two nodes each),
  B01 network, B02 parallel file system, B03 object store, B04 management.

## 4. Rack elevations

![Figure 2. Rack elevations](figures/lld-02-rack-elevations.svg)

*Figure 2. Rack elevations for a training rack, B01, B02 and B07*

### 4.1 Standard positions

*Table 3. Standard U positions*

| Rack type | Position | Device |
|---|---|---|
| GPU rack | U03, U13, U23, U33 | Node 1 to node 4 (10U each) |
| Every occupied rack | U44 | OOB rack switch (1U) |
| Every occupied rack | U45 | Patch panels |
| Every occupied rack | 0U rear | PDUs A1, A2 (left) and B1, B2 (right) |
| B01 | U03, U04 | UFM appliances |
| B01 | U10 to U17 | IB leaves, rail 1 to rail 8 |
| B01 | U26 to U33 | IB spines 1 to 8 |
| B02 | U10, U11 | Ethernet leaf A, leaf B |
| B02 | U20, U22 | Edge routers (2U) |
| B02 | U26, U28 | Firewalls (2U) |
| B02 | U32, U33 | OOB aggregation pair |
| B03 to B06 | U03, U06, U09, U12 | Storage servers (2U, 1U gap for airflow) |
| B07 | From U03 | Management servers in role order, 1U gap between roles |

### 4.2 Rack contents (generated)

*Table 4. SIN1 rack contents (from [LLD tables](generated/lld-tables.md))*

| Rack | Mounted devices | Contents |
|---|---|---|
| A01 to A07 | 4 each | 4 x DGX B200 (train-a) |
| A08 | 3 | 3 x DGX B200 (train-a) |
| A09 | 4 | 4 x HGX B200 (infer-a, full GPU) |
| A10 | 4 | 2 x HGX B200 full GPU, 2 x HGX B200 MIG (infer-a) |
| B01 | 18 | 2 x UFM, 8 x IB leaf, 8 x IB spine |
| B02 | 8 | 2 x Ethernet leaf, 2 x edge router, 2 x firewall, 2 x OOB aggregation |
| B03, B04 | 4 each | Parallel file system servers |
| B05, B06 | 4 each | Object storage servers |
| B07 | 16 | Management servers (section 4.3) |

### 4.3 Management servers

*Table 5. SIN1 management servers (generated)*

| Hostname | Rack | U | In-band (VLAN 200) | BMC (VLAN 100) | Role |
|---|---|---|---|---|---|
| sin1-mon-01 to 03 | B07 | U03, U05, U07 | 10.10.10.1 to .3 | 10.10.1.1 to .3 | Prometheus, Alertmanager, Grafana, Loki (2U) |
| sin1-bcm-01, 02 | B07 | U10, U11 | 10.10.10.4, .5 | 10.10.1.4, .5 | BCM head nodes (HA), DHCP, DNS, PXE |
| sin1-slurm-01, 02 | B07 | U13, U14 | 10.10.10.6, .7 | 10.10.1.6, .7 | slurmctld primary and backup |
| sin1-slurmdbd-01, 02 | B07 | U16, U17 | 10.10.10.8, .9 | 10.10.1.8, .9 | slurmdbd and accounting database |
| sin1-login-01, 02 | B07 | U19, U20 | 10.10.10.10, .11 | 10.10.1.10, .11 | Tenant login nodes |
| sin1-k8s-cp-01 to 03 | B07 | U22 to U24 | 10.10.10.12 to .14 | 10.10.1.12 to .14 | Kubernetes control plane and etcd |
| sin1-jump-01, 02 | B07 | U26, U27 | 10.10.10.15, .16 | 10.10.1.15, .16 | Operator jump hosts with session recording |

MAA1 has mon (2), bcm (2), k8s-cp (3) and jump (2). It has no Slurm or login servers. The full
list is in the [LLD tables](generated/lld-tables.md).

## 5. InfiniBand compute fabric

![Figure 3. Rail cabling](figures/lld-03-rail-cabling.svg)

*Figure 3. Rail cabling: NIC n of every node to leaf n, leaves to all spines*

### 5.1 Port allocation rules

*Table 6. QM9700 port allocation*

| Switch | Ports | Use |
|---|---|---|
| Leaf l (rail l) | 1 to 31 | Node 1 to node 31, NIC l |
| Leaf 1 to 4 | 32 | UFM appliance HCA (ufm01 on leaves 1 and 2, ufm02 on leaves 3 and 4) |
| Leaf 5 to 8 | 32 | Spare |
| Leaf l | 33 to 64 | Uplinks: 4 to each spine. Leaf port = 32 + (s - 1) x 4 + k, for spine s and link k = 1 to 4 |
| Spine s | 1 to 32 | Downlinks from leaves 1 to 8 of SU1. Spine port = (l - 1) x 4 + k |
| Spine s | 33 to 64 | Reserved for SU2 leaves |

Each QM9700 cage holds a twin-port OSFP carrying two logical 400G ports. Cage = (port + 1) / 2
rounded down, lane = 1 for odd ports and 2 for even ports. The cable plan gives cage and lane
for every link so the installer plugs the right half of a splitter.

### 5.2 Link counts

*Table 7. IB link counts (generated, matches the SuperPOD tables)*

| Link type | Logical links | Physical cables | Media |
|---|---|---|---|
| Node to leaf | 248 | 248 | NDR 400G multimode, node OSFP to leaf twin-port OSFP (splitter) |
| UFM to leaf | 4 | 4 | NDR 400G multimode (splitter) |
| Leaf to spine | 256 | 128 | NDR 800G twin-port DAC, each carrying two 400G links |
| Total | 508 | 380 | |

### 5.3 Cable plan

The full plan is in `network/sin1-ib-cable-plan.csv` (508 rows). The first rows:

*Table 8. IB cable plan sample*

| Cable | A end | A port | B end | B port (cage/lane) | Length | A label | B label |
|---|---|---|---|---|---|---|---|
| SIN1-IB-0001 | sin1-dgx001 (A01 U03) | NIC1 | sin1-ibl01 (B01 U10) | 1 (1/1) | 7 m | SIN1-A01-U03-N1 | SIN1-B01-U10-P01 |
| SIN1-IB-0002 | sin1-dgx001 (A01 U03) | NIC2 | sin1-ibl02 (B01 U11) | 1 (1/1) | 7 m | SIN1-A01-U03-N2 | SIN1-B01-U11-P01 |
| SIN1-IB-0003 | sin1-dgx001 (A01 U03) | NIC3 | sin1-ibl03 (B01 U12) | 1 (1/1) | 7 m | SIN1-A01-U03-N3 | SIN1-B01-U12-P01 |

### 5.4 Subnet manager, routing and partitions

- UFM Enterprise runs on sin1-ufm01 (active) and sin1-ufm02 (standby) with a shared virtual IP
  10.10.10.204 on the in-band network. No other subnet manager runs on the fabric. SM
  priority on the switches is set below UFM's.
- Routing engine: adaptive routing enabled for the fat tree. SHARP aggregation manager enabled
  so NCCL can offload all-reduce.
- Management keys (M_Key) are set so only UFM can change port settings.

*Table 9. Tenant partitions (generated, `slurm/ib-pkeys.csv`)*

| Slurm account | PKey | UFM partition name | Tenant |
|---|---|---|---|
| orchid | 0x0101 | orchid-health | Orchid Health (SIN1) |
| merlion | 0x0102 | merlion-labs | Merlion Labs (SIN1) |
| tamarind | 0x0103 | tamarind-bank | Tamarind Bank (SIN1) |

Kaveri Gov is an inference tenant in MAA1 and has no PKey.

PKey flow for one job:

1. `PrologSlurmctld` (`slurm/ctld.d/ib-pkey.sh`) runs on the Slurm controller. It looks up the
   job's account in `ib-pkeys.csv`, creates the partition in UFM if it does not exist
   (`POST /ufmRest/resources/pkeys/add`) and adds the job's nodes with full membership
   (`POST /ufmRest/resources/pkeys/hosts`).
2. `TaskProlog` (`slurm/task.d/nccl-pkey.sh`) runs on each node. NCCL needs the PKey's index
   in the HCA's PKey table, not its value. The script finds the index in sysfs and exports
   `NCCL_IB_PKEY` into every task, including tasks inside Pyxis containers.
3. `EpilogSlurmctld` removes the nodes (`DELETE /ufmRest/resources/pkeys/<pkey>/hosts/<list>`).
   If UFM does not answer, it drains the nodes so they cannot carry another tenant's job until
   an operator clears them.

Nodes stay limited members of the default partition (0x7fff) so UFM can manage them but
tenants cannot reach each other through it. Check at build that UFM's default partition
membership is set to limited for compute ports.

### 5.5 Cable lengths

Length = 0.6 m x racks apart + 1.2 m to cross rows + 4 m of vertical and tray run + 1 m slack,
rounded up to 2, 3, 5, 7, 10, 15, 20 or 30 m. Links inside one rack use 2 m.

*Table 10. Cable length summary (generated)*

| Fabric | Logical links | Lengths |
|---|---|---|
| SIN1 InfiniBand | 508 | 2 m x 260, 7 m x 64, 10 m x 160, 15 m x 24 |
| SIN1 Ethernet | 154 | 2 m x 8, 7 m x 52, 10 m x 78, 15 m x 16 |
| MAA1 Ethernet | 50 | 2 m x 8, 7 m x 42 |

Order 10% spares of each length and media type.

## 6. IP addressing and VLANs

### 6.1 Subnets

*Table 11. SIN1 subnets (generated)*

| VLAN | Name | Subnet | Gateway | Use |
|---|---|---|---|---|
| 100 | oob-bmc | 10.10.0.0/22 | 10.10.3.254 | BMC of every server (Redfish, IPMI disabled) |
| 101 | oob-switch | 10.10.4.0/24 | 10.10.4.254 | Switch, UFM and firewall management ports |
| 102 | oob-facility | 10.10.5.0/24 | 10.10.5.254 | Rack PDUs and heat exchanger controllers |
| 200 | inband | 10.10.8.0/22 | 10.10.11.254 (VRR) | PXE, Slurm, Kubernetes, monitoring, SSH |
| 300 | storage | 10.10.16.0/22 | 10.10.19.254 (VRR) | Parallel file system and object store, RoCE lossless |
| - | loopback | 10.10.255.0/24 | - | Switch and router loopbacks, BGP router IDs |
| - | k8s-pods | 10.110.0.0/16 | - | Kubernetes pod network |
| - | k8s-services | 10.111.0.0/16 | - | Kubernetes service network |

MAA1 uses the same layout in 10.20.0.0/16, with pods in 10.120.0.0/16 and services in
10.121.0.0/16.

### 6.2 Address offsets

Each device class has a fixed offset, so an address tells you what the device is.

*Table 12. Address offsets inside each site /16*

| Network | Training node n | Inference node m | Management server i | PFS server i | Object server i |
|---|---|---|---|---|---|
| BMC (VLAN 100) | .0.n | .0.(100 + m) | .1.i | .1.(50 + i) | .1.(70 + i) |
| In-band (VLAN 200) | .8.n | .9.m | .10.i | .11.i | .11.(50 + i) |
| Storage (VLAN 300) | .16.n | .17.m | .18.i | .19.i | .19.(50 + i) |

*Table 13. Switch and facility addresses*

| Device | Address (VLAN 101 unless stated) |
|---|---|
| IB leaf l, IB spine s | .4.(10 + l), .4.(20 + s) |
| Ethernet leaf A, B | .4.31, .4.32; loopbacks .255.1, .255.2 |
| UFM appliances | .4.41, .4.42; in-band .10.91, .10.92; BMC .1.91, .1.92 |
| Edge routers | .4.51, .4.52; loopbacks .255.11, .255.12 |
| Firewalls | .4.53, .4.54 |
| OOB aggregation | .4.61, .4.62 |
| Rack OOB switch | .4.(100 + rack ordinal) |
| Rack PDUs (VLAN 102) | .5.(4 x (rack ordinal - 1) + q), q = 1 to 4 for A1, A2, B1, B2 |
| Heat exchanger controllers (VLAN 102) | .5.(200 + rack ordinal) |

*Table 14. SIN1 virtual IPs (VLAN 200)*

| Service | Address |
|---|---|
| Kubernetes API | 10.10.10.200 |
| BCM head nodes | 10.10.10.201 |
| Grafana | 10.10.10.202 |
| Inference gateway (internal) | 10.10.10.203 |
| UFM | 10.10.10.204 |
| Leaf SVIs, VLAN 200 | 10.10.11.252 (A), 10.10.11.253 (B) |
| Leaf SVIs, VLAN 300 | 10.10.19.252 (A), 10.10.19.253 (B) |

The full per-device plan is in `network/sin1-ip-plan.csv` (204 rows) and
`network/maa1-ip-plan.csv` (72 rows). Tests check that every address is unique, sits inside
its subnet and is not a network or broadcast address.

## 7. Ethernet storage and in-band fabric

### 7.1 MLAG design

*Table 15. MLAG pair settings*

| Setting | Leaf A (ethl01) | Leaf B (ethl02) |
|---|---|---|
| Management | 10.10.4.31/24 | 10.10.4.32/24 |
| Loopback, BGP router ID | 10.10.255.1 | 10.10.255.2 |
| BGP AS | 65101 | 65102 |
| MLAG priority | 1000 (primary) | 2000 |
| Peer link | swp63s0, swp63s1, swp64s0, swp64s1 (4 x 400G) | Same |
| MLAG backup heartbeat | 10.10.4.32 over the mgmt VRF | 10.10.4.31 over the mgmt VRF |
| System MAC (MLAG) | 44:38:39:BE:EF:10 | Same |
| VRR anycast MAC | 44:38:39:FF:00:10 | Same |
| Uplinks | swp57s0 to edge01, swp58s0 to edge02 (400G DR4) | Same |

### 7.2 Port map

The same port map applies to both leaves. Port A of a server goes to leaf A, port B to leaf B,
on the same port number.

*Table 16. SIN1 leaf port map (generated)*

| Kind | Ports | Cages | Breakout | MLAG ids | First to last port |
|---|---|---|---|---|---|
| GPU host | 39 | 1 to 20 | 2 x 400G | 1 to 39 | swp1s0 to swp20s0 |
| Storage server | 16 | 25 to 32 | 2 x 400G | 101 to 116 | swp25s0 to swp32s1 |
| Management and UFM | 18 | 41 to 45 | 4 x 100G | 201 to 218 | swp41s0 to swp45s1 |
| Uplink | 2 | 57, 58 | 2 x 400G | - | swp57s0, swp58s0 |
| Peer link | 4 | 63, 64 | 2 x 400G | - | swp63s0 to swp64s1 |

Cages 21 to 24 (GPU hosts) and 33 to 40 and 46 to 56 stay free for growth. The full cable list
is in `network/sin1-eth-cable-plan.csv`.

### 7.3 Server bonds

Every server port pair is an LACP bond on the host and an MLAG bond on the leaves:

- `bond{id} bond member swpXsY`, `bond mlag id {id}` on both leaves.
- `bond lacp-bypass on`, so a server that is PXE booting (no LACP yet) can still reach BCM.
- VLAN 200 untagged, VLAN 300 tagged, MTU 9216 on the switch ports and 9000 on the hosts and
  SVIs.

Host side example (`network/host/netplan-sin1-inf001.yaml`):

```yaml
bonds:
  bond0:
    interfaces: [nic-a, nic-b]
    mtu: 9000
    parameters: {mode: 802.3ad, lacp-rate: fast, transmit-hash-policy: layer3+4}
    addresses: [10.10.9.1/22]
    routes: [{to: default, via: 10.10.11.254}]
vlans:
  bond0.300: {id: 300, link: bond0, mtu: 9000, addresses: [10.10.17.1/22]}
```

On DGX nodes the bond uses the two BlueField-3 ports. RoCE LAG is enabled on the NICs, so RDMA
traffic on VLAN 300 stays on one member link per queue pair and fails over with the bond.

### 7.4 Leaf configuration

The complete NVUE configs are generated:
`network/nvue/sin1-ethl01.nvue`, `sin1-ethl02.nvue`, `maa1-ethl01.nvue`, `maa1-ethl02.nvue`.
Each config has these blocks, in order:

*Table 17. Leaf config blocks*

| Block | What it sets |
|---|---|
| System and management | Hostname, eth0 address and gateway, loopback |
| Breakouts | 2 x 400G on host, storage, uplink and peer link cages; 4 x 100G on management cages |
| MLAG | Peer link bond, MLAG MAC, backup heartbeat, priority, anycast MAC, bridge VLANs 200 and 300 |
| Server bonds | One bond per server with member, MLAG id, LACP bypass, description, MTU, VLANs |
| Gateways | SVIs for VLAN 200 and 300 with VRR anycast addresses |
| RoCE | `nv set qos roce mode lossless` (PFC on priority 3, ECN) |
| Routing | BGP AS and router ID, unnumbered neighbours on both uplinks and the peer link, advertised networks |

Extract of the gateway and routing blocks on sin1-ethl01:

```text
nv set interface vlan200 ip address 10.10.11.252/22
nv set interface vlan200 ip vrr address 10.10.11.254/22
nv set interface vlan200 ip vrr state up
nv set interface vlan300 ip address 10.10.19.252/22
nv set interface vlan300 ip vrr address 10.10.19.254/22
nv set qos roce mode lossless
nv set router bgp autonomous-system 65101
nv set vrf default router bgp neighbor swp57s0 remote-as external
nv set vrf default router bgp neighbor swp58s0 remote-as external
nv set vrf default router bgp neighbor peerlink.4094 remote-as external
nv set vrf default router bgp address-family ipv4-unicast network 10.10.8.0/22
```

### 7.5 Failure behaviour

*Table 18. Ethernet failure cases*

| Failure | Effect | Recovery |
|---|---|---|
| One server cable or NIC port | Bond runs on one member at half bandwidth | Replace cable or optic; bond rejoins |
| One leaf | All servers run on the other leaf; VRR gateway stays up on the survivor | Replace or reboot leaf; MLAG resyncs |
| Peer link | Secondary leaf shuts its MLAG bonds after the backup heartbeat confirms the primary is alive; servers run on leaf A | Restore peer link |
| One uplink | BGP withdraws the route; traffic leaves through the other edge router | Restore uplink |

## 8. Out-of-band network

- Each occupied rack has a 48-port 1GbE switch at U44. It connects BMCs, PDUs, the heat
  exchanger controller, and the management ports of any switch in the rack.
- Rack switches uplink with two 10GbE links, one to each OOB aggregation switch in B02.
- The aggregation pair routes VLANs 100, 101 and 102 and connects only to the jump hosts and
  the monitoring servers. There is no route from VLAN 200 or 300 into the OOB VLANs.
- BMCs run Redfish over HTTPS. IPMI over LAN is disabled.

## 9. Storage layout

![Figure 4. Storage layout](figures/lld-04-storage-layout.svg)

*Figure 4. Storage servers, client attachment and namespace*

*Table 19. Storage servers*

| Site | Parallel file system | Object store |
|---|---|---|
| SIN1 | 8 servers in B03, B04; 2 PB usable; 100 GB/s read, 50 GB/s write | 8 servers in B05, B06; 10 PB usable |
| MAA1 | 4 servers in B02; 0.5 PB usable; 40 GB/s read, 20 GB/s write | 4 servers in B03; 4 PB usable |

*Table 20. Namespace*

| Path or bucket | Owner | Use | Policy |
|---|---|---|---|
| `/pfs/tenants/<t>/datasets` | Tenant | Training data | Tenant quota |
| `/pfs/tenants/<t>/checkpoints` | Tenant | Checkpoints every 30 minutes | Tenant quota, every sixth copied to object storage |
| `/pfs/tenants/<t>/scratch` | Tenant | Temporary files | Purged after 14 days |
| `/pfs/models` | Platform | Signed base models | Read-only to tenants |
| `s3://<site>-<t>-raw` | Tenant | Raw data uploads | Per-tenant key, in-country only |
| `s3://<site>-<t>-ckpt` | Tenant | Checkpoint archive | 30-day retention |
| `s3://<site>-models` | Platform | Model registry | Versioned, immutable, replicated between sites |
| `s3://<site>-logs` | Platform | Gateway and audit logs | In-country only |

Clients mount the parallel file system over VLAN 300 with RDMA. Each tenant's directory tree
is owned by a group that matches the tenant's Slurm account, and encryption at rest uses one
key per tenant.

## 10. Slurm configuration

*Table 21. Slurm files*

| File | Content | Source |
|---|---|---|
| `slurm/slurm.conf` | Controllers, scheduler, cgroup, accounting, priority, prolog and epilog paths | Hand-written |
| `slurm/nodes.conf` | `NodeName=sin1-dgx[001-031]` with CPU, memory and `gpu:b200:8`; `batch` and `debug` partitions | Generated |
| `slurm/topology.conf` | One switch per SU under a spine switch | Generated |
| `slurm/gres.conf` | `AutoDetect=nvml` | Hand-written |
| `slurm/cgroup.conf` | cgroup v2, cores, memory and devices constrained, no swap | Hand-written |
| `slurm/ib-pkeys.csv` | Account to PKey map | Generated |
| `slurm/ctld.d/ib-pkey.sh` | Controller prolog and epilog for PKeys | Hand-written |
| `slurm/task.d/nccl-pkey.sh` | Task prolog that sets `NCCL_IB_PKEY` | Hand-written |
| `slurm/prolog.d/10-dcgm-health.sh` | DCGM health and level-1 diagnostic | Hand-written |
| `slurm/prolog.d/20-ib-links.sh` | All eight IB ports Active at 400G | Hand-written |
| `slurm/epilog.d/10-gpu-cleanup.sh` | Leftover processes and new XID errors drain the node | Hand-written |
| `slurm/jobs/llm-pretrain.sbatch` | Full-pod training job with requeue and checkpoint signal | Hand-written |
| `slurm/jobs/nccl-tests.sbatch` | All-reduce bandwidth test for acceptance | Hand-written |

*Table 22. Partitions*

| Partition | Nodes | Limits | Use |
|---|---|---|---|
| batch (default) | sin1-dgx[001-031] | Exclusive nodes, 7 days | Tenant training |
| debug | sin1-dgx[001-031] | 2 nodes, 2 hours, priority tier 10 | Quick tests |

Accounts and QoS: one account per tenant (orchid, merlion, tamarind) with a fair-share value
from the contract. QoS `normal`, `high` (contracted priority) and `preemptible` (cheaper, can be
requeued). The controllers keep state on `/shared/slurm/state` on the parallel file system so
the backup controller takes over with no lost jobs.

## 11. Kubernetes configuration

*Table 23. Kubernetes manifests*

| File | Content |
|---|---|
| `kubernetes/gpu-operator/values.yaml` | GPU Operator values: driver, MIG Manager, mixed strategy, DCGM exporter |
| `kubernetes/gpu-operator/mig-parted-config.yaml` | MIG layouts (section 13 of the HLD) |
| `kubernetes/network-operator/values.yaml`, `nic-cluster-policy.yaml` | Network Operator and RDMA shared device plugin for VLAN 300 |
| `kubernetes/kueue/flavors-and-queues.yaml` | ResourceFlavors `b200-full`, `b200-mig`; ClusterQueues per tenant in one cohort |
| `kubernetes/security/tenant-namespace.yaml` | Namespace, pod security `restricted`, default-deny NetworkPolicy, ResourceQuota, residency label |
| `kubernetes/inference/llm-deployment.yaml` | 70B FP8 model server with anti-affinity and a model cache volume |
| `kubernetes/monitoring/*.yaml` | kube-prometheus-stack values and DCGM alert rules |

*Table 24. Node labels*

| Label | Values | Set by |
|---|---|---|
| `kestrel.ai/gpu-pool` | `full`, `mig` | BCM at provisioning |
| `nvidia.com/mig.config` | `all-disabled`, `mixed-inference`, other layouts | Operator, through the MIG runbook |
| `kestrel.ai/site` | `sin1`, `maa1` | BCM at provisioning |

The control plane runs on three management servers per site behind the API VIP. Worker nodes
reach the API over VLAN 200. Pod traffic uses the pod CIDR as an overlay on VLAN 200, and
model servers that read the parallel file system use a secondary RDMA interface on VLAN 300
from the Network Operator.

## 12. Power and cooling calculations

![Figure 5. Power distribution](figures/lld-07-power-distribution.svg)

*Figure 5. Rack power distribution with A and B feeds*

### 12.1 Rack power

*Table 25. Training rack power*

| Item | Value |
|---|---|
| Rack load | 4 x 14.3 kW + OOB switch and doors = 57.35 kW |
| PDU | 415 V three-phase, 63 A: 1.732 x 415 x 63 = 45.3 kVA |
| PDU usable at 80% continuous | About 36 kW |
| Per side (two PDUs) | About 72 kW, so one side carries the full rack |
| PSU mapping | PSU 1 to 3 on side A (PDU A1, A2), PSU 4 to 6 on side B (PDU B1, B2) |

MAA1 inference racks carry two nodes (28.6 kW plus overhead) against a 45 kW door rating.

### 12.2 Cooling

*Table 26. Cooling figures per training rack*

| Item | Formula | Value |
|---|---|---|
| Heat load | 57.35 kW x 3,412 BTU/h per kW | About 195,700 BTU/h |
| Airflow through the nodes | CFM = 3.16 x W / delta-T in F, at 20 F (11 C) | About 9,060 CFM |
| Chilled water per door | kW / (4.186 x water delta-T), at 6 C | About 2.3 kg/s (137 L/min) |

*Table 27. Site cooling load*

| Site | IT load | Refrigeration tons (kW / 3.517) |
|---|---|---|
| SIN1 installed | 690 kW | About 196 tons |
| SIN1 with SU2 | 1,162 kW | About 330 tons |
| MAA1 | 103 kW | About 29 tons |

## 13. Bill of materials

The BOM is generated from the device inventory and cable plans: [docs/generated/bom.md](generated/bom.md).

*Table 28. SIN1 BOM summary*

| Item | Qty |
|---|---|
| DGX B200 | 31 |
| HGX B200 (OEM) | 8 |
| QM9700 NDR switches (8 leaf, 8 spine) | 16 |
| UFM Enterprise appliances | 2 |
| SN5600 Ethernet leaves | 2 |
| Edge routers, firewalls, OOB aggregation | 2 each |
| Storage servers (PFS and object) | 16 |
| Management servers | 16 |
| Rack OOB switches | 17 |
| Rack PDUs | 68 |
| Rear-door heat exchangers | 10 |
| IB cables (node and UFM splitters, leaf-spine DACs) | 252 splitter cables, 128 DACs |
| Ethernet cables (400G multimode, 100G AOC, 400G DR4, 800G DAC) | 110, 36, 4, 4 |

## 14. Configuration artefact register

*Table 29. Artefacts produced for the build*

| Artefact | Path | Generated | Consumed by |
|---|---|---|---|
| IB cable plan | `network/sin1-ib-cable-plan.csv` | Yes | Cabling contractor, UFM cable validation |
| Ethernet cable plans | `network/{sin1,maa1}-eth-cable-plan.csv` | Yes | Cabling contractor |
| IP plans | `network/{sin1,maa1}-ip-plan.csv` | Yes | BCM import, DNS, IPAM |
| Leaf configs | `network/nvue/*.nvue` | Yes | Network engineers at leaf build |
| Host bond example | `network/host/netplan-sin1-inf001.yaml` | No | BCM node templates |
| PKey map | `slurm/ib-pkeys.csv` | Yes | Slurm controllers |
| Slurm node and topology | `slurm/nodes.conf`, `slurm/topology.conf` | Yes | Slurm controllers |
| BOM | `docs/generated/bom.md` | Yes | Procurement |
| LLD tables | `docs/generated/lld-tables.md` | Yes | This document |
| Kubernetes platform | `terraform/`, `kubernetes/` | No | Platform pipeline |

## 15. Items to confirm at build

*Table 30. Build confirmations*

| ID | Item | Where |
|---|---|---|
| B1 | NVUE commands not covered by the Cumulus 5.10 MLAG and VRR reference (MLAG MAC and priority, breakout, untagged VLAN, description, RoCE mode, BGP network) | Staging lab, before leaf build |
| B2 | UFM REST endpoints and default partition membership on the installed UFM release | Staging lab |
| B3 | NIC names for the host bonds on each server model | First node of each model |
| B4 | DGX power supply to PDU mapping against the DGX site guide | Rack build |
| B5 | Network Operator component versions from the 26.10.1 matrix | Platform pipeline |
| B6 | Storage vendor's client mount options for RDMA over a bond | Storage build |
