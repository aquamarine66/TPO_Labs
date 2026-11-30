# Лабораторная работа № 6: Нагрузочное тестирование с использованием Locust

**Дисциплина:** Тестирование программного обеспечения (ТПО)  
**Вариант:** № 16 (OpenBMC)  
**Выполнил:** студент группы ИП-414 Рудиш Т. А.  

## Цель работы

Научиться разрабатывать сценарии нагрузочного тестирования с использованием **Locust**, тестируя **OpenBMC Redfish API** и открытые публичные API (**JSONPlaceholder** и **wttr.in**). Оценить производительность системы, проанализировать задержки, процент ошибок и возможные точки отказа.

## Структура проекта

- `locustfile.py` — основной сценарий нагрузочного тестирования Locust с двумя классами виртуальных пользователей:
  - `OpenBMCUser` — тестирование OpenBMC Redfish API (`/redfish/v1/Systems/system`, проверка `PowerState` и статуса системы);
  - `PublicAPIUser` — тестирование публичных API (`https://jsonplaceholder.typicode.com/posts` и `https://wttr.in/Novosibirsk?format=j1`).
- `mock_openbmc.py` — локальный эмулятор OpenBMC Redfish API (поддержка Basic Auth `root:0penBmc` и имитация задержек контроллера под конкурентной нагрузкой).
- `generate_charts.py` — скрипт генерации графиков нагрузки из CSV-отчетов Locust.
- `requirements.txt` — список Python-зависимостей (`locust`, `matplotlib`).
- `results/` — собранные CSV-метрики, HTML-отчеты Locust и графики анализа производительности.

## Установка и настройка окружения

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Проверка доступности OpenBMC

Для локального стенда (эмулятор OpenBMC):

```bash
# Терминал 1: запуск эмулятора OpenBMC на порту 8000
python3 mock_openbmc.py 8000

# Терминал 2: проверка доступности через curl
curl -s -u root:0penBmc http://127.0.0.1:8000/redfish/v1/
```

Для реального OpenBMC / QEMU-стенда:

```bash
curl -k -u root:0penBmc https://<BMC_IP>/redfish/v1/
export OPENBMC_HOST="https://<BMC_IP>"
```

## Запуск нагрузочного тестирования

### 1. Режим веб-интерфейса (интерактивный)

```bash
source .venv/bin/activate
locust -f locustfile.py
```

Открыть в браузере `http://localhost:8089`, задать параметры (например, `10` пользователей, скорость запуска `2` польз./сек) и нажать **Start**.

### 2. Консольный режим (headless) с сохранением отчетов

```bash
# Профиль 1: базовая нагрузка (10 пользователей, 2/с)
locust -f locustfile.py --headless -u 10 -r 2 -t 25s --csv=results/run_10u --html=results/report_10u.html

# Профиль 2: повышенная нагрузка (30 пользователей, 5/с)
locust -f locustfile.py --headless -u 30 -r 5 -t 25s --csv=results/run_30u --html=results/report_30u.html

# Профиль 3: стресс-нагрузка (60 пользователей, 10/с)
locust -f locustfile.py --headless -u 60 -r 10 -t 25s --csv=results/run_60u --html=results/report_60u.html

# Построение графиков анализа
python generate_charts.py
```
