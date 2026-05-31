from __future__ import annotations

import asyncio
import os
from pathlib import Path

import httpx
import tinytuya
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

PLUG_IP         = os.getenv("PLUG_IP", "")
PLUG_DEVICE_ID  = os.getenv("PLUG_DEVICE_ID", "")
PLUG_LOCAL_KEY  = os.getenv("PLUG_LOCAL_KEY", "")
PLUG_VERSION    = float(os.getenv("PLUG_VERSION", "3.3"))
PLUG_NAME       = os.getenv("PLUG_NAME", "Smart Plug")

LIGHT_IP        = os.getenv("LIGHT_IP", "")
LIGHT_DEVICE_ID = os.getenv("LIGHT_DEVICE_ID", "")
LIGHT_LOCAL_KEY = os.getenv("LIGHT_LOCAL_KEY", "")
LIGHT_VERSION   = float(os.getenv("LIGHT_VERSION", "3.3"))
LIGHT_NAME      = os.getenv("LIGHT_NAME", "A60 RGBCW")

CAMERA_IP       = os.getenv("CAMERA_IP", "")
CAMERA_USER     = os.getenv("CAMERA_USER", "admin")
CAMERA_PASS     = os.getenv("CAMERA_PASS", "")
CAMERA_NAME     = os.getenv("CAMERA_NAME", "VisionONE")

BASE_DIR   = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Smart Home")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── Error messages ────────────────────────────────────────────────────────────

def _friendly(e: Exception) -> str:
    msg = str(e)
    if not PLUG_DEVICE_ID and "plug" in msg.lower():
        return "PLUG_DEVICE_ID no configurado — ejecutá tinytuya wizard"
    if not LIGHT_DEVICE_ID and "light" in msg.lower():
        return "LIGHT_DEVICE_ID no configurado — ejecutá tinytuya wizard"
    if "Connection refused" in msg or "ConnectionRefused" in msg:
        return "Dispositivo rechazó la conexión — verificá que esté encendido y en la misma WiFi"
    if "timed out" in msg.lower() or "Elapsed" in msg or "timeout" in msg.lower():
        return "Tiempo de espera agotado — dispositivo no responde"
    if "key" in msg.lower() and ("invalid" in msg.lower() or "wrong" in msg.lower()):
        return "LOCAL_KEY incorrecta — revisá el .env"
    if "decryption" in msg.lower() or "decrypt" in msg.lower():
        return "Error de encriptación — probá cambiando PLUG_VERSION o LIGHT_VERSION en .env (3.3, 3.4, 3.5)"
    if not msg.strip() or msg == "None":
        return "Sin respuesta del dispositivo — verificá IP y que esté en la misma red"
    return msg[:150]


# ── Device factories ──────────────────────────────────────────────────────────

def _make_plug() -> tinytuya.OutletDevice:
    if not PLUG_DEVICE_ID or not PLUG_LOCAL_KEY:
        raise RuntimeError("PLUG_DEVICE_ID / PLUG_LOCAL_KEY no configurados en .env")
    d = tinytuya.OutletDevice(PLUG_DEVICE_ID, PLUG_IP, PLUG_LOCAL_KEY)
    d.set_version(PLUG_VERSION)
    d.set_socketPersistent(False)
    return d


def _make_light() -> tinytuya.BulbDevice:
    if not LIGHT_DEVICE_ID or not LIGHT_LOCAL_KEY:
        raise RuntimeError("LIGHT_DEVICE_ID / LIGHT_LOCAL_KEY no configurados en .env")
    d = tinytuya.BulbDevice(LIGHT_DEVICE_ID, LIGHT_IP, LIGHT_LOCAL_KEY)
    d.set_version(LIGHT_VERSION)
    d.set_socketPersistent(False)
    return d


# ── Tuya color helpers ────────────────────────────────────────────────────────

def _parse_tuya_color(hex_str: str) -> tuple[int, int, int]:
    """Parse Tuya 12-char HSV hex → (hue 0-360, sat 0-100, val 0-100)."""
    if not hex_str or len(hex_str) < 12:
        return 0, 0, 0
    h = int(hex_str[0:4], 16)          # 0–360
    s = round(int(hex_str[4:8], 16) / 10)   # 0–1000 → 0–100
    v = round(int(hex_str[8:12], 16) / 10)  # 0–1000 → 0–100
    return h, s, v


def _check_response(data: dict, label: str) -> dict:
    if not data:
        raise RuntimeError(f"Sin respuesta del {label}")
    if "Error" in data:
        raise RuntimeError(data.get("Err", data["Error"]))
    return data


# ── Enchufe ───────────────────────────────────────────────────────────────────

def _plug_status_sync() -> dict:
    d = _make_plug()
    data = _check_response(d.status(), "enchufe")
    dps = data.get("dps", {})
    on = bool(dps.get("1", False))
    # Tuya plugs report power in DPS 19 (W×10) or DPS 9
    raw = dps.get("19") or dps.get("9")
    power_w = round(raw / 10, 1) if raw is not None else None  # DPS 19 en 0.1W
    voltage_v = round(dps.get("20", 0) / 10, 1) if dps.get("20") else None
    return {"on": on, "name": PLUG_NAME, "power_w": power_w, "voltage_v": voltage_v}


def _plug_set_sync(state: bool) -> dict:
    d = _make_plug()
    d.turn_on() if state else d.turn_off()
    return {"on": state}


