#!/usr/bin/env bash
# Slurm accounting limits for team accounts (LLD section 8.3). Run once on head01 as root.
# Team names come from the platform lead at G1; pass them as arguments.
set -euo pipefail
[ "$#" -ge 1 ] || { echo "usage: $0 team [team ...]" >&2; exit 2; }

# Normal QoS: one team can hold at most half the training GPUs (108 of 216) at a time.
sacctmgr -i add qos normal 2>/dev/null || true
sacctmgr -i modify qos normal set GrpTRES=gres/gpu=108 MaxWall=14-00:00:00 Priority=10
# Hero QoS: a full-unit run (all 216 training GPUs) needs the platform lead to add it to the
# team for the length of the run, then remove it.
sacctmgr -i add qos hero 2>/dev/null || true
sacctmgr -i modify qos hero set GrpTRES=gres/gpu=216 MaxWall=21-00:00:00 Priority=100

for team in "$@"; do
  sacctmgr -i add account "$team" Description="team $team" Organization=ai-platform
  sacctmgr -i modify account "$team" set QOS=normal DefaultQOS=normal Fairshare=1
done
