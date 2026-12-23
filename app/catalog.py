"""Official software and Paper-plugin catalog integrations for ServerEtcher.

Providers:
- PaperMC Fill v3: official Paper server metadata and stable downloads.
- Modrinth API v2: Paper plugin discovery, compatible releases and downloads.

Downloads are streamed to temporary files, size-limited, hash-verified, then
atomically moved into place. Never install a plugin while its server is running.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import httpx

APP_UA = "ServerEtcher/1.0.0 (https://github.com/SAMYAR751/ServerEtcher)"
PAPER_API = "https://fill.papermc.io/v3"
MODRINTH_API = "https://api.modrinth.com/v2"
MAX_SERVER_JAR = 150 * 1024 * 1024
MAX_PLUGIN_JAR = 100 * 1024 * 1024

Progress = Callable[[int, str], None]


def _progress(callback: Progress | None, percent: int, message: str) -> None:
    if callback:
        callback(max(0, min(100, int(percent))), message)


def _safe_https_url(url: str, allowed_hosts: set[str]) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("آدرس دانلود امن نیست")
    host = parsed.hostname.lower()
    if host not in allowed_hosts:
        raise ValueError(f"میزبان دانلود تأیید نشده است: {host}")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("دانلود از آدرس IP مستقیم مجاز نیست")
    return url


async def _json(client: httpx.AsyncClient, url: str, **kwargs: Any) -> Any:
    response = await client.get(url, **kwargs)
    response.raise_for_status()
    return response.json()


async def paper_versions() -> list[str]:
    headers = {"User-Agent": APP_UA, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:
        data = await _json(client, f"{PAPER_API}/projects/paper")
    groups = data.get("versions", {})
    versions: list[str] = []
    if isinstance(groups, dict):
        for group_versions in groups.values():
            if isinstance(group_versions, list):
                versions.extend(str(v) for v in group_versions)
    elif isinstance(groups, list):
        versions = [str(v) for v in groups]
    return list(dict.fromkeys(versions))


async def latest_paper_build(version: str) -> dict[str, Any]:
    if not re.fullmatch(r"\d{1,2}\.\d{1,2}(?:\.\d{1,2})?", version):
        raise ValueError("نسخه Minecraft نامعتبر است")
    headers = {"User-Agent": APP_UA, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=25, headers=headers, follow_redirects=True) as client:
        builds = await _json(client, f"{PAPER_API}/projects/paper/versions/{version}/builds")
    if not isinstance(builds, list):
        raise RuntimeError("پاسخ PaperMC قابل شناسایی نیست")
    stable = [b for b in builds if str(b.get("channel", "")).upper() == "STABLE"]
    if not stable:
        raise RuntimeError(f"برای Minecraft {version} نسخه پایدار Paper موجود نیست")
    stable.sort(key=lambda item: int(item.get("id", 0)), reverse=True)
    build = stable[0]
    download = (build.get("downloads") or {}).get("server:default") or {}
    url = download.get("url")
    if not url:
        raise RuntimeError("لینک دانلود رسمی Paper در پاسخ وجود ندارد")
    return {
        "version": version,
        "build": build.get("id"),
        "url": _safe_https_url(url, {"fill-data.papermc.io"}),
        "name": download.get("name") or f"paper-{version}-{build.get('id')}.jar",
        "sha256": (download.get("checksums") or {}).get("sha256"),
        "size": download.get("size"),
        "channel": "STABLE",
    }


async def download_verified(
    url: str,
    destination: Path,
    *,
    expected_sha256: str | None = None,
    max_bytes: int = MAX_SERVER_JAR,
    progress: Progress | None = None,
    label: str = "Downloading",
    allowed_hosts: set[str],
) -> dict[str, Any]:
    url = _safe_https_url(url, allowed_hosts)
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    received = 0
    temp_path: Path | None = None
    headers = {"User-Agent": APP_UA, "Accept": "application/octet-stream"}
    timeout = httpx.Timeout(connect=20, read=90, write=30, pool=20)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, headers=headers) as client:
            async with client.stream("GET", url) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location", "")
                    redirected = str(httpx.URL(url).join(location))
                    redirected = _safe_https_url(redirected, allowed_hosts)
                    async with client.stream("GET", redirected) as redirected_response:
                        redirected_response.raise_for_status()
                        temp_path, received = await _write_stream(
                            redirected_response, destination, digest, max_bytes,
                            progress, label,
                        )
                else:
                    response.raise_for_status()
                    temp_path, received = await _write_stream(
                        response, destination, digest, max_bytes,
                        progress, label,
                    )
        actual_hash = digest.hexdigest()
        if expected_sha256 and actual_hash.lower() != expected_sha256.lower():
            raise ValueError("SHA-256 فایل با مقدار اعلام‌شده توسط منبع رسمی مطابقت ندارد")
        os.replace(temp_path, destination)
        temp_path = None
        _progress(progress, 100, f"{label}: verified")
        return {"path": str(destination), "size": received, "sha256": actual_hash}
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink(missing_ok=True)


async def _write_stream(response, destination, digest, max_bytes, progress, label):
    total_header = response.headers.get("content-length")
    total = int(total_header) if total_header and total_header.isdigit() else 0
    fd, temp_name = tempfile.mkstemp(prefix=".se-download-", suffix=".part", dir=destination.parent)
    os.close(fd)
    temp_path = Path(temp_name)
    received = 0
    try:
        with temp_path.open("wb") as output:
            async for chunk in response.aiter_bytes(1024 * 256):
                if not chunk:
                    continue
                received += len(chunk)
                if received > max_bytes:
                    raise ValueError("حجم فایل از سقف مجاز بیشتر است")
                output.write(chunk)
                digest.update(chunk)
                percent = int(received * 100 / total) if total else min(95, received // (1024 * 1024))
                _progress(progress, percent, f"{label}: {received / 1048576:.1f} MB")
            output.flush()
            os.fsync(output.fileno())
        if received == 0:
            raise ValueError("فایل دانلودشده خالی است")
        return temp_path, received
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


async def search_paper_plugins(
    query: str,
    minecraft_version: str,
    *,
    limit: int = 30,
) -> list[dict[str, Any]]:
    query = str(query or "").strip()[:100]
    if not re.fullmatch(r"\d{1,2}\.\d{1,2}(?:\.\d{1,2})?", minecraft_version):
        raise ValueError("نسخه Minecraft نامعتبر است")
    facets = [["all_project_types:plugin"], [f"versions:{minecraft_version}"]]
    params = {
        "query": query,
        "facets": json.dumps(facets, separators=(",", ":")),
        "limit": max(1, min(int(limit), 50)),
        "index": "relevance",
    }
    headers = {"User-Agent": APP_UA, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=25, headers=headers, follow_redirects=True) as client:
        data = await _json(client, f"{MODRINTH_API}/search", params=params)
    results = []
    for hit in data.get("hits", []):
        results.append({
            "project_id": hit.get("project_id"),
            "slug": hit.get("slug"),
            "title": hit.get("title") or "Untitled",
            "author": hit.get("author") or "Unknown",
            "description": hit.get("description") or "",
            "downloads": int(hit.get("downloads") or 0),
            "icon_url": hit.get("icon_url"),
            "versions": hit.get("versions") or [],
            "source": "Modrinth",
            "url": f"https://modrinth.com/plugin/{hit.get('slug') or hit.get('project_id')}",
        })
    return results


async def get_plugin_releases(project_id: str, minecraft_version: str) -> list[dict[str, Any]]:
    if not re.fullmatch(r"[A-Za-z0-9]{4,16}", project_id):
        raise ValueError("شناسه پروژه نامعتبر است")
    params = {
        "game_versions": json.dumps([minecraft_version]),
        "loaders": json.dumps(["paper"]),
    }
    headers = {"User-Agent": APP_UA, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=25, headers=headers, follow_redirects=True) as client:
        versions = await _json(client, f"{MODRINTH_API}/project/{project_id}/version", params=params)
    releases = []
    for version in versions:
        files = version.get("files") or []
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary:
            continue
        releases.append({
            "version_id": version.get("id"),
            "version_number": version.get("version_number"),
            "name": version.get("name") or version.get("version_number"),
            "game_versions": version.get("game_versions") or [],
            "loaders": version.get("loaders") or [],
            "filename": primary.get("filename"),
            "url": _safe_https_url(primary.get("url", ""), {"cdn.modrinth.com"}),
            "sha512": (primary.get("hashes") or {}).get("sha512"),
            "sha1": (primary.get("hashes") or {}).get("sha1"),
            "size": primary.get("size"),
        })
    return releases


async def install_modrinth_plugin(
    server_dir: Path,
    release: dict[str, Any],
    *,
    progress: Progress | None = None,
) -> dict[str, Any]:
    server_dir = server_dir.resolve()
    if not (server_dir / "paper.jar").is_file():
        raise ValueError("سرور Paper در این مسیر پیدا نشد")
    plugin_dir = (server_dir / "plugins").resolve()
    plugin_dir.mkdir(parents=True, exist_ok=True)
    if not plugin_dir.is_relative_to(server_dir):
        raise ValueError("مسیر افزونه نامعتبر است")
    filename = Path(str(release.get("filename", ""))).name
    if not filename.lower().endswith(".jar") or not re.fullmatch(r"[A-Za-z0-9_. -]{1,120}\.jar", filename):
        raise ValueError("نام فایل افزونه معتبر نیست")
    if release.get("size") and int(release["size"]) > MAX_PLUGIN_JAR:
        raise ValueError("افزونه بزرگ‌تر از 100 مگابایت است")
    target = plugin_dir / filename
    if target.exists():
        raise FileExistsError(f"افزونه {filename} از قبل نصب شده است")
    result = await download_verified(
        release["url"], target,
        expected_sha256=None,
        max_bytes=MAX_PLUGIN_JAR,
        progress=progress,
        label=f"Installing {filename}",
        allowed_hosts={"cdn.modrinth.com"},
    )
    expected_sha512 = release.get("sha512")
    if expected_sha512:
        actual = hashlib.sha512(target.read_bytes()).hexdigest()
        if actual.lower() != expected_sha512.lower():
            target.unlink(missing_ok=True)
            raise ValueError("SHA-512 افزونه با مقدار اعلام‌شده توسط Modrinth مطابقت ندارد")
    return {"ok": True, "filename": filename, "size_mb": round(result["size"] / 1048576, 2), "sha256": result["sha256"]}
