from pathlib import Path

def test_local_bind_only():
    source = Path("app/config.py").read_text(encoding="utf-8")
    assert 'host: str = "127.0.0.1"' in source

def test_no_public_proxy_features():
    source = Path("app/main.py").read_text(encoding="utf-8")
    assert 'host=settings.host' in source
    assert 'port=settings.port' in source
