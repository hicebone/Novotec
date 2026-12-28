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
# PRECAUCIÓN: este directorio YA existe y es usado por el monitor SEO.
# Comprobar propietario/permisos; no modificarlos recursivamente.
stat -c '%U:%G %a %n' /opt/novotec-seo-monitor/data
test -d /opt/novotec-seo-monitor/data
# El archivo comercial se crea con permisos privados por su CLI.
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

## 6. Protocolo seguro de recuperación y rollback (preparación; NO ejecutar en producción sin autorización)

### 6.1 Preflight obligatorio, en modo solo lectura

Antes de modificar archivos o servicios, guardar evidencia de la configuración actual de Nginx, el estado de los servicios existentes, los permisos del directorio de datos y la versión de los scripts. Los siguientes comandos solo consultan información:

```bash
date -Is
systemctl is-active nginx novotec-seo-monitor.service || true
systemctl list-units --type=service --all 'novotec*'
stat -c '%U:%G %a %n' /opt/novotec-seo-monitor/data
nginx -t
```

Confirmar que `/opt/novotec-seo-monitor/data/` y `novotec_seo.db` continúan disponibles para el monitor SEO. **No aplicar `chmod/chown -R` a ese directorio**: es compartido con componentes ya desplegados. La base `novotec_commercial.db` debe crearse separadamente con permisos `0600`, sin tocar archivos existentes.

Antes de insertar el snippet de Nginx, revisar el `server` TLS actual, las rutas `location` existentes, la zona `limit_req` configurada y que el nuevo servicio no interfiera con otro puerto. No asumir que los nombres de servicios del documento coinciden con los del VPS hasta verificarlos.

### 6.2 Reversión operativa, sin tocar datos comerciales

Si el despliegue nuevo causara errores, el rollback **primario** consiste en restaurar el virtualhost de Nginx respaldado y detener el servicio comercial nuevo. Se requiere acceso administrativo autorizado y verificación explícita de la copia previa.

```bash
# Ejemplo para ejecutar MANUALMENTE solo con autorización y ruta confirmada:
# cp /etc/nginx/sites-available/stats.novotec.mx.bak.<TIMESTAMP> \
#   /etc/nginx/sites-available/stats.novotec.mx
# nginx -t && systemctl reload nginx
# systemctl stop novotec-comercial.service
```

Verificar nuevamente el panel SEO original, TLS, y la ausencia de exposición de datos comerciales. **No borrar ni sobrescribir la base comercial durante un rollback de código o Nginx.** No prometer tiempos de recuperación sin haberlos medido en un ensayo controlado.

### 6.3 Restauración de datos (solo ante pérdida o corrupción comprobada)

La recuperación de SQLite es una **operación distinta** y potencialmente destructiva: requiere suspender todas las escrituras y conexiones a esa base, verificar ruta de origen y destino, confirmar SHA-256 y conservar un respaldo preventivo antes de restaurar. Antes de usar `restore`, ejecutar ensayos con archivos COPIA en un entorno de pruebas y comprobar `PRAGMA integrity_check` y `foreign_key_check`.

```bash
# PLANTILLA DE REFERENCIA — NO EJECUTAR EN PRODUCCIÓN SIN AUTORIZACIÓN.
# sudo -u novotec_seo /usr/bin/python3 -m novotec_comercial.cli restore \
#   --backup /RUTA/AL/RESPALDO_VALIDADO.db \
#   --target-db /RUTA/A/BASE_COMERCIAL_CONFIRMADA.db
```

**No ejecutar `migrate-down` como parte de una reversión habitual.** Las migraciones descendentes pueden eliminar tablas o datos. Su uso requiere un respaldo verificado, compatibilidad evaluada y aprobación específica.

### 6.4 Criterios de aceptación previos a producción

- Las 10 URLs públicas de `novotec.mx` conservan disponibilidad e indexación; no se altera GitHub Pages.
- `stats.novotec.mx` conserva su servicio SEO existente y su base sin modificar.
- `/comercial` requiere autenticación; `viewer` solo recibe agregados; `admin` puede registrar datos sintéticos.
- Nginx supera `nginx -t`, conserva HTTPS y cabeceras de seguridad, y el nuevo backend escucha únicamente en `127.0.0.1`.
- Se ensayó y verificó un respaldo, restauración y rollback *en preproducción*, y se documentó un procedimiento manual de recuperación sin pérdida inesperada.
- NVDA tiene confirmación de prueba por el propietario; TalkBack queda expresamente para la **última prueba de aceptación**, una vez completadas las restantes revisiones.
- Cualquier fusión a `main` o modificación real del VPS requiere autorización explícita del propietario.

