from __future__ import annotations

"""ServerEtcher Plugin Studio — Flet 0.28.x compatible backend and UI.

AI code generation is opt-in and requires an OpenAI-compatible endpoint configured
through environment variables. No source code is transmitted without explicit consent.
"""

import difflib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_HOME = Path(os.environ.get("SERVERETCHER_HOME", Path.home() / ".serveretcher")).expanduser().resolve()
PROJECTS_DIR = APP_HOME / "plugin_projects"
BACKUP_DIR = APP_HOME / "plugin_backups"
STATE_FILE = APP_HOME / "plugin_studio_state.json"
for _directory in (PROJECTS_DIR, BACKUP_DIR):
    _directory.mkdir(parents=True, exist_ok=True)

_LOCK = threading.RLock()
_IGNORED_DIRS = {".git", ".idea", ".vscode", "target", "node_modules", "__pycache__", ".venv", "venv"}
_ALLOWED_TEXT_SUFFIXES = {".java", ".xml", ".yml", ".yaml", ".json", ".properties", ".md", ".txt", ".toml", ".gradle", ".kts"}


def _project_root(project_path: str | Path) -> Path:
    root = Path(project_path).expanduser().resolve()
    if not root.is_dir() or not root.is_relative_to(PROJECTS_DIR.resolve()):
        raise ValueError("پروژه خارج از فضای Plugin Studio است یا وجود ندارد.")
    return root


