import asyncio, json
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi import HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from .config import load_env, settings
from .monitor import collect
from . import store
from . import server_manager as sm
from . import hosting_manager as hm

load_env()
state = {"snapshot": None, "previous": {}}
async def monitor_loop():
    while True:
        try:
            snap = await collect(settings)
            old = state.get("previous", {})
            previous_ip = old.get("public_ip")
            current_ip = snap.get("public_ip", {}).get("ip")
            if previous_ip and current_ip and previous_ip != current_ip:
                store.event("warning", "IP عمومی تغییر کرد", f"{previous_ip} → {current_ip}")
            for key, title in (("minecraft", "Minecraft/Paper"), ("website", "Website")):
                status = snap[key]["status"]
                if old.get(key) != status:
                    store.event("info" if status == "online" else "warning", f"وضعیت {title}: {status}", f"{snap[key].get('host')}:{snap[key].get('port')}")
            state["previous"] = {k: snap[k]["status"] for k in ("minecraft", "website")}
            state["previous"]["public_ip"] = current_ip
            state["snapshot"] = snap
            store.save_sample(snap)
        except Exception as exc:
            store.event("error", "خطا در پایش", str(exc))
        await asyncio.sleep(settings.interval)

@asynccontextmanager
async def lifespan(app):
    store.init()
    task = asyncio.create_task(monitor_loop())
    yield
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass

app = FastAPI(title=settings.name, version=settings.version, lifespan=lifespan)
WEB = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=WEB), name="static")

@app.get("/", response_class=HTMLResponse)
async def home():
    return (WEB / "index.html").read_text(encoding="utf-8")

@app.get("/api/status")
async def status():
    return state["snapshot"] or {"status": "starting", "message": "اولین بررسی در حال انجام است"}

@app.get("/api/history")
async def get_history():
    return store.history()

@app.get("/api/events")
async def get_events():
    return store.events()

@app.get("/api/report")
async def report():
    return JSONResponse({"app": settings.name, "version": settings.version, "snapshot": state["snapshot"], "history": store.history(100), "events": store.events(100)})


@app.get("/api/servers")
async def servers():
    return {"root": str(sm.ROOT), "servers": sm.list_servers(), "versions": sm.VERSIONS}

@app.post("/api/servers/create")
async def create_server(request: Request):
    try:
        data = await request.json()
        return await sm.create_server(str(data.get("name", "ServerEtcher")), str(data.get("version", "1.20.4")),
                                      int(data.get("ram_mb", 2048)), str(data.get("mode", "local")))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/servers/{name}/status")
async def server_status(name: str):
    try: return sm.server_status(name)
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/servers/{name}/start")
async def server_start(name: str):
    try: return sm.start_server(name)
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/servers/{name}/stop")
async def server_stop(name: str):
    try: return sm.stop_server(name)
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/servers/{name}/plugins/install")
async def install_server_plugin(name: str, request: Request):
    try:
        data = await request.json()
        return sm.install_plugin(name, str(data.get("filename", "")), str(data.get("data", "")))
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/servers/{name}/plugins")
async def server_plugins(name: str):
    try: return {"plugins": sm.plugin_list(name)}
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/servers/{name}/export-public")
async def server_export(name: str):
    try:
        result = sm.export_bundle(name)
        return {"file": result["file"], "message": result["message"], "download": f"/api/servers/{name}/bundle"}
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/servers/{name}/bundle")
async def server_bundle(name: str):
    try:
        p = sm.server_path(name).parent / f"{sm.safe_name(name)}-public-host-bundle.zip"
        if not p.exists(): raise HTTPException(status_code=404, detail="ابتدا بسته را بسازید")
        return FileResponse(p, filename=p.name, media_type="application/zip")
    except HTTPException: raise
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/health")
async def health():
    return {"status": "ok", "version": settings.version, "bind": "127.0.0.1", "mode": "local-admin; managed-public-package"}

def run():
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")


@app.get("/api/hosting/status")
async def hosting_status():
    return hm.status()

@app.get("/api/hosting/diagnostics")
async def hosting_diagnostics():
    return hm.diagnostics()

@app.post("/api/hosting/settings")
async def hosting_settings(request: Request):
    try:
        data = await request.json()
        return hm.save_settings(data.get("mode"), data.get("website_dir"), data.get("website_port"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/hosting/website/start")
async def hosting_website_start():
    try: return hm.start_website()
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/hosting/website/stop")
async def hosting_website_stop():
    return hm.stop_website()


@app.post("/api/hosting/website/export")
async def hosting_website_export():
    try: return hm.export_website_bundle()
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/hosting/website/bundle")
async def hosting_website_bundle():
    try:
        d=hm.load_settings()
        folder=Path(d.get("website_dir") or "").resolve()
        out=hm._user_data_dir()/f"{folder.name}-website-deploy.zip"
        if not out.exists(): raise HTTPException(status_code=404, detail="ابتدا بستهٔ وب‌سایت را بسازید")
        return FileResponse(out, filename=out.name, media_type="application/zip")
    except HTTPException: raise
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.post("/api/hosting/profile/apply")
async def hosting_profile_apply(request: Request):
    try:
        data=await request.json()
        mode=str(data.get("mode", "local"))
        result=hm.save_settings(mode=mode)
        # Apply safe server-side defaults to all managed Minecraft configurations.
        changed=[]
        for server in sm.list_servers():
            p=sm.server_path(server["name"])/"server.properties"
            if not p.exists(): continue
            lines=p.read_text(encoding="utf-8", errors="replace").splitlines()
            values={}
            for line in lines:
                if "=" in line and not line.lstrip().startswith("#"):
                    k,v=line.split("=",1); values[k.strip()]=v.strip()
            # Always preserve authenticated online mode; private profile enables whitelist.
            values["online-mode"]="true"
            values["white-list"]="true" if mode in {"private", "home", "local"} else values.get("white-list", "true")
            out=[f"{k}={v}" for k,v in values.items()]
            p.write_text("\n".join(out)+"\n",encoding="utf-8")
            changed.append(server["name"])
        return {"ok":True,"profile":result,"servers_updated":changed,
                "message":"پروفایل برای سرویس‌های مدیریت‌شده ذخیره شد؛ تنظیمات امنیتی ویندوز/روتر تغییر نکرد."}
    except Exception as exc: raise HTTPException(status_code=400, detail=str(exc))

@app.get("/api/hosting/deployment")
async def hosting_deployment_status():
    return {"provider_connected":False,"provider":None,"ready":False,
            "required":["انتخاب ارائه‌دهندهٔ میزبان عمومی","اتصال رسمی حساب و مجوز API","تعریف مقصد استقرار و دامنه"],
            "available_now":["ساخت بستهٔ وب‌سایت PHP","ساخت بستهٔ Minecraft","اجرای محلی و پایش روی همین دستگاه"],
            "note":"استقرار خودکار زنده بدون انتخاب ارائه‌دهنده و اتصال حساب ممکن نیست؛ این نسخه هیچ اعتبارنامه‌ای را حدس نمی‌زند."}


@app.post("/api/servers/{name}/backup")
async def server_backup(name: str):
    try:
        return sm.create_backup(name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
