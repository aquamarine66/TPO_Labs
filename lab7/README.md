# Лабораторная работа № 7: CI/CD (GitHub + Jenkins в Docker + OpenBMC)

**Дисциплина:** Тестирование программного обеспечения (ТПО)  
**Вариант:** № 16 (OpenBMC)  
**Выполнил:** студент группы ИП-414 Рудиш Т. А.  

## Цель работы

Ознакомиться с принципами CI/CD (Continuous Integration / Continuous Delivery) в контексте разработки и тестирования OpenBMC с использованием GitHub и Jenkins в Docker.

## Структура проекта

- `Dockerfile` — образ Jenkins LTS с предустановленными плагинами (`workflow-aggregator`, `git`, `github`, `junit`, `configuration-as-code`, `job-dsl`) и Python-окружением (`/opt/openbmc-venv`: `pytest`, `pytest-html`, `requests`, `locust`).
- `docker-compose.yml` — запуск Jenkins в Docker на порту `8080`.
- `jenkins/casc/jenkins.yaml` — автоконфигурация Jenkins (JCasC): пользователь `admin` / `admin123` и готовый Pipeline `OpenBMC-CI-CD-Pipeline`, подключенный к GitHub-репозиторию (ветка `lab7`).
- `Jenkinsfile` — декларативный Pipeline на Groovy из 4 этапов с архивацией отчетов каждого этапа в артефакты Jenkins:
  1. **Start QEMU / OpenBMC** (`scripts/start_openbmc.sh`) → артефакты `stage1_openbmc_boot.log`, `stage1_openbmc_health.json`.
  2. **Run OpenBMC API Autotests (PyTest)** (`tests/test_redfish_api.py`) → артефакты `stage2_pytest_results.xml`, `stage2_pytest_report.html`, `stage2_pytest_console.log`.
  3. **Run OpenBMC WebUI Tests** (`tests/test_webui.py`) → артефакты `stage3_webui_results.xml`, `stage3_webui_report.html`, `stage3_webui_console.log`.
  4. **Run OpenBMC Load Testing (Locust)** (`tests/locustfile.py`) → артефакты `stage4_locust_report.html`, `stage4_locust_stats.csv`, `stage4_locust_console.log`.
- `scripts/mock_openbmc.py` — эмулятор OpenBMC (Redfish API + WebUI), используемый автоматически при отсутствии смонтированного QEMU-образа.

## Быстрый запуск Jenkins в Docker

```bash
cd /home/aquanp/Документы/TPO_Labs/lab7
docker compose up -d --build
```

После запуска (~30–40 секунд):
1. Открыть `http://localhost:8080`.
2. Войти с учетными данными `admin` / `admin123`.
3. Открыть задачу **OpenBMC-CI-CD-Pipeline** и нажать **Build Now**.
4. По завершении сборки открыть **Build Artifacts** и **Test Result** для просмотра отчетов всех 4 этапов.

Остановка контейнера:
```bash
docker compose down
```
