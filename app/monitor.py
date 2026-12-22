import asyncio
import ipaddress
import platform
import re
import socket
import subprocess
import time
from datetime import datetime, timezone

import httpx
import psutil

IP_SERVICES = ["https://api.ipify.org", "https://checkip.amazonaws.com"]


def now():
    return datetime.now(timezone.utc).isoformat()


async def public_ip():
    async with httpx.AsyncClient(timeout=4.5, follow_redirects=True) as client:
        for url in IP_SERVICES:
            try:
                response = await client.get(url, headers={"User-Agent": "ServerEtcher-Gateway/1.6"})
                response.raise_for_status()
                value = response.text.strip()
                parsed = ipaddress.ip_address(value)
                return {
                    "status": "online", "ip": str(parsed),
                    "ip_version": parsed.version, "source": url,
                    "checked_at": now(),
                }
            except (httpx.HTTPError, ValueError, OSError):
                continue
    return {"status": "unknown", "ip": None, "ip_version": None, "source": None, "checked_at": now()}


def tcp_check(host, port, timeout=1.5):
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return {"status": "online", "latency_ms": round((time.perf_counter() - started) * 1000, 2), "host": host, "port": port}
    except OSError as exc:
        return {"status": "offline", "latency_ms": None, "host": host, "port": port, "error": str(exc)}


def ping_check(host):
    system = platform.system().lower()
    cmd = ["ping", "-n", "1", "-w", "1800", host] if system == "windows" else ["ping", "-c", "1", "-W", "2", host]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        output = (p.stdout or "") + (p.stderr or "")
        patterns = [r"time[=<]([0-9.]+)\s*ms", r"Average = ([0-9.]+)ms"]
        for pattern in patterns:
            match = re.search(pattern, output, re.I)
            if match:
                return {"status": "online", "latency_ms": float(match.group(1)), "target": host}
        if p.returncode == 0:
            return {"status": "online", "latency_ms": None, "target": host, "note": "پاسخ دریافت شد؛ زمان قابل استخراج نبود"}
        return {"status": "unknown", "latency_ms": None, "target": host, "note": "Ping پاسخ نداد یا مسدود است"}
    except Exception as exc:
        return {"status": "unknown", "latency_ms": None, "target": host, "note": str(exc)}


def system_stats():
    vm = psutil.virtual_memory()
    disk_root = "C:\\" if platform.system() == "Windows" else "/"
    disk = psutil.disk_usage(disk_root)
    boot = psutil.boot_time()
    uptime_seconds = max(0, int(time.time() - boot))
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_percent": vm.percent,
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "boot_time": datetime.fromtimestamp(boot).astimezone().isoformat(),
        "uptime_seconds": uptime_seconds,
        "checked_at": now(),
    }


async def collect(settings):
    ip, ping = await asyncio.gather(public_ip(), asyncio.to_thread(ping_check, "1.1.1.1"))
    return {
        "checked_at": now(),
        "public_ip": ip,
        "internet_ping": ping,
        "minecraft": tcp_check(settings.paper_host, settings.paper_port),
        "website": tcp_check(settings.website_host, settings.website_port),
        "system": system_stats(),
        "gateway": {"status": "local_only", "message": "داشبورد فقط محلی است؛ تونل یا پراکسی عمومی فعال نیست"},
    }
