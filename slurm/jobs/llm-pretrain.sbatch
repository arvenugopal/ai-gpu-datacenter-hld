#!/usr/bin/env bash
#SBATCH --job-name=llm-70b-pretrain
#SBATCH --partition=batch
#SBATCH --nodes=31
#SBATCH --ntasks-per-node=8
#SBATCH --gpus-per-node=8
#SBATCH --cpus-per-task=24
#SBATCH --exclusive
#SBATCH --time=7-00:00:00
#SBATCH --requeue
#SBATCH --signal=B:USR1@600
#SBATCH --output=/shared/logs/%x-%j.out
# Full-pod data-parallel + tensor-parallel training. The container image path and
# training entry point are placeholders for the tenant's own framework.
set -euo pipefail

# NCCL over the eight compute rails (one ConnectX-7 per GPU), names from LLD 6.2.
export NCCL_IB_HCA="=mlx5_4,mlx5_7,mlx5_8,mlx5_9,mlx5_10,mlx5_13,mlx5_14,mlx5_15"
export NCCL_IB_GID_INDEX=0
export NCCL_SOCKET_IFNAME=bond0
# NCCL_IB_PKEY is set per node by the TaskProlog (slurm/task.d/nccl-pkey.sh).
export NCCL_DEBUG=WARN
export UCX_TLS=rc,cuda_copy,cuda_ipc

CKPT_DIR="/pfs/tenants/${SLURM_JOB_ACCOUNT:-tenant}/checkpoints/${SLURM_JOB_NAME}"
mkdir -p "${CKPT_DIR}"

# On the warning signal, ask the trainer to checkpoint; Slurm requeues the job.
trap 'echo "checkpoint requested"; touch "${CKPT_DIR}/.save-now"' USR1

srun --mpi=pmix \
  --container-image="${TRAIN_IMAGE:?set TRAIN_IMAGE}" \
  --container-mounts="/pfs/tenants/${SLURM_JOB_ACCOUNT:-tenant}:/pfs/tenants/${SLURM_JOB_ACCOUNT:-tenant},/pfs/models:/pfs/models:ro" \
  python -m train \
    --tensor-parallel 8 \
    --pipeline-parallel 1 \
    --checkpoint-dir "${CKPT_DIR}" \
    --checkpoint-interval-minutes 30 \
    --resume-latest &
wait
