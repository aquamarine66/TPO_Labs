#!/usr/bin/env python3
"""
Парсинг логов perf stat, vmstat, замеров памяти QEMU и nmon.
Формирует сводный JSON (results/summary.json) и графики для отчета.
"""

import csv
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS_DIR = Path("/workspace/results")
if not RESULTS_DIR.exists():
    RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


def parse_vmstat(path: Path):
    """Возвращает список (us, sy, id, wa, cpu_used) по секундам (пропуская первую суммарную строку)."""
    rows = []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) >= 16 and parts[0].isdigit():
            us, sy, idle, wa = int(parts[12]), int(parts[13]), int(parts[14]), int(parts[15])
            rows.append({"us": us, "sy": sy, "id": idle, "wa": wa, "cpu_used": 100 - idle})
    # Первая строка vmstat — среднее с момента загрузки ОС, исключаем ее
    return rows[1:] if len(rows) > 1 else rows


def parse_qemu_mem(path: Path):
    secs, rss, vsz, cpu = [], [], [], []
    with path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            secs.append(int(row["second"]))
            rss.append(float(row["rss_mb"]))
            vsz.append(float(row["vsz_mb"]))
            cpu.append(float(row["cpu_pct"]))
    return secs, rss, vsz, cpu


def parse_nmon_network(path: Path):
    """Извлекает суммарный сетевой трафик (read KB/s и write KB/s) из файла nmon."""
    header_cols = []
    rx_series, tx_series = [], []
    if not path.exists():
        return rx_series, tx_series
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("NET,Network I/O"):
            header_cols = line.split(",")[2:]
        elif line.startswith("NET,T"):
            vals = line.split(",")[2:]
            rx_total, tx_total = 0.0, 0.0
            for col, val in zip(header_cols, vals):
                try:
                    num = float(val)
                except ValueError:
                    continue
                if "-read-KB/s" in col:
                    rx_total += num
                elif "-write-KB/s" in col:
                    tx_total += num
            rx_series.append(round(rx_total, 2))
            tx_series.append(round(tx_total, 2))
    return rx_series, tx_series


def parse_perf(path: Path):
    metrics = {}
    text = path.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        m = re.match(r"^\s*([\d,\.\s]+?)\s+([a-zA-Z0-9_\-:/]+)", line)
        if m:
            raw_val = m.group(1).replace(",", "").replace(" ", "")
            key = m.group(2).rstrip("/")
            if any(k in key for k in ("cycles", "instructions", "cache-misses", "task-clock", "context-switches", "page-faults")):
                metrics[key] = raw_val
        elif "seconds user" in line:
            metrics["user_sec"] = line.split()[0]
        elif "seconds sys" in line:
            metrics["sys_sec"] = line.split()[0]
        elif "seconds time elapsed" in line:
            metrics["elapsed_sec"] = line.split()[0]
    return metrics


def avg(lst):
    return round(sum(lst) / len(lst), 2) if lst else 0.0


