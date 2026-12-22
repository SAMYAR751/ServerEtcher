"""ServerEtcher local hosting and safe deployment packaging.

The dashboard and local website bind to loopback only. This module never changes
Windows firewall/router settings, creates tunnels, or exposes a home machine.
"""
from __future__ import annotations
import json, os, platform, re, shutil, subprocess, threading, time, zipfile
from pathlib import Path
from typing import Any

try:
    import psutil
except Exception:  # diagnostics still work without psutil
    psutil = None

BASE = Path(__file__).resolve().parents[1]
def _user_data_dir():
    if os.name == 'nt':
        root = Path(os.getenv('LOCALAPPDATA', str(Path.home() / 'AppData' / 'Local')))
    else:
        root = Path(os.getenv('XDG_DATA_HOME', str(Path.home() / '.local' / 'share')))
    new_path = root / 'ServerEtcher' / 'ControlCenter'
    legacy_path = root / 'ServerEtcher' / 'ControlCenter'
    # Preserve existing user data during the rebrand; never delete or move it.
    path = legacy_path if legacy_path.exists() and not new_path.exists() else new_path
    path.mkdir(parents=True, exist_ok=True)
    return path
DATA = _user_data_dir() / 'hosting-settings.json' 
WEB_PROC = None
WEB_LOG = None

MODES = {
    'local': {'title': 'Local', 'scope': 'فقط همین کامپیوتر', 'public': False},
    'private': {'title': 'Private', 'scope': 'خصوصی؛ تنظیمات امن سرویس‌های مدیریت‌شده', 'public': False},
    'home': {'title': 'Home', 'scope': 'میزبانی محلی روی کامپیوتر خانگی؛ بدون انتشار ورودی اینترنت', 'public': False},
    'public': {'title': 'Public', 'scope': 'آماده‌سازی برای استقرار روی میزبان عمومی مدیریت‌شده', 'public': True},
}


def load_settings():
    try: d=json.loads(DATA.read_text(encoding='utf-8')) if DATA.exists() else {}
    except Exception: d={}
    d.setdefault('mode','local'); d.setdefault('website_dir','')
    if d['mode'] not in MODES: d['mode']='local'
    d.setdefault('website_port', 8088)
    return d


def save_settings(mode=None, website_dir=None, website_port=None):
    d=load_settings()
    if mode is not None:
        if mode not in MODES: raise ValueError('حالت میزبانی نامعتبر است')
        d['mode']=mode
    if website_dir is not None:
        if not str(website_dir).strip():
            d['website_dir']=''
        else:
            p=Path(website_dir).expanduser().resolve()
            if not p.exists() or not p.is_dir(): raise ValueError('پوشهٔ وب‌سایت معتبر نیست')
            d['website_dir']=str(p)
    if website_port is not None:
        port=int(website_port)
        if not 1024 <= port <= 65535: raise ValueError('پورت محلی باید بین 1024 و 65535 باشد')
        d['website_port']=port
    DATA.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
    return status()


def _version(cmd, args):
    exe=shutil.which(cmd)
    if not exe: return {'installed':False,'path':None,'version':None}
    try:
        r=subprocess.run([exe,*args],capture_output=True,text=True,timeout=6)
        out=(r.stdout+' '+r.stderr).strip().splitlines()
        return {'installed':True,'path':exe,'version':out[0][:180] if out else 'شناسایی شد'}
    except Exception as e: return {'installed':True,'path':exe,'version':str(e)[:120]}


def _java_major(info):
    raw=info.get('version') or ''
    m=re.search(r'version "(?:1\.)?(\d+)', raw)
    return int(m.group(1)) if m else None


def diagnostics():
    java=_version('java',['-version']); php=_version('php',['-v'])
    mysql=_version('mysql',['--version']); python=_version('python',['--version'])
    apache=_version('httpd',['-v']); d=load_settings(); webdir=Path(d.get('website_dir') or '.')
    web_ok=bool(d.get('website_dir') and webdir.is_dir())
    vm=psutil.virtual_memory() if psutil else None
    disk=psutil.disk_usage(str(BASE)) if psutil else None
    cpu_count=psutil.cpu_count() if psutil else os.cpu_count()
    return {
      'machine': {'os':platform.platform(), 'system':platform.system(), 'release':platform.release(),
                  'architecture':platform.machine(), 'processor':platform.processor() or 'نامشخص',
                  'cpu_threads':cpu_count, 'ram_total_gb':round(vm.total/1073741824,2) if vm else None,
                  'ram_available_gb':round(vm.available/1073741824,2) if vm else None,
                  'disk_free_gb':round(disk.free/1073741824,2) if disk else None},
      'python':python,'java':java,'java_major':_java_major(java),'php':php,'mysql':mysql,'apache':apache,
      'website':{'configured':web_ok,'directory':str(webdir) if web_ok else None,
                 'index_exists':bool(web_ok and any((webdir/n).exists() for n in ('index.php','index.html')))},
      'recommendations':[
        {'name':'Java','needed':'برای اجرای Minecraft؛ نسخهٔ Java با نسخهٔ بازی هماهنگ باشد','url':'https://adoptium.net/temurin/releases/'},
        {'name':'PHP','needed':'برای اجرای سایت‌های PHP','url':'https://www.php.net/downloads.php'},
        {'name':'XAMPP','needed':'بستهٔ یکپارچهٔ Apache + PHP + MariaDB برای ویندوز','url':'https://www.apachefriends.org/download.html'},
        {'name':'MySQL','needed':'برای پروژه‌هایی که MySQL لازم دارند؛ در XAMPP معمولاً MariaDB ارائه می‌شود','url':'https://dev.mysql.com/downloads/installer/'},
        {'name':'Python','needed':'برای اجرای خود ServerEtcher','url':'https://www.python.org/downloads/'},
      ],
      'notes':['حالت انتخابی روی سرویس‌هایی اعمال می‌شود که خود ServerEtcher مدیریت می‌کند؛ تنظیمات امنیتی کل ویندوز را تغییر نمی‌دهد.',
               'IP عمومی خروجی، به‌تنهایی آدرس قابل اتصال برای Minecraft یا وب‌سایت نیست.',
               'Public package فقط فایل استقرار می‌سازد؛ انتشار زنده به میزبان عمومی و دسترسی API همان ارائه‌دهنده نیاز دارد.',
               'این برنامه به‌صورت خودکار Firewall، Port Forwarding، DNS یا تونل ورودی ایجاد نمی‌کند.']
    }