def _safe_file(project_path: str | Path, relative_path: str | Path) -> Path:
    root = _project_root(project_path)
    rel = Path(relative_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("مسیر فایل معتبر نیست.")
    target = (root / rel).resolve()
    if not target.is_relative_to(root):
        raise ValueError("دسترسی خارج از پوشه پروژه مجاز نیست.")
    # Reject symlink components, not just the final path.
    cursor = root
    for part in rel.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ValueError("مسیرهای symbolic link پشتیبانی نمی‌شوند.")
    return target


def list_projects() -> list[dict[str, Any]]:
    """Compatibility API used by ServerEtcher's navigation/dashboard."""
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    result = []
    for folder in PROJECTS_DIR.iterdir():
        if folder.is_dir() and not folder.is_symlink():
            result.append({
                "name": folder.name,
                "path": str(folder),
                "has_pom": (folder / "pom.xml").is_file(),
                "has_src": (folder / "src").is_dir(),
            })
    return sorted(result, key=lambda item: item["name"].casefold())


def create_project(name: str, group_id: str = "dev.serveretcher", version: str = "1.0.0") -> str:
    name = name.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise ValueError("نام پروژه باید فقط شامل حروف انگلیسی، عدد، نقطه، خط تیره یا زیرخط باشد.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", group_id):
        raise ValueError("Group ID معتبر نیست.")
    root = (PROJECTS_DIR / name).resolve()
    if root.exists():
        raise FileExistsError("پروژه‌ای با این نام وجود دارد.")
    package_path = Path(*group_id.split("."))
    java_dir = root / "src" / "main" / "java" / package_path
    resources_dir = root / "src" / "main" / "resources"
    java_dir.mkdir(parents=True)
    resources_dir.mkdir(parents=True)
    safe_artifact = re.sub(r"[^A-Za-z0-9_.-]", "-", name).lower()
    pom = f'''<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>{group_id}</groupId>
  <artifactId>{safe_artifact}</artifactId>
  <version>{version}</version>
  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
'''
    (root / "pom.xml").write_text(pom, encoding="utf-8")
    (resources_dir / "plugin.yml").write_text(
        f"name: {name}\nversion: {version}\nmain: {group_id}.Main\napi-version: '1.21'\n",
        encoding="utf-8",
    )
    main_java = f'''package {group_id};

public final class Main {{
    private Main() {{}}

    public static void main(String[] args) {{
        System.out.println("{name} plugin project ready");
    }}
}}
'''
    (java_dir / "Main.java").write_text(main_java, encoding="utf-8")
    return str(root)


def list_files(project_path: str) -> list[str]:
    root = _project_root(project_path)
    found: list[str] = []
    for path in root.rglob("*"):
        if any(part in _IGNORED_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_symlink() or not path.is_file():
            continue
        if path.suffix.lower() in _ALLOWED_TEXT_SUFFIXES or path.name in {"pom.xml", "plugin.yml"}:
            found.append(path.relative_to(root).as_posix())
    return sorted(found, key=str.casefold)


def read_file(project_path: str, relative_path: str) -> str:
    target = _safe_file(project_path, relative_path)
    if not target.is_file() or target.stat().st_size > 2_000_000:
        raise ValueError("فایل وجود ندارد یا برای ویرایش بیش از حد بزرگ است.")
    return target.read_text(encoding="utf-8")


def _backup_file(project_path: str, relative_path: str, target: Path) -> str | None:
    if not target.exists():
        return None
    root = _project_root(project_path)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    backup = BACKUP_DIR / root.name / Path(relative_path)
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup_path = backup.with_name(f"{backup.name}.{stamp}.bak")
    shutil.copy2(target, backup_path)
    return str(backup_path)


def save_file(project_path: str, relative_path: str, content: str) -> dict[str, Any]:
    target = _safe_file(project_path, relative_path)
    if not isinstance(content, str) or len(content.encode("utf-8")) > 2_000_000:
        raise ValueError("محتوای فایل نامعتبر یا بیش از حد بزرگ است.")
    with _LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        backup = _backup_file(project_path, relative_path, target)
        fd, temp_name = tempfile.mkstemp(prefix=".se-write-", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, target)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
    return {"success": True, "path": str(target), "backup": backup}


def preview_diff(old_content: str, new_content: str, filename: str = "source") -> str:
    return "".join(difflib.unified_diff(
        old_content.splitlines(keepends=True),
        new_content.splitlines(keepends=True),
        fromfile=f"a/{filename}", tofile=f"b/{filename}",
    ))


def apply_update(project_path: str, relative_path: str, new_content: str, approved: bool = False) -> dict[str, Any]:
    if not approved:
        raise PermissionError("برای اعمال تغییرات باید تأیید صریح انجام شود.")
    old = read_file(project_path, relative_path)
    diff = preview_diff(old, new_content, relative_path)
    if not diff:
        return {"success": True, "changed": False, "diff": ""}
    saved = save_file(project_path, relative_path, new_content)
    return {"success": True, "changed": True, "diff": diff, **saved}


def list_backups(project_path: str, relative_path: str) -> list[Path]:
    root = _project_root(project_path)
    rel = Path(relative_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("مسیر فایل نامعتبر است.")
    folder = BACKUP_DIR / root.name / rel.parent
    if not folder.is_dir():
        return []
    return sorted(folder.glob(f"{rel.name}.*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)


def rollback(project_path: str, relative_path: str, backup_index: int = 0) -> dict[str, Any]:
    target = _safe_file(project_path, relative_path)
    backups = list_backups(project_path, relative_path)
    if not backups:
        raise FileNotFoundError("برای این فایل نسخه پشتیبانی وجود ندارد.")
    if backup_index < 0 or backup_index >= len(backups):
        raise IndexError("نسخه پشتیبان انتخاب‌شده وجود ندارد.")
    selected = backups[backup_index]
    content = selected.read_text(encoding="utf-8")
    saved = save_file(project_path, relative_path, content)
    return {"success": True, "restored_from": str(selected), **saved}


def build_project(project_path: str, timeout: int = 180) -> dict[str, Any]:
    root = _project_root(project_path)
    if not (root / "pom.xml").is_file():
        raise ValueError("فایل pom.xml پیدا نشد؛ این پروژه Maven نیست.")
    if os.name == "nt":
        command = ["mvn.cmd", "-B", "clean", "package"]
    else:
        command = ["mvn", "-B", "clean", "package"]
    try:
        completed = subprocess.run(command, cwd=root, capture_output=True, text=True,
                                   timeout=max(15, min(timeout, 600)), shell=False)
        return {"success": completed.returncode == 0, "returncode": completed.returncode,
                "stdout": completed.stdout[-16000:], "stderr": completed.stderr[-16000:]}
    except FileNotFoundError:
        return {"success": False, "error": "Maven در PATH پیدا نشد. نصب Maven و تنظیم PATH را بررسی کنید."}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "زمان Build تمام شد؛ خروجی Maven را بررسی کنید."}


def ai_is_configured() -> bool:
    return bool(os.environ.get("SERVERETCHER_AI_API_KEY") and os.environ.get("SERVERETCHER_AI_MODEL"))


def generate_update(instruction: str, source_code: str, filename: str, *, consent: bool = False) -> str:
    """Call an explicitly configured OpenAI-compatible endpoint after user consent."""
    if not consent:
        raise PermissionError("ارسال کد به سرویس هوش مصنوعی نیازمند اجازه صریح است.")
    if not ai_is_configured():
        raise RuntimeError("AI تنظیم نشده است. متغیرهای SERVERETCHER_AI_BASE_URL، SERVERETCHER_AI_API_KEY و SERVERETCHER_AI_MODEL را تنظیم کنید.")
    if not instruction.strip():
        raise ValueError("شرح تغییرات خالی است.")
    base = os.environ.get("SERVERETCHER_AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    endpoint = base + "/chat/completions"
    model = os.environ["SERVERETCHER_AI_MODEL"]
    api_key = os.environ["SERVERETCHER_AI_API_KEY"]
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "You are a senior Java plugin engineer. Return only the complete updated file content. Do not use Markdown fences. Preserve unrelated behavior. If the requested change is unsafe or underspecified, explain that instead of inventing APIs."},
            {"role": "user", "content": f"File: {filename}\nTask:\n{instruction}\n\nCurrent file content:\n{source_code}"},
        ],
    }
    request = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode("utf-8", errors="replace")
        raise RuntimeError(f"AI API error {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"اتصال به AI برقرار نشد: {exc.reason}") from exc
    try:
        content = result["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("پاسخ سرویس AI ساختار قابل‌قبولی ندارد.") from exc
    if content.startswith("```"):
        content = re.sub(r"^```(?:java|xml|yaml|yml|text)?\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
    if not content.strip():
        raise RuntimeError("AI محتوای خالی برگرداند.")
    return content


def plugin_studio_view(page):
    """Build the Plugin Studio page using the ServerEtcher Flet 0.28.x UI."""
    import flet as ft

    BG, PANEL, PANEL2, LINE = "#080B14", "#101727", "#151F33", "#26334B"
    TEXT, MUTED, CYAN, PURPLE, GREEN, RED = "#F1F5FF", "#94A3B8", "#4DE1D2", "#9B8CFF", "#56D69B", "#FF7185"
    state: dict[str, Any] = {"project": None, "file": None, "original": "", "proposal": None}
    project_dd = ft.Dropdown(label="پروژه", width=280, options=[])
    file_dd = ft.Dropdown(label="فایل", width=440, options=[])
    editor = ft.TextField(label="ویرایشگر کد", multiline=True, min_lines=18, max_lines=26, expand=True,
                          text_size=12, border_radius=12, text_style=ft.TextStyle(font_family="Consolas"))
    task = ft.TextField(label="توضیح تغییر موردنظر (فارسی یا انگلیسی)", multiline=True, min_lines=2, max_lines=4, expand=True)
    diff_box = ft.TextField(label="پیش‌نمایش Diff — قبل از اعمال بررسی کنید", multiline=True,
                            min_lines=8, max_lines=14, read_only=True, text_size=11, expand=True)
    log = ft.Text("محیط توسعه افزونه آماده است.", color=MUTED, selectable=True, size=11)
    consent = ft.Checkbox(label="اجازه می‌دهم محتوای فایل انتخاب‌شده برای تولید تغییرات به سرویس AI تنظیم‌شده ارسال شود.", value=False)
    busy = ft.ProgressRing(visible=False, width=18, height=18, stroke_width=2)

    def notify(message: str, error: bool = False):
        log.value = str(message)
        log.color = RED if error else GREEN
        page.update()

    def refresh_projects(_=None):
        projects = list_projects()
        project_dd.options = [ft.dropdown.Option(key=p["path"], text=p["name"]) for p in projects]
        if state["project"] and state["project"] not in [p["path"] for p in projects]:
            state["project"] = None
        page.update()

    def on_project_change(_):
        state["project"] = project_dd.value
        state["file"] = None
        state["proposal"] = None
        file_dd.options = [ft.dropdown.Option(key=f, text=f) for f in list_files(state["project"])] if state["project"] else []
        file_dd.value = None
        editor.value = ""
        diff_box.value = ""
        page.update()

    def on_file_change(_):
        if not state["project"] or not file_dd.value:
            return
        try:
            state["file"] = file_dd.value
            state["original"] = read_file(state["project"], state["file"])
            state["proposal"] = None
            editor.value = state["original"]
            diff_box.value = ""
            notify(f"فایل {state['file']} بارگذاری شد.")
        except Exception as exc:
            notify(exc, True)

    def save_current(_=None):
        if not state["project"] or not state["file"]:
            notify("ابتدا پروژه و فایل را انتخاب کنید.", True); return
        try:
            save_file(state["project"], state["file"], editor.value or "")
            state["original"] = editor.value or ""
            state["proposal"] = None
            notify("ذخیره شد؛ نسخه قبلی در Backup نگهداری شد.")
        except Exception as exc:
            notify(exc, True)

    def preview_current(_=None):
        if not state["file"]:
            notify("ابتدا یک فایل انتخاب کنید.", True); return
        proposed = editor.value or ""
        diff = preview_diff(state["original"], proposed, state["file"])
        state["proposal"] = proposed
        diff_box.value = diff or "تغییری شناسایی نشد."
        notify("پیش‌نمایش آماده است. قبل از اعمال، تغییرات را بررسی کنید.")

    def apply_current(_=None):
        if state["proposal"] is None:
            notify("ابتدا Preview Diff را اجرا کنید.", True); return
        try:
            result = apply_update(state["project"], state["file"], state["proposal"], approved=True)
            state["original"] = state["proposal"]
            state["proposal"] = None
            notify("تغییرات اعمال شد و نسخه پشتیبان ساخته شد." if result["changed"] else "فایلی برای تغییر وجود نداشت.")
        except Exception as exc:
            notify(exc, True)

    def rollback_current(_=None):
        if not state["project"] or not state["file"]:
            notify("ابتدا پروژه و فایل را انتخاب کنید.", True); return
        try:
            rollback(state["project"], state["file"])
            state["original"] = read_file(state["project"], state["file"])
            state["proposal"] = None
            editor.value = state["original"]
            diff_box.value = ""
            notify("آخرین نسخه پشتیبان بازیابی شد.")
        except Exception as exc:
            notify(exc, True)

    def build_current(_=None):
        if not state["project"]:
            notify("ابتدا پروژه را انتخاب کنید.", True); return
        notify("Maven Build در حال اجراست…")
        busy.visible = True
        page.update()
        result = build_project(state["project"])
        busy.visible = False
        if result["success"]:
            notify("Build موفق بود. خروجی در target قرار دارد.\n" + result.get("stdout", "")[-5000:])
        else:
            notify("Build ناموفق بود.\n" + result.get("error", result.get("stderr", ""))[-5000:], True)
        page.update()

    def generate_current(_=None):
        if not state["project"] or not state["file"]:
            notify("ابتدا پروژه و فایل را انتخاب کنید.", True); return
        if not consent.value:
            notify("برای ارسال سورس به سرویس AI، گزینه رضایت را فعال کنید.", True); return
        try:
            proposed = generate_update(task.value or "", state["original"], state["file"], consent=True)
            state["proposal"] = proposed
            editor.value = proposed
            diff_box.value = preview_diff(state["original"], proposed, state["file"]) or "بدون تغییر"
            notify("پیشنهاد AI آماده شد. هنوز روی فایل ذخیره نشده؛ Diff را بررسی و سپس Apply کنید.")
        except Exception as exc:
            notify(exc, True)

    new_name = ft.TextField(label="نام پروژه جدید", width=220)
    group_id = ft.TextField(label="Java package / Group ID", value="dev.serveretcher", width=260)
    def create_new(_=None):
        try:
            path = create_project(new_name.value or "", group_id.value or "dev.serveretcher")
            refresh_projects()
            project_dd.value = path
            on_project_change(None)
            notify(f"پروژه ساخته شد: {path}")
        except Exception as exc:
            notify(exc, True)

    header = ft.Row([
        ft.Column([ft.Text("Plugin Studio", size=25, weight=ft.FontWeight.BOLD, color=TEXT),
                   ft.Text("Java · Maven · AI Code Assistant · Safe Updates", size=11, color=MUTED)], spacing=3, expand=True),
        ft.Container(bgcolor="#242044", border_radius=13, padding=12, content=ft.Icon(ft.Icons.CODE_ROUNDED, color=PURPLE, size=25)),
        ft.IconButton(ft.Icons.REFRESH_ROUNDED, tooltip="بازخوانی پروژه‌ها", icon_color=CYAN, on_click=refresh_projects),
    ])
    project_card = ft.Container(bgcolor=PANEL, border=ft.border.all(1, LINE), border_radius=16, padding=16,
        content=ft.Column([ft.Text("مدیریت پروژه", color=TEXT, weight=ft.FontWeight.BOLD),
            ft.Row([project_dd, file_dd], wrap=True),
            ft.Row([new_name, group_id, ft.FilledButton("پروژه جدید", icon=ft.Icons.ADD_ROUNDED, on_click=create_new)], wrap=True)], spacing=12))
    actions = ft.Row([
        ft.FilledButton("ذخیره", icon=ft.Icons.SAVE_ROUNDED, on_click=save_current),
        ft.OutlinedButton("Preview Diff", icon=ft.Icons.DIFFERENCE_ROUNDED, on_click=preview_current),
        ft.FilledButton("اعمال تغییرات", icon=ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED, on_click=apply_current),
        ft.OutlinedButton("بازگردانی", icon=ft.Icons.HISTORY_ROUNDED, on_click=rollback_current),
        ft.OutlinedButton("Maven Build", icon=ft.Icons.BUILD_ROUNDED, on_click=build_current),
    ], wrap=True)
    ai_card = ft.Container(bgcolor=PANEL, border=ft.border.all(1, LINE), border_radius=16, padding=16,
        content=ft.Column([ft.Row([ft.Icon(ft.Icons.AUTO_AWESOME, color=PURPLE), ft.Text("AI Code Update", color=TEXT, weight=ft.FontWeight.BOLD)]),
            task, consent, ft.Row([ft.FilledButton("تولید پیشنهاد کد", icon=ft.Icons.AUTO_FIX_HIGH_ROUNDED, on_click=generate_current), busy])], spacing=10))
    return ft.Column([
        header,
        ft.Text("کد قبل از اعمال تغییر نمی‌کند؛ هر ذخیره نسخه پشتیبان دارد و امکان Rollback فراهم است.", color=MUTED, size=11),
        project_card,
        actions,
        ft.Container(bgcolor=PANEL, border=ft.border.all(1, LINE), border_radius=16, padding=12, content=editor, expand=True),
        ai_card,
        ft.Container(bgcolor="#070A10", border=ft.border.all(1, LINE), border_radius=12, padding=12, content=diff_box),
        ft.Container(bgcolor=PANEL2, border_radius=10, padding=10, content=log),
    ], expand=True, spacing=12, scroll=ft.ScrollMode.AUTO)
