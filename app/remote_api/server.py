"""Remote HTTP API để điều khiển CamouFlow từ xa.

Module này chỉ dùng standard library để tránh thêm dependency mới.
Chạy bằng lệnh: python -m app.remote_api.server
"""

from __future__ import annotations

import configparser
import json
import logging
import sys
import threading
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, Tuple

from app.services.scenario_engine import run_scenario
from app.storage.db import (
    CODE_ROOT,
    Scenario,
    db_get_accounts,
    db_get_scenario,
    db_get_scenario_path,
    db_get_scenarios,
    init_db,
)
from app.utils.gui_logging import PROFILE_FILTER, ProfileFormatter

LOGGER = logging.getLogger(__name__)

CONFIG_PATH = CODE_ROOT / "config.ini"
LOGS_DIR = CODE_ROOT / "logs"
APP_LOG_PATH = LOGS_DIR / "app.log"
REMOTE_LOG_FORMAT = "[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s"
REMOTE_API_SECTION = "remote_api"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
API_KEY_PLACEHOLDER = "ĐIỀN_API_KEY_CỦA_BẠN_VÀO_ĐÂY"
MAX_BODY_BYTES = 1024 * 1024


def setup_logging() -> None:
    """Thiết lập logging ra console và logs/app.log."""
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        if PROFILE_FILTER not in root_logger.filters:
            root_logger.addFilter(PROFILE_FILTER)

        formatter = ProfileFormatter(REMOTE_LOG_FORMAT)
        has_file_handler = any(
            isinstance(handler, logging.FileHandler) and Path(handler.baseFilename) == APP_LOG_PATH
            for handler in root_logger.handlers
        )
        if not has_file_handler:
            file_handler = logging.FileHandler(APP_LOG_PATH, encoding="utf-8")
            file_handler.setFormatter(formatter)
            file_handler.addFilter(PROFILE_FILTER)
            root_logger.addHandler(file_handler)

        has_stream_handler = any(
            isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler)
            for handler in root_logger.handlers
        )
        if not has_stream_handler:
            stream_handler = logging.StreamHandler()
            stream_handler.setFormatter(formatter)
            stream_handler.addFilter(PROFILE_FILTER)
            root_logger.addHandler(stream_handler)
    except Exception:
        logging.basicConfig(level=logging.INFO, format=REMOTE_LOG_FORMAT)
        LOGGER.exception("Không thể thiết lập logging đầy đủ")