def status():
    d=load_settings(); mode=d['mode']; running=bool(WEB_PROC and WEB_PROC.poll() is None)
    return {'mode':mode,'mode_info':MODES[mode],'website_dir':d.get('website_dir',''),
            'website_running':running,'website_url':f"http://127.0.0.1:{d.get('website_port',8088)}" if running else None,
            'website_port':d.get('website_port',8088),'admin_bind':'127.0.0.1',
            'public_home_hosting':False,'deployment_provider':'not_configured',
            'public_deploy_ready':False}


def start_website():
    global WEB_PROC, WEB_LOG
    d=load_settings(); folder=d.get('website_dir')
    if not folder or not Path(folder).is_dir(): raise ValueError('ابتدا پوشهٔ وب‌سایت معتبر را ذخیره کنید')
    php=shutil.which('php')
    if not php: raise ValueError('PHP نصب نیست. از بخش پیش‌نیازها PHP یا XAMPP را نصب کنید')
    if not any((Path(folder)/n).exists() for n in ('index.php','index.html')):
        raise ValueError('در پوشه، index.php یا index.html پیدا نشد')
    if WEB_PROC and WEB_PROC.poll() is None: return status()
    port=int(d.get('website_port',8088))
    WEB_LOG=open(_user_data_dir()/'website-local.log','a',encoding='utf-8')
    WEB_PROC=subprocess.Popen([php,'-S',f'127.0.0.1:{port}','-t',str(Path(folder).resolve())],
      cwd=str(Path(folder).resolve()),stdout=WEB_LOG,stderr=subprocess.STDOUT,
      creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    time.sleep(.5)
    if WEB_PROC.poll() is not None:
        WEB_PROC=None
        if WEB_LOG: WEB_LOG.close(); WEB_LOG=None
        raise ValueError('PHP server اجرا نشد؛ پورت انتخابی یا website-local.log را بررسی کنید')
    return status()


def stop_website():
    global WEB_PROC, WEB_LOG
    if WEB_PROC and WEB_PROC.poll() is None:
        WEB_PROC.terminate()
        try: WEB_PROC.wait(timeout=5)
        except subprocess.TimeoutExpired: WEB_PROC.kill()
    WEB_PROC=None
    if WEB_LOG: WEB_LOG.close(); WEB_LOG=None
    return status()


_SECRET_NAMES={'.env','.env.local','.env.production','id_rsa','id_ed25519','credentials.json','secrets.json'}
_SKIP_DIRS={'.git','.svn','node_modules','.venv','venv','__pycache__','.pytest_cache','cache','caches','logs','tmp','temp'}
_SKIP_SUFFIXES={'.log','.sqlite','.sqlite3','.db-wal','.db-shm','.pem','.key','.p12','.pfx','.sql','.dump','.bak','.backup'}


def export_website_bundle():
    d=load_settings(); folder=Path(d.get('website_dir') or '').resolve()
    if not d.get('website_dir') or not folder.is_dir(): raise ValueError('ابتدا مسیر معتبر وب‌سایت را ذخیره کنید')
    if not any((folder/n).exists() for n in ('index.php','index.html')): raise ValueError('index.php یا index.html پیدا نشد')
    out=_user_data_dir()/f'{folder.name}-website-deploy.zip'
    readme='''ServerEtcher Website Deployment Package\n\nاین بسته برای انتقال به میزبان PHP مدیریت‌شده آماده شده است.\n1) محتویات را در Document Root میزبان قرار دهید.\n2) نسخه PHP و افزونه‌های لازم را با پروژه هماهنگ کنید.\n3) پایگاه داده را جداگانه در کنترل پنل میزبان بسازید و اطلاعات اتصال را در محیط امن مقصد وارد کنید.\n4) فایل‌های محرمانه مانند .env عمداً در بسته قرار نگرفته‌اند.\n5) پیش از انتشار، مسیرهای localhost را به دامنه نهایی تغییر دهید.\n\nاین بسته به‌تنهایی وب‌سایت را روی اینترنت منتشر نمی‌کند.\n'''
    count=0
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for f in folder.rglob('*'):
            if not f.is_file(): continue
            rel=f.relative_to(folder); parts={x.lower() for x in rel.parts}; name=f.name.lower()
            if parts & _SKIP_DIRS or name in _SECRET_NAMES or name.startswith('.env') or f.suffix.lower() in _SKIP_SUFFIXES: continue
            if name in {'config.php','database.php','db.php','wp-config.php'}: continue
            z.write(f,rel.as_posix()); count+=1
        z.writestr('VICECRAFT-DEPLOY-README.txt',readme)
    return {'file':str(out),'filename':out.name,'files_included':count,
            'download':'/api/hosting/website/bundle','message':'بسته ساخته شد؛ فایل‌های تنظیمات محرمانه عمداً حذف شده‌اند.'}
