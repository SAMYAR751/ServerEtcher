from pathlib import Path

import pytest

from app import file_manager as fm


def test_create_list_and_text_edit(tmp_path: Path):
    fm.create_folder(tmp_path, "", "config")
    rel = fm.create_file(tmp_path, "config", "server.properties")
    assert rel == "config/server.properties"
    fm.write_text(tmp_path, rel, "motd=Hello\n")
    assert fm.read_text(tmp_path, rel) == "motd=Hello\n"
    entries = fm.list_directory(tmp_path, "config")
    assert len(entries) == 1
    assert entries[0]["name"] == "server.properties"


def test_rename_copy_move_and_delete(tmp_path: Path):
    fm.create_folder(tmp_path, "", "one")
    fm.create_folder(tmp_path, "", "two")
    fm.create_folder(tmp_path, "", "three")
    rel = fm.create_file(tmp_path, "one", "a.txt")
    (tmp_path / rel).write_text("hello", encoding="utf-8")
    renamed = fm.rename_item(tmp_path, rel, "b.txt")
    copied = fm.copy_item(tmp_path, renamed, "two")
    assert (tmp_path / copied).read_text(encoding="utf-8") == "hello"
    moved = fm.move_item(tmp_path, renamed, "three")
    assert (tmp_path / moved).exists()
    fm.delete_item(tmp_path, copied)
    assert not (tmp_path / copied).exists()


def test_prevent_path_escape(tmp_path: Path):
    outside = tmp_path.parent / "outside-serveretcher-test.txt"
    outside.write_text("safe", encoding="utf-8")
    try:
        with pytest.raises(ValueError):
            fm.read_text(tmp_path, "../outside-serveretcher-test.txt")
    finally:
        outside.unlink(missing_ok=True)


def test_reject_binary_editor(tmp_path: Path):
    (tmp_path / "server.jar").write_bytes(b"\x00\x01")
    with pytest.raises(ValueError):
        fm.read_text(tmp_path, "server.jar")


def test_search(tmp_path: Path):
    fm.create_folder(tmp_path, "", "plugins")
    fm.create_file(tmp_path, "plugins", "LuckPerms.jar")
    results = fm.search_files(tmp_path, "luck")
    assert len(results) == 1
    assert results[0]["relative"] == "plugins/LuckPerms.jar"