@app.get("/api/plug/status")
async def plug_status():
    try:
        return await asyncio.to_thread(_plug_status_sync)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/plug/on")
async def plug_on():
    try:
        return await asyncio.to_thread(_plug_set_sync, True)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/plug/off")
async def plug_off():
    try:
        return await asyncio.to_thread(_plug_set_sync, False)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


# ── Luz ───────────────────────────────────────────────────────────────────────

class ColorReq(BaseModel):
    hue: int        # 0–360
    saturation: int # 0–100
    brightness: int # 1–100

class TempReq(BaseModel):
    color_temp: int  # 0–100  (0=cálida, 100=fría)
    brightness: int  # 1–100

class BrightnessReq(BaseModel):
    brightness: int  # 1–100


def _light_status_sync() -> dict:
    d = _make_light()
    data = _check_response(d.status(), "luz")
    dps = data.get("dps", {})
    # DPS keys: 20=switch, 21=mode, 22=brightness, 23=temp, 24=colour
    on   = bool(dps.get("20", dps.get("1", False)))
    mode = dps.get("21", "white")
    bri  = round(dps.get("22", 1000) / 10)   # 10–1000 → 1–100
    temp = round(dps.get("23", 0)    / 10)   # 0–1000  → 0–100
    hue, sat, _ = _parse_tuya_color(dps.get("24", ""))
    return {
        "on": on, "name": LIGHT_NAME,
        "brightness": max(1, bri),
        "hue": hue, "saturation": sat,
        "color_temp": temp,
        "mode": mode,
    }


def _light_set_sync(state: bool) -> dict:
    d = _make_light()
    d.turn_on() if state else d.turn_off()
    return {"on": state}


def _light_color_sync(hue: int, saturation: int, brightness: int) -> dict:
    d = _make_light()
    # Convert HSB → RGB for tinytuya's set_colour()
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(hue / 360, saturation / 100, brightness / 100)
    d.set_colour(round(r * 255), round(g * 255), round(b * 255))
    return {"hue": hue, "saturation": saturation, "brightness": brightness}


def _light_temp_sync(color_temp: int, brightness: int) -> dict:
    d = _make_light()
    d.set_white_percentage(brightness, color_temp)
    return {"color_temp": color_temp, "brightness": brightness}


def _light_brightness_sync(brightness: int) -> dict:
    d = _make_light()
    d.set_brightness_percentage(brightness)
    return {"brightness": brightness}


@app.get("/api/light/status")
async def light_status():
    try:
        return await asyncio.to_thread(_light_status_sync)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/light/on")
async def light_on():
    try:
        return await asyncio.to_thread(_light_set_sync, True)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/light/off")
async def light_off():
    try:
        return await asyncio.to_thread(_light_set_sync, False)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/light/color")
async def light_color(req: ColorReq):
    try:
        return await asyncio.to_thread(_light_color_sync, req.hue, req.saturation, req.brightness)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/light/temperature")
async def light_temperature(req: TempReq):
    try:
        return await asyncio.to_thread(_light_temp_sync, req.color_temp, req.brightness)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


@app.post("/api/light/brightness")
async def light_brightness(req: BrightnessReq):
    try:
        return await asyncio.to_thread(_light_brightness_sync, req.brightness)
    except Exception as e:
        raise HTTPException(502, detail=_friendly(e))


# ── Cámara v720 ───────────────────────────────────────────────────────────────

V720_RTSP_PATHS = [
    ("/live/ch00_0", "/live/ch00_1"),
    ("/11",          "/12"),
    ("/videoMain",   "/videoSub"),
]


@app.get("/api/camera/info")
async def camera_info():
    if not CAMERA_IP:
        raise HTTPException(404, detail="Cámara no configurada en .env")
    creds = f"{CAMERA_USER}:{CAMERA_PASS}@" if CAMERA_PASS else f"{CAMERA_USER}:@"
    base  = f"rtsp://{creds}{CAMERA_IP}:554"
    return {
        "name":        "VisionONE",
        "model":       "monitor2",
        "ip":          CAMERA_IP,
        "rtsp_hd":     f"{base}{V720_RTSP_PATHS[0][0]}",
        "rtsp_sd":     f"{base}{V720_RTSP_PATHS[0][1]}",
        "rtsp_alt_hd": f"{base}{V720_RTSP_PATHS[1][0]}",
        "rtsp_alt_sd": f"{base}{V720_RTSP_PATHS[1][1]}",
    }


@app.get("/api/camera/snapshot")
async def camera_snapshot():
    if not CAMERA_IP:
        raise HTTPException(404, detail="Cámara no configurada")
    from fastapi.responses import Response
    candidates = [
        f"http://{CAMERA_IP}/cgi-bin/snapshot.cgi?user={CAMERA_USER}&pwd={CAMERA_PASS}",
        f"http://{CAMERA_IP}/snapshot.jpg",
        f"http://{CAMERA_IP}/web/auto.jpg",
    ]
    async with httpx.AsyncClient(timeout=5) as client:
        for url in candidates:
            try:
                r = await client.get(url)
                if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                    return Response(content=r.content, media_type=r.headers["content-type"])
            except Exception:
                continue
    raise HTTPException(502, detail="Sin snapshot HTTP — usá RTSP con VLC")


# ── Dashboard ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    html = STATIC_DIR / "index.html"
    if html.exists():
        return HTMLResponse(html.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Falta static/index.html</h1>")
