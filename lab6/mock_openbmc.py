#!/usr/bin/env python3
"""
Эмулятор OpenBMC Redfish API для локального нагрузочного тестирования (Locust).
Поддерживает HTTP Basic Auth (root:0penBmc) и основные Redfish-эндпоинты.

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

SYSTEM_STATE = {
    "PowerState": "On",
    "cpu_temp": 44.2,
    "active_requests": 0,
}
STATE_LOCK = threading.Lock()

EXPECTED_AUTH = "Basic " + base64.b64encode(b"root:0penBmc").decode("ascii")


class MockOpenBMCHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_json(self, status_code, data, headers=None):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if headers:
            for k, v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _check_auth(self):
        auth_header = self.headers.get("Authorization", "")
        token_header = self.headers.get("X-Auth-Token", "")
        if auth_header == EXPECTED_AUTH or token_header == "mock-x-auth-token-xyz123":
            return True
        self._send_json(
            401,
            {"error": {"code": "Base.1.8.1.GeneralError", "message": "Unauthorized"}},
            headers={"WWW-Authenticate": 'Basic realm="OpenBMC Redfish"'},
        )
        return False

    def _simulate_bmc_latency(self):
        """Имитация времени обработки контроллером OpenBMC с ростом задержки под нагрузкой."""
        with STATE_LOCK:
            SYSTEM_STATE["active_requests"] += 1
            concurrency = SYSTEM_STATE["active_requests"]

        # Базовая задержка BMC ~15-35 мс + деградация при высокой конкурентности
        base_delay = random.uniform(0.015, 0.035)
        contention_delay = max(0, concurrency - 8) * random.uniform(0.008, 0.018)
        time.sleep(base_delay + contention_delay)

        with STATE_LOCK:
            SYSTEM_STATE["active_requests"] -= 1

    def do_GET(self):
        path = self.path.split("?")[0]
        self._simulate_bmc_latency()

        # Корневой сервис Redfish доступен без аутентификации или с ней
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

        if not self._check_auth():
            return

        if path == "/redfish/v1/Systems":
            self._send_json(
                200,
                {
                    "@odata.id": "/redfish/v1/Systems",
                    "Name": "Computer System Collection",
                    "Members": [{"@odata.id": "/redfish/v1/Systems/system"}],
                    "Members@odata.count": 1,
                },
            )
        elif path == "/redfish/v1/Systems/system":
            self._send_json(
                200,
                {
                    "@odata.id": "/redfish/v1/Systems/system",
                    "@odata.type": "#ComputerSystem.v1_16_0.ComputerSystem",
                    "Id": "system",
                    "Name": "OpenBMC System",
                    "SystemType": "Physical",
                    "Manufacturer": "OpenBMC",
                    "Model": "Romulus (QEMU/Mock)",
                    "PowerState": SYSTEM_STATE["PowerState"],
                    "Status": {
                        "State": "Enabled",
                        "Health": "OK",
                    },
                    "ProcessorSummary": {
                        "Count": 2,
                        "Status": {"State": "Enabled", "Health": "OK"},
                    },
                    "MemorySummary": {
                        "TotalSystemMemoryGiB": 16,
                        "Status": {"State": "Enabled", "Health": "OK"},
                    },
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
                            "ReadingCelsius": round(SYSTEM_STATE["cpu_temp"] + random.uniform(-0.5, 0.5), 1),
                            "UpperThresholdNonCritical": 75.0,
                            "UpperThresholdCritical": 85.0,
                            "Status": {"State": "Enabled", "Health": "OK"},
                        }
                    ],
                },
            )
        else:
            self._send_json(404, {"error": "Not Found"})

    def log_message(self, format, *args):
        pass


def run_mock_server(port=8000):
    ThreadingHTTPServer.allow_reuse_address = True
    server_address = ("127.0.0.1", port)
    httpd = ThreadingHTTPServer(server_address, MockOpenBMCHandler)
    print(f"Mock OpenBMC Redfish server running on http://127.0.0.1:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    run_mock_server(port)
