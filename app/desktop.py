"""Native desktop shell for ServerEtcher Control Center.

The FastAPI service remains bound to loopback only. pywebview displays it in
an application window instead of opening the user's default browser.
"""
from __future__ import annotations

import socket
import threading
import time

import uvicorn
import webview

from .config import settings
from .main import app


def _wait_for_server(host: str, port: int, timeout: float = 25.0) -> None:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError as exc:
            last_error = exc
            time.sleep(0.2)
    raise RuntimeError(
        f"سرور داخلی روی {host}:{port} در زمان مناسب آماده نشد. "
        f"ممکن است پورت اشغال باشد. جزئیات: {last_error}"
    )


def run_desktop() -> None:
    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    server_thread = threading.Thread(
        target=server.run,
        name="ServerEtcher-Local-API",
        daemon=True,
    )
    server_thread.start()

    try:
        _wait_for_server(settings.host, settings.port)
        window = webview.create_window(
            title=f"{settings.name}  |  v{settings.version}",
            url=f"http://{settings.host}:{settings.port}/",
            width=1500,
            height=960,
            min_size=(1100, 720),
            background_color="#090b12",
            text_select=True,
        )

        def shutdown(*_args) -> None:
            server.should_exit = True

        window.events.closed += shutdown
        webview.start(debug=False)
    finally:
        server.should_exit = True
        server_thread.join(timeout=8)
