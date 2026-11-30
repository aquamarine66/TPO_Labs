#!/usr/bin/env python3
"""
Генерация графиков анализа нагрузочного тестирования из CSV-отчетов Locust.
Запуск:
    .venv/bin/python generate_charts.py
"""

import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def read_stats(csv_path: Path):
    rows = {}
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows[row["Name"]] = row
    return rows


def read_history(csv_path: Path):
    timestamps, users, rps, fails_s, avg_rt, p95_rt = [], [], [], [], [], []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        t0 = None
        for row in reader:
            if row.get("Name") != "Aggregated":
                continue
            ts = int(row["Timestamp"])
            if t0 is None:
                t0 = ts
            timestamps.append(ts - t0)
            users.append(int(float(row["User Count"] or 0)))
            rps.append(float(row["Requests/s"] or 0))
            fails_s.append(float(row["Failures/s"] or 0))
            avg_rt.append(float(row["Total Average Response Time"] or 0))
            p95_val = row.get("95%", "0")
            p95_rt.append(float(p95_val) if p95_val not in ("", "N/A", None) else 0.0)
    return timestamps, users, rps, fails_s, avg_rt, p95_rt


def plot_timeline(prefix: str, title: str, out_name: str):
    hist_path = RESULTS_DIR / f"{prefix}_stats_history.csv"
    t, u, rps, fails, avg_rt, p95_rt = read_history(hist_path)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 6.2), sharex=True)
    fig.suptitle(title, fontsize=13, fontweight="bold")

    # Верхний график: RPS, Ошибки/с и Пользователи
    ax1.plot(t, rps, color="#1f77b4", linewidth=2, label="RPS (запросов/с)")
    ax1.plot(t, fails, color="#d62728", linewidth=1.8, linestyle="--", label="Ошибок/с")
    ax1.set_ylabel("Запросов / сек", fontsize=10)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1_r = ax1.twinx()
    ax1_r.plot(t, u, color="#2ca02c", linewidth=1.6, linestyle="-.", label="Пользователи")
    ax1_r.set_ylabel("Виртуальные пользователи", color="#2ca02c", fontsize=10)
    ax1_r.tick_params(axis="y", labelcolor="#2ca02c")

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=9)

    # Нижний график: Среднее время отклика и P95
    ax2.plot(t, avg_rt, color="#ff7f0e", linewidth=2, label="Среднее время отклика (мс)")
    ax2.plot(t, p95_rt, color="#9467bd", linewidth=2, linestyle="--", label="95-й перцентиль P95 (мс)")
    ax2.set_xlabel("Время эксперимента (сек)", fontsize=10)
    ax2.set_ylabel("Время отклика (мс)", fontsize=10)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="upper left", fontsize=9)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(RESULTS_DIR / out_name, dpi=160)
    plt.close(fig)


def plot_comparison():
    profiles = [
        ("run_10u", 10),
        ("run_30u", 30),
        ("run_60u", 60),
    ]
    endpoints = [
        ("OpenBMC: GET /redfish/v1/Systems/system", "OpenBMC Systems", "#1f77b4"),
        ("OpenBMC: GET PowerState", "OpenBMC PowerState", "#17becf"),
        ("JSONPlaceholder: GET /posts", "JSONPlaceholder /posts", "#2ca02c"),
        ("wttr.in: GET Novosibirsk?format=j1", "wttr.in Novosibirsk", "#ff7f0e"),
    ]

    user_counts = [u for _, u in profiles]
    stats_by_u = {u: read_stats(RESULTS_DIR / f"{p}_stats.csv") for p, u in profiles}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))
    fig.suptitle("Зависимость производительности и надежности API от нагрузки", fontsize=13, fontweight="bold")

    # Левый график: Среднее время отклика по эндпоинтам
    for ep_key, ep_label, color in endpoints:
        vals = []
        for u in user_counts:
            row = stats_by_u[u].get(ep_key)
            vals.append(float(row["Average Response Time"]) if row else 0.0)
        ax1.plot(user_counts, vals, marker="o", linewidth=2, color=color, label=ep_label)

    ax1.set_title("Среднее время отклика (мс)", fontsize=11)
    ax1.set_xlabel("Количество виртуальных пользователей", fontsize=10)
    ax1.set_ylabel("Время отклика (мс)", fontsize=10)
    ax1.set_xticks(user_counts)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(fontsize=8.5)

    # Правый график: Суммарный RPS и процент ошибок
    agg_rps = [float(stats_by_u[u]["Aggregated"]["Requests/s"]) for u in user_counts]
    agg_err_pct = []
    for u in user_counts:
        req = float(stats_by_u[u]["Aggregated"]["Request Count"])
        fail = float(stats_by_u[u]["Aggregated"]["Failure Count"])
        agg_err_pct.append((fail / req * 100.0) if req > 0 else 0.0)

    bars = ax2.bar([str(u) for u in user_counts], agg_rps, color="#4c78a8", alpha=0.82, width=0.45, label="Суммарный RPS")
    ax2.set_ylim(0, max(agg_rps) * 1.18)
    for bar, val in zip(bars, agg_rps):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + max(agg_rps) * 0.02, f"{val:.1f}", ha="center", va="bottom", fontsize=9)
    ax2.set_title("Пропускная способность и процент ошибок", fontsize=11)
    ax2.set_xlabel("Количество виртуальных пользователей", fontsize=10)
    ax2.set_ylabel("Запросов в секунду (RPS)", color="#4c78a8", fontsize=10)
    ax2.grid(True, axis="y", linestyle=":", alpha=0.6)

    ax2_r = ax2.twinx()
    ax2_r.plot([str(u) for u in user_counts], agg_err_pct, color="#d62728", marker="s", linewidth=2.2, label="Процент ошибок (%)")
    ax2_r.set_ylabel("Ошибки (%)", color="#d62728", fontsize=10)
    ax2_r.tick_params(axis="y", labelcolor="#d62728")
    ax2_r.set_ylim(0, max(10.0, max(agg_err_pct) * 1.25))

    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8.5)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(RESULTS_DIR / "load_comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    plot_timeline("run_10u", "Профиль 1: Базовая нагрузка (10 пользователей, 2 польз./с)", "load_timeline_10u.png")
    plot_timeline("run_60u", "Профиль 3: Стресс-нагрузка (60 пользователей, 10 польз./с)", "load_timeline_60u.png")
    plot_comparison()
    print("Charts successfully generated in", RESULTS_DIR)
