"""
Лабораторная работа № 6.
Разработка сценария нагрузочного тестирования с использованием Locust.
Вариант № 16 (OpenBMC).

Скрипт содержит два класса виртуальных пользователей:
1. OpenBMCUser — тестирование OpenBMC Redfish API:
   - получение информации о системе (/redfish/v1/Systems/system);
   - проверка состояния питания (PowerState).
2. PublicAPIUser — тестирование публичных API:
   - получение списка постов с JSONPlaceholder (/posts);
   - получение прогноза погоды с wttr.in (https://wttr.in/Novosibirsk?format=j1).
"""

import os
import urllib3
from locust import HttpUser, between, task

# Отключаем предупреждения для самоподписанных TLS-сертификатов OpenBMC
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OPENBMC_HOST = os.getenv("OPENBMC_HOST", "http://127.0.0.1:8000")
OPENBMC_USER = os.getenv("OPENBMC_USER", "root")
OPENBMC_PASSWORD = os.getenv("OPENBMC_PASSWORD", "0penBmc")
PUBLIC_JSONPLACEHOLDER_HOST = "https://jsonplaceholder.typicode.com"
WTTR_URL = "https://wttr.in/Novosibirsk?format=j1"


class OpenBMCUser(HttpUser):
    """Класс нагрузки для тестирования OpenBMC Redfish API."""

    host = OPENBMC_HOST
    wait_time = between(0.5, 1.5)
    weight = 2

    def on_start(self):
        self.client.verify = False
        self.auth = (OPENBMC_USER, OPENBMC_PASSWORD)

    @task(2)
    def get_system_info(self):
        """Запрос на получение общей информации о системе (/redfish/v1/Systems/system)."""
        with self.client.get(
            "/redfish/v1/Systems/system",
            auth=self.auth,
            name="OpenBMC: GET /redfish/v1/Systems/system",
            timeout=10,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Ожидался статус 200, получен {response.status_code}")
                return
            try:
                data = response.json()
            except ValueError as exc:
                response.failure(f"Некорректный JSON от OpenBMC: {exc}")
                return

            if data.get("Id") != "system" or "Status" not in data:
                response.failure("Отсутствуют обязательные поля информации о системе")
            else:
                response.success()

    @task(2)
    def get_power_state(self):
        """Запрос и валидация состояния питания (PowerState) системы OpenBMC."""
        with self.client.get(
            "/redfish/v1/Systems/system",
            auth=self.auth,
            name="OpenBMC: GET PowerState",
            timeout=10,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Ожидался статус 200, получен {response.status_code}")
                return
            try:
                data = response.json()
            except ValueError as exc:
                response.failure(f"Некорректный JSON при проверке PowerState: {exc}")
                return

            power_state = data.get("PowerState")
            if power_state not in ("On", "Off", "PoweringOn", "PoweringOff"):
                response.failure(f"Недопустимое значение PowerState: {power_state!r}")
            else:
                response.success()


class PublicAPIUser(HttpUser):
    """Класс нагрузки для тестирования открытых публичных API."""

    host = PUBLIC_JSONPLACEHOLDER_HOST
    wait_time = between(0.5, 1.5)
    weight = 1

    @task(2)
    def get_jsonplaceholder_posts(self):
        """Запрос списка постов с JSONPlaceholder (/posts)."""
        with self.client.get(
            "/posts",
            name="JSONPlaceholder: GET /posts",
            timeout=10,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"Ожидался статус 200, получен {response.status_code}")
                return
            try:
                posts = response.json()
            except ValueError as exc:
                response.failure(f"Некорректный JSON от JSONPlaceholder: {exc}")
                return

            if not isinstance(posts, list) or len(posts) == 0:
                response.failure("Пустой или некорректный список постов")
            else:
                response.success()

    @task(1)
    def get_weather_novosibirsk(self):
        """Запрос прогноза погоды в Новосибирске с wttr.in."""
        with self.client.get(
            WTTR_URL,
            name="wttr.in: GET Novosibirsk?format=j1",
            timeout=10,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"wttr.in вернул статус {response.status_code}")
                return
            try:
                weather = response.json()
            except ValueError as exc:
                response.failure(f"Некорректный JSON от wttr.in: {exc}")
                return

            if "current_condition" not in weather:
                response.failure("В ответе wttr.in отсутствует поле current_condition")
            else:
                response.success()
