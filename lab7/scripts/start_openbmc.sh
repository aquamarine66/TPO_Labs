#!/usr/bin/env bash
# Запуск OpenBMC в Pipeline (QEMU при наличии образа или локальный эмулятор OpenBMC)
set -euo pipefail

ARTIFACTS_DIR="${ARTIFACTS_DIR:-artifacts}"
OPENBMC_PORT="${OPENBMC_PORT:-8000}"
OPENBMC_HOST="${OPENBMC_HOST:-http://127.0.0.1:${OPENBMC_PORT}}"
PID_FILE="${ARTIFACTS_DIR}/openbmc.pid"
BOOT_LOG="${ARTIFACTS_DIR}/stage1_openbmc_boot.log"
HEALTH_JSON="${ARTIFACTS_DIR}/stage1_openbmc_health.json"

mkdir -p "${ARTIFACTS_DIR}"

{
  echo "=== Stage 1: Запуск OpenBMC ==="
  echo "Timestamp: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  if [[ -n "${OPENBMC_QEMU_IMAGE:-}" && -f "${OPENBMC_QEMU_IMAGE}" && -x "$(command -v qemu-system-arm || true)" ]]; then
    echo "Mode: QEMU (qemu-system-arm, image=${OPENBMC_QEMU_IMAGE})"
    nohup qemu-system-arm \
      -m 256 \
      -M romulus-bmc \
      -nographic \
      -drive "file=${OPENBMC_QEMU_IMAGE},format=raw,if=mtd" \
      -net nic \
      -net "user,hostfwd=:127.0.0.1:${OPENBMC_PORT}-:443,hostfwd=:127.0.0.1:2222-:22" \
      >> "${BOOT_LOG}" 2>&1 &
    echo $! > "${PID_FILE}"
  else
    echo "Mode: OpenBMC Redfish+WebUI Mock Emulator (QEMU image not mounted)"
    nohup python3 "$(dirname "$0")/mock_openbmc.py" "${OPENBMC_PORT}" >> "${BOOT_LOG}" 2>&1 &
    echo $! > "${PID_FILE}"
  fi
  echo "Started PID: $(cat "${PID_FILE}")"
} >> "${BOOT_LOG}"

# Ожидание готовности Redfish API
echo "Waiting for OpenBMC at ${OPENBMC_HOST}/redfish/v1/ ..." >> "${BOOT_LOG}"
for i in $(seq 1 30); do
  if curl -sk -u root:0penBmc "${OPENBMC_HOST}/redfish/v1/" -o "${HEALTH_JSON}" -w "%{http_code}" | grep -q "200"; then
    echo "OpenBMC is READY (attempt ${i})" >> "${BOOT_LOG}"
    cat "${BOOT_LOG}"
    exit 0
  fi
  sleep 1
done

echo "ERROR: OpenBMC failed to start within timeout" >> "${BOOT_LOG}"
cat "${BOOT_LOG}"
exit 1
