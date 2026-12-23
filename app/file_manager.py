"""Safe local file-management helpers for ServerEtcher.

All operations are restricted to a user-selected root directory. Symlinks are
not followed, and text editing is limited to a conservative set of extensions.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from datetime import datetime

TEXT_EXTENSIONS = {
    ".txt", ".md", ".yml", ".yaml", ".json", ".properties", ".toml",
    ".ini", ".cfg", ".conf", ".xml", ".html", ".htm", ".css", ".js",
    ".ts", ".py", ".bat", ".cmd", ".ps1", ".sh", ".log", ".csv",
    ".sql", ".env.example"
}
MAX_EDIT_BYTES = 2 * 1024 * 1024


def _root(root: str | Path) -> Path:
    p = Path(root).expanduser().resolve()
    if not p.exists() or not p.is_dir():
        raise ValueError("پوشهٔ ریشه معتبر نیست یا وجود ندارد")
    return p


def _inside(root: Path, candidate: str | Path, *, allow_root: bool = True) -> Path:
    raw = Path(candidate)
    target = raw if raw.is_absolute() else root / raw
    # Reject symlinks in every existing component to avoid escaping the root.
    current = root
    try:
        rel = target.relative_to(root) if target.is_absolute() else target
    except ValueError:
        raise ValueError("دسترسی خارج از پوشهٔ انتخاب‌شده مجاز نیست")
    for part in rel.parts:
        if part in ("", ".", ".."):
            if part == "..":
                raise ValueError("مسیر نامعتبر است")
            continue
        current = current / part
        if current.is_symlink():
            raise ValueError("دسترسی به پیوندهای نمادین برای ایمنی غیرفعال است")
    resolved = target.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError:
        raise ValueError("دسترسی خارج از پوشهٔ انتخاب‌شده مجاز نیست")
    if not allow_root and resolved == root:
        raise ValueError("عملیات روی پوشهٔ ریشه مجاز نیست")
    return resolved


def list_directory(root: str | Path, relative: str = "") -> list[dict]:
    base = _root(root)
    folder = _inside(base, relative or ".")
    if not folder.is_dir():
        raise ValueError("مسیر انتخاب‌شده پوشه نیست")
    items = []
    with os.scandir(folder) as entries:
        for entry in entries:
            try:
                p = Path(entry.path)
                if entry.is_symlink():
                    kind, size, modified = "link", 0, entry.stat(follow_symlinks=False).st_mtime
                elif entry.is_dir(follow_symlinks=False):
                    kind, size, modified = "folder", 0, entry.stat(follow_symlinks=False).st_mtime
                elif entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    kind, size, modified = "file", st.st_size, st.st_mtime
                else:
                    continue
                items.append({
                    "name": entry.name, "relative": p.relative_to(base).as_posix(),
                    "kind": kind, "size": size,
                    "modified": datetime.fromtimestamp(modified).strftime("%Y-%m-%d %H:%M"),
                    "extension": p.suffix.lower(),
                })
            except (OSError, PermissionError):
                continue
    return sorted(items, key=lambda x: (x["kind"] != "folder", x["name"].casefold()))


def read_text(root: str | Path, relative: str) -> str:
    base = _root(root)
    path = _inside(base, relative, allow_root=False)
    if not path.is_file() or path.suffix.lower() not in TEXT_EXTENSIONS:
        raise ValueError("این نوع فایل برای ویرایش متنی پشتیبانی نمی‌شود")
    if path.stat().st_size > MAX_EDIT_BYTES:
        raise ValueError("فایل بزرگ‌تر از حد مجاز ویرایش متنی است (۲ مگابایت)")
    return path.read_text(encoding="utf-8-sig")


def write_text(root: str | Path, relative: str, content: str) -> None:
    base = _root(root)
    path = _inside(base, relative, allow_root=False)
    if path.suffix.lower() not in TEXT_EXTENSIONS:
        raise ValueError("پسوند فایل برای ویرایش متنی مجاز نیست")
    if len(content.encode("utf-8")) > MAX_EDIT_BYTES:
        raise ValueError("محتوای فایل از حد مجاز (۲ مگابایت) بیشتر است")
    if not path.exists() or not path.is_file():
        raise ValueError("فایل برای ذخیره وجود ندارد")
    temp = path.with_name(path.name + ".serveretcher-tmp")
    try:
        temp.write_text(content, encoding="utf-8", newline="")
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink(missing_ok=True)


def create_folder(root: str | Path, parent: str, name: str) -> str:
    base = _root(root)
    if not name or name in {".", ".."} or any(x in name for x in ("/", "\\", "\0")):
        raise ValueError("نام پوشه معتبر نیست")
    target = _inside(base, Path(parent or ".") / name, allow_root=False)
    target.mkdir()
    return target.relative_to(base).as_posix()


def create_file(root: str | Path, parent: str, name: str) -> str:
    base = _root(root)
    if not name or name in {".", ".."} or any(x in name for x in ("/", "\\", "\0")):
        raise ValueError("نام فایل معتبر نیست")
    target = _inside(base, Path(parent or ".") / name, allow_root=False)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.touch(exist_ok=False)
    return target.relative_to(base).as_posix()


def rename_item(root: str | Path, relative: str, new_name: str) -> str:
    base = _root(root)
    src = _inside(base, relative, allow_root=False)
    if not new_name or new_name in {".", ".."} or any(x in new_name for x in ("/", "\\", "\0")):
        raise ValueError("نام جدید معتبر نیست")
    dst = _inside(base, src.parent / new_name, allow_root=False)
    if dst.exists():
        raise FileExistsError("فایل یا پوشه‌ای با این نام وجود دارد")
    src.rename(dst)
    return dst.relative_to(base).as_posix()


def delete_item(root: str | Path, relative: str) -> None:
    base = _root(root)
    target = _inside(base, relative, allow_root=False)
    if target.is_symlink():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)
    elif target.exists():
        target.unlink()
    else:
        raise FileNotFoundError("فایل یا پوشه پیدا نشد")


def copy_item(root: str | Path, relative: str, destination_folder: str) -> str:
    base = _root(root)
    src = _inside(base, relative, allow_root=False)
    dst_folder = _inside(base, destination_folder or ".")
    if not dst_folder.is_dir():
        raise ValueError("پوشه مقصد وجود ندارد")
    dst = _inside(base, dst_folder / src.name, allow_root=False)
    if dst.exists():
        raise FileExistsError("در مقصد موردنظر موردی با همین نام وجود دارد")
    if src.is_dir() and (dst_folder == src or src in dst_folder.parents):
        raise ValueError("کپی پوشه به داخل خودش مجاز نیست")
    if src.is_dir():
        shutil.copytree(src, dst, symlinks=False)
    else:
        shutil.copy2(src, dst)
    return dst.relative_to(base).as_posix()


def move_item(root: str | Path, relative: str, destination_folder: str) -> str:
    base = _root(root)
    src = _inside(base, relative, allow_root=False)
    dst_folder = _inside(base, destination_folder or ".")
    if not dst_folder.is_dir():
        raise ValueError("پوشه مقصد وجود ندارد")
    if src.is_dir() and (dst_folder == src or src in dst_folder.parents):
        raise ValueError("انتقال پوشه به داخل خودش مجاز نیست")
    dst = _inside(base, dst_folder / src.name, allow_root=False)
    if dst.exists():
        raise FileExistsError("در مقصد موردنظر موردی با همین نام وجود دارد")
    src.rename(dst)
    return dst.relative_to(base).as_posix()


def search_files(root: str | Path, query: str, limit: int = 500) -> list[dict]:
    base = _root(root)
    needle = query.casefold().strip()
    if not needle:
        return []
    results = []
    for current, dirs, files in os.walk(base, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(current) / d).is_symlink()]
        for name in dirs + files:
            if needle in name.casefold():
                p = Path(current) / name
                try:
                    if p.is_symlink():
                        continue
                    st = p.stat()
                    results.append({"name": name, "relative": p.relative_to(base).as_posix(),
                                    "kind": "folder" if p.is_dir() else "file", "size": st.st_size if p.is_file() else 0,
                                    "modified": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                                    "extension": p.suffix.lower()})
                    if len(results) >= limit:
                        return results
                except OSError:
                    pass
    return results
