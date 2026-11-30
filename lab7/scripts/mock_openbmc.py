#!/usr/bin/env python3
"""
Эмулятор OpenBMC (Redfish API + WebUI) для CI/CD Pipeline в Jenkins.
Поддерживает HTTP Basic Auth (root:0penBmc), сессионную аутентификацию Redfish,
управление питанием, температурные сенсоры и веб-интерфейс OpenBMC WebUI.

Запуск:
    python3 mock_openbmc.py [порт, по умолчанию 8000]
"""

import base64
import json
import random
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

SYSTEM_STATE = {
    "PowerState": "Off",
    "cpu_temp": 43.5,
    "valid_tokens": set(),
    "active_requests": 0,
}
STATE_LOCK = threading.Lock()
EXPECTED_AUTH = "Basic " + base64.b64encode(b"root:0penBmc").decode("ascii")


class MockOpenBMCHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_bytes(self, status_code, body, content_type="application/json", headers=None):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, status_code, data, headers=None):
        body = json.dumps(data).encode("utf-8")
        self._send_bytes(status_code, body, "application/json; charset=utf-8", headers)

    def _send_html(self, status_code, html, headers=None):
        body = html.encode("utf-8")
        self._send_bytes(status_code, body, "text/html; charset=utf-8", headers)

    def _is_authenticated(self):
        auth_header = self.headers.get("Authorization", "")
        token_header = self.headers.get("X-Auth-Token", "")
        cookie_header = self.headers.get("Cookie", "")
        return (
            auth_header == EXPECTED_AUTH
            or token_header in SYSTEM_STATE["valid_tokens"]
            or "SESSION=openbmc-webui-session" in cookie_header
        )

    def _require_auth(self):
        if self._is_authenticated():
            return True
        self._send_json(
            401,
            {"error": {"code": "Base.1.8.1.GeneralError", "message": "Unauthorized"}},
            headers={"WWW-Authenticate": 'Basic realm="OpenBMC Redfish"'},
        )
        return False

    def _render_login_page(self, error_msg=""):
        err_html = f'<div class="alert-error">{error_msg}</div>' if error_msg else ""
        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>OpenBMC WebUI - Login</title></head>
<body>
  <header><h1>OpenBMC WebUI</h1></header>
  <main>
    {err_html}
    <form id="login-form" method="POST" action="/webui/login">
      <label for="username">Username</label>
      <input id="username" name="username" type="text" required />
      <label for="password">Password</label>
      <input id="password" name="password" type="password" required />
      <button id="login-submit" type="submit">Log in</button>
    </form>
  </main>
