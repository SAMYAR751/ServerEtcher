from __future__ import annotations

import asyncio
import platform
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

import flet as ft
import psutil

from app import hosting_manager as hm
from app import server_manager as sm
from app.monitor import system_stats
from app import network_tools, plugin_studio, website_builder, updater

VERSION = "1.0.0"
BUILD = "361"
BG = "#090D18"
SIDEBAR = "#0D1422"
PANEL = "#121C2D"
PANEL_ALT = "#17243A"
LINE = "#26364F"
TEXT = "#F3F6FC"
MUTED = "#94A3B8"
CYAN = "#49D9D0"
PURPLE = "#A78BFA"
GREEN = "#45D49A"
RED = "#FB7185"
AMBER = "#FBBF24"

TRANSLATIONS = {
    "Dashboard": "داشبورد", "Minecraft Servers": "سرورهای Minecraft",
    "Website Hosting": "میزبانی وب‌سایت", "System Health": "سلامت سیستم",
    "Settings": "تنظیمات", "Overview of your workstation and managed services": "نمای کلی سیستم و سرویس‌های مدیریت‌شده",
    "CPU Usage": "مصرف پردازنده", "Memory Usage": "مصرف حافظه", "Disk Usage": "مصرف دیسک",
    "Minecraft Server": "سرور Minecraft", "Website Service": "سرویس وب‌سایت",
    "Operating System": "سیستم‌عامل", "Network & Connectivity": "شبکه و اتصال",
    "Public IP": "IP عمومی", "Internet Latency": "تأخیر اینترنت", "Local Services": "سرویس‌های محلی",
    "Quick Actions": "دسترسی سریع", "Recent Activity": "فعالیت‌های اخیر",
    "Refresh Dashboard": "بازخوانی داشبورد", "Create Minecraft Server": "ساخت سرور Minecraft",
    "Open Website Settings": "تنظیمات وب‌سایت", "Run Diagnostics": "اجرای عیب‌یابی",
    "Security & Deployment": "امنیت و استقرار", "Local-only control panel": "پنل مدیریت فقط محلی",
    "This dashboard does not expose services to the public internet.": "این داشبورد سرویس‌ها را در اینترنت عمومی منتشر نمی‌کند.",
    "Running": "در حال اجرا", "Stopped": "متوقف", "Unknown": "نامشخص",
    "Ready": "آماده به کار", "Version": "نسخه", "Build": "بیلد",
    "Select a server": "یک سرور انتخاب کنید", "Create Server": "ساخت سرور",
    "Refresh List": "بازخوانی فهرست", "Start": "اجرا", "Stop Safely": "توقف امن",
    "Backup": "پشتیبان‌گیری", "Export Package": "ساخت بسته انتقال",
    "Server List": "فهرست سرورها", "Server Controls": "کنترل سرور",
    "Console Output": "خروجی کنسول", "No servers have been created yet.": "هنوز سروری ساخته نشده است.",
    "Website Directory": "مسیر پوشه وب‌سایت", "Local Port": "پورت محلی",
    "Hosting Mode": "حالت میزبانی", "Save Settings": "ذخیره تنظیمات",
    "Start Website": "اجرای وب‌سایت", "Stop Website": "توقف وب‌سایت",
    "Create Deployment Package": "ساخت بسته استقرار", "Local service is bound to 127.0.0.1.": "سرویس محلی فقط روی 127.0.0.1 اجرا می‌شود.",
    "Machine Information": "اطلاعات سیستم", "Detected Dependencies": "پیش‌نیازهای شناسایی‌شده",
    "Recommendations": "پیشنهادها", "Application Language": "زبان برنامه",
    "English": "English", "Persian": "فارسی", "Language changes are saved automatically.": "تغییر زبان به‌صورت خودکار ذخیره می‌شود.",
    "About ServerEtcher": "درباره ServerEtcher", "Data Directory": "مسیر داده‌ها",
    "Security Notice": "نکته امنیتی", "Local": "محلی", "Private": "خصوصی",
    "Home": "خانگی", "Public · Package only": "عمومی · فقط بسته استقرار",
    "Java": "Java", "PHP": "PHP", "MySQL / MariaDB": "MySQL / MariaDB",
    "Apache": "Apache", "Python": "Python", "Installed": "نصب شده",
    "Not detected": "شناسایی نشد", "No recent events recorded.": "هنوز رویدادی ثبت نشده است.",
    "System uptime": "مدت روشن بودن سیستم", "Processor threads": "تعداد رشته پردازنده",
    "Available memory": "حافظه در دسترس", "Free disk space": "فضای خالی دیسک",
    "Last checked": "آخرین بررسی", "Open": "باز کردن", "Save": "ذخیره",
    "Cancel": "انصراف", "Name": "نام", "Minecraft Version": "نسخه Minecraft",
    "Allocated RAM": "حافظه اختصاصی", "Create": "ایجاد", "Choose a language for the interface.": "زبان رابط کاربری را انتخاب کنید.",
    "Language updated.": "زبان با موفقیت تغییر کرد.", "The selected server is not available.": "سرور انتخاب‌شده در دسترس نیست.",
    "No log output yet.": "هنوز خروجی لاگی وجود ندارد.", "Online": "آنلاین", "Offline": "آفلاین",
    "Checking…": "در حال بررسی…", "Not configured": "پیکربندی نشده",
    "Deployment packages do not publish your computer automatically.": "بسته استقرار، کامپیوتر شما را خودکار در اینترنت منتشر نمی‌کند.",
}


