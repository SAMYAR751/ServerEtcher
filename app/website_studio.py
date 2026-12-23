
from __future__ import annotations

import os
import re
import json
import shutil
import zipfile
import tempfile
from pathlib import Path, PurePosixPath
from datetime import datetime
from urllib.parse import urlparse

import httpx


APP_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path.home() / ".serveretcher"
BACKUP_DIR = DATA_DIR / "website_backups"
CONFIG_FILE = DATA_DIR / "website_config.json"

MAX_DOWNLOAD = 256 * 1024 * 1024
MAX_EXTRACTED = 512 * 1024 * 1024

PRESERVE = {
    ".env",
    ".env.local",
    ".env.production",
    "wp-config.php",
    "config.php",
    "database.php",
    "credentials.json",
}

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
}


def load_config():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if CONFIG_FILE.exists():
        try:
            return json.loads(
                CONFIG_FILE.read_text(encoding="utf-8")
            )
        except Exception:
            pass

    return {
        "github_repo": "",
        "auto_check": True,
        "last_checked": None,
    }


def save_config(config):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    CONFIG_FILE.write_text(
        json.dumps(config, indent=4),
        encoding="utf-8"
    )


def validate_repo(repo):
    repo = repo.strip()

    repo = repo.replace(
        "https://github.com/",
        ""
    ).strip("/")

    if repo.endswith(".git"):
        repo = repo[:-4]

    if not re.fullmatch(
        r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
        repo
    ):
        raise ValueError("Invalid GitHub repository")

    return repo


def create_website(
    destination,
    name,
    template="html"
):
    destination = Path(destination).resolve()

    if not re.fullmatch(
        r"[A-Za-z0-9_-]+",
        name
    ):
        raise ValueError("Invalid project name")

    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError(
            "Destination folder must be empty"
        )

    destination.mkdir(
        parents=True,
        exist_ok=True
    )

    files = {}

    if template == "html":

        files = {
            "index.html": f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name}</title>
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<main class="hero">
<div class="tag">SERVERETCHER WEBSITE STUDIO</div>
<h1>{name}</h1>
<p>Your website is ready.</p>
<a href="#about">Explore</a>
</main>
<section id="about">
<h2>About</h2>
<p>Build something amazing.</p>
</section>
<script src="assets/app.js"></script>
</body>
</html>
""",

            "assets/style.css": """
* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: #080d18;
    color: #eef4ff;
    font-family: Arial, sans-serif;
}

.hero {
    min-height: 75vh;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
}

.tag {
    color: #56e0ce;
    letter-spacing: 3px;
}

h1 {
    font-size: 64px;
}

p {
    color: #aab8cf;
}

a {
    padding: 12px 25px;
    background: #56e0ce;
    color: #07111d;
    border-radius: 12px;
    text-decoration: none;
}

section {
    margin: 30px auto;
    max-width: 800px;
    padding: 30px;
    background: #111b2d;
    border-radius: 20px;
}
""",

            "assets/app.js": """
console.log("ServerEtcher Website Ready");
""",

            "README.md": f"""
# {name}

Created with ServerEtcher Website Studio.
"""
        }

    elif template == "php":

        files = {
            "index.php": """<?php
$title = "My Website";
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= htmlspecialchars($title) ?></title>
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<h1><?= htmlspecialchars($title) ?></h1>
<p>Powered by ServerEtcher</p>
</body>
</html>
""",

            "assets/style.css": """
