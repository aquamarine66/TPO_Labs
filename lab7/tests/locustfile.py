"""
Stage 4: Сценарий нагрузочного тестирования OpenBMC (Locust) для Jenkins CI/CD Pipeline.
"""

import os
import urllib3
from locust import HttpUser, between, task

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OPENBMC_HOST = os.getenv("OPENBMC_HOST", "http://127.0.0.1:8000")
OPENBMC_USER = os.getenv("OPENBMC_USER", "root")
OPENBMC_PASSWORD = os.getenv("OPENBMC_PASSWORD", "0penBmc")


class OpenBMCCILoadUser(HttpUser):
    host = OPENBMC_HOST
    wait_time = between(0.2, 0.6)

    def on_start(self):
        self.client.verify = False
        self.auth = (OPENBMC_USER, OPENBMC_PASSWORD)

    @task(3)
    def get_system_info(self):
        with self.client.get(
            "/redfish/v1/Systems/system",
            auth=self.auth,
            name="OpenBMC: GET /redfish/v1/Systems/system",
            timeout=10,
            catch_response=True,
        ) as resp:
            if resp.status_code == 200 and resp.json().get("Id") == "system":
                resp.success()
            else:
                resp.failure(f"Unexpected response: {resp.status_code}")

    @task(2)
    def get_power_state(self):
        with self.client.get(
            "/redfish/v1/Systems/system",
            auth=self.auth,
            name="OpenBMC: GET PowerState",
            timeout=10,
            catch_response=True,
        ) as resp:
            if resp.status_code == 200 and resp.json().get("PowerState") in ("On", "Off"):
                resp.success()
            else:
                resp.failure(f"Invalid PowerState response: {resp.status_code}")

    @task(2)
    def get_thermal(self):
        with self.client.get(
            "/redfish/v1/Chassis/chassis/Thermal",
            auth=self.auth,
            name="OpenBMC: GET Thermal",
            timeout=10,
            catch_response=True,
        ) as resp:
            if resp.status_code == 200 and "Temperatures" in resp.json():
                resp.success()
            else:
                resp.failure(f"Thermal error: {resp.status_code}")

    @task(1)
    def get_webui_home(self):
        with self.client.get(
            "/",
            name="OpenBMC WebUI: GET /",
            timeout=10,
            catch_response=True,
        ) as resp:
            if resp.status_code == 200 and "OpenBMC WebUI" in resp.text:
                resp.success()
            else:
                resp.failure(f"WebUI error: {resp.status_code}")
