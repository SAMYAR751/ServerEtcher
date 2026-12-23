from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def _preferences_file() -> Path:
    if os.name == "nt":
        root = Path(os.getenv("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config"))
    folder = root / "ServerEtcher"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "preferences.json"


PREFERENCES_FILE = _preferences_file()


def load_preferences() -> dict[str, Any]:
    try:
        value = json.loads(PREFERENCES_FILE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def load_language() -> str:
    language = load_preferences().get("language", "en")
    return language if language in {"en", "fa"} else "en"


def save_language(language: str) -> None:
    if language not in {"en", "fa"}:
        raise ValueError("Unsupported language. Use 'en' or 'fa'.")

    PREFERENCES_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = load_preferences()
    data["language"] = language
    temporary = PREFERENCES_FILE.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary.replace(PREFERENCES_FILE)
