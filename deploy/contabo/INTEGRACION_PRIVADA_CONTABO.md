# Guía de Integración Privada de Fase 6 en VPS Contabo (`stats.novotec.mx`)

> **Nota de gobernanza**: Este paquete está verificado al 100 % en entorno local aislado y **no modifica el servidor Contabo en producción** hasta contar con autorización expresa del propietario. Ningún archivo, ruta ni base de datos de Fase 6 se publica jamás en GitHub Pages (`novotec.mx`).

## 1. Arquitectura de Aislamiento, Usuario `novotec_seo` y Privacidad

1. **Principio de mínimo privilegio (`novotec_seo`)**:
   - Todos los procesos de Fase 6 (`novotec-comercial.service`, inicialización CLI, respaldos y lectura desde `stats_server.py`) se ejecutan bajo el usuario y grupo sin privilegios `novotec_seo:novotec_seo` (nunca como `root`).
2. **Separación física de bases SQLite**:
   - `novotec_seo.db` (`/opt/novotec-seo-monitor/data/novotec_seo.db`): conserva exclusivamente métricas SEO, disponibilidad y eventos anónimos del navegador (`commercial_events`).
   - `novotec_commercial.db` (`/opt/novotec-seo-monitor/data/novotec_commercial.db`, propietario `novotec_seo:novotec_seo`, permisos `0600`): almacena prospectos, cotizaciones, órdenes de servicio, ingresos cobrados y bitácora de auditoría, protegida por la tabla `commercial_registry_identity` (`NOVOTEC_COMMERCIAL_REGISTRY_V2`). Esta ruta dentro de `/opt/novotec-seo-monitor/data/` es directamente compatible con `ReadWritePaths` de `novotec-seo-backup.service`.
   - Si cualquier proceso intenta apuntar el módulo de Fase 6 hacia `novotec_seo.db`, el motor aborta en modo solo lectura lanzando `InvalidDatabaseIdentityError` sin alterar ni un solo byte.
3. **Protección de otros servicios del VPS**:
   - El servicio comercial escucha únicamente en `127.0.0.1:8075` (loopback local).
   - No toca puertos, bases de datos, procesos ni virtualhosts de Citas IA Pro ni de ningún otro proyecto alojado en Contabo.

## 2. Configuración de Credenciales y Roles (`stats_panel.env`)

En `/opt/novotec-seo-monitor/secrets/stats_panel.env`, conservar `PANEL_USER` y `PANEL_PASS` existentes para el rol `admin` (lectura y escritura) y añadir opcionalmente un rol `viewer` (solo lectura de indicadores) y llave HMAC dedicada para tokens anti-CSRF:

```ini
# Rol administrador (lectura y escritura) - ya existente en Contabo
PANEL_USER=<USUARIO_ADMIN_EXISTENTE>
PANEL_PASS=<CLAVE_ADMIN_EXISTENTE>

# Rol opcional de solo lectura (recibe HTTP 403 en cualquier POST)
PANEL_VIEWER_USER=<USUARIO_CONSULTA_OPCIONAL>
PANEL_VIEWER_PASS=<GENERAR_CON_PYTHON_SECRETS_TOKEN_URLSAFE_32>

# Secreto dedicado para firma HMAC-SHA256 de tokens anti-CSRF
PANEL_CSRF_SECRET=<GENERAR_CON_PYTHON_SECRETS_TOKEN_HEX_32>
```

Asegurar propiedad `root:novotec_seo` y permisos `0640` para que el servicio `novotec_seo` pueda leer las variables sin poder sobrescribir el archivo de secretos:

```bash
chown root:novotec_seo /opt/novotec-seo-monitor/secrets/stats_panel.env
chmod 0640 /opt/novotec-seo-monitor/secrets/stats_panel.env
```

### Alcance mínimo del rol `viewer`