def load_remote_api_config(config_path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Đọc cấu hình Remote API từ config.ini với fallback an toàn."""
    parser = configparser.ConfigParser()
    if config_path.exists():
        parser.read(config_path, encoding="utf-8")

    enabled = parser.getboolean(REMOTE_API_SECTION, "enabled", fallback=False)
    host = parser.get(REMOTE_API_SECTION, "host", fallback=DEFAULT_HOST).strip() or DEFAULT_HOST
    port = parser.getint(REMOTE_API_SECTION, "port", fallback=DEFAULT_PORT)
    api_key = parser.get(REMOTE_API_SECTION, "api_key", fallback="").strip()

    return {
        "enabled": enabled,
        "host": host,
        "port": port,
        "api_key": api_key,
    }


def _safe_account_payload(account: Dict[str, Any]) -> Dict[str, Any]:
    """Ẩn thông tin nhạy cảm trước khi trả profile qua API."""
    hidden_keys = {"proxy_password", "password", "token", "api_key", "secret"}
    output: Dict[str, Any] = {}
    for key, value in account.items():
        if str(key).lower() in hidden_keys:
            output[str(key)] = "***"
        else:
            output[str(key)] = value
    return output


def _scenario_to_dict(scenario: Scenario) -> Dict[str, Any]:
    """Chuyển Scenario sang dict gọn cho response JSON."""
    return {
        "name": scenario.name,
        "description": scenario.description or "",
        "steps": len(scenario.steps or []),
    }


def _json_response(handler: BaseHTTPRequestHandler, status: HTTPStatus, payload: Dict[str, Any]) -> None:
    """Gửi JSON response UTF-8."""
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(int(status))
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class RemoteApiHandler(BaseHTTPRequestHandler):
    """HTTP handler cho các endpoint điều khiển từ xa."""

    server_version = "CamouFlowRemoteAPI/1.0"
    routes_get: Dict[str, Callable[["RemoteApiHandler"], None]] = {}
    routes_post: Dict[str, Callable[["RemoteApiHandler"], None]] = {}

    def log_message(self, fmt: str, *args: Any) -> None:
        """Ghi access log qua logging thay vì stderr thô."""
        LOGGER.info("Remote API: " + fmt, *args)

    def do_GET(self) -> None:  # noqa: N802
        """Xử lý GET request."""
        self._dispatch(self.routes_get)

    def do_POST(self) -> None:  # noqa: N802
        """Xử lý POST request."""
        self._dispatch(self.routes_post)

    def _dispatch(self, routes: Dict[str, Callable[["RemoteApiHandler"], None]]) -> None:
        """Điều hướng request và trả lỗi có cấu trúc khi exception."""
        try:
            path = self.path.split("?", 1)[0].rstrip("/") or "/"
            handler = routes.get(path)
            if handler is None:
                _json_response(self, HTTPStatus.NOT_FOUND, {"ok": False, "error": "Endpoint không tồn tại"})
                return
            if path != "/health" and not self._is_authorized():
                _json_response(self, HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sai hoặc thiếu X-Api-Key"})
                return
            handler(self)
        except Exception as exc:
            LOGGER.error("Remote API request failed: %s\n%s", exc, traceback.format_exc())
            _json_response(self, HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})

    def _is_authorized(self) -> bool:
        """Kiểm tra X-Api-Key nếu config có api_key hợp lệ."""
        api_key = str(getattr(self.server, "api_key", "") or "").strip()
        if not api_key or api_key == API_KEY_PLACEHOLDER:
            return True
        return self.headers.get("X-Api-Key", "").strip() == api_key

    def _read_json_body(self) -> Dict[str, Any]:
        """Đọc JSON body với giới hạn dung lượng."""
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ValueError("Content-Length không hợp lệ") from exc
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValueError("Request body quá lớn")
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("JSON body không hợp lệ") from exc
        if not isinstance(payload, dict):
            raise ValueError("JSON body phải là object")
        return payload


def handle_health(handler: RemoteApiHandler) -> None:
    """Trả trạng thái API."""
    _json_response(handler, HTTPStatus.OK, {"ok": True, "service": "CamouFlow Remote API"})


def handle_profiles(handler: RemoteApiHandler) -> None:
    """Trả danh sách profile đã ẩn secret."""
    accounts = [_safe_account_payload(account) for account in db_get_accounts()]
    _json_response(handler, HTTPStatus.OK, {"ok": True, "profiles": accounts})


def handle_scenarios(handler: RemoteApiHandler) -> None:
    """Trả danh sách scenario."""
    scenarios = [_scenario_to_dict(scenario) for scenario in db_get_scenarios()]
    _json_response(handler, HTTPStatus.OK, {"ok": True, "scenarios": scenarios})


def handle_run_scenario(handler: RemoteApiHandler) -> None:
    """Chạy scenario cho profile được chỉ định."""
    payload = handler._read_json_body()
    profile_name = str(payload.get("profile") or payload.get("profile_name") or "").strip()
    scenario_name = str(payload.get("scenario") or payload.get("scenario_name") or "").strip()
    max_accounts = _positive_int(payload.get("max_accounts"), default=1)

    if not profile_name:
        _json_response(handler, HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Thiếu profile"})
        return
    if not scenario_name:
        _json_response(handler, HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Thiếu scenario"})
        return

    accounts = [account for account in db_get_accounts() if str(account.get("name") or "") == profile_name]
    scenario = db_get_scenario(scenario_name)
    if not accounts:
        _json_response(handler, HTTPStatus.NOT_FOUND, {"ok": False, "error": "Profile không tồn tại"})
        return
    if scenario is None:
        _json_response(handler, HTTPStatus.NOT_FOUND, {"ok": False, "error": "Scenario không tồn tại"})
        return

    def worker() -> None:
        try:
            LOGGER.info("Remote API running scenario %s for %s", scenario.name, profile_name)
            processed = run_scenario(
                accounts,
                scenario,
                max_accounts=max_accounts,
                scenario_path=db_get_scenario_path(scenario.name),
            )
            LOGGER.info("Remote API scenario finished: %s profile(s)", len(processed))
        except Exception:
            LOGGER.error("Remote API scenario worker failed\n%s", traceback.format_exc())

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    _json_response(
        handler,
        HTTPStatus.ACCEPTED,
        {"ok": True, "message": "Scenario đã được đưa vào hàng chạy", "profile": profile_name, "scenario": scenario_name},
    )


def _positive_int(value: Any, default: int) -> int:
    """Ép kiểu số nguyên dương với fallback."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def build_server(config: Dict[str, Any]) -> ThreadingHTTPServer:
    """Tạo ThreadingHTTPServer với routes và api_key."""
    RemoteApiHandler.routes_get = {
        "/health": handle_health,
        "/profiles": handle_profiles,
        "/scenarios": handle_scenarios,
    }
    RemoteApiHandler.routes_post = {
        "/scenario/run": handle_run_scenario,
    }
    address: Tuple[str, int] = (str(config["host"]), int(config["port"]))
    server = ThreadingHTTPServer(address, RemoteApiHandler)
    server.api_key = str(config.get("api_key") or "")
    return server


def main() -> None:
    """Entry point cho Remote API server."""
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stderr is not None:
        sys.stderr.reconfigure(encoding="utf-8")
    setup_logging()
    LOGGER.info("Remote API starting with Python %s on %s", sys.version.split()[0], sys.platform)
    init_db()
    config = load_remote_api_config()
    if not bool(config.get("enabled")):
        LOGGER.warning("Remote API đang tắt trong config.ini: [remote_api] enabled = false")
        print("Remote API dang tat. Hay doi [remote_api] enabled = true trong config.ini")
        return

    server = build_server(config)
    host, port = server.server_address[:2]
    LOGGER.info("Remote API listening on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Remote API stopped by user")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()