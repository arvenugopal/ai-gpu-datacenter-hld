#!/bin/sh
# Back up the BMC configuration of every DGX through Redfish (LLD section 17.9).
# Commands from the DGX B200 user guide, "Backing Up and Restoring BMC Configurations":
# https://docs.nvidia.com/dgx/dgxb200-user-guide/redfish-api-supp.html
#
# Usage: BMC_USER=... BMC_PASS=... sh bmc-backup.sh aes_key.bin outdir
# The AES key is made once with: openssl rand -out aes_key.bin 32, and kept in the vault.
# "Network and Services" is left out of the backup on purpose: each BMC keeps its own
# address, which BCM sets. A restore needs a factory reset first and reboots the BMC.
# -k follows the guide; swap it for --cacert once the BMCs carry site certificates.
set -eu
KEY=$1
OUT=$2
PLAN=$(dirname "$0")/../network/ip-plan.csv
mkdir -p "$OUT"
grep '^dgx' "$PLAN" | cut -d, -f1,3 | while IFS=, read -r host bmc; do
  base="https://$bmc/redfish/v1/Managers/BMC/Actions/Oem"
  curl -sS -k -u "$BMC_USER:$BMC_PASS" --request POST \
    "$base/NvidiaManager.UploadAESKey" --form "AESKey=@$KEY" -o /dev/null -w "%{http_code} $host key\n"
  curl -sS -k -u "$BMC_USER:$BMC_PASS" --request POST \
    "$base/NvidiaManager.BackupConfig" -H 'Content-Type: application/json' \
    --data-raw '{"BackupFeatures":["NTP","Syslog","Authentication","SNMP","IPMI","KVM"]}' \
    -o "$OUT/$host-bmc-config.bak"
  echo "$host $(wc -c < "$OUT/$host-bmc-config.bak") bytes"
done
