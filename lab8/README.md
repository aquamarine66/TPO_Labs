# Лабораторная работа № 8: Профилирование ПО (QEMU / OpenBMC)

**Дисциплина:** Тестирование программного обеспечения (ТПО)  
**Вариант:** № 16 (OpenBMC)  
**Выполнил:** студент группы ИП-414 Рудиш Т. А.  

## Цель работы

Освоить методы профилирования ПО (`perf`, `vmstat`, `nmon`) для выявления узких мест в производительности при запуске эмулятора **QEMU** (`qemu-system-arm -M romulus-bmc`) и разработать рекомендации по оптимизации используемых ресурсов.

## Структура проекта

- `Dockerfile` — контейнерная среда профилирования (`qemu-system-arm`, `linux-perf`, `procps`/`vmstat`, `nmon`, `python3-matplotlib`).
- `scripts/profile_qemu.sh` — автоматизированный скрипт сбора метрик:
  1. Базовый замер хоста до теста (`vmstat 1`).
  2. Сбор сетевых и системных метрик с помощью `nmon`.
  3. Профилирование QEMU (`perf stat`, `vmstat`, RSS/VSZ память) со стандартными параметрами.
  4. Профилирование QEMU с оптимизированными параметрами (`-m 256 -display none -vga none -nodefaults -accel tcg,tb-size=32,thread=single`).
- `scripts/analyze_results.py` — парсинг логов `perf`, `vmstat`, `nmon` и построение графиков.
- `results/` — собранные логи, сводка `summary.json` и графики (`cpu_memory_profile.png`, `network_nmon.png`).

## Запуск профилирования в Docker

```bash
cd /home/aquanp/Документы/TPO_Labs/lab8
docker build -t openbmc-profiler .
docker run --rm --privileged -v "$(pwd):/workspace" openbmc-profiler bash /workspace/scripts/profile_qemu.sh
```
