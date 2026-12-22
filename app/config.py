import os
from dataclasses import dataclass
from pathlib import Path


def load_env():
    p = Path(__file__).resolve().parent.parent / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()


@dataclass(frozen=True)
class Settings:
    name: str = os.getenv("APP_NAME", "ServerEtcher")
    version: str = os.getenv("APP_VERSION", "1.0.0")
    # Intentionally loopback-only. Do not change this to 0.0.0.0.
    host: str = "127.0.0.1"
    port: int = int(os.getenv("PORT", "8765"))
    interval: int = max(5, min(300, int(os.getenv("CHECK_INTERVAL", "10"))))
    paper_host: str = "127.0.0.1"
    paper_port: int = int(os.getenv("PAPER_PORT", "25565"))
    website_host: str = "127.0.0.1"
    website_port: int = int(os.getenv("WEBSITE_PORT", "80"))


settings = Settings()