body {
    background: #080d18;
    color: white;
    font-family: Arial;
    text-align: center;
    padding: 100px;
}
"""
        }

    else:
        raise ValueError("Unsupported template")

    for relative, content in files.items():

        target = destination / relative

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        target.write_text(
            content,
            encoding="utf-8"
        )

    return {
        "directory": str(destination),
        "files": len(files)
    }


def get_releases(repo):
    repo = validate_repo(repo)

    url = (
        f"https://api.github.com/repos/"
        f"{repo}/releases"
    )

    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ServerEtcher"
    }

    response = httpx.get(
        url,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    config = load_config()

    config["last_checked"] = (
        datetime.now().isoformat()
    )

    save_config(config)

    releases = []

    for release in response.json():

        if release.get("draft"):
            continue

        releases.append({
            "name": release.get("name") or "Release",
            "tag": release.get("tag_name"),
            "date": release.get("published_at"),
            "url": release.get("html_url"),
            "zipball_url": release.get("zipball_url"),
            "description": release.get("body") or "",
            "assets": release.get("assets", [])
        })

    return releases


def safe_archive_path(name):

    path = PurePosixPath(
        name.replace("\\", "/")
    )

    if path.is_absolute():
        return None

    if any(
        part in ("", ".", "..")
        for part in path.parts
    ):
        return None

    # Ignore the top-level GitHub source folder.
    if len(path.parts) > 1:
        path = PurePosixPath(*path.parts[1:])

    if not path.parts:
        return None

    if any(
        part.lower() in SKIP_DIRS
        for part in path.parts
    ):
        return None

    filename = path.name.lower()

    if filename in PRESERVE:
        return None

    if filename.startswith(".env"):
        return None

    if path.suffix.lower() in {
        ".key", ".pem", ".p12", ".pfx", ".db"
    }:
        return None

    return path


def install_release(
    repo,
    release,
    destination,
    progress=None
):
    repo = validate_repo(repo)

    destination = Path(
        destination
    ).resolve()

    if not destination.is_dir():
        raise ValueError("Invalid website directory")

    archive_url = release.get("zipball_url")

    if not archive_url:
        raise ValueError("Release archive unavailable")

    parsed = urlparse(archive_url)

    if (
        parsed.scheme != "https"
        or parsed.hostname not in {
            "api.github.com",
            "github.com",
            "codeload.github.com"
        }
    ):
        raise ValueError("Untrusted download host")

    BACKUP_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    backup = BACKUP_DIR / datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    backup.mkdir(parents=True)

    temporary = None
    staging = None

    try:

        if progress:
            progress(5, "Downloading GitHub Release...")

        with httpx.stream(
            "GET",
            archive_url,
            follow_redirects=True,
            timeout=60,
            headers={
                "User-Agent": "ServerEtcher"
            }
        ) as response:

            response.raise_for_status()

            fd, temp_name = tempfile.mkstemp(
                suffix=".zip"
            )

            os.close(fd)

            temporary = Path(temp_name)

            total = 0

            with temporary.open("wb") as output:

                for chunk in response.iter_bytes(
                    128 * 1024
                ):

                    total += len(chunk)

                    if total > MAX_DOWNLOAD:
                        raise ValueError(
                            "Download exceeds size limit"
                        )

                    output.write(chunk)

        if progress:
            progress(45, "Checking archive...")

        staging = Path(
            tempfile.mkdtemp(
                prefix="serveretcher_"
            )
        )

        with zipfile.ZipFile(temporary) as archive:

            entries = archive.infolist()

            if len(entries) > 5000:
                raise ValueError("Too many archive files")

            expanded = sum(
                item.file_size
                for item in entries
            )

            if expanded > MAX_EXTRACTED:
                raise ValueError(
                    "Archive expansion limit exceeded"
                )

            prepared = []

            for item in entries:

                if item.is_dir():
                    continue

                relative = safe_archive_path(
                    item.filename
                )

                if relative is None:
                    continue

                # Reject symbolic links.
                mode = (
                    item.external_attr >> 16
                ) & 0o170000

                if mode == 0o120000:
                    continue

                staged_file = staging.joinpath(
                    *relative.parts
                )

                staged_file.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                with archive.open(item) as source:
                    with staged_file.open("wb") as output:
                        shutil.copyfileobj(
                            source,
                            output
                        )

                prepared.append(
                    (staged_file, relative)
                )

        if progress:
            progress(65, "Creating backup...")

        updated = 0

        for source, relative in prepared:

            target = destination.joinpath(
                *relative.parts
            )

            # Avoid writing through symlinked parents.
            cursor = destination
            unsafe = False

            for part in relative.parts[:-1]:

                cursor = cursor / part

                if cursor.is_symlink():
                    unsafe = True
                    break

            if unsafe:
                continue

            if target.exists() and target.is_dir():
                continue

            if target.exists():

                backup_file = backup.joinpath(
                    *relative.parts
                )

                backup_file.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                shutil.copy2(
                    target,
                    backup_file
                )

            target.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            shutil.copy2(
                source,
                target
            )

            updated += 1

        if progress:
            progress(
                100,
                f"Updated {updated} files"
            )

        return {
            "updated": updated,
            "backup": str(backup),
            "release": release.get("tag")
        }

    finally:

        if temporary and temporary.exists():
            temporary.unlink(missing_ok=True)

        if staging and staging.exists():
            shutil.rmtree(
                staging,
                ignore_errors=True
            )
