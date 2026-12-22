import platform
import socket

def system_info():
    info = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "hostname": socket.gethostname(),
        "psutil": False,
        "memory_percent": None,
        "memory_used": None,
        "memory_total": None,
        "cpu_percent": None,
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        info.update({
            "psutil": True,
            "memory_percent": vm.percent,
            "memory_used": round(vm.used / (1024**3), 2),
            "memory_total": round(vm.total / (1024**3), 2),
            "cpu_percent": psutil.cpu_percent(interval=0.1),
        })
    except Exception:
        pass
    return info
