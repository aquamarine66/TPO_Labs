"""
Stage 2: Автотесты OpenBMC Redfish API (PyTest).
Проверяют доступность корневого сервиса, сессионную аутентификацию,
информацию о системе, управление питанием и температурные датчики CPU.
"""

import os
import pytest
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OPENBMC_HOST = os.getenv("OPENBMC_HOST", "http://127.0.0.1:8000").rstrip("/")
OPENBMC_USER = os.getenv("OPENBMC_USER", "root")
OPENBMC_PASSWORD = os.getenv("OPENBMC_PASSWORD", "0penBmc")


@pytest.fixture(scope="module")
def auth_session():
    session = requests.Session()
    session.verify = False
    resp = session.post(
        f"{OPENBMC_HOST}/redfish/v1/SessionService/Sessions",
        json={"UserName": OPENBMC_USER, "Password": OPENBMC_PASSWORD},
        timeout=10,
    )
    assert resp.status_code in (200, 201), f"Auth failed: {resp.status_code} {resp.text}"
    token = resp.headers.get("X-Auth-Token") or resp.json().get("Token")
    assert token, "X-Auth-Token missing in response"
    session.headers.update({"X-Auth-Token": token})
    location = resp.headers.get("Location")

    yield session

    if location:
        session.delete(f"{OPENBMC_HOST}{location}", timeout=5)
    session.close()


def test_redfish_service_root():
    resp = requests.get(f"{OPENBMC_HOST}/redfish/v1/", verify=False, timeout=10)
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("Id") == "RootService"
    assert "Systems" in data


def test_session_authentication(auth_session):
    assert "X-Auth-Token" in auth_session.headers
    assert len(auth_session.headers["X-Auth-Token"]) > 5


def test_system_info(auth_session):
    resp = auth_session.get(f"{OPENBMC_HOST}/redfish/v1/Systems/system", timeout=10)
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("Id") == "system"
    assert "PowerState" in data
    assert data.get("Status", {}).get("Health") == "OK"


def test_power_management_on(auth_session):
    reset_resp = auth_session.post(
        f"{OPENBMC_HOST}/redfish/v1/Systems/system/Actions/ComputerSystem.Reset",
        json={"ResetType": "On"},
        timeout=10,
    )
    assert reset_resp.status_code in (200, 202, 204)

    sys_resp = auth_session.get(f"{OPENBMC_HOST}/redfish/v1/Systems/system", timeout=10)
    assert sys_resp.status_code == 200
    assert sys_resp.json().get("PowerState") == "On"


def test_cpu_thermal_sensor(auth_session):
    resp = auth_session.get(f"{OPENBMC_HOST}/redfish/v1/Chassis/chassis/Thermal", timeout=10)
    assert resp.status_code == 200
    temps = resp.json().get("Temperatures", [])
    assert len(temps) > 0, "No temperature sensors returned"
    cpu_sensor = temps[0]
    reading = cpu_sensor["ReadingCelsius"]
    critical = cpu_sensor["UpperThresholdCritical"]
    assert 0.0 < reading < critical, f"CPU temperature {reading}C exceeds critical {critical}C"
    assert cpu_sensor["Status"]["Health"] == "OK"
