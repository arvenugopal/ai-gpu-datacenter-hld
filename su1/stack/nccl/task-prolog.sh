#!/usr/bin/env bash
# Slurm TaskProlog for the training partition: exports the NCCL defaults in nccl-b200.env into
# every task (Slurm reads "export NAME=value" lines printed on stdout). Variables a job already
# set are left alone, so a batch script can override any default.
set -euo pipefail
env_file="${NCCL_ENV_FILE:-/etc/slurm/nccl-b200.env}"
[[ -r "${env_file}" ]] || exit 0
while IFS= read -r line; do
  [[ -z "${line}" || "${line}" == \#* ]] && continue
  name="${line%%=*}"
  value="${line#*=}"
  if [[ -z "${!name:-}" ]]; then
    echo "export ${name}=${value}"
  fi
done < "${env_file}"
