from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.catalog import _safe_https_url


def test_catalog_only_accepts_approved_https_hosts():
    assert _safe_https_url(
        "https://cdn.modrinth.com/data/example/file.jar",
        {"cdn.modrinth.com"},
    ).startswith("https://")
    with pytest.raises(ValueError):
        _safe_https_url("http://cdn.modrinth.com/file.jar", {"cdn.modrinth.com"})
    with pytest.raises(ValueError):
        _safe_https_url("https://example.com/file.jar", {"cdn.modrinth.com"})


def test_catalog_rejects_ip_literal_download_hosts():
    with pytest.raises(ValueError):
        _safe_https_url("https://127.0.0.1/file.jar", {"127.0.0.1"})
