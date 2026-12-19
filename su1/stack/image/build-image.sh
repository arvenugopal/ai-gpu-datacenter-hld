#!/usr/bin/env bash
# Build the DGX B200 node image for one stack release in Base Command Manager (KSA-DES-007 7.1).
# Run on the active BCM head node as root, from the root of this repository. The image is a clone of the previous release, so a
# rollback is pointing the category back at the previous image name.
#
#   build-image.sh <previous-image> <release>     e.g. build-image.sh dgxos7-b200 27.1
#
# Versions come from su1/stack/stack-matrix.yaml. Package names follow "Upgrading Your GPU Driver
# Branch" in the DGX OS 7 user guide; B200 needs the open kernel modules. Checked on the pilot image.
# The script stops at the first failed step.
set -euo pipefail

prev="${1:?previous image name}"
release="${2:?release, e.g. 27.1}"
driver_branch="620"
driver_version="620.70.10"
dcgm_version="4.7.0"
image="dgxos7-b200-r${driver_branch}-${release}"
root="/cm/images/${image}"

echo "== clone ${prev} -> ${image}"
cmsh -c "softwareimage; clone ${prev} ${image}; commit --wait"

in_image() { cm-chroot-sw-img "${root}" -- bash -c "$1"; }

echo "== packages from the DGX OS and CUDA repositories"
in_image "apt-get update"
# Driver branch metapackage pins the branch; the exact version is checked after install.
in_image "DEBIAN_FRONTEND=noninteractive apt-get install -y --allow-downgrades \
  nvidia-driver-${driver_branch}-open nvidia-fabricmanager-${driver_branch} \
  datacenter-gpu-manager-4-core=1:${dcgm_version}* datacenter-gpu-manager-4-cuda13=1:${dcgm_version}*"
in_image "apt-mark hold datacenter-gpu-manager-4-core datacenter-gpu-manager-4-cuda13"

echo "== check versions inside the image"
got="$(in_image "dpkg-query -W -f='\${Version}' nvidia-driver-${driver_branch}-open")"
[[ "${got}" == ${driver_version}* ]] || { echo "driver ${got}, expected ${driver_version}"; exit 1; }
in_image "dpkg-query -W nvidia-container-toolkit"
in_image "systemctl is-enabled nvidia-fabricmanager nvidia-dcgm"

echo "== platform files from this repository (run from the repository root)"
install -D -m 0755 su1/stack/upgrade/node-acceptance.sh "${root}/opt/ai-stack/node-acceptance.sh"
install -D -m 0755 su1/stack/nccl/task-prolog.sh "${root}/etc/slurm/task-prolog-nccl.sh"
install -D -m 0644 su1/stack/nccl/nccl-b200.env "${root}/etc/slurm/nccl-b200.env"

echo "== record the release in the image"
in_image "printf 'release=%s\ndriver=%s\ndcgm=%s\n' '${release}' '${driver_version}' '${dcgm_version}' \
  > /etc/ai-stack-release"
echo "${image} built. Next: assign it to the canary category (docs/runbooks/stack-upgrade.md step 3)."
