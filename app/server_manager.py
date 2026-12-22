"""Local Minecraft server builder and process manager.

The dashboard is intentionally loopback-only. Public deployments are exported as
portable server folders for a managed host/VPS; this module never opens router ports
or creates inbound tunnels.
"""
from __future__ import annotations
import asyncio, base64, json, os, re, shutil, subprocess, sys, time, zipfile
from pathlib import Path
from typing import Optional
import httpx

def _user_data_dir():
    if os.name == "nt":
        root = Path(os.getenv("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    else:
        root = Path(os.getenv("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    new_path = root / "ServerEtcher" / "ControlCenter"
    legacy_path = root / "ViceCraft" / "ControlCenter"
    # Keep existing servers visible after rebranding; never move or delete user data.
    if legacy_path.exists() and not new_path.exists():
        path = legacy_path
    else:
        path = new_path
    path.mkdir(parents=True, exist_ok=True)
    return path

ROOT = Path(os.getenv("SERVERETCHER_SERVERS_DIR", str(_user_data_dir() / "servers"))).expanduser().resolve()
VERSIONS = ["1.8.8", "1.12.2", "1.16.5", "1.18.2", "1.19.4", "1.20.1", "1.20.4", "1.21.1", "1.21.4"]
PROCESSES: dict[str, subprocess.Popen] = {}
LOG_HANDLES: dict[str, object] = {}


def safe_name(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-_")[:40]
    if not value:
        raise ValueError("نام سرور معتبر نیست")
    return value


def server_path(name: str) -> Path:
    path = (ROOT / safe_name(name)).resolve()
    if ROOT not in path.parents:
        raise ValueError("مسیر سرور نامعتبر است")
    return path

async def create_server(name: str, version: str, ram_mb: int, mode: str):
    if version not in VERSIONS:
        raise ValueError("این نسخه در فهرست نسخه‌های پشتیبانی‌شده نیست")
    if mode not in {"local", "private", "home", "public"}:
        raise ValueError("حالت سرور نامعتبر است")
    if not 1024 <= ram_mb <= 8192:
        raise ValueError("RAM باید بین 1024 تا 8192 مگابایت باشد")
    path = server_path(name)
    if path.exists() and any(path.iterdir()):
        raise ValueError("پوشه‌ای با این نام و دارای فایل از قبل وجود دارد")
    path.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        meta_url = f"https://api.papermc.io/v2/projects/paper/versions/{version}"
        meta = await client.get(meta_url)
        meta.raise_for_status()
        builds = meta.json().get("builds", [])
        if not builds:
            raise ValueError("برای این نسخه build رسمی Paper پیدا نشد")
        build = builds[-1]
        info_url = f"https://api.papermc.io/v2/projects/paper/versions/{version}/builds/{build}"
        info = await client.get(info_url)
        info.raise_for_status()
        app_name = info.json()["downloads"]["application"]["name"]
        jar_url = f"https://api.papermc.io/v2/projects/paper/versions/{version}/builds/{build}/downloads/{app_name}"
        jar = await client.get(jar_url)
        jar.raise_for_status()
        (path / "paper.jar").write_bytes(jar.content)
    (path / "eula.txt").write_text("eula=false\n", encoding="utf-8")
    (path / "server.properties").write_text(
        "# ServerEtcher generated configuration\n"
        f"server-port=25565\nmax-players=20\nserver-name={safe_name(name)}\n"
        "online-mode=true\nwhite-list=true\nspawn-protection=16\nview-distance=6\n",
        encoding="utf-8")
    (path / "start.bat").write_text(
        "@echo off\r\ncd /d %~dp0\r\n"
        f"java -Xms512M -Xmx{ram_mb}M -jar paper.jar nogui\r\n"
        "pause\r\n", encoding="utf-8")
    (path / "start.sh").write_text(
        "#!/usr/bin/env bash\ncd \"$(dirname \"$0\")\"\n"
        f"java -Xms512M -Xmx{ram_mb}M -jar paper.jar nogui\n", encoding="utf-8")
    readme = f"""ServerEtcher Server: {name}\nMinecraft: {version}\nPaper build: {build}\n\nقبل از اجرا، متن EULA رسمی Minecraft را بخوانید و در صورت موافقت eula=false را به eula=true تغییر دهید.\nبرای اجرای ویندوز start.bat و برای Linux ./start.sh را اجرا کنید.\nحالت انتخاب‌شده در پنل: {mode}\n\nحالت Public فقط بستهٔ قابل‌انتقال برای بارگذاری روی هاست/VPS مدیریت‌شده تولید می‌کند؛ این برنامه شبکهٔ خانگی را در معرض اینترنت قرار نمی‌دهد.\n"""
    (path / "README-FA.txt").write_text(readme, encoding="utf-8")
    return {"name": safe_name(name), "server_name": safe_name(name), "version": version, "build": build, "path": str(path), "mode": mode,
            "eula_required": True, "jar": "paper.jar"}


def list_servers():
    ROOT.mkdir(parents=True, exist_ok=True)
    result = []
    for p in sorted(ROOT.iterdir()):
        if p.is_dir() and (p / "paper.jar").exists():
            eula = (p / "eula.txt").read_text(errors="ignore") if (p / "eula.txt").exists() else ""
            proc = PROCESSES.get(p.name)
            result.append({"name": p.name, "path": str(p), "eula_accepted": "eula=true" in eula.lower(),
                           "running": bool(proc and proc.poll() is None), "has_jar": True})
    return result


def server_status(name: str):
    p = server_path(name)
    proc = PROCESSES.get(p.name)
    running = bool(proc and proc.poll() is None)
    log = p / "logs" / "latest.log"
    tail = ""
    if log.exists():
        try: tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-100:])
        except OSError: pass
    return {"name": p.name, "running": running, "pid": proc.pid if running else None,
            "eula_accepted": (p / "eula.txt").exists() and "eula=true" in (p / "eula.txt").read_text(errors="ignore").lower(),
            "log": tail}


def start_server(name: str):
    p = server_path(name)
    if not (p / "paper.jar").exists(): raise ValueError("paper.jar پیدا نشد")
    eula = p / "eula.txt"
    if not eula.exists() or "eula=true" not in eula.read_text(errors="ignore").lower():
        raise ValueError("ابتدا EULA را مطالعه و در صورت موافقت در eula.txt فعال کنید")
    current = PROCESSES.get(p.name)
    if current and current.poll() is None: return {"ok": True, "message": "سرور در حال اجراست", "pid": current.pid}
    version_text = (p / "README-FA.txt").read_text(encoding="utf-8", errors="ignore") if (p / "README-FA.txt").exists() else ""
    version_match = re.search(r"Minecraft:\s*([0-9.]+)", version_text)
    mc_version = version_match.group(1) if version_match else "1.20.4"
    required_java = 21 if mc_version.startswith("1.21") or mc_version in {"1.20.5", "1.20.6"} else 17 if mc_version.startswith(("1.18", "1.19", "1.20")) else 8
    try:
        java_check = subprocess.run(["java", "-version"], capture_output=True, text=True, timeout=5)
        java_text = (java_check.stderr or "") + (java_check.stdout or "")
        java_match = re.search(r'version \"(?:1\.)?(\d+)', java_text)
        installed_java = int(java_match.group(1)) if java_match else 0
    except (OSError, subprocess.SubprocessError):
        installed_java = 0
    if installed_java < required_java:
        raise ValueError(f"این نسخه به Java {required_java} یا بالاتر نیاز دارد؛ Java شناسایی‌شده: {installed_java or 'نامشخص'}")
    props = (p / "server.properties").read_text(errors="ignore") if (p / "server.properties").exists() else ""
    ram_match = re.search(r"-Xmx(\d+)M", (p / "start.bat").read_text(errors="ignore"))
    ram = ram_match.group(1) if ram_match else "2048"
    log_dir = p / "logs"; log_dir.mkdir(exist_ok=True)
    handle = open(log_dir / "vicecraft-console.log", "a", encoding="utf-8", errors="replace")
    command = ["java", f"-Xms512M", f"-Xmx{ram}M", "-jar", "paper.jar", "nogui"]
    proc = subprocess.Popen(command, cwd=p, stdin=subprocess.PIPE, stdout=handle, stderr=subprocess.STDOUT,
                            text=True, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    PROCESSES[p.name] = proc; LOG_HANDLES[p.name] = handle
    return {"ok": True, "message": "فرمان اجرا ارسال شد", "pid": proc.pid}


def stop_server(name: str):
    p = server_path(name); proc = PROCESSES.get(p.name)
    if not proc or proc.poll() is not None: return {"ok": True, "message": "سرور در حال اجرا نیست"}
    try:
        proc.stdin.write("stop\n"); proc.stdin.flush()
        try: proc.wait(timeout=25)
        except subprocess.TimeoutExpired: return {"ok": False, "message": "سرور هنوز در حال خاموش‌شدن است؛ توقف اجباری انجام نشد"}
    finally:
        h = LOG_HANDLES.pop(p.name, None)
        if h: h.close()
    return {"ok": True, "message": "سرور به‌صورت عادی متوقف شد"}


def plugin_list(name: str):
    folder = server_path(name) / "plugins"; folder.mkdir(exist_ok=True)
    return [{"name": x.name, "size_mb": round(x.stat().st_size / 1048576, 2)} for x in sorted(folder.glob("*.jar"))]


def export_bundle(name: str):
    p = server_path(name)
    if not (p / "paper.jar").exists(): raise ValueError("سرور پیدا نشد")
    out = p.parent / f"{p.name}-public-host-bundle.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in p.rglob("*"):
            if f.is_file() and "logs" not in f.parts :
                z.write(f, f.relative_to(p))
    return {"file": str(out), "message": "بستهٔ سرور ساخته شد؛ آن را فقط روی هاست/VPS مدیریت‌شده بارگذاری کنید."}


def install_plugin(name: str, filename: str, encoded: str):
    filename = Path(filename).name
    if not filename.lower().endswith(".jar") or not re.fullmatch(r"[a-zA-Z0-9_. -]{1,100}\.jar", filename):
        raise ValueError("فقط فایل JAR با نام ساده پذیرفته می‌شود")
    raw = base64.b64decode(encoded, validate=True)
    if not raw or len(raw) > 25 * 1024 * 1024:
        raise ValueError("حجم افزونه باید کمتر از 25 مگابایت باشد")
    p = server_path(name)
    if not (p / "paper.jar").exists(): raise ValueError("سرور پیدا نشد")
    proc = PROCESSES.get(p.name)
    if proc and proc.poll() is None: raise ValueError("برای نصب افزونه، ابتدا سرور را به‌صورت عادی متوقف کنید")
    folder = p / "plugins"; folder.mkdir(exist_ok=True)
    target = folder / filename
    if target.exists():
        backup = folder / "backup"; backup.mkdir(exist_ok=True)
        shutil.copy2(target, backup / f"{target.stem}-{int(time.time())}.jar")
    target.write_bytes(raw)
    return {"ok": True, "message": f"{filename} نصب شد؛ پس از بررسی منبع افزونه سرور را اجرا کنید."}


def create_backup(name: str):
    """Create a timestamped local ZIP backup, excluding volatile logs/cache."""
    from datetime import datetime
    p = server_path(name)
    if not (p / "paper.jar").exists():
        raise ValueError("سرور پیدا نشد")
    backup_dir = ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = backup_dir / f"{p.name}-{stamp}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in p.rglob("*"):
            if not item.is_file():
                continue
            rel = item.relative_to(p)
            if any(part.lower() in {"logs", "cache", ".cache"} for part in rel.parts):
                continue
            archive.write(item, rel.as_posix())
    return {"ok": True, "file": str(out), "filename": out.name, "size_mb": round(out.stat().st_size / 1048576, 2),
            "message": "بکاپ محلی ساخته شد. پیش از انتقال، محتویات آن را بررسی کنید."}