def main():
    vm_base = parse_vmstat(RESULTS_DIR / "vmstat_baseline.log")
    vm_def = parse_vmstat(RESULTS_DIR / "vmstat_default.log")
    vm_opt = parse_vmstat(RESULTS_DIR / "vmstat_optimized.log")

    s_def, rss_def, vsz_def, qcpu_def = parse_qemu_mem(RESULTS_DIR / "qemu_memory_default.csv")
    s_opt, rss_opt, vsz_opt, qcpu_opt = parse_qemu_mem(RESULTS_DIR / "qemu_memory_optimized.csv")

    rx_nmon, tx_nmon = parse_nmon_network(RESULTS_DIR / "nmon_profile.nmon")

    perf_def = parse_perf(RESULTS_DIR / "perf_qemu_default.log")
    perf_opt = parse_perf(RESULTS_DIR / "perf_qemu_optimized.log")

    base_cpu = [r["cpu_used"] for r in vm_base]
    def_cpu = [r["cpu_used"] for r in vm_def]
    opt_cpu = [r["cpu_used"] for r in vm_opt]

    # Исключаем t=0 (0 MB) из среднего рабочего потребления
    rss_def_active = [x for x in rss_def if x > 0]
    rss_opt_active = [x for x in rss_opt if x > 0]

    summary = {
        "host_cpu_pct": {
            "before_avg": avg(base_cpu),
            "before_max": max(base_cpu) if base_cpu else 0,
            "during_default_avg": avg(def_cpu),
            "during_default_max": max(def_cpu) if def_cpu else 0,
            "during_optimized_avg": avg(opt_cpu),
            "during_optimized_max": max(opt_cpu) if opt_cpu else 0,
        },
        "qemu_memory_mb": {
            "before": 0.0,
            "default_avg_rss": avg(rss_def_active),
            "default_peak_rss": max(rss_def_active) if rss_def_active else 0.0,
            "default_peak_vsz": max(vsz_def) if vsz_def else 0.0,
            "optimized_avg_rss": avg(rss_opt_active),
            "optimized_peak_rss": max(rss_opt_active) if rss_opt_active else 0.0,
            "optimized_peak_vsz": max(vsz_opt) if vsz_opt else 0.0,
        },
        "qemu_process_cpu_pct": {
            "default_avg": avg([x for x in qcpu_def if x > 0]),
            "optimized_avg": avg([x for x in qcpu_opt if x > 0]),
        },
        "perf_default": perf_def,
        "perf_optimized": perf_opt,
        "nmon_network_kbs": {
            "samples": len(rx_nmon),
            "rx_avg": avg(rx_nmon),
            "rx_max": max(rx_nmon) if rx_nmon else 0.0,
            "tx_avg": avg(tx_nmon),
            "tx_max": max(tx_nmon) if tx_nmon else 0.0,
        },
    }

    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    # График 1: CPU хоста и память QEMU (до теста, стандартный запуск, оптимизированный запуск)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3))
    fig.suptitle("Профилирование QEMU (romulus-bmc): CPU хоста и память процесса", fontsize=12.5, fontweight="bold")

    labels = ["До теста\n(Baseline)", "QEMU\n(Стандарт)", "QEMU\n(Оптимиз.)"]
    cpu_avgs = [
        summary["host_cpu_pct"]["before_avg"],
        summary["host_cpu_pct"]["during_default_avg"],
        summary["host_cpu_pct"]["during_optimized_avg"],
    ]
    bars = ax1.bar(labels, cpu_avgs, color=["#7f7f7f", "#d62728", "#2ca02c"], width=0.5, alpha=0.85)
    ax1.set_ylim(0, max(20.0, max(cpu_avgs) * 1.25))
    for bar, val in zip(bars, cpu_avgs):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.4, f"{val:.1f}%", ha="center", va="bottom", fontsize=9.5)
    ax1.set_title("Средняя загрузка CPU хоста (vmstat)", fontsize=11)
    ax1.set_ylabel("CPU хоста (%)", fontsize=10)
    ax1.grid(True, axis="y", linestyle=":", alpha=0.6)

    ax2.plot(s_def, rss_def, marker="o", linewidth=2, color="#d62728", label="QEMU Стандарт (RSS, MB)")
    ax2.plot(s_opt, rss_opt, marker="s", linewidth=2, color="#2ca02c", label="QEMU Оптимизир. (RSS, MB)")
    ax2.set_title("Потребление памяти QEMU (RSS, MB)", fontsize=11)
    ax2.set_xlabel("Время от запуска (сек)", fontsize=10)
    ax2.set_ylabel("Память RSS (MB)", fontsize=10)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(RESULTS_DIR / "cpu_memory_profile.png", dpi=160)
    plt.close(fig)

    # График 2: Сетевые метрики nmon
    if rx_nmon:
        fig, ax = plt.subplots(figsize=(9.5, 3.6))
        t_net = list(range(1, len(rx_nmon) + 1))
        ax.plot(t_net, rx_nmon, color="#1f77b4", linewidth=1.8, label="Приём (RX, KB/s)")
        ax.plot(t_net, tx_nmon, color="#ff7f0e", linewidth=1.8, linestyle="--", label="Передача (TX, KB/s)")
        ax.set_title("Сетевые метрики хоста по данным nmon (NET)", fontsize=12, fontweight="bold")
        ax.set_xlabel("Время наблюдения (сек)", fontsize=10)
        ax.set_ylabel("Скорость (KB/s)", fontsize=10)
        ax.grid(True, linestyle=":", alpha=0.6)
        ax.legend(fontsize=9)
        plt.tight_layout()
        plt.savefig(RESULTS_DIR / "network_nmon.png", dpi=160)
        plt.close(fig)


if __name__ == "__main__":
    main()
