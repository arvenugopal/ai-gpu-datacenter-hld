#!/bin/sh
# Answers from a VIP leave by the VLAN they came in on (App LLD KSA-DES-004, section 4.3).
# BCM gives each node one default route, through the in-band gateway 10.40.8.1. Without this,
# a reply from 10.40.16.x would leave on bond0 (in-band) instead of bond0.40.
# Run at boot by vip-policy-routing.service on service nodes (VLAN 40, table 40) and on
# object store nodes (VLAN 50, table 50):  vip-policy-routing.sh 40 10.40.16.0/24 10.40.16.1
set -eu
vlan="$1"; net="$2"; gw="$3"; dev="bond0.${vlan}"
ip route replace "$net" dev "$dev" table "$vlan"
ip route replace default via "$gw" dev "$dev" table "$vlan"
ip rule del from "$net" table "$vlan" 2>/dev/null || true
ip rule add from "$net" table "$vlan" priority 1000
