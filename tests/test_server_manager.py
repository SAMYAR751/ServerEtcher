import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.server_manager import safe_name, server_path, VERSIONS

def test_server_name_is_sanitized():
    assert safe_name('../Vice Craft!') == 'Vice-Craft'
    with pytest.raises(ValueError):
        safe_name('   ')

def test_server_path_stays_under_root():
    path = server_path('../../outside')
    assert path.parent == __import__('app.server_manager', fromlist=['ROOT']).ROOT

def test_supported_versions_are_explicit():
    assert '1.8.8' in VERSIONS and '1.21.4' in VERSIONS

def test_backup_creates_zip_without_logs(tmp_path, monkeypatch):
    import zipfile
    import app.server_manager as sm
    monkeypatch.setattr(sm, 'ROOT', tmp_path / 'servers')
    server = sm.server_path('Demo')
    server.mkdir(parents=True)
    (server / 'paper.jar').write_bytes(b'jar-placeholder')
    (server / 'server.properties').write_text('online-mode=true\n', encoding='utf-8')
    (server / 'logs').mkdir()
    (server / 'logs' / 'latest.log').write_text('volatile log', encoding='utf-8')
    result = sm.create_backup('Demo')
    with zipfile.ZipFile(result['file']) as archive:
        names = set(archive.namelist())
    assert 'paper.jar' in names and 'server.properties' in names
    assert not any(name.startswith('logs/') for name in names)
