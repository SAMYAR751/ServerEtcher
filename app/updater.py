
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import httpx


APP_DIR = Path.home() / ".serveretcher"
CONFIG = APP_DIR / "update-source.json"
UPDATE_DIR = APP_DIR / "updates"

GITHUB_API = "https://api.github.com"
MAX_DOWNLOAD_SIZE = 500 * 1024 * 1024
TIMEOUT = httpx.Timeout(30.0, read=120.0)


class UpdateError(Exception):
    """Raised when an update operation fails."""


def _ensure_dirs():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)


def _valid_repository(repository: str) -> str:
    repository = repository.strip().strip("/")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise UpdateError("فرمت مخزن GitHub معتبر نیست. مثال: owner/repository")
    return repository


def save_repository(repository: str) -> bool:
    _ensure_dirs()
    repository = _valid_repository(repository)

    data = {
        "repository": repository,
        "provider": "github",
    }

    temp = CONFIG.with_suffix(".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(temp, CONFIG)
    return True


def get_repository() -> str | None:
    try:
        if not CONFIG.exists():
            return None

        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        repository = data.get("repository")

        if not isinstance(repository, str):
            return None

        return _valid_repository(repository)

    except (OSError, ValueError, UpdateError):
        return None


def _version_parts(version: str) -> tuple:
    """
    Parse versions such as:
    1.0.0
    v1.2.3
    1.0.0-Build359
    1.0.0-beta.2
    """
    version = str(version).strip().lower().lstrip("v")

    match = re.fullmatch(
        r"(\d+(?:\.\d+)*)"
        r"(?:[-+]([a-z0-9.-]+))?",
        version,
    )

    if not match:
        raise UpdateError(f"نسخه نامعتبر است: {version}")

    numbers = tuple(int(x) for x in match.group(1).split("."))
    suffix = match.group(2)

    return numbers, suffix


def _compare_versions(current: str, latest: str) -> int:
    current_numbers, current_suffix = _version_parts(current)
    latest_numbers, latest_suffix = _version_parts(latest)

    length = max(len(current_numbers), len(latest_numbers))

    current_numbers += (0,) * (length - len(current_numbers))
    latest_numbers += (0,) * (length - len(latest_numbers))

    if latest_numbers > current_numbers:
        return 1

    if latest_numbers < current_numbers:
        return -1

    # A stable release is newer than its prerelease.
    if current_suffix and not latest_suffix:
        return 1

    if latest_suffix and not current_suffix:
        return -1

    if current_suffix == latest_suffix:
        return 0

    return (latest_suffix or "") > (current_suffix or "") and 1 or -1


def check_latest(current_version: str = "1.0.0") -> dict:
    repository = get_repository()

    if not repository:
        raise UpdateError("ابتدا آدرس GitHub Repository را ذخیره کنید.")

    url = f"{GITHUB_API}/repos/{repository}/releases/latest"

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ServerEtcher-Updater",
    }

    try:
        with httpx.Client(
            timeout=TIMEOUT,
            follow_redirects=True,
        ) as client:
            response = client.get(url, headers=headers)

        if response.status_code == 404:
            raise UpdateError(
                "Release منتشرشده‌ای پیدا نشد. "
                "مخزن یا دسترسی آن را بررسی کنید."
            )

        if response.status_code == 403:
            raise UpdateError(
                "GitHub API محدودیت درخواست اعمال کرده است. "
                "کمی بعد دوباره امتحان کنید."
            )

        response.raise_for_status()
        release = response.json()

    except httpx.HTTPError as exc:
        raise UpdateError(f"خطای اتصال به GitHub: {exc}") from exc

    if not isinstance(release, dict):
        raise UpdateError("پاسخ GitHub معتبر نیست.")

    tag = release.get("tag_name")

    if not isinstance(tag, str) or not tag.strip():
        raise UpdateError("نسخه Release در GitHub مشخص نشده است.")

    try:
        comparison = _compare_versions(current_version, tag)
    except UpdateError:
        comparison = 0

    assets = []

    for asset in release.get("assets", []):
        if not isinstance(asset, dict):
            continue

        name = asset.get("name")
        download_url = asset.get("browser_download_url")

        if not name or not download_url:
            continue

        parsed = urlparse(download_url)

        if parsed.scheme != "https" or parsed.hostname != "github.com":
            continue

        assets.append({
            "name": name,
            "url": download_url,
            "size": asset.get("size", 0),
            "content_type": asset.get("content_type"),
            "digest": asset.get("digest"),
        })

    return {
        "repository": repository,
        "current_version": current_version,
        "latest_version": tag,
        "version": tag,
        "update_available": comparison > 0,
        "is_latest": comparison <= 0,
        "release_name": release.get("name") or tag,
        "release_url": release.get("html_url"),
        "release_notes": release.get("body") or "",
        "published_at": release.get("published_at"),
        "prerelease": release.get("prerelease", False),
        "assets": assets,
    }


def download_asset(
    url: str,
    destination: str | Path,
    expected_sha256: str | None = None,
) -> Path:
    parsed = urlparse(url)

    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise UpdateError("آدرس دانلود معتبر یا امن نیست.")

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None

    try:
        digest = hashlib.sha256()
        total_size = 0

        with httpx.Client(
            timeout=TIMEOUT,
            follow_redirects=True,
        ) as client:

            with client.stream(
                "GET",
                url,
                headers={"User-Agent": "ServerEtcher-Updater"},
            ) as response:

                response.raise_for_status()

                # GitHub may redirect downloads to its asset CDN.
                final_host = urlparse(str(response.url)).hostname or ""

                allowed_hosts = (
                    "github.com",
                    "objects.githubusercontent.com",
                    "release-assets.githubusercontent.com",
                )

                if not any(
                    final_host == host or final_host.endswith("." + host)
                    for host in allowed_hosts
                ):
                    raise UpdateError("مقصد نهایی دانلود مجاز نیست.")

                content_length = response.headers.get("content-length")

                if content_length:
                    try:
                        if int(content_length) > MAX_DOWNLOAD_SIZE:
                            raise UpdateError("حجم فایل بیشتر از حد مجاز است.")
                    except ValueError:
                        pass

                fd, temp_name = tempfile.mkstemp(
                    prefix="serveretcher_",
                    suffix=".part",
                    dir=str(destination.parent),
                )
                temp_path = Path(temp_name)

                with os.fdopen(fd, "wb") as file:
                    for chunk in response.iter_bytes(1024 * 1024):
                        if not chunk:
                            continue

                        total_size += len(chunk)

                        if total_size > MAX_DOWNLOAD_SIZE:
                            raise UpdateError("حجم دانلود از حد مجاز بیشتر شد.")

                        digest.update(chunk)
                        file.write(chunk)

        if total_size == 0:
            raise UpdateError("فایل دانلودشده خالی است.")

        actual_hash = digest.hexdigest()

        if expected_sha256:
            expected = expected_sha256.lower().replace("sha256:", "")

            if actual_hash.lower() != expected:
                raise UpdateError("SHA-256 فایل با مقدار مورد انتظار مطابقت ندارد.")

        os.replace(temp_path, destination)
        temp_path = None

        return destination

    except UpdateError:
        raise

    except httpx.HTTPError as exc:
        raise UpdateError(f"خطای دانلود: {exc}") from exc

    except OSError as exc:
        raise UpdateError(f"خطای ذخیره فایل: {exc}") from exc

    finally:
        if temp_path and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def get_update_directory() -> Path:
    _ensure_dirs()
    return UPDATE_DIR
