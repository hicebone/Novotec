# Guía de Integración Privada de Fase 6 en VPS Contabo (`stats.novotec.mx`)

> **Nota de gobernanza**: Este paquete está verificado al 100 % en entorno local aislado y **no modifica el servidor Contabo en producción** hasta contar con autorización expresa del propietario. Ningún archivo, ruta ni base de datos de Fase 6 se publica jamás en GitHub Pages (`novotec.mx`).

## 1. Arquitectura de Aislamiento y Privacidad

1. **Separación física de bases SQLite**:
   - `novotec_seo.db` (`/opt/novotec-seo-monitor/data/novotec_seo.db`): conserva exclusivamente métricas SEO, disponibilidad y eventos anónimos del navegador (`commercial_events`).
   - `novotec_commercial.db` (`/opt/novotec-seo-monitor/data/novotec_commercial.db`, permisos `0600`): almacena prospectos, cotizaciones, órdenes de servicio, ingresos cobrados y bitácora de auditoría, protegida por la tabla `commercial_registry_identity` (`NOVOTEC_COMMERCIAL_REGISTRY_V2`).
   - Si cualquier proceso intenta apuntar el módulo de Fase 6 hacia `novotec_seo.db`, el motor aborta en modo solo lectura lanzando `InvalidDatabaseIdentityError` sin alterar ni un solo byte.
2. **Protección de otros servicios del VPS**:
   - El servicio comercial escucha únicamente en `127.0.0.1:8075` (loopback local).
   - No toca puertos, bases de datos, procesos ni virtualhosts de Citas IA Pro ni de ningún otro proyecto alojado en Contabo.

## 2. Configuración de Credenciales y Roles (`stats_panel.env`)

En `/opt/novotec-seo-monitor/secrets/stats_panel.env` (permisos `0600`), conservar `PANEL_USER` y `PANEL_PASS` existentes para el rol `admin` (lectura y escritura) y añadir opcionalmente un rol `viewer` (solo lectura de indicadores) y llave HMAC dedicada para tokens anti-CSRF:

```ini
# Rol administrador (lectura y escritura) - ya existente en Contabo
PANEL_USER=<USUARIO_ADMIN_EXISTENTE>
PANEL_PASS=<CLAVE_ADMIN_EXISTENTE>

# Rol opcional de solo lectura (recibe HTTP 403 en cualquier POST)
PANEL_VIEWER_USER=<USUARIO_CONSULTA_OPCIONAL>
PANEL_VIEWER_PASS=<GENERAR_CON_PYTHON_SECRETS_TOKEN_URLSFE_32>

# Secreto dedicado para firma HMAC-SHA256 de tokens anti-CSRF
PANEL_CSRF_SECRET=<GENERAR_CON_PYTHON_SECRETS_TOKEN_HEX_32>
```

## 3. Inicialización de la Base Comercial con Permisos `0600`

1. Copiar el paquete `backend/novotec_comercial/` dentro de `/opt/novotec-seo-monitor/novotec_comercial/` con el usuario de servicio correspondiente.
2. Inicializar la base comercial dedicada y verificar permisos `0600`:

```bash
cd /opt/novotec-seo-monitor
python3 -m novotec_comercial.cli init \
  --db /opt/novotec-seo-monitor/data/novotec_commercial.db
chmod 600 /opt/novotec-seo-monitor/data/novotec_commercial.db
ls -l /opt/novotec-seo-monitor/data/novotec_commercial.db
```

## 4. Servicio Local `systemd` e Integración con `stats_server.py`

### 4.1 Unidad `systemd` (`/etc/systemd/system/novotec-comercial.service`)

