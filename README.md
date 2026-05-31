# Smart Home Dashboard

Control local de dispositivos Tuya (enchufe + luz) y cámara IP, sin depender de apps de terceros.

## Dispositivos soportados

| Dispositivo | Protocolo | Variable de entorno |
|-------------|-----------|---------------------|
| Smart Plug  | Tuya local (tinytuya) | `PLUG_*` |
| A60 RGBCW   | Tuya local (tinytuya) | `LIGHT_*` |
| Cámara IP   | RTSP / HTTP snapshot  | `CAMERA_*` |

## Requisitos

- Python 3.12 (no 3.13/3.14 — incompatible con pydantic-core)
- Credenciales Tuya (Device ID + Local Key) — obtenidas con `tinytuya wizard`

## Configuración

```bash
cp .env.example .env
nano .env   # completá tus IPs y keys
```

Variables del `.env`:

```
PLUG_IP=
PLUG_DEVICE_ID=
PLUG_LOCAL_KEY=
PLUG_VERSION=3.4

LIGHT_IP=
LIGHT_DEVICE_ID=
LIGHT_LOCAL_KEY=
LIGHT_VERSION=3.4

CAMERA_IP=
CAMERA_USER=admin
CAMERA_PASS=
```

## Iniciar

```bash
./start.sh
```

Abre **http://localhost:8765** en el navegador.

> **Puerto:** siempre `8765`. No usar `8000` (reservado para otra app en este entorno).

Para levantar manualmente:

```bash
source .venv/bin/activate
uvicorn main:app --reload --port 8765
```

## API

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/api/plug/status` | Estado del enchufe (on/off, watts, volts) |
| POST | `/api/plug/on` | Encender enchufe |
| POST | `/api/plug/off` | Apagar enchufe |
| GET | `/api/light/status` | Estado de la luz |
| POST | `/api/light/on` | Encender luz |
| POST | `/api/light/off` | Apagar luz |
| POST | `/api/light/color` | Color HSB `{"hue":0-360,"saturation":0-100,"brightness":1-100}` |
| POST | `/api/light/temperature` | Blanco `{"color_temp":0-100,"brightness":1-100}` |
| POST | `/api/light/brightness` | Brillo `{"brightness":1-100}` |
| GET | `/api/camera/info` | URLs RTSP de la cámara |
| GET | `/api/camera/snapshot` | Snapshot JPEG (si la cámara lo soporta por HTTP) |