</body>
</html>"""

    def _render_dashboard_page(self):
        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>OpenBMC WebUI - Overview</title></head>
<body>
  <header>
    <h1>OpenBMC WebUI</h1>
    <nav id="main-nav">
      <a href="/webui/overview">Overview</a>
      <a href="/webui/power">Server power operations</a>
      <a href="/webui/sensors">Sensors</a>
    </nav>
  </header>
  <main id="dashboard">
    <section id="system-info">
      <h2>Server Information</h2>
      <p id="system-name">OpenBMC System</p>
      <p id="system-health">Health: OK</p>
    </section>
    <section id="power-panel">
      <h2>Power Status</h2>
      <span id="power-state">{SYSTEM_STATE["PowerState"]}</span>
      <form id="power-form" method="POST" action="/webui/power">
        <button name="action" value="On" type="submit">Power On</button>
        <button name="action" value="ForceOff" type="submit">Power Off</button>
      </form>
    </section>
    <section id="thermal-panel">
      <h2>Thermal Sensors</h2>
      <span id="cpu-temp">{SYSTEM_STATE["cpu_temp"]} C</span>
    </section>
  </main>
</body>
</html>"""

    def do_GET(self):
        path = self.path.split("?")[0]

        # WebUI endpoints
        if path in ("/", "/login", "/webui/login"):
            self._send_html(200, self._render_login_page())
            return

        if path in ("/webui/overview", "/webui/power", "/webui/sensors"):
            if not self._is_authenticated():
                self._send_html(401, self._render_login_page("Authentication required"))
                return
            self._send_html(200, self._render_dashboard_page())
            return

        # Redfish root
        if path in ("/redfish", "/redfish/v1", "/redfish/v1/"):
            self._send_json(
                200,
                {
                    "@odata.id": "/redfish/v1",
                    "@odata.type": "#ServiceRoot.v1_11_0.ServiceRoot",
                    "Id": "RootService",
                    "Name": "Root Service",
                    "RedfishVersion": "1.11.0",
                    "Systems": {"@odata.id": "/redfish/v1/Systems"},
                    "Chassis": {"@odata.id": "/redfish/v1/Chassis"},
                    "SessionService": {"@odata.id": "/redfish/v1/SessionService"},
                },
            )
            return

        if not self._require_auth():
            return

        # Slight realistic latency for load tests
        with STATE_LOCK:
            SYSTEM_STATE["active_requests"] += 1
            concurrency = SYSTEM_STATE["active_requests"]
        time.sleep(random.uniform(0.005, 0.015) + max(0, concurrency - 10) * 0.004)
        with STATE_LOCK:
            SYSTEM_STATE["active_requests"] -= 1

        if path == "/redfish/v1/Systems/system":
            self._send_json(
                200,
                {
                    "@odata.id": "/redfish/v1/Systems/system",
                    "@odata.type": "#ComputerSystem.v1_16_0.ComputerSystem",
                    "Id": "system",
                    "Name": "OpenBMC System",
                    "Model": "Romulus (OpenBMC CI)",
                    "PowerState": SYSTEM_STATE["PowerState"],
                    "Status": {"State": "Enabled", "Health": "OK"},
                    "Actions": {
                        "#ComputerSystem.Reset": {
                            "target": "/redfish/v1/Systems/system/Actions/ComputerSystem.Reset",
                            "ResetType@Redfish.AllowableValues": [
                                "On",
                                "ForceOff",
                                "GracefulShutdown",
                                "ForceRestart",
                            ],
                        }
                    },
                },
            )
        elif path in ("/redfish/v1/Chassis/chassis/Thermal", "/redfish/v1/Chassis/system/Thermal"):
            self._send_json(
                200,
                {
                    "@odata.id": path,
                    "Id": "Thermal",
                    "Name": "Thermal Subsystem",
                    "Temperatures": [
                        {
                            "MemberId": "cpu0_temp",
                            "Name": "CPU 0 Temperature",
                            "ReadingCelsius": SYSTEM_STATE["cpu_temp"],
                            "UpperThresholdNonCritical": 75.0,
                            "UpperThresholdCritical": 85.0,
                            "Status": {"State": "Enabled", "Health": "OK"},
                        }
                    ],
                },
            )
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else ""

        # WebUI Login
        if path == "/webui/login":
            form = parse_qs(raw_body)
            username = form.get("username", [""])[0]
            password = form.get("password", [""])[0]
            if username == "root" and password == "0penBmc":
                self._send_html(
                    200,
                    self._render_dashboard_page(),
                    headers={"Set-Cookie": "SESSION=openbmc-webui-session; Path=/"},
                )
            else:
                self._send_html(401, self._render_login_page("Invalid username or password"))
            return

        # WebUI Power Control
        if path == "/webui/power":
            if not self._is_authenticated():
                self._send_html(401, self._render_login_page("Authentication required"))
                return
            form = parse_qs(raw_body)
            action = form.get("action", [""])[0]
            if action == "On":
                SYSTEM_STATE["PowerState"] = "On"
            elif action in ("ForceOff", "GracefulShutdown"):
                SYSTEM_STATE["PowerState"] = "Off"
            self._send_html(200, self._render_dashboard_page())
            return

        try:
            payload = json.loads(raw_body) if raw_body else {}
        except ValueError:
            payload = {}

        # Redfish Session Auth
        if path == "/redfish/v1/SessionService/Sessions":
            if payload.get("UserName") == "root" and payload.get("Password") == "0penBmc":
                token = "openbmc-ci-x-auth-token-16"
                SYSTEM_STATE["valid_tokens"].add(token)
                self._send_json(
                    201,
                    {
                        "@odata.id": "/redfish/v1/SessionService/Sessions/1",
                        "Id": "1",
                        "UserName": "root",
                        "Token": token,
                    },
                    headers={
                        "X-Auth-Token": token,
                        "Location": "/redfish/v1/SessionService/Sessions/1",
                    },
                )
            else:
                self._send_json(401, {"error": "Unauthorized"})
            return

        if not self._require_auth():
            return

        # Redfish Power Reset
        if path == "/redfish/v1/Systems/system/Actions/ComputerSystem.Reset":
            reset_type = payload.get("ResetType")
            if reset_type == "On":
                SYSTEM_STATE["PowerState"] = "On"
            elif reset_type in ("ForceOff", "GracefulShutdown"):
                SYSTEM_STATE["PowerState"] = "Off"
            self._send_json(
                202,
                {
                    "@odata.type": "#Task.v1_4_3.Task",
                    "Id": "1",
                    "TaskState": "Completed",
                    "TaskStatus": "OK",
                },
            )
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_DELETE(self):
        path = self.path.split("?")[0]
        if path.startswith("/redfish/v1/SessionService/Sessions/"):
            self.send_response(204)
            self.end_headers()
        else:
            self._send_json(404, {"error": "Not Found"})

    def log_message(self, format, *args):
        pass


def run_server(port=8000):
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer(("127.0.0.1", port), MockOpenBMCHandler)
    print(f"[OpenBMC] Server listening on http://127.0.0.1:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    run_server(port)
