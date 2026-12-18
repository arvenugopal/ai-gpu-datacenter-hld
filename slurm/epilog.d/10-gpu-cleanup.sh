#!/usr/bin/env bash
# After a job: make sure no process still holds a GPU and that no XID error was
# logged during the job. Either problem drains the node for investigation.
set -euo pipefail

node="$(hostname -s)"
if [[ -n "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)" ]]; then
  scontrol update nodename="${node}" state=drain reason="epilog: GPU process left behind"
  exit 0
fi

since="${SLURM_JOB_START_TIME:+@${SLURM_JOB_START_TIME}}"
if grep -q "NVRM: Xid" < <(journalctl -k --since "${since:--1h}" --no-pager); then
  scontrol update nodename="${node}" state=drain reason="epilog: XID logged during job ${SLURM_JOB_ID:-unknown}"
fi
exit 0
