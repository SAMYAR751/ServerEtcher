from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.hosting_manager as hm


def test_mode_profiles_are_defined():
    assert set(hm.MODES) == {'local', 'private', 'home', 'public'}
    assert hm.MODES['public']['public'] is True


def test_diagnostics_contains_hardware_and_dependencies():
    result = hm.diagnostics()
    assert 'machine' in result and 'ram_total_gb' in result['machine']
    for key in ('java', 'php', 'mysql', 'apache', 'python'):
        assert key in result


def test_website_bundle_excludes_common_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(hm, 'BASE', tmp_path)
    monkeypatch.setattr(hm, 'DATA', tmp_path / 'settings.json')
    site = tmp_path / 'site'; site.mkdir()
    (site / 'index.php').write_text('<?php echo "hello"; ?>')
    (site / '.env').write_text('DB_PASSWORD=secret')
    (site / 'config.php').write_text('<?php $password="secret";')
    (site / 'public.css').write_text('body{}')
    hm.save_settings(mode='public', website_dir=str(site))
    result = hm.export_website_bundle()
    import zipfile
    with zipfile.ZipFile(result['file']) as z:
        names = set(z.namelist())
    assert 'index.php' in names and 'public.css' in names
    assert '.env' not in names and 'config.php' not in names


def test_empty_website_path_can_be_cleared(tmp_path, monkeypatch):
    monkeypatch.setattr(hm, 'BASE', tmp_path)
    monkeypatch.setattr(hm, 'DATA', tmp_path / 'settings.json')
    hm.save_settings(mode='local', website_dir='')
    assert hm.load_settings()['website_dir'] == ''
