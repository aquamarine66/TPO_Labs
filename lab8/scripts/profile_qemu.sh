#!/usr/bin/env bash
# Профилирование QEMU (romulus-bmc): perf stat + vmstat + nmon + замер памяти QEMU
set -euo pipefail

RESULTS_DIR="${RESULTS_DIR:-/workspace/results}"
mkdir -p "${RESULTS_DIR}"
rm -f "${RESULTS_DIR}"/*.log "${RESULTS_DIR}"/*.csv "${RESULTS_DIR}"/*.nmon "${RESULTS_DIR}"/*.json

echo "=== [1/4] Базовый замер хоста ДО запуска QEMU (vmstat 1, 10 сек) ==="
vmstat 1 10 | tee "${RESULTS_DIR}/vmstat_baseline.log"

echo "=== [2/4] Запуск nmon для сбора сетевых и системных метрик (45 сек) ==="
nmon -f -s 1 -c 45 -m "${RESULTS_DIR}" -F nmon_profile.nmon

run_qemu_profile() {
  local mode="$1"
  local perf_log="${RESULTS_DIR}/perf_qemu_${mode}.log"
  local vmstat_log="${RESULTS_DIR}/vmstat_${mode}.log"
  local mem_csv="${RESULTS_DIR}/qemu_memory_${mode}.csv"
  shift
  local qemu_args=("$@")

  echo "=== Профилирование QEMU (режим: ${mode}) ==="
  echo "second,rss_mb,vsz_mb,cpu_pct" > "${mem_csv}"
  echo "0,0.00,0.00,0.0" >> "${mem_csv}"

  # Запускаем vmstat в фоне на 18 секунд
  vmstat 1 18 > "${vmstat_log}" 2>&1 &
  local vmstat_pid=$!

  # Запускаем QEMU под perf stat с ограничением 18 сек
  if perf stat -e cycles,instructions,cache-misses true >/dev/null 2>&1; then
    timeout -s INT 18s perf stat -e cycles,instructions,cache-misses \
      qemu-system-arm "${qemu_args[@]}" \
      > /dev/null 2> "${perf_log}" &
  else
    timeout -s INT 18s perf stat -e task-clock,context-switches,cpu-migrations,page-faults \
      qemu-system-arm "${qemu_args[@]}" \
      > /dev/null 2> "${perf_log}" &
  fi
  local perf_pid=$!

  # Снимаем память процесса qemu-system-arm и создаем сетевую активность на monitor-порт 5555
  for sec in $(seq 1 17); do
    sleep 1
    local qpid
    qpid=$(pgrep -n qemu-system-arm || true)
    if [[ -n "${qpid}" ]]; then
      local stats
      stats=$(ps -p "${qpid}" -o rss=,vsz=,%cpu= 2>/dev/null || echo "0 0 0.0")
      local rss_kb vsz_kb cpu_p
      read -r rss_kb vsz_kb cpu_p <<< "${stats}"
      local rss_mb vsz_mb
      rss_mb=$(awk "BEGIN {printf \"%.2f\", ${rss_kb:-0}/1024}")
      vsz_mb=$(awk "BEGIN {printf \"%.2f\", ${vsz_kb:-0}/1024}")
      echo "${sec},${rss_mb},${vsz_mb},${cpu_p:-0.0}" >> "${mem_csv}"
      # Запрос к QEMU monitor по TCP (127.0.0.1:5555) для генерации сетевых метрик
      printf "info status\ninfo cpus\n" | nc -w 1 127.0.0.1 5555 >/dev/null 2>&1 || true
    fi
  done

  wait "${perf_pid}" || true
  wait "${vmstat_pid}" || true
  pkill -9 qemu-system-arm 2>/dev/null || true
  sleep 1
}

echo "=== [3/4] Профилирование QEMU со стандартными параметрами ==="
run_qemu_profile "default" \
  -M romulus-bmc \
  -monitor telnet:127.0.0.1:5555,server,nowait \
  -serial mon:stdio \
  -nographic

echo "=== [4/4] Профилирование QEMU с оптимизированными параметрами ==="
run_qemu_profile "optimized" \
  -M romulus-bmc \
  -m 256 \
  -display none \
  -vga none \
  -nodefaults \
  -accel tcg,tb-size=32,thread=single \
  -monitor telnet:127.0.0.1:5555,server,nowait \
  -serial none

echo "=== Анализ результатов и построение графиков ==="
python3 /workspace/scripts/analyze_results.py
echo "=== Готово! ==="
