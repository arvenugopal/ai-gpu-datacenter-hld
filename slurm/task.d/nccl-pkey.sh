#!/usr/bin/env bash
# TaskProlog: tell NCCL which InfiniBand partition to use for this job.
#
# NCCL_IB_PKEY takes the INDEX of the partition in the HCA's PKey table, not the PKey
# value. UFM picks the index when PrologSlurmctld adds the node to the tenant partition,
# so look it up here on the node. Slurm reads lines of the form "export NAME=value"
# from this script's output and sets them in every task's environment, including tasks
# that Pyxis starts inside a container.
set -euo pipefail

MAP=/etc/slurm/ib-pkeys.csv
HCA=mlx5_0   # rail 1; all eight rails join the same partitions
account="${SLURM_JOB_ACCOUNT:-}"
pkey="$(awk -F, -v a="$account" '$1 == a {print $2}' "$MAP" | head -n1)"
[[ -z "$pkey" ]] && exit 0   # no tenant partition, NCCL uses the default (index 0)

want=$(( pkey & 0x7fff ))
for f in "/sys/class/infiniband/${HCA}/ports/1/pkeys"/*; do
  value=$(( $(<"$f") & 0x7fff ))
  if (( value == want )); then
    echo "export NCCL_IB_PKEY=$(basename "$f")"
    exit 0
  fi
done
# The controller prolog should have added this node. Without the partition the job
# would run in the default partition, so stop the task instead.
echo "print ib-pkey: partition ${pkey} not found on ${HCA}, check PrologSlurmctld"
exit 1
