import asyncio
import time
from datetime import datetime, timezone
from app.config import CHECK_TIMEOUT

async def check_tcp(host, port):
    started = time.perf_counter()
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=CHECK_TIMEOUT
        )
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return {
            "online": True, "host": host, "port": port,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "message": "TCP connection successful"
        }
    except Exception as exc:
        return {
            "online": False, "host": host, "port": port,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "message": f"{type(exc).__name__}: {exc}"
        }