```ini
[Unit]
Description=Novotec Fase 6 - Panel Comercial Privado (127.0.0.1:8075)
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/novotec-seo-monitor
ExecStart=/usr/bin/python3 -m novotec_comercial.cli serve \
  --db /opt/novotec-seo-monitor/data/novotec_commercial.db \
  --seo-db /opt/novotec-seo-monitor/data/novotec_seo.db \
  --env-file /opt/novotec-seo-monitor/secrets/stats_panel.env \
  --host 127.0.0.1 \
  --port 8075
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

### 4.2 Conexión con las tarjetas de `stats_server.py` y `reporter.py`

En `stats_server.py` (donde actualmente se muestra `"No registrado (Fase 6)"` en las líneas 333-336), importar en modo de solo lectura `open_commercial_db` y `get_commercial_indicators`:

```python
import contextlib
from pathlib import Path
from novotec_comercial import get_commercial_indicators, open_commercial_db

comm_db_path = Path("/opt/novotec-seo-monitor/data/novotec_commercial.db")
if comm_db_path.exists():
    with contextlib.closing(open_commercial_db(comm_db_path, auto_migrate=False)) as c_conn:
        c_kpis = get_commercial_indicators(c_conn, date_from=cutoff_date, date_to=today_str)
```

Esto reemplaza las leyendas `"No registrado (Fase 6)"` por los 9 indicadores reales verificados (`prospects_registered`, `quotes_generated`, `quotes_accepted`, `services_in_progress`, `services_completed`, `services_delivered`, `real_revenue_formatted`, `verified_conversions` y `by_origin`) y enlaza hacia `<a href="/comercial">Abrir gestión comercial completa (Fase 6)</a>`, manteniendo 100 % separados los clics web de `commercial_events`.

### 4.3 Habilitación en Nginx (`/etc/nginx/sites-available/stats.novotec.mx`)

1. Respaldar la configuración actual:
   ```bash
   cp /etc/nginx/sites-available/stats.novotec.mx /etc/nginx/sites-available/stats.novotec.mx.bak.$(date +%Y%m%d_%H%M%S)
   ```
2. Insertar dentro del bloque `server { listen 443 ssl ... }` de `stats.novotec.mx` las dos ubicaciones definidas en `deploy/contabo/nginx_stats_fase6_snippet.conf` (`/comercial` y `/api/comercial`).
3. Validar sintaxis antes de recargar:
   ```bash
   nginx -t && systemctl reload nginx
   ```

## 5. Integración en `novotec-seo-backup.timer`

Añadir al script ejecutado por `novotec-seo-backup.service` el comando de respaldo en caliente verificado (con `PRAGMA integrity_check`, archivo `.sha256` y permisos `0600`):

```bash
python3 -m novotec_comercial.cli backup \
  --db /opt/novotec-seo-monitor/data/novotec_commercial.db \
  --out-dir /opt/novotec-seo-monitor/backups/commercial
```

## 6. Protocolo de Restauración y Reversión Inmediata (Rollback)

1. **Reversión de Nginx y servicio** (en menos de 30 segundos, sin afectar `stats.novotec.mx` actual):
   ```bash
   cp /etc/nginx/sites-available/stats.novotec.mx.bak.<TIMESTAMP> /etc/nginx/sites-available/stats.novotec.mx
   nginx -t && systemctl reload nginx
   systemctl stop novotec-comercial.service
   ```
2. **Restauración verificada desde respaldo** (valida `.sha256`, `integrity_check`, marcador `NOVOTEC_COMMERCIAL_REGISTRY_V2`, crea respaldo preventivo previo y comprueba `foreign_key_check`):
   ```bash
   python3 -m novotec_comercial.cli restore \
     --backup /opt/novotec-seo-monitor/backups/commercial/novotec_commercial_<STAMP>.db \
     --target-db /opt/novotec-seo-monitor/data/novotec_commercial.db
   ```
3. **Reversión de migraciones de esquema**:
   ```bash
   python3 -m novotec_comercial.cli migrate-down \
     --db /opt/novotec-seo-monitor/data/novotec_commercial.db \
     --to 1
   ```