- `admin`: puede consultar expedientes nominales de prospectos, cotizaciones, órdenes e ingresos y registrar o editar información.
- `viewer`: **solo recibe los nueve indicadores comerciales agregados y filtros autorizados**. No se sirven al navegador listas de expedientes, nombres, teléfonos, contactos, equipos ni enlaces de edición; tampoco se consultan esos registros nominales durante el renderizado de este rol.
- El acceso mediante `?editar_prospecto=...` (y demás identificadores de edición) no habilita la lectura de expedientes para `viewer`.
- Importante: los agregados con pocos registros pueden permitir inferencias estadísticas sobre individuos. Conceder `viewer` solo a personal autorizado para conocer cifras comerciales; revisar si se requiere umbral de privacidad para filtros muy específicos antes de dar acceso a terceros.
- Antes de publicar, comprobar tanto el HTML como la API de indicadores y conservar los tests de privacidad por rol en CI.

## 3. Preparación de Directorios e Inicialización como `novotec_seo` (`0600`)

1. Copiar el paquete `backend/novotec_comercial/` dentro de `/opt/novotec-seo-monitor/novotec_comercial/` y preparar directorios con propietario `novotec_seo:novotec_seo`:

```bash
install -d -o novotec_seo -g novotec_seo -m 0700 /opt/novotec-seo-monitor/data
install -d -o novotec_seo -g novotec_seo -m 0700 /opt/novotec-seo-monitor/backups/commercial
chown -R root:novotec_seo /opt/novotec-seo-monitor/novotec_comercial
chmod -R u=rwX,g=rX,o= /opt/novotec-seo-monitor/novotec_comercial
```

2. Inicializar la base comercial dedicada ejecutando como `novotec_seo` y verificar permisos `0600`:

```bash
cd /opt/novotec-seo-monitor
sudo -u novotec_seo /usr/bin/python3 -m novotec_comercial.cli init \
  --db /opt/novotec-seo-monitor/data/novotec_commercial.db
chmod 0600 /opt/novotec-seo-monitor/data/novotec_commercial.db
ls -la /opt/novotec-seo-monitor/data/novotec_commercial.db
# Salida esperada: -rw------- 1 novotec_seo novotec_seo ... novotec_commercial.db
```

## 4. Servicio Local `systemd` e Integración con `stats_server.py`

### 4.1 Unidad `systemd` (`/etc/systemd/system/novotec-comercial.service`)

```ini
[Unit]
Description=Novotec Fase 6 - Panel Comercial Privado (127.0.0.1:8075)
After=network.target

[Service]
Type=simple
User=novotec_seo
Group=novotec_seo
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

Dado que `stats_server.py` y `reporter.py` se ejecutan bajo el mismo usuario `novotec_seo`, pueden consultar `/opt/novotec-seo-monitor/data/novotec_commercial.db` (`0600`, `novotec_seo:novotec_seo`) sin elevar privilegios:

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

Añadir al script ejecutado por `novotec-seo-backup.service` (que corre bajo `User=novotec_seo` con acceso a `/opt/novotec-seo-monitor/data/` y `/opt/novotec-seo-monitor/backups/`) el respaldo en caliente verificado con `PRAGMA integrity_check`, archivo `.sha256` y permisos `0600`:

```bash
sudo -u novotec_seo /usr/bin/python3 -m novotec_comercial.cli backup \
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
2. **Restauración verificada desde respaldo como `novotec_seo`** (valida `.sha256`, `integrity_check`, marcador `NOVOTEC_COMMERCIAL_REGISTRY_V2`, crea respaldo preventivo previo y comprueba `foreign_key_check`):
   ```bash
   sudo -u novotec_seo /usr/bin/python3 -m novotec_comercial.cli restore \
     --backup /opt/novotec-seo-monitor/backups/commercial/novotec_commercial_<STAMP>.db \
     --target-db /opt/novotec-seo-monitor/data/novotec_commercial.db
   ```
3. **Reversión de migraciones de esquema como `novotec_seo`**:
   ```bash
   sudo -u novotec_seo /usr/bin/python3 -m novotec_comercial.cli migrate-down \
     --db /opt/novotec-seo-monitor/data/novotec_commercial.db \
     --to 1
   ```
