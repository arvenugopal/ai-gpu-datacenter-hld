#!/usr/bin/env bash
# Quick GPU health check before a job starts. A failing node is drained with a
# reason so the job is placed elsewhere and operations get a ticket.
set -euo pipefail

reason=""
if ! dcgmi health --check --group 0 >/tmp/dcgm-health.$$ 2>&1; then
  reason="dcgm health check failed"
elif ! dcgmi diag --run 1 >/tmp/dcgm-diag.$$ 2>&1; then
  reason="dcgm diag level 1 failed"
fi

expected_gpus="${EXPECTED_GPUS:-8}"
found_gpus="$(nvidia-smi --query-gpu=index --format=csv,noheader | wc -l)"
if [[ -z "${reason}" && "${found_gpus}" -ne "${expected_gpus}" ]]; then
  reason="expected ${expected_gpus} GPUs, found ${found_gpus}"
fi

rm -f /tmp/dcgm-health.$$ /tmp/dcgm-diag.$$
if [[ -n "${reason}" ]]; then
  scontrol update nodename="$(hostname -s)" state=drain reason="prolog: ${reason}"
  exit 1
fi
exit 0
