from pathlib import Path
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from app.db import get_all_devices, get_latest_health, get_recent_events, update_device

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="LAN Watchdog")


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    devices = get_all_devices()
    events = get_recent_events(limit=15)
    health = get_latest_health()
    stats = {
        "total": len(devices),
        "online": sum(1 for d in devices if d["is_online"]),
        "unknown": sum(1 for d in devices if not d["is_known"]),
    }
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "devices": devices,
            "events": events,
            "stats": stats,
            "health": health,
        },
    )


@app.post("/devices/{mac}", response_class=HTMLResponse)
def save_device(
    request: Request,
    mac: str,
    label: str = Form(""),
    is_known: bool = Form(False),
):
    updated = update_device(mac=mac, label=label, is_known=is_known)
    if not updated:
        raise HTTPException(status_code=404, detail="Device not found")
    return templates.TemplateResponse(
        request=request,
        name="partials/device_row.html",
        context={"d": updated},
    )