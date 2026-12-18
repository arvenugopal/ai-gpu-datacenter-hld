# Runbook: Ethernet leaf, peerlink or bond member down

**Triggers**: switch telemetry alarm for a leaf or peerlink port; `MlagPeerDown`; a server bond
with one member; storage latency alarm on several nodes at once.

The in-band and storage network is one SN5600 MLAG pair per site (ADR-0008). Every server
bonds one port to each leaf, so one leaf, one peerlink cable or one server port can fail
without an outage. This runbook restores redundancy.

## 1. Find what failed

```bash
nv show mlag                      # on both leaves: peer alive, backup active, role
nv show interface peerlink        # members up, MTU 9216
nv show interface bond<id>        # the server bond named in the alarm
cat /proc/net/bonding/bond0       # on the server: both members, same aggregator id
```

## 2. Decide

| Symptom | Likely cause | Action |
|---|---|---|
| One leaf unreachable, servers on one member | Leaf down | Open vendor case; check power feeds; servers carry on through the other leaf |
| Peer alive over backup, peerlink down | Peerlink cables or optics | Secondary leaf shuts its bond ports by design; reseat or replace peerlink DACs; traffic carries on through the primary |
| One server bond with one member | Server port, cable or leaf port | Check the leaf port and cable label against `network/<site>-eth-cable-plan.csv`; replace the cable or optic |
| Both members up but bond not aggregating | LACP or MLAG id mismatch | Compare the leaf's bond MLAG id with the plan; fix in `config/sites.yaml`, regenerate, apply through change |
| BGP to an edge router down | Uplink or edge | Check the other uplink still carries the in-band /22; raise with the edge team |

## 3. Act

1. For a single server: no drain needed while the other member is up. Fix within one business
   day so the node is not one failure from losing storage.
2. For a leaf or peerlink: declare a severity 2 incident. The site runs without network
   redundancy until it is fixed.
3. After the fix, check `nv show mlag` on both leaves and the bond on every affected server.
4. Run the Ethernet cable check for the rack:
   `aidc validate-cabling network/<site>-eth-cable-plan.csv --lldp <export>`.
5. Never change a leaf by hand. Any config change comes from the generated NVUE file in Git.