def main(page: ft.Page):
    language = {"value": "en"}
    try:
        from app.i18n import load_language, save_language
        language["value"] = load_language()
    except Exception:
        pass

    def tr(value: str) -> str:
        if language["value"] == "fa":
            return TRANSLATIONS.get(value, value)
        return value

    page.title = f"ServerEtcher {VERSION} · Build {BUILD}"
    page.bgcolor = BG
    page.padding = 0
    page.spacing = 0
    page.rtl = language["value"] == "fa"
    page.theme_mode = ft.ThemeMode.DARK
    page.fonts = {
        "ServerEtcher": "fonts/ServerEtcherArabic-Regular.ttf",
        "ServerEtcherBold": "fonts/ServerEtcherArabic-Bold.ttf",
    }
    page.theme = ft.Theme(
        color_scheme_seed=PURPLE,
        font_family="ServerEtcher",
        use_material3=True,
    )
    # Compact default window size; users can still resize it.
    page.window.width = 1120
    page.window.height = 720
    page.window.min_width = 900
    page.window.min_height = 600
    page.window.center()

    current_page = {"index": 0}
    nav_buttons: list[ft.Container] = []
    page_content = ft.Container(expand=True, padding=24)
    status_label = ft.Text(tr("Ready"), color=GREEN, size=11)
    toast = ft.SnackBar(content=ft.Text(""), bgcolor=PANEL_ALT)
    page.overlay.append(toast)
    last_snapshot: dict[str, Any] = {}

    def notify(message: str, error: bool = False):
        toast.content = ft.Text(str(message), color=TEXT)
        toast.bgcolor = "#512333" if error else "#173D3B"
        toast.open = True
        page.update()

    def panel(title: str, subtitle: str | None = None, icon=ft.Icons.AUTO_AWESOME, body=None, expand=False):
        heading = ft.Row(
            [
                ft.Container(
                    width=36, height=36, border_radius=11,
                    bgcolor="#202D45", alignment=ft.alignment.center,
                    content=ft.Icon(icon, color=CYAN, size=19),
                ),
                ft.Column(
                    [ft.Text(title, color=TEXT, size=14, weight=ft.FontWeight.BOLD)]
                    + ([ft.Text(subtitle, color=MUTED, size=10)] if subtitle else []),
                    spacing=3, expand=True,
                ),
            ], spacing=10,
        )
        controls = [heading]
        if body is not None:
            controls.append(body)
        return ft.Container(
            expand=expand, bgcolor=PANEL, border=ft.border.all(1, LINE),
            border_radius=17, padding=17,
            content=ft.Column(controls, spacing=14, tight=True),
        )

    def metric(title: str, value: str, percent: float, icon, tint=CYAN, footnote: str = ""):
        percent = max(0.0, min(100.0, float(percent or 0)))
        return ft.Container(
            expand=True, bgcolor=PANEL, border=ft.border.all(1, LINE),
            border_radius=17, padding=16,
            content=ft.Column(
                [
                    ft.Row(
                        [ft.Icon(icon, color=tint, size=19), ft.Text(title, color=MUTED, size=11, expand=True)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Text(value, color=TEXT, size=23, weight=ft.FontWeight.BOLD),
                    ft.ProgressBar(value=percent / 100, color=tint, bgcolor="#27354A", height=6, border_radius=5),
                    ft.Text(footnote or f"{percent:.0f}%", color=MUTED, size=10),
                ], spacing=9,
            ),
        )

    def header(title: str, subtitle: str, icon):
        return ft.Row(
            [
                ft.Column(
                    [ft.Text(title, color=TEXT, size=25, weight=ft.FontWeight.BOLD),
                     ft.Text(subtitle, color=MUTED, size=11)], spacing=4, expand=True,
                ),
                ft.Container(
                    width=48, height=48, border_radius=15, bgcolor=PANEL_ALT,
                    alignment=ft.alignment.center,
                    content=ft.Icon(icon, color=CYAN, size=24),
                ),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )

    def safe_website_status():
        try:
            return hm.status()
        except Exception:
            return {"website_running": False, "website_url": None, "website_port": 8088}

    def safe_servers():
        try:
            return sm.list_servers()
        except Exception:
            return []

    def uptime_text(seconds: int) -> str:
        seconds = max(0, int(seconds))
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        return f"{days}d {hours}h {minutes}m" if days else f"{hours}h {minutes}m"

    def dashboard_view():
        try:
            stats = system_stats()
        except Exception as exc:
            stats = {
                "cpu_percent": 0, "ram_percent": 0, "ram_used_gb": 0,
                "ram_total_gb": 0, "disk_percent": 0, "disk_used_gb": 0,
                "disk_total_gb": 0, "uptime_seconds": 0,
            }
            error_note = str(exc)
        else:
            error_note = ""

        servers = safe_servers()
        web = safe_website_status()
        running_servers = sum(1 for item in servers if item.get("running"))
        cpu = float(stats.get("cpu_percent", 0) or 0)
        ram = float(stats.get("ram_percent", 0) or 0)
        disk = float(stats.get("disk_percent", 0) or 0)

        metric_row = ft.Row(
            [
                metric(tr("CPU Usage"), f"{cpu:.0f}%", cpu, ft.Icons.MEMORY_ROUNDED, PURPLE,
                       f"{psutil.cpu_count(logical=True) or 0} {tr('Processor threads')}"),
                metric(tr("Memory Usage"), f"{stats.get('ram_used_gb', 0):.1f} / {stats.get('ram_total_gb', 0):.1f} GB", ram,
                       ft.Icons.DEVELOPER_BOARD_ROUNDED, CYAN, f"{100-ram:.0f}% {tr('Available memory')}"),
                metric(tr("Disk Usage"), f"{stats.get('disk_used_gb', 0):.1f} / {stats.get('disk_total_gb', 0):.1f} GB", disk,
                       ft.Icons.STORAGE_ROUNDED, GREEN, f"{100-disk:.0f}% {tr('Free disk space')}"),
            ], spacing=12,
        )

        minecraft_state = tr("Running") if running_servers else tr("Stopped")
        website_state = tr("Running") if web.get("website_running") else tr("Stopped")
        services = ft.Column(
            [
                service_line(tr("Minecraft Server"), f"{running_servers} / {len(servers)}", minecraft_state,
                             running_servers > 0, ft.Icons.GAMES_ROUNDED),
                ft.Divider(color=LINE, height=1),
                service_line(tr("Website Service"), str(web.get("website_url") or f"127.0.0.1:{web.get('website_port', 8088)}"),
                             website_state, bool(web.get("website_running")), ft.Icons.LANGUAGE_ROUNDED),
            ], spacing=8,
        )

        system_info = ft.Column(
            [
                info_line(tr("Operating System"), f"{platform.system()} {platform.release()}"),
                info_line(tr("Processor threads"), str(psutil.cpu_count(logical=True) or "—")),
                info_line(tr("System uptime"), uptime_text(stats.get("uptime_seconds", 0))),
                info_line(tr("Last checked"), datetime.now().astimezone().strftime("%H:%M:%S")),
            ], spacing=10,
        )

        network_info = ft.Column(
            [
                info_line(tr("Public IP"), str(last_snapshot.get("ip") or tr("Checking…"))),
                info_line(tr("Internet Latency"), str(last_snapshot.get("latency") or tr("Unknown"))),
                info_line(tr("Local Services"), "127.0.0.1"),
            ], spacing=10,
        )

        actions = ft.Row(
            [
                ft.FilledButton(tr("Create Minecraft Server"), icon=ft.Icons.ADD_ROUNDED,
                                on_click=lambda e: navigate(1)),
                ft.OutlinedButton(tr("Open Website Settings"), icon=ft.Icons.WEB_ROUNDED,
                                  on_click=lambda e: navigate(2)),
                ft.OutlinedButton(tr("Run Diagnostics"), icon=ft.Icons.HEALTH_AND_SAFETY_ROUNDED,
                                  on_click=lambda e: navigate(3)),
                ft.OutlinedButton(tr("Refresh Dashboard"), icon=ft.Icons.REFRESH_ROUNDED,
                                  on_click=lambda e: refresh_dashboard()),
            ], wrap=True, spacing=9,
        )

        activity_items = []
        try:
            from app import store
            for event in store.events(5):
                activity_items.append(
                    ft.Row(
                        [
                            ft.Icon(
                                ft.Icons.ERROR_OUTLINE if event.get("level") == "error" else ft.Icons.INFO_OUTLINE,
                                color=RED if event.get("level") == "error" else CYAN, size=17,
                            ),
                            ft.Column(
                                [ft.Text(event.get("title", "Event"), color=TEXT, size=11),
                                 ft.Text(event.get("created_at", ""), color=MUTED, size=9)],
                                spacing=2, expand=True,
                            ),
                        ], spacing=9,
                    )
                )
        except Exception:
            pass
        if not activity_items:
            activity_items = [ft.Text(tr("No recent events recorded."), color=MUTED, size=11)]

        security = ft.Container(
            bgcolor="#132B2D", border=ft.border.all(1, "#235154"), border_radius=15,
            padding=15,
            content=ft.Row(
                [ft.Icon(ft.Icons.SHIELD_OUTLINED, color=CYAN, size=23),
                 ft.Column(
                     [ft.Text(tr("Security & Deployment"), color=TEXT, weight=ft.FontWeight.BOLD, size=12),
                      ft.Text(tr("This dashboard does not expose services to the public internet."), color="#A8C9C8", size=10)],
                     spacing=4, expand=True,
                 ),
                 ft.Container(bgcolor="#1B4544", border_radius=20, padding=ft.padding.symmetric(horizontal=10, vertical=6),
                             content=ft.Text(tr("Local-only control panel"), color=CYAN, size=9)),
                ], spacing=10,
            ),
        )

        content = [
            header(tr("Dashboard"), tr("Overview of your workstation and managed services"), ft.Icons.DASHBOARD_ROUNDED),
            metric_row,
            ft.ResponsiveRow(
                [
                    ft.Container(content=panel(tr("Local Services"), tr("Minecraft and website status"), ft.Icons.DNS_ROUNDED, services), col={"sm": 12, "md": 6}),
                    ft.Container(content=panel(tr("Operating System"), tr("Live workstation details"), ft.Icons.COMPUTER_ROUNDED, system_info), col={"sm": 12, "md": 6}),
                ], spacing=12, run_spacing=12,
            ),
            ft.ResponsiveRow(
                [
                    ft.Container(content=panel(tr("Network & Connectivity"), tr("Network status overview"), ft.Icons.WIFI_ROUNDED, network_info), col={"sm": 12, "md": 6}),
                    ft.Container(content=panel(tr("Recent Activity"), tr("Latest application events"), ft.Icons.HISTORY_ROUNDED,
                                                ft.Column(activity_items, spacing=10)), col={"sm": 12, "md": 6}),
                ], spacing=12, run_spacing=12,
            ),
            panel(tr("Quick Actions"), tr("Common tasks"), ft.Icons.BOLT_ROUNDED, actions),
            security,
        ]
        if error_note:
            content.append(ft.Text(error_note, color=AMBER, size=10))
        return ft.Column(content, spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    def info_line(label: str, value: str):
        return ft.Row(
            [ft.Text(label, color=MUTED, size=10, expand=True),
             ft.Text(value, color=TEXT, size=10, text_align=ft.TextAlign.RIGHT)],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )

    def service_line(title: str, detail: str, state: str, running: bool, icon):
        return ft.Row(
            [
                ft.Container(width=36, height=36, bgcolor=PANEL_ALT, border_radius=11,
                             alignment=ft.alignment.center, content=ft.Icon(icon, color=CYAN, size=18)),
                ft.Column([ft.Text(title, color=TEXT, size=11, weight=ft.FontWeight.BOLD),
                           ft.Text(detail, color=MUTED, size=9)], spacing=2, expand=True),
                ft.Container(bgcolor="#14392F" if running else "#332A24", border_radius=20,
                             padding=ft.padding.symmetric(horizontal=9, vertical=5),
                             content=ft.Text(state, color=GREEN if running else AMBER, size=9)),
            ], spacing=9,
        )

    def refresh_dashboard():
        try:
            page_content.content = dashboard_view()
            page.update()
        except Exception as exc:
            notify(f"Dashboard error: {exc}", True)

    # ---- Minecraft page ----
    server_dropdown = ft.Dropdown(label=tr("Select a server"), width=300, options=[])
    server_list = ft.Column(spacing=8)
    console_output = ft.Text(tr("No log output yet."), color=MUTED, size=10, selectable=True)

    def refresh_servers():
        try:
            servers = safe_servers()
            server_list.controls.clear()
            if not servers:
                server_list.controls.append(
                    ft.Container(padding=18, bgcolor=PANEL_ALT, border_radius=12,
                                 content=ft.Text(tr("No servers have been created yet."), color=MUTED, size=11))
                )
            for server in servers:
                running = bool(server.get("running"))
                server_list.controls.append(
                    ft.Container(
                        bgcolor=PANEL_ALT, border_radius=12, padding=12,
                        content=ft.Row(
                            [ft.Icon(ft.Icons.DNS_ROUNDED, color=GREEN if running else MUTED),
                             ft.Column([ft.Text(server.get("name", "Server"), color=TEXT, size=11, weight=ft.FontWeight.BOLD),
                                        ft.Text(tr("Running") if running else tr("Stopped"), color=GREEN if running else MUTED, size=9)],
                                       spacing=2, expand=True),
                             ft.Text("EULA ✓" if server.get("eula_accepted") else "EULA !",
                                     color=GREEN if server.get("eula_accepted") else AMBER, size=9)],
                            spacing=10,
                        ),
                    )
                )
            names = [item.get("name") for item in servers]
            server_dropdown.options = [ft.dropdown.Option(name) for name in names]
            if server_dropdown.value not in names:
                server_dropdown.value = names[0] if names else None
            page.update()
        except Exception as exc:
            notify(f"Server list error: {exc}", True)

    def selected_server_name():
        name = server_dropdown.value
        if not name:
            raise ValueError(tr("The selected server is not available."))
        return name

    def server_action(action):
        try:
            name = selected_server_name()
            result = action(name)
            notify(result.get("message", "Done"), not result.get("ok", True))
            try:
                console_output.value = sm.server_status(name).get("log") or tr("No log output yet.")
            except Exception:
                console_output.value = tr("No log output yet.")
            refresh_servers()
            page.update()
        except Exception as exc:
            notify(str(exc), True)

    async def create_server_dialog(_=None):
        name = ft.TextField(label=tr("Name"), hint_text="my-server", autofocus=True)
        version = ft.Dropdown(label=tr("Minecraft Version"), value="1.21.4",
                              options=[ft.dropdown.Option(v) for v in sm.VERSIONS])
        ram = ft.Dropdown(label=tr("Allocated RAM"), value="2048",
                          options=[ft.dropdown.Option(str(v), f"{v} MB") for v in (1024, 1536, 2048, 3072, 4096, 6144, 8192)])
        mode = ft.Dropdown(label=tr("Hosting Mode"), value="local", options=[
            ft.dropdown.Option("local", tr("Local")), ft.dropdown.Option("private", tr("Private")),
            ft.dropdown.Option("home", tr("Home")), ft.dropdown.Option("public", tr("Public · Package only")),
        ])
        dialog = ft.AlertDialog(
            modal=True, title=ft.Text(tr("Create Minecraft Server")),
            content=ft.Column([name, version, ram, mode], tight=True, width=380, spacing=10),
            actions=[ft.TextButton(tr("Cancel"), on_click=lambda e: close_dialog(dialog)),
                     ft.FilledButton(tr("Create"), icon=ft.Icons.ADD_ROUNDED, on_click=lambda e: submit_server())],
        )

        async def submit_server():
            if not name.value or not name.value.strip():
                name.error_text = tr("Name")
                page.update()
                return
            close_dialog(dialog)
            notify(tr("Checking…"))
            try:
                result = await sm.create_server(name.value.strip(), version.value, int(ram.value), mode.value)
                refresh_servers()
                notify(f"{result.get('name')} created. Review and accept the EULA before starting.")
            except Exception as exc:
                notify(str(exc), True)

        page.overlay.append(dialog)
        dialog.open = True
        page.update()

    def close_dialog(dialog):
        dialog.open = False
        page.update()

    def servers_view():
        refresh_servers()
        return ft.Column(
            [
                header(tr("Minecraft Servers"), "Create, run, back up and manage Paper servers", ft.Icons.GAMES_ROUNDED),
                ft.Row([ft.FilledButton(tr("Create Server"), icon=ft.Icons.ADD_ROUNDED, on_click=create_server_dialog),
                        ft.OutlinedButton(tr("Refresh List"), icon=ft.Icons.REFRESH_ROUNDED, on_click=lambda e: refresh_servers())], wrap=True),
                panel(tr("Server List"), "Servers stored on this computer", ft.Icons.DNS_ROUNDED, server_list),
                panel(tr("Server Controls"), "Actions apply only to the selected server", ft.Icons.TERMINAL_ROUNDED,
                      ft.Column([
                          server_dropdown,
                          ft.Row([
                              ft.FilledButton(tr("Start"), icon=ft.Icons.PLAY_ARROW_ROUNDED,
                                              on_click=lambda e: server_action(sm.start_server)),
                              ft.OutlinedButton(tr("Stop Safely"), icon=ft.Icons.STOP_ROUNDED,
                                                on_click=lambda e: server_action(sm.stop_server)),
                              ft.OutlinedButton(tr("Backup"), icon=ft.Icons.BACKUP_ROUNDED,
                                                on_click=lambda e: server_action(sm.create_backup)),
                              ft.OutlinedButton(tr("Export Package"), icon=ft.Icons.ARCHIVE_ROUNDED,
                                                on_click=lambda e: server_action(sm.export_bundle)),
                          ], wrap=True, spacing=8),
                          ft.Text(tr("Console Output"), color=TEXT, size=12, weight=ft.FontWeight.BOLD),
                          ft.Container(bgcolor="#070B12", border_radius=12, padding=12,
                                       content=ft.Column([console_output], height=190, scroll=ft.ScrollMode.AUTO)),
                      ], spacing=12)),
            ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True,
        )

    # ---- Website page ----
    def website_view():
        try:
            config = hm.load_settings()
        except Exception:
            config = {"website_dir": "", "website_port": 8088, "mode": "local"}
        folder = ft.TextField(label=tr("Website Directory"), value=config.get("website_dir", ""), expand=True)
        port = ft.TextField(label=tr("Local Port"), value=str(config.get("website_port", 8088)), width=140)
        mode = ft.Dropdown(label=tr("Hosting Mode"), value=config.get("mode", "local"), options=[
            ft.dropdown.Option("local", tr("Local")), ft.dropdown.Option("private", tr("Private")),
            ft.dropdown.Option("home", tr("Home")), ft.dropdown.Option("public", tr("Public · Package only")),
        ], width=240)
        result_text = ft.Text(tr("Local service is bound to 127.0.0.1."), color=MUTED, size=10)
        new_site_name = ft.TextField(label="Project name", hint_text="my-website", width=260)
        new_site_parent = ft.TextField(label="Parent folder", value=str(Path.home() / "Documents"), expand=True)
        new_site_template = ft.Dropdown(label="Template", value="html", width=180,
            options=[ft.dropdown.Option("html", "Static HTML/CSS"), ft.dropdown.Option("php", "PHP website")])

        def create_site(_):
            try:
                created = website_builder.create_website(new_site_name.value or "", new_site_parent.value or "", new_site_template.value or "html")
                folder.value = str(created)
                hm.save_settings(mode=mode.value, website_dir=str(created), website_port=int(port.value))
                result_text.value = f"Created: {created}"
                result_text.color = GREEN
                page.update()
                notify("Website project created")
            except Exception as exc:
                notify(str(exc), True)

        def save_settings(_):
            try:
                hm.save_settings(mode=mode.value, website_dir=folder.value, website_port=int(port.value))
                result_text.value = "Settings saved"
                result_text.color = GREEN
                page.update()
            except Exception as exc:
                notify(str(exc), True)

        def start_website(_):
            try:
                result = hm.start_website()
                result_text.value = result.get("website_url") or "Website started"
                result_text.color = GREEN
                page.update()
            except Exception as exc:
                notify(str(exc), True)

        def stop_website(_):
            try:
                hm.stop_website()
                result_text.value = "Website stopped"
                result_text.color = MUTED
                page.update()
            except Exception as exc:
                notify(str(exc), True)

        def export_website(_):
            try:
                result = hm.export_website_bundle()
                notify(f"Package created: {result.get('file')}")
            except Exception as exc:
                notify(str(exc), True)

        return ft.Column([
            header(tr("Website Hosting"), "Run a local PHP site and prepare deployment files", ft.Icons.WEB_ROUNDED),
            panel("Create a Website", "Generate a starter project and open it in your editor", ft.Icons.ADD_TO_DRIVE_ROUNDED,
                  ft.Column([ft.Row([new_site_name, new_site_template], wrap=True), new_site_parent,
                             ft.FilledButton("Create Website Project", icon=ft.Icons.ADD_ROUNDED, on_click=create_site)], spacing=10)),
            panel(tr("Website Configuration"), "Project directory, port and hosting mode", ft.Icons.SETTINGS_ROUNDED,
                  ft.Column([folder, ft.Row([port, mode], wrap=True),
                             ft.Row([ft.FilledButton(tr("Save Settings"), icon=ft.Icons.SAVE_ROUNDED, on_click=save_settings),
                                     ft.OutlinedButton(tr("Start Website"), icon=ft.Icons.PLAY_ARROW_ROUNDED, on_click=start_website),
                                     ft.OutlinedButton(tr("Stop Website"), icon=ft.Icons.STOP_ROUNDED, on_click=stop_website),
                                     ft.OutlinedButton(tr("Create Deployment Package"), icon=ft.Icons.ARCHIVE_ROUNDED, on_click=export_website)], wrap=True, spacing=8),
                             result_text], spacing=12)),
            panel(tr("Security & Deployment"), tr("Deployment packages do not publish your computer automatically."),
                  ft.Icons.SHIELD_OUTLINED,
                  ft.Text("Deploy the exported package to a managed PHP host or VPS. ServerEtcher does not change router, firewall or inbound tunnel settings.", color=MUTED, size=11)),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---- Diagnostics page ----
    def diagnostics_view():
        try:
            data = hm.diagnostics()
            machine = data.get("machine", {})
        except Exception as exc:
            data = {}
            machine = {}
            diagnostic_error = str(exc)
        else:
            diagnostic_error = ""
        dependency_rows = []
        for key, label in (("java", "Java"), ("php", "PHP"), ("mysql", "MySQL / MariaDB"), ("apache", "Apache"), ("python", "Python")):
            item = data.get(key, {})
            installed = bool(item.get("installed"))
            dependency_rows.append(
                ft.Row([ft.Text(label, color=TEXT, size=11, width=145),
                        ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if installed else ft.Icons.CANCEL_ROUNDED,
                                color=GREEN if installed else RED, size=17),
                        ft.Text(item.get("version") or tr("Not detected"), color=MUTED, size=10, expand=True)], spacing=8)
            )
        # Extend runtime discovery beyond the basic PHP/Java checks.
        try:
            extra_dependencies = network_tools.check_dependencies()
        except Exception:
            extra_dependencies = []
        existing_names = {"Java Runtime", "PHP", "MySQL client", "Apache HTTP Server", "Python"}
        for dep in extra_dependencies:
            if dep["name"] in existing_names:
                continue
            dependency_rows.append(ft.Row([
                ft.Text(dep["name"], color=TEXT, size=11, width=145),
                ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if dep["installed"] else ft.Icons.CANCEL_ROUNDED,
                        color=GREEN if dep["installed"] else RED, size=17),
                ft.Text(dep["version"], color=MUTED, size=10, expand=True)
            ], spacing=8))
        recommendations = data.get("recommendations", [])
        recommendation_controls = [ft.Text(f"• {item.get('name', '')}: {item.get('needed', '')}", color=MUTED, size=10) for item in recommendations]
        return ft.Column([
            header(tr("System Health"), "Check runtime environment and required dependencies", ft.Icons.HEALTH_AND_SAFETY_ROUNDED),
            panel(tr("Machine Information"), machine.get("os", platform.platform()), ft.Icons.COMPUTER_ROUNDED,
                  ft.Column([info_line("Processor", machine.get("processor", "Unknown")),
                             info_line(tr("Processor threads"), str(machine.get("cpu_threads", "—"))),
                             info_line("RAM", f"{machine.get('ram_total_gb', '—')} GB"),
                             info_line(tr("Free disk space"), f"{machine.get('disk_free_gb', '—')} GB")], spacing=10)),
            panel(tr("Detected Dependencies"), "Tools discovered through the system PATH", ft.Icons.TASK_ALT,
                  ft.Column(dependency_rows, spacing=11)),
            panel(tr("Recommendations"), "Suggested runtime components", ft.Icons.LIGHTBULB_OUTLINE_ROUNDED,
                  ft.Column(recommendation_controls or [ft.Text("No recommendations available", color=MUTED)], spacing=9)),
            *([ft.Text(diagnostic_error, color=AMBER, size=10)] if diagnostic_error else []),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---- Network diagnostics page ----
    def network_view():
        rows = ft.Column(spacing=10)
        summary = ft.Text("Run a connection test for DNS, HTTPS and provider APIs.", color=MUTED, size=11)
        def run_network(_):
            summary.value = "Testing network connections..."
            rows.controls.clear()
            page.update()
            try:
                data = network_tools.test_network()
                summary.value = f"Reachable endpoints: {data['online']} / {data['total']}"
                for item in data["results"]:
                    rows.controls.append(ft.Row([
                        ft.Icon(ft.Icons.CHECK_CIRCLE_ROUNDED if item["ok"] else ft.Icons.ERROR_ROUNDED,
                                color=GREEN if item["ok"] else RED),
                        ft.Column([ft.Text(item["name"], color=TEXT, size=11, weight=ft.FontWeight.BOLD),
                                   ft.Text(f"{item['host']}:{item['port']} · {item['latency_ms']} ms" if item["ok"] else item["detail"], color=MUTED, size=9)], expand=True, spacing=2),
                    ]))
            except Exception as exc:
                summary.value = f"Network test failed: {exc}"
            page.update()
        return ft.Column([
            header("Network Connectivity", "Test access to the internet and required provider APIs", ft.Icons.WIFI_ROUNDED),
            panel("Connection Test", "Checks DNS/TCP reachability; it does not change firewall or router settings.", ft.Icons.NETWORK_CHECK_ROUNDED,
                  ft.Column([ft.FilledButton("Run Network Test", icon=ft.Icons.PLAY_ARROW_ROUNDED, on_click=run_network), summary, rows], spacing=12)),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---- Plugin Studio page ----
    def plugin_view():
        projects = plugin_studio.list_projects()
        project_pick = ft.Dropdown(label="Plugin project", width=260,
            options=[ft.dropdown.Option(x) for x in projects], value=projects[0] if projects else None)
        file_pick = ft.Dropdown(label="File", expand=True, options=[])
        editor = ft.TextField(multiline=True, min_lines=18, max_lines=28, expand=True,
                              text_style=ft.TextStyle(font_family="Consolas", size=12),
                              hint_text="Select a project file to edit...")
        save_state = ft.Text("Autosave ready", color=MUTED, size=10)
        new_name = ft.TextField(label="New plugin name", width=230, hint_text="MyPlugin")
        package = ft.TextField(label="Java package", width=260, value="com.example")
        selected = {"project": None, "file": None}
        def load_files(_=None):
            try:
                name = project_pick.value
                if not name: return
                selected["project"] = name
                names = plugin_studio.project_files(name)
                file_pick.options = [ft.dropdown.Option(x) for x in names]
                file_pick.value = names[0] if names else None
                load_file()
                page.update()
            except Exception as exc: notify(str(exc), True)
        def load_file(_=None):
            try:
                if not project_pick.value or not file_pick.value: return
                selected["project"], selected["file"] = project_pick.value, file_pick.value
                editor.value = plugin_studio.read_file(selected["project"], selected["file"])
                save_state.value = "Loaded · autosave enabled"
                page.update()
            except Exception as exc: notify(str(exc), True)
        def edit_changed(_):
            if selected["project"] and selected["file"]:
                try:
                    plugin_studio.autosave(selected["project"], selected["file"], editor.value or "")
                    save_state.value = "Unsaved changes · saving shortly..."
                    page.update()
                except Exception as exc: save_state.value = str(exc); page.update()
        def create_plugin(_):
            try:
                path = plugin_studio.create_project(new_name.value or "", package.value or "com.example")
                project_pick.options = [ft.dropdown.Option(x) for x in plugin_studio.list_projects()]
                project_pick.value = path.name
                load_files()
                notify(f"Plugin project created: {path}")
            except Exception as exc: notify(str(exc), True)
        return ft.Column([
            header("Plugin Studio", "Create and edit Paper/Spigot Java plugin projects", ft.Icons.EXTENSION_ROUNDED),
            panel("New Plugin", "A project skeleton with plugin.yml and a Java main class will be generated.", ft.Icons.ADD_CIRCLE_OUTLINE_ROUNDED,
                  ft.Column([ft.Row([new_name, package], wrap=True), ft.FilledButton("Create Plugin Project", icon=ft.Icons.ADD_ROUNDED, on_click=create_plugin)], spacing=10)),
            panel("Code Editor", "Changes are automatically saved to the selected project after a short pause.", ft.Icons.CODE_ROUNDED,
                  ft.Column([ft.Row([project_pick, ft.OutlinedButton("Load", icon=ft.Icons.FOLDER_OPEN_ROUNDED, on_click=load_files), file_pick], wrap=True),
                             ft.Row([ft.OutlinedButton("Open File", icon=ft.Icons.FILE_OPEN_ROUNDED, on_click=load_file), save_state], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                             editor], spacing=10)),
            ft.Text("Note: This editor saves source files; it does not execute plugin code. Build the project with a trusted Maven/Gradle setup, then install the resulting JAR while the server is stopped.", color=MUTED, size=10),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---- App updater page ----
    def updates_view():
        repository = ft.TextField(label="GitHub repository (owner/name)", value=updater.get_repository(), width=360,
                                  hint_text="your-account/your-repository")
        status = ft.Text("Set the GitHub repository to enable release checks.", color=MUTED, size=11)
        details = ft.Text("", color=TEXT, size=10, selectable=True)
        asset_pick = ft.Dropdown(label="Release asset", width=360, options=[])
        release_cache = {"info": None}
        def save_update_source(_):
            try:
                value = updater.save_repository(repository.value or "")
                notify(f"Update source saved: {value}")
            except Exception as exc: notify(str(exc), True)
        async def check_update(_=None):
            status.value = "Checking GitHub Releases..."
            page.update()
            try:
                info = await updater.check_latest(VERSION)
                release_cache["info"] = info
                asset_pick.options = [ft.dropdown.Option(str(i), a["name"]) for i, a in enumerate(info.get("assets", []))]
                asset_pick.value = "0" if info.get("assets") else None
                status.value = (f"Update available: {info['tag']}" if info["update_available"] else f"You are up to date · latest {info['tag']}")
                details.value = f"{info['name']}\nPublished: {info.get('published_at') or 'Unknown'}\n\n{info['notes']}\n\nRelease: {info.get('html_url')}"
                if info["update_available"]:
                    notify(f"ServerEtcher {info['tag']} is available. Review the release before installing.")
            except Exception as exc:
                status.value = f"Update check failed: {exc}"
            page.update()
        async def download_release(_=None):
            try:
                info = release_cache.get("info")
                if not info or not asset_pick.value:
                    raise ValueError("Check releases and select an asset first")
                asset = info["assets"][int(asset_pick.value)]
                destination = Path.home() / ".serveretcher" / "updates" / asset["name"]
                saved = await updater.download_asset(asset["url"], str(destination))
                notify(f"Release downloaded to staging: {saved}")
            except Exception as exc:
                notify(str(exc), True)
        return ft.Column([
            header("Application Updates", "Check official GitHub Releases for new versions", ft.Icons.SYSTEM_UPDATE_ROUNDED),
            panel("GitHub Release Checker", "The app checks periodically. Updates are never silently installed; review and confirm the release first.", ft.Icons.CLOUD_DOWNLOAD_ROUNDED,
                  ft.Column([repository, ft.Row([ft.OutlinedButton("Save Repository", icon=ft.Icons.SAVE_ROUNDED, on_click=save_update_source),
                                                   ft.FilledButton("Check Now", icon=ft.Icons.REFRESH_ROUNDED, on_click=check_update)], wrap=True),
                             asset_pick, ft.OutlinedButton("Download Selected Release", icon=ft.Icons.DOWNLOAD_ROUNDED, on_click=download_release), status, details], spacing=12)),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---- Settings page ----
    def settings_view():
        language_dropdown = ft.Dropdown(
            label=tr("Application Language"), value=language["value"], width=280,
            options=[ft.dropdown.Option("en", "English"), ft.dropdown.Option("fa", "فارسی")],
        )
        return ft.Column([
            header(tr("Settings"), "Application preferences and build information", ft.Icons.TUNE_ROUNDED),
            panel(tr("Application Language"), tr("Choose a language for the interface."), ft.Icons.LANGUAGE_ROUNDED,
                  ft.Column([language_dropdown,
                             ft.Text(tr("Language changes are saved automatically."), color=MUTED, size=10),
                             ft.FilledButton(tr("Save Settings"), icon=ft.Icons.TRANSLATE_ROUNDED,
                                             on_click=lambda e: set_language(language_dropdown.value))], spacing=10)),
            panel(tr("About ServerEtcher"), "Desktop Control Center", ft.Icons.INFO_OUTLINE_ROUNDED,
                  ft.Column([ft.Text(f"ServerEtcher {VERSION}", color=TEXT, size=22, weight=ft.FontWeight.BOLD),
                             ft.Text(f"Build {BUILD}", color=CYAN, size=15),
                             ft.Text("Flet · Python · Local-first management", color=MUTED, size=10)], spacing=6)),
            panel(tr("Data Directory"), "Application and server data", ft.Icons.FOLDER_OPEN_ROUNDED,
                  ft.Text(str(sm.ROOT), color=MUTED, selectable=True, size=10)),
            panel(tr("Security Notice"), tr("Local-only control panel"), ft.Icons.SHIELD_OUTLINED,
                  ft.Text(tr("This dashboard does not expose services to the public internet."), color=MUTED, size=11)),
        ], spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    def set_language(value: str):
        if value not in ("en", "fa"):
            return
        try:
            try:
                from app.i18n import save_language
                save_language(value)
            except ImportError:
                pass
            language["value"] = value
            page.rtl = value == "fa"
            page_content.content = views[current_page["index"]]()
            rebuild_sidebar()
            page.update()
            notify(tr("Language updated."))
        except Exception as exc:
            notify(str(exc), True)

    views = [dashboard_view, servers_view, website_view, plugin_view, network_view, diagnostics_view, updates_view, settings_view]
    nav_items = [
        ("Dashboard", ft.Icons.DASHBOARD_ROUNDED),
        ("Minecraft Servers", ft.Icons.GAMES_ROUNDED),
        ("Website Hosting", ft.Icons.WEB_ROUNDED),
        ("Plugin Studio", ft.Icons.EXTENSION_ROUNDED),
        ("Network Test", ft.Icons.WIFI_ROUNDED),
        ("System Health", ft.Icons.MONITOR_HEART_ROUNDED),
        ("Application Updates", ft.Icons.SYSTEM_UPDATE_ROUNDED),
        ("Settings", ft.Icons.SETTINGS_ROUNDED),
    ]

    def navigate(index: int):
        if not 0 <= index < len(views):
            return
        current_page["index"] = index
        page_content.content = views[index]()
        rebuild_sidebar()
        page.update()

    def nav_item(index: int, title: str, icon):
        selected = current_page["index"] == index
        return ft.Container(
            height=47, border_radius=12,
            bgcolor="#26304A" if selected else None,
            border=ft.border.only(left=ft.BorderSide(3, PURPLE)) if selected and language["value"] == "en" else None,
            padding=ft.padding.symmetric(horizontal=13, vertical=8),
            ink=True,
            on_click=lambda e, i=index: navigate(i),
            content=ft.Row(
                [ft.Icon(icon, color=PURPLE if selected else MUTED, size=19),
                 ft.Text(tr(title), color=TEXT if selected else MUTED, size=11,
                         weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL, expand=True)],
                spacing=12,
            ),
        )

    def rebuild_sidebar():
        nav_buttons.clear()
        for index, (title, icon) in enumerate(nav_items):
            nav_buttons.append(nav_item(index, title, icon))
        sidebar_nav.controls = nav_buttons
        brand_title.value = "SERVERETCHER"
        brand_subtitle.value = "MINECRAFT & WEB"

    brand_title = ft.Text("SERVERETCHER", size=15, weight=ft.FontWeight.BOLD, color=TEXT)
    brand_subtitle = ft.Text("MINECRAFT & WEB", size=9, color=MUTED)
    sidebar_nav = ft.Column(spacing=6)

    brand = ft.Container(
        padding=ft.padding.only(left=17, top=22, right=17, bottom=20),
        content=ft.Row([
            ft.Container(width=43, height=43, bgcolor="#282345", border_radius=14,
                         alignment=ft.alignment.center,
                         content=ft.Icon(ft.Icons.ROCKET_LAUNCH_ROUNDED, color=PURPLE, size=23)),
            ft.Column([brand_title, brand_subtitle], spacing=2, expand=True),
        ], spacing=10),
    )

    sidebar = ft.Container(
        width=245, bgcolor=SIDEBAR,
        border=ft.border.only(right=ft.BorderSide(1, LINE)),
        content=ft.Column([
            brand,
            ft.Divider(color=LINE, height=1),
            ft.Container(padding=ft.padding.symmetric(horizontal=12, vertical=16), content=sidebar_nav),
            ft.Container(expand=True),
            ft.Container(padding=17, content=ft.Column([
                ft.Text("SERVERETCHER", color=MUTED, size=9, weight=ft.FontWeight.BOLD),
                ft.Text(f"v{VERSION}  ·  Build {BUILD}", color=CYAN, size=10),
                ft.Text("LOCAL CONTROL CENTER", color="#64748B", size=8),
            ], spacing=4)),
        ], spacing=0),
    )

    topbar = ft.Container(
        height=70, bgcolor=BG, padding=ft.padding.symmetric(horizontal=23, vertical=12),
        border=ft.border.only(bottom=ft.BorderSide(1, LINE)),
        content=ft.Row([
            ft.Column([ft.Text(tr("Dashboard"), color=TEXT, size=14, weight=ft.FontWeight.BOLD),
                       ft.Text(f"ServerEtcher  ·  {VERSION}  ·  Build {BUILD}", color=MUTED, size=9)], spacing=2, expand=True),
            ft.Container(bgcolor="#14372F", border_radius=20, padding=ft.padding.symmetric(horizontal=11, vertical=7),
                         content=ft.Row([ft.Container(width=7, height=7, bgcolor=GREEN, border_radius=10), status_label], spacing=7)),
            ft.IconButton(ft.Icons.REFRESH_ROUNDED, tooltip=tr("Refresh Dashboard"), icon_color=CYAN,
                          on_click=lambda e: refresh_dashboard()),
        ], spacing=12),
    )

    page_content.content = dashboard_view()
    rebuild_sidebar()
    page.add(ft.Row([sidebar, ft.Column([topbar, page_content], expand=True, spacing=0)], expand=True, spacing=0))

    async def background_refresh():
        last_update_check = 0.0
        while True:
            try:
                status_label.value = tr("Ready")
                # Check GitHub Releases at startup and then every six hours.
                import time as _time
                if _time.time() - last_update_check >= 6 * 60 * 60:
                    last_update_check = _time.time()
                    if updater.get_repository():
                        try:
                            release_info = await updater.check_latest(VERSION)
                            if release_info.get("update_available"):
                                status_label.value = f"Update {release_info['tag']} available"
                        except Exception:
                            # Network may be unavailable; retry at the next scheduled check.
                            pass
                if current_page["index"] == 0:
                    page_content.content = dashboard_view()
                    page.update()
            except Exception:
                # Keep the UI alive if an optional system metric is unavailable.
                pass
            await asyncio.sleep(15)

    try:
        page.run_task(background_refresh)
    except Exception:
        pass


if __name__ == "__main__":
    ft.app(target=main, assets_dir="assets")
