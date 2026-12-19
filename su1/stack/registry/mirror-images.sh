#!/usr/bin/env bash
# Copy the release's NGC images into the internal registry by digest (KSA-DES-007 section 7.3).
# Runs in the mirror job, the only place that holds the NGC API key. Each image is scanned
# before it is copied; a critical finding without a recorded waiver stops the run.
#
#   mirror-images.sh images.txt images.lock
set -euo pipefail

list="${1:?images.txt}"
lock="${2:?images.lock}"
target="registry.ai.internal"
: > "${lock}.tmp"

while read -r src path; do
  [[ -z "${src}" || "${src}" == \#* ]] && continue
  digest="$(skopeo inspect --format '{{.Digest}}' "docker://${src}")"
  echo "== ${src} -> ${target}/${path}@${digest}"
  trivy image --quiet --severity CRITICAL --exit-code 1 \
    --ignorefile "waivers/${path//\//_}.trivyignore" "${src}@${digest}"
  skopeo copy --all --preserve-digests "docker://${src%%:*}@${digest}" "docker://${target}/${path}@${digest}"
  printf '%s %s/%s@%s\n' "${src}" "${target}" "${path}" "${digest}" >> "${lock}.tmp"
done < "${list}"

mv "${lock}.tmp" "${lock}"
echo "wrote ${lock}"
