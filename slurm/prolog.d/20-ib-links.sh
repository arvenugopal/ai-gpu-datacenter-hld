#!/usr/bin/env bash
# Every compute rail must be Active at the expected rate before a multi-node job runs.
set -euo pipefail

expected_rails="${EXPECTED_RAILS:-8}"
expected_rate="${EXPECTED_RATE:-400}"
active=0
for dev in /sys/class/infiniband/mlx5_*; do
  port="${dev}/ports/1"
  [[ -r "${port}/link_layer" ]] || continue
  [[ "$(cat "${port}/link_layer")" == "InfiniBand" ]] || continue
  state="$(cut -d' ' -f2 "${port}/state")"
  rate="$(cut -d' ' -f1 "${port}/rate")"
  if [[ "${state}" == "ACTIVE" && "${rate}" == "${expected_rate}" ]]; then
    active=$((active + 1))
  fi
done

if [[ "${active}" -lt "${expected_rails}" ]]; then
  scontrol update nodename="$(hostname -s)" state=drain \
    reason="prolog: ${active}/${expected_rails} IB rails active at ${expected_rate}G"
  exit 1
fi
exit 0
