#!/usr/bin/env bash
# Node acceptance after a stack change (KSA-DES-007 section 12). Run on the node, as root.
# Exit 0 only if every check passes. Used on the canary, then on each batch of the rollout.
#
#   node-acceptance.sh [diag-level]     diag-level 2 (default, about 3 minutes) or 3 (canary)
set -uo pipefail

level="${1:-2}"
want_driver="${WANT_DRIVER:-620.70.10}"
want_gpus=8
rails=(mlx5_4 mlx5_7 mlx5_8 mlx5_9 mlx5_10 mlx5_13 mlx5_14 mlx5_15)
fail=0
check() { if eval "$2" >/dev/null 2>&1; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }

driver="$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | sort -u)"
check "driver ${want_driver} (found ${driver})" "[[ '${driver}' == '${want_driver}' ]]"
check "${want_gpus} GPUs visible" "[[ \$(nvidia-smi -L | wc -l) -eq ${want_gpus} ]]"
check "fabric manager running" "systemctl is-active --quiet nvidia-fabricmanager"
check "DCGM host engine running" "systemctl is-active --quiet nvidia-dcgm"
check "no retired-page or row-remap pending" \
  "! nvidia-smi -q -d ROW_REMAPPER | grep -q 'Pending *: Yes'"
for hca in "${rails[@]}"; do
  check "rail ${hca} active at 400 Gb/s" \
    "ibstat ${hca} | grep -q 'State: Active' && ibstat ${hca} | grep -q 'Rate: 400'"
done
check "DCGM diagnostic level ${level}" "dcgmi diag -r ${level}"
check "container runtime sees the GPUs" \
  "nvidia-ctk cdi list | grep -q 'nvidia.com/gpu=all'"

exit "${fail}"
