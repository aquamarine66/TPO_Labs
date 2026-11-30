"""
Stage 3: WebUI тесты OpenBMC.
Проверяют загрузку веб-интерфейса OpenBMC, форму авторизации,
защиту от неавторизованного доступа, отображение дашборда и управление питанием.
"""

import os
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

OPENBMC_HOST = os.getenv("OPENBMC_HOST", "http://127.0.0.1:8000").rstrip("/")
OPENBMC_USER = os.getenv("OPENBMC_USER", "root")
OPENBMC_PASSWORD = os.getenv("OPENBMC_PASSWORD", "0penBmc")


def test_webui_login_page_loads():
    resp = requests.get(f"{OPENBMC_HOST}/", verify=False, timeout=10)
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("Content-Type", "")
    assert "OpenBMC WebUI" in resp.text
    assert 'id="login-form"' in resp.text
    assert 'name="username"' in resp.text
    assert 'name="password"' in resp.text


def test_webui_rejects_unauthenticated_dashboard():
    resp = requests.get(f"{OPENBMC_HOST}/webui/overview", verify=False, timeout=10)
    assert resp.status_code == 401
    assert "Authentication required" in resp.text


def test_webui_rejects_invalid_credentials():
    resp = requests.post(
        f"{OPENBMC_HOST}/webui/login",
        data={"username": "root", "password": "wrong_password"},
        verify=False,
        timeout=10,
    )
    assert resp.status_code == 401
    assert "Invalid username or password" in resp.text


def test_webui_login_and_dashboard_elements():
    session = requests.Session()
    session.verify = False
    resp = session.post(
        f"{OPENBMC_HOST}/webui/login",
        data={"username": OPENBMC_USER, "password": OPENBMC_PASSWORD},
        timeout=10,
    )
    assert resp.status_code == 200
    assert "OpenBMC WebUI - Overview" in resp.text
    assert 'id="dashboard"' in resp.text
    assert "OpenBMC System" in resp.text
    assert "Health: OK" in resp.text
    assert 'id="power-state"' in resp.text
    assert 'id="cpu-temp"' in resp.text
    session.close()


def test_webui_power_control_toggle():
    session = requests.Session()
    session.verify = False
    login_resp = session.post(
        f"{OPENBMC_HOST}/webui/login",
        data={"username": OPENBMC_USER, "password": OPENBMC_PASSWORD},
        timeout=10,
    )
    assert login_resp.status_code == 200

    off_resp = session.post(f"{OPENBMC_HOST}/webui/power", data={"action": "ForceOff"}, timeout=10)
    assert off_resp.status_code == 200
    assert '<span id="power-state">Off</span>' in off_resp.text

    on_resp = session.post(f"{OPENBMC_HOST}/webui/power", data={"action": "On"}, timeout=10)
    assert on_resp.status_code == 200
    assert '<span id="power-state">On</span>' in on_resp.text
    session.close()
