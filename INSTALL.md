# Instalación de Smart Home como servicio permanente (macOS)

## Opción 1: Launchd (Recomendado para Mac)

Launchd es el gestor de servicios nativo de macOS. El servidor se iniciará automáticamente al encender y se reiniciará si falla.

### 1. Instalar el servicio

```bash
# Copiar el archivo plist a la carpeta de servicios del usuario
cp com.josetabuyo.smarthome.plist ~/Library/LaunchAgents/

# Cargar el servicio
launchctl load ~/Library/LaunchAgents/com.josetabuyo.smarthome.plist

# Verificar que está activo
launchctl list | grep smarthome
```

### 2. El servidor ahora:
- ✅ Se inicia automáticamente al encender la Mac
- ✅ Se reinicia si falla o si la Mac se suspende
- ✅ Los logs se guardan en `/var/log/smarthome.log`

### 3. Comandos útiles

```bash
# Ver estado
launchctl list com.josetabuyo.smarthome

# Ver logs en tiempo real
tail -f /var/log/smarthome.log

# Detener el servicio
launchctl unload ~/Library/LaunchAgents/com.josetabuyo.smarthome.plist

# Reiniciar el servicio
launchctl stop com.josetabuyo.smarthome
launchctl start com.josetabuyo.smarthome

# Recargar después de cambios en el plist
launchctl unload ~/Library/LaunchAgents/com.josetabuyo.smarthome.plist
launchctl load ~/Library/LaunchAgents/com.josetabuyo.smarthome.plist
```

---

## Opción 2: Docker (Para producción en Linux/VPS)

Si en el futuro quieres deployar esto en Linux o un servidor remoto, aquí está la configuración Docker:

```dockerfile
# Dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8800
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8800"]
```

```yaml
# docker-compose.yml
services:
  smart-home:
    build: .
    restart: always
    network_mode: host  # Necesario para alcanzar IPs locales 192.168.0.x
    env_file: .env
    volumes:
      - ./.env:/app/.env
```

En Linux con `network_mode: host`, Docker puede alcanzar perfectamente los dispositivos locales.

---

## ¿Por qué Launchd para Mac y Docker para Linux?

| Aspecto | Launchd (Mac) | Docker (Linux) |
|--------|---|---|
| Redes locales | ✅ Funciona perfecto | ✅ Funciona perfecto |
| Portabilidad | ❌ Solo Mac | ✅ Cualquier servidor |
| Instalación | ✅ Simple | ⚠️ Requiere Docker |
| Persistencia | ✅ Reinicio automático | ✅ Reinicio automático |
