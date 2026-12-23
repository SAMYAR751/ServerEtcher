"""Network reachability and dependency checks; no firewall/router changes."""
from __future__ import annotations
import shutil, socket, subprocess, time
from concurrent.futures import ThreadPoolExecutor, as_completed

TARGETS = [("Cloudflare DNS", "1.1.1.1", 443), ("Google HTTPS", "google.com", 443),
           ("GitHub API", "api.github.com", 443), ("Modrinth API", "api.modrinth.com", 443),
           ("PaperMC API", "fill.papermc.io", 443)]


def _probe(item):
    name, host, port = item
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=3.0):
            return {"name": name, "host": host, "port": port, "ok": True,
                    "latency_ms": round((time.perf_counter()-start)*1000, 1), "detail": "TCP connection successful"}
    except OSError as exc:
        return {"name": name, "host": host, "port": port, "ok": False,
                "latency_ms": None, "detail": str(exc)}


def test_network():
    results = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(_probe, item) for item in TARGETS]
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda x: next(i for i, t in enumerate(TARGETS) if t[0] == x["name"]))
    return {"results": results, "online": sum(x["ok"] for x in results), "total": len(results)}


def check_dependencies():
    commands = {
        "Java Runtime": ("java", ["-version"]), "Java Compiler": ("javac", ["-version"]),
        "Maven": ("mvn", ["-version"]), "Gradle": ("gradle", ["-version"]),
        "PHP": ("php", ["-v"]), "Composer": ("composer", ["--version"]),
        "Node.js": ("node", ["--version"]), "npm": ("npm", ["--version"]),
        "Python": ("python", ["--version"]), "Git": ("git", ["--version"]),
        "MySQL client": ("mysql", ["--version"]), "Apache HTTP Server": ("httpd", ["-v"]),
    }
    rows = []
    for label, (command, args) in commands.items():
        path = shutil.which(command)
        version = "Not installed / not in PATH"
        if path:
            try:
                proc = subprocess.run([path, *args], capture_output=True, text=True, timeout=5)
                output = (proc.stdout + " " + proc.stderr).strip().splitlines()
                version = output[0][:180] if output else "Detected"
            except Exception as exc:
                version = f"Detected; version check failed: {exc}"
        rows.append({"name": label, "command": command, "installed": bool(path), "path": path, "version": version})
    return rows
