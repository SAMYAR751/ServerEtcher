from __future__ import annotations
import asyncio, platform, shutil, traceback
from pathlib import Path
import flet as ft
import psutil
from app import server_manager as sm
from app import hosting_manager as hm
from app.monitor import system_stats

VERSION = "1.0.0"
BUILD = "359"
BG = "#080B14"
PANEL = "#101727"
PANEL2 = "#151F33"
LINE = "#26334B"
TEXT = "#F1F5FF"
MUTED = "#94A3B8"
CYAN = "#4DE1D2"
PURPLE = "#9B8CFF"
GREEN = "#56D69B"
RED = "#FF7185"
FONT = "ServerEtcher"


def main(page: ft.Page):
    page.title = f"ServerEtcher | {VERSION} (Build {BUILD})"
    page.bgcolor = BG
    page.padding = 0
    page.spacing = 0
    page.rtl = True
    page.theme_mode = ft.ThemeMode.DARK
    page.fonts = {FONT: "fonts/ServerEtcherArabic-Regular.ttf", "ServerEtcherBold": "fonts/ServerEtcherArabic-Bold.ttf"}
    page.theme = ft.Theme(color_scheme_seed=PURPLE, font_family=FONT, use_material3=True)
    page.window.width = 1480
    page.window.height = 940
    page.window.min_width = 1120
    page.window.min_height = 720
    page.window.center()

    content = ft.Container(expand=True, padding=28)
    nav_selected = {"index": 0}
    status_text = ft.Text("آماده به کار", color=GREEN, size=12)
    toast = ft.SnackBar(content=ft.Text(""), bgcolor=PANEL2)
    page.overlay.append(toast)

    def notify(message, error=False):
        toast.content = ft.Text(str(message), color=TEXT, font_family=FONT)
        toast.bgcolor = "#54202D" if error else "#173D3B"
        toast.open = True
        page.update()

    def card(title, subtitle=None, icon=ft.Icons.AUTO_AWESOME, body=None, width=None):
        items = [ft.Row([ft.Icon(icon, color=CYAN, size=21), ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=TEXT)], spacing=10)]
        if subtitle:
            items.append(ft.Text(subtitle, size=11, color=MUTED))
        if body is not None:
            items.append(body)
        return ft.Container(width=width, bgcolor=PANEL, border=ft.border.all(1, LINE), border_radius=18, padding=18, content=ft.Column(items, spacing=12, tight=True))

    def metric(title, value, percent, icon, tint=CYAN):
        return ft.Container(expand=True, bgcolor=PANEL, border=ft.border.all(1, LINE), border_radius=18, padding=17,
            content=ft.Column([ft.Row([ft.Icon(icon, color=tint), ft.Text(title, color=MUTED, size=12)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text(value, color=TEXT, size=25, weight=ft.FontWeight.BOLD),
                ft.ProgressBar(value=max(0, min(1, percent/100)), color=tint, bgcolor="#253149", height=6)], spacing=10))

    def page_header(title, desc, icon):
        return ft.Row([ft.Column([ft.Text(title, size=26, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(desc, size=12, color=MUTED)], spacing=4, expand=True),
                       ft.Container(bgcolor=PANEL2, border_radius=14, padding=13, content=ft.Icon(icon, color=CYAN, size=25))], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)

    def system_view():
        s = system_stats()
        return ft.Column([
            page_header("مرکز فرماندهی", "نمای زنده وضعیت سیستم و سرویس‌های ServerEtcher", ft.Icons.DASHBOARD_ROUNDED),
            ft.Row([metric("پردازنده", f"{s['cpu_percent']:.0f}%", s['cpu_percent'], ft.Icons.MEMORY_ROUNDED, PURPLE),
                    metric("حافظه RAM", f"{s['ram_used_gb']} / {s['ram_total_gb']} GB", s['ram_percent'], ft.Icons.DEVELOPER_BOARD_ROUNDED),
                    metric("فضای دیسک", f"{s['disk_used_gb']} / {s['disk_total_gb']} GB", s['disk_percent'], ft.Icons.STORAGE_ROUNDED, GREEN)], spacing=14),
            ft.Row([card("وضعیت Minecraft", "مدیریت سرورهای محلی", ft.Icons.GAMES_ROUNDED,
                         ft.Column([ft.Text(f"{len(sm.list_servers())} سرور شناسایی شد", color=TEXT), ft.Text("کنترل اجرا، توقف، بکاپ و افزونه‌ها", color=MUTED, size=11)])),
                    card("وضعیت وب‌سایت", "PHP local hosting", ft.Icons.LANGUAGE_ROUNDED,
                         ft.Column([ft.Text("در حال اجرا" if hm.status()['website_running'] else "متوقف", color=GREEN if hm.status()['website_running'] else MUTED), ft.Text(hm.status().get('website_url') or "127.0.0.1 · فقط محلی", color=MUTED, size=11)])),
                    card("محیط اجرا", platform.system(), ft.Icons.COMPUTER_ROUNDED,
                         ft.Column([ft.Text(platform.platform(), color=TEXT, size=11), ft.Text(f"ServerEtcher {VERSION} · Build {BUILD}", color=CYAN, size=11)]))], spacing=14),
            card("نکته امنیتی", "ServerEtcher برای مدیریت محلی طراحی شده است.", ft.Icons.SHIELD_ROUNDED,
                 ft.Text("این برنامه پورت روتر یا فایروال را باز نمی‌کند و تونل ورودی نمی‌سازد. برای دسترسی عمومی، بسته انتقال را روی میزبان مدیریت‌شده مستقر کنید.", color=MUTED, size=12)),
        ], spacing=18, scroll=ft.ScrollMode.AUTO)

    server_list = ft.Column(spacing=8)
    selected_server = ft.Ref[ft.Dropdown]()
    console_text = ft.Text("برای مشاهده لاگ، یک سرور انتخاب کنید.", color=MUTED, size=11, selectable=True)

    def refresh_servers():
        server_list.controls.clear()
        servers = sm.list_servers()
        if not servers:
            server_list.controls.append(ft.Container(padding=20, content=ft.Text("هنوز سروری ساخته نشده است.", color=MUTED)))
        for item in servers:
            running = item['running']
            server_list.controls.append(ft.Container(bgcolor=PANEL2, border_radius=12, padding=12, content=ft.Row([
                ft.Icon(ft.Icons.DNS_ROUNDED, color=GREEN if running else MUTED),
                ft.Column([ft.Text(item['name'], color=TEXT, weight=ft.FontWeight.BOLD), ft.Text("در حال اجرا" if running else "متوقف", color=GREEN if running else MUTED, size=11)], expand=True, spacing=2),
                ft.Text("EULA تأیید شده" if item['eula_accepted'] else "نیازمند تأیید EULA", color=GREEN if item['eula_accepted'] else "#F6C76B", size=10)
            ])))
        if selected_server.current:
            selected_server.current.options = [ft.dropdown.Option(x['name']) for x in servers]
            if selected_server.current.value not in [x['name'] for x in servers]:
                selected_server.current.value = servers[0]['name'] if servers else None
        page.update()

    def get_selected():
        if not selected_server.current or not selected_server.current.value:
            raise ValueError("ابتدا یک سرور انتخاب کنید")
        return selected_server.current.value

    async def create_server_dialog(_):
        name = ft.TextField(label="server-name", hint_text="my-server", autofocus=True, border_radius=10)
        version = ft.Dropdown(label="نسخه Minecraft", value="1.21.4", options=[ft.dropdown.Option(x) for x in sm.VERSIONS])
        ram = ft.Dropdown(label="حافظه اختصاصی", value="2048", options=[ft.dropdown.Option(str(x), f"{x} MB") for x in (1024, 1536, 2048, 3072, 4096, 6144, 8192)])
        mode = ft.Dropdown(label="نوع آماده‌سازی", value="local", options=[ft.dropdown.Option("local", "Local"), ft.dropdown.Option("private", "Private"), ft.dropdown.Option("home", "Home"), ft.dropdown.Option("public", "Public · بسته انتقال")])
        async def submit(e):
            if not name.value.strip():
                name.error_text = "نام را وارد کنید"; page.update(); return
            dlg.open = False; page.update()
            notify("در حال دریافت فایل رسمی Paper؛ لطفاً صبر کنید…")
            try:
                result = await sm.create_server(name.value, version.value, int(ram.value), mode.value)
                refresh_servers(); notify(f"سرور {result['name']} ساخته شد. برای اجرا EULA را بررسی و در صورت موافقت تأیید کنید.")
            except Exception as ex: notify(str(ex), True)
        dlg = ft.AlertDialog(modal=True, title=ft.Text("ساخت سرور Minecraft"), content=ft.Column([name, version, ram, mode], tight=True, width=380), actions=[ft.TextButton("انصراف", on_click=lambda e: close_dialog(dlg)), ft.FilledButton("ساخت سرور", icon=ft.Icons.ADD_ROUNDED, on_click=submit)])
        page.overlay.append(dlg); dlg.open = True; page.update()

    def close_dialog(dlg):
        dlg.open = False; page.update()

    def server_action(action):
        try:
            name = get_selected()
            result = action(name)
            notify(result.get("message", "عملیات انجام شد"))
            refresh_servers()
            console_text.value = sm.server_status(name).get("log") or "هنوز لاگی ثبت نشده است."
            page.update()
        except Exception as ex: notify(str(ex), True)

    def servers_view():
        dd = ft.Dropdown(ref=selected_server, label="انتخاب سرور", width=280, options=[])
        refresh_servers()
        return ft.Column([page_header("مدیریت Minecraft", "ساخت، اجرا، توقف، بررسی لاگ و نگهداری سرورها", ft.Icons.GAMES_ROUNDED),
            ft.Row([ft.FilledButton("ساخت سرور جدید", icon=ft.Icons.ADD, on_click=create_server_dialog), ft.OutlinedButton("به‌روزرسانی فهرست", icon=ft.Icons.REFRESH, on_click=lambda e: refresh_servers())]),
            card("سرورهای شناسایی‌شده", "اطلاعات از پوشه داده محلی خوانده می‌شود.", ft.Icons.DNS_ROUNDED, server_list),
            card("کنترل سرور", "فرمان‌ها فقط برای سرور انتخاب‌شده ارسال می‌شوند.", ft.Icons.TERMINAL_ROUNDED,
                ft.Column([dd, ft.Row([ft.FilledButton("اجرا", icon=ft.Icons.PLAY_ARROW, on_click=lambda e: server_action(sm.start_server)), ft.OutlinedButton("توقف امن", icon=ft.Icons.STOP, on_click=lambda e: server_action(sm.stop_server)), ft.OutlinedButton("بکاپ", icon=ft.Icons.BACKUP_ROUNDED, on_click=lambda e: server_action(sm.create_backup)), ft.OutlinedButton("ساخت بسته انتقال", icon=ft.Icons.ARCHIVE_ROUNDED, on_click=lambda e: server_action(sm.export_bundle))], wrap=True), ft.Text("کنسول و آخرین لاگ", color=TEXT, weight=ft.FontWeight.BOLD), ft.Container(bgcolor="#070A10", border_radius=10, padding=12, content=ft.Column([console_text], scroll=ft.ScrollMode.AUTO, height=170))])),
            ft.Text("افزونه‌ها فایل اجرایی JAR هستند؛ فقط فایل‌های منبع مورد اعتماد را نصب کنید.", color=MUTED, size=11)
        ], spacing=16, scroll=ft.ScrollMode.AUTO)

    def website_view():
        current = hm.load_settings()
        folder = ft.TextField(label="مسیر پوشه وب‌سایت", value=current.get("website_dir", ""), expand=True, hint_text=r"D:\Web\my-site")
        port = ft.TextField(label="پورت محلی", value=str(current.get("website_port", 8088)), width=140)
        mode = ft.Dropdown(label="حالت", value=current.get("mode", "local"), options=[ft.dropdown.Option("local", "Local"), ft.dropdown.Option("private", "Private"), ft.dropdown.Option("home", "Home"), ft.dropdown.Option("public", "Public · فقط بسته انتقال")], width=220)
        info = ft.Text("سرویس فقط روی 127.0.0.1 اجرا می‌شود.", color=MUTED, size=11)
        def save(e):
            try: hm.save_settings(mode=mode.value, website_dir=folder.value, website_port=int(port.value)); info.value="تنظیمات ذخیره شد."; info.color=GREEN; page.update()
            except Exception as ex: notify(str(ex), True)
        def start(e):
            try: hm.start_website(); info.value=hm.status().get("website_url") or "سایت اجرا شد"; info.color=GREEN; page.update()
            except Exception as ex: notify(str(ex), True)
        def stop(e):
            try: hm.stop_website(); info.value="وب‌سایت متوقف شد"; info.color=MUTED; page.update()
            except Exception as ex: notify(str(ex), True)
        def export(e):
            try: result=hm.export_website_bundle(); notify(f"بسته ساخته شد: {result.get('file')}")
            except Exception as ex: notify(str(ex), True)
        return ft.Column([page_header("مدیریت وب‌سایت", "اجرای PHP محلی و آماده‌سازی بسته انتقال", ft.Icons.LANGUAGE_ROUNDED),
            card("پیکربندی وب‌سایت", "مسیر پروژه و پورت سرویس محلی", ft.Icons.SETTINGS_ROUNDED,
                ft.Column([folder, ft.Row([port, mode]), ft.Row([ft.FilledButton("ذخیره تنظیمات", icon=ft.Icons.SAVE, on_click=save), ft.OutlinedButton("اجرای محلی", icon=ft.Icons.PLAY_ARROW, on_click=start), ft.OutlinedButton("توقف", icon=ft.Icons.STOP, on_click=stop), ft.OutlinedButton("ساخت بسته انتقال", icon=ft.Icons.ARCHIVE, on_click=export)], wrap=True), info])),
            card("نکته استقرار", "Public به معنی انتشار خودکار از خانه نیست.", ft.Icons.SHIELD_OUTLINED, ft.Text("برای انتشار عمومی، خروجی را به هاست یا VPS مدیریت‌شده منتقل کنید. این برنامه تنظیمات روتر، فایروال یا تونل ورودی را تغییر نمی‌دهد.", color=MUTED, size=12))], spacing=16, scroll=ft.ScrollMode.AUTO)

    def diagnostics_view():
        d = hm.diagnostics(); m=d['machine']
        rows=[]
        for key,label in [("java","Java"),("php","PHP"),("mysql","MySQL / MariaDB"),("apache","Apache"),("python","Python")]:
            v=d[key]; rows.append(ft.Row([ft.Text(label, color=TEXT, width=160), ft.Icon(ft.Icons.CHECK_CIRCLE if v['installed'] else ft.Icons.CANCEL, color=GREEN if v['installed'] else RED), ft.Text(v.get('version') or "نصب یا شناسایی نشد", color=MUTED, size=11, expand=True)], spacing=10))
        return ft.Column([page_header("سلامت و پیش‌نیازها", "بررسی محیط اجرا و ابزارهای موردنیاز", ft.Icons.HEALTH_AND_SAFETY_ROUNDED),
            card("مشخصات سیستم", m.get('os'), ft.Icons.COMPUTER, ft.Text(f"پردازنده: {m.get('processor')}\nتعداد رشته: {m.get('cpu_threads')}\nRAM: {m.get('ram_total_gb')} GB\nفضای آزاد: {m.get('disk_free_gb')} GB", color=MUTED, size=12)),
            card("ابزارهای شناسایی‌شده", "وضعیت از PATH سیستم خوانده می‌شود.", ft.Icons.TASK_ALT, ft.Column(rows, spacing=12)),
            card("پیشنهادها", "برای نسخه‌های مختلف Minecraft به نسخه Java سازگار نیاز دارید.", ft.Icons.LIGHTBULB_OUTLINE, ft.Column([ft.Text(x['name']+" — "+x['needed'], color=MUTED, size=11) for x in d['recommendations']], spacing=8))], spacing=16, scroll=ft.ScrollMode.AUTO)

    def settings_view():
        return ft.Column([page_header("تنظیمات و درباره برنامه", "مشخصات نسخه، مسیر داده و اطلاعات ساخت", ft.Icons.TUNE_ROUNDED),
            card("نسخه برنامه", "ServerEtcher · Desktop Control Center", ft.Icons.INFO_OUTLINE,
                 ft.Column([ft.Text(f"Version {VERSION}", color=TEXT, size=22, weight=ft.FontWeight.BOLD), ft.Text(f"Build {BUILD}", color=CYAN, size=18), ft.Text("Flet UI · Python backend · Windows packaging", color=MUTED, size=11)])),
            card("مسیر داده‌ها", "تنظیمات و سرورها در پوشه کاربر نگهداری می‌شوند.", ft.Icons.FOLDER_OPEN, ft.Text(str(sm.ROOT), color=MUTED, selectable=True, size=11)),
            card("امنیت", "کنترل محلی و بسته انتقال امن", ft.Icons.SHIELD, ft.Text("پنل مدیریتی به شبکه محلی bind نمی‌شود. از انتشار مستقیم سرویس خانگی خودداری کنید؛ بسته‌ها را روی میزبان مدیریت‌شده مستقر کنید.", color=MUTED, size=12))], spacing=16, scroll=ft.ScrollMode.AUTO)

    views=[system_view, servers_view, website_view, diagnostics_view, settings_view]
    labels=[("داشبورد",ft.Icons.DASHBOARD_ROUNDED),("Minecraft",ft.Icons.GAMES_ROUNDED),("وب‌سایت",ft.Icons.LANGUAGE_ROUNDED),("سلامت سیستم",ft.Icons.MONITOR_HEART_ROUNDED),("تنظیمات",ft.Icons.SETTINGS_ROUNDED)]
    def navigate(index):
        nav_selected['index']=index
        content.content=views[index]()
        for i,control in enumerate(rail_destinations):
            control.selected = i==index
        page.update()

    rail_destinations=[ft.NavigationRailDestination(icon=icon, label=label) for label,icon in labels]
    rail=ft.NavigationRail(selected_index=0, label_type=ft.NavigationRailLabelType.ALL, bgcolor=PANEL, indicator_color="#283454", destinations=rail_destinations, on_change=lambda e:navigate(e.control.selected_index), min_width=92, group_alignment=-0.85)
    brand=ft.Container(padding=ft.padding.symmetric(horizontal=20,vertical=18),content=ft.Row([ft.Container(width=46,height=46,bgcolor="#242044",border_radius=15,alignment=ft.alignment.center,content=ft.Icon(ft.Icons.ROCKET_LAUNCH_ROUNDED,color=PURPLE,size=24)),ft.Column([ft.Text("SERVERETCHER",size=16,weight=ft.FontWeight.BOLD,color=TEXT),ft.Text("MINECRAFT & WEB",size=9,color=MUTED)],spacing=0)],spacing=12))
    top=ft.Container(padding=ft.padding.symmetric(horizontal=24,vertical=14),border=ft.border.only(bottom=ft.BorderSide(1,LINE)),content=ft.Row([ft.Column([ft.Text("پنل مدیریت یکپارچه",color=TEXT,weight=ft.FontWeight.BOLD,size=14),ft.Text("Desktop Edition  ·  Build 359",color=MUTED,size=10)],spacing=2,expand=True),ft.Container(bgcolor="#12342F",border_radius=20,padding=ft.padding.symmetric(horizontal=12,vertical=7),content=ft.Row([ft.Container(width=7,height=7,bgcolor=GREEN,border_radius=10),status_text],spacing=7)),ft.IconButton(ft.Icons.REFRESH_ROUNDED,tooltip="بازخوانی داشبورد",icon_color=CYAN,on_click=lambda e:navigate(nav_selected['index']))]))
    sidebar=ft.Container(width=236,bgcolor=PANEL,border=ft.border.only(left=ft.BorderSide(1,LINE)),content=ft.Column([brand,ft.Divider(color=LINE,height=1),ft.Container(padding=ft.padding.only(right=8),content=rail),ft.Container(expand=True),ft.Container(padding=18,content=ft.Column([ft.Text("SERVERETCHER",color=MUTED,size=9),ft.Text(f"v{VERSION} · Build {BUILD}",color=CYAN,size=11)],spacing=3))]))
    content.content=system_view()
    page.add(ft.Row([sidebar,ft.Column([top,content],expand=True,spacing=0)],expand=True,spacing=0))

    async def heartbeat():
        while True:
            try:
                status_text.value="سیستم فعال"
                if nav_selected['index']==0:
                    content.content=system_view(); page.update()
            except Exception:
                pass
            await asyncio.sleep(8)
    page.run_task(heartbeat)

if __name__ == "__main__":
    ft.app(target=main, assets_dir="assets")
