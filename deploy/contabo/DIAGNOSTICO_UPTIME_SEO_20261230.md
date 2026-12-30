# Diagnóstico del informe SEO del 30-dic-2026 — solo lectura

**Estado:** investigación pendiente en el VPS; este documento NO ejecuta cambios ni declara causa resuelta. **Prioridad:** entender 198/200 comprobaciones exitosas y comprobar si el reporte diario omite alertas de respaldos. **Fuente:** correo "NOVOTEC — Informe SEO diario" de 2026-12-30 08:30 (Hermosillo).

## Hechos que sí constan en el correo

| Métrica | 29-dic | 30-dic |
| --- | ---: | ---: |
| Últimas 200 comprobaciones de disponibilidad exitosas | 200 | 198 |
| Latencia promedio de esa ventana | 176.1 ms | 374.4 ms |
| Páginas con HTTP 200 al momento del informe | 10/10 | 10/10 |
| URL indexadas | 10/10 | 10/10 |
| TLS mínimo | 54 días | 53 días |
| 28 días: clics / impresiones | 7 / 435 | 8 / 478 |

**Interpretación:** 198/200 NO demuestra caída actual ni identifica por sí solo qué página o endpoint falló. El promedio mayor puede deberse a latencias extremas en una fracción de las comprobaciones. El reporte no incluye por sí mismo timestamp, URL, código HTTP ni detalle técnico de las dos fallas.

El informe además incluye una carga de `/administrator/indexphp`, que puede ser exploración automatizada y **no demuestra compromiso**. No confundir evento de navegación con monitor de disponibilidad.

## Verificación autorizada en Contabo: estrictamente read-only

1. Identificar el *corte exacto* y la consulta SQL real usada por el reporte para "últimas 200 comprobaciones". **No asumir** que las dos fallas son del 29 o 30-dic; pudieron ser comprobaciones anteriores que todavía están en la ventana.
2. Localizar el esquema, tabla, campos y origen del monitor de uptime mediante lectura de `src/`, `reporter.py`, `store.py`, `cli.py` y `systemd`; listar solo metadata, no credenciales, y no realizar migraciones.
3. Antes de abrir `novotec_seo.db`, evaluar el modo WAL y permisos: una conexión SQLite incluso con `mode=ro` puede crear `-shm`. **No abrir una base WAL viva si la operación puede escribir archivos auxiliares y el mandato es lectura estricta.** Preferir información ya persistida en registros/reportes o una copia coherente existente (no copiar solo el archivo principal de una base WAL viva).
4. Revisar el historial y resultado de `novotec-seo-uptime.service` y timer con `systemctl status`, `systemctl show` y `journalctl --no-pager`, acotando fechas relevantes y sin volcar secretos. Verificar si hubo DNS, TLS, timeout, 4xx/5xx, rate limiting, redirección o caída de dependencia externa.
5. Revisar en los mismos tiempos el estado de `novotec-seo-stats.service`, Nginx y logs HTTP existentes; separar errores de tráfico bot (como `/administrator/indexphp`) de fallos del checker. No realizar solicitudes de diagnóstico que escriban archivos de producción ni reiniciar servicios.
6. Comprobar por qué el reporte dice "No se detectaron problemas técnicos críticos" mientras `novotec-seo-backup.service` registraba fallas el 20 y 27-dic. Distinguir si esa sección únicamente inspecciona HTTP/HTML/SEO y **no** contempla el respaldo semanal. Proponer una alerta específica por servicio fallido, respaldo de 0 bytes, falta de copia íntegra reciente y expiración, con fechas y criterios verificables.
7. Redactar informe sin datos personales, secretos, tokens ni configuración sensible. Para cada falla: timestamp con zona, URL normalizada, tipo de check, condición fallida, código/error, duración y correlación de logs. Si falta evidencia, informar "desconocido", nunca inventar causa.

## Criterios de conclusión

- Identificar ambas comprobaciones fallidas con evidencia, o informar honestamente que la fuente de datos solo confirma 198/200 sin detalle.
- Diferenciar entre fallos transitorios, errores de configuración, tráfico de escáner y alarmas reales del sitio.
- Comprobar si el reporte SEO oculta el incidente de backup por omisión de monitorización y diseñar una verificación sin falsos positivos.
- **No corregir automáticamente Nginx, DNS, systemd, permisos, SQLite ni Fase 6**. Una implementación posterior exige revisión, tests y autorización separada.
- Mantener PR #30 draft y TalkBack reservado a la última prueba.


## Resultado del diagnóstico real del VPS (reporte de Antigravity del 30-dic-2026)

**Estado:** dos comprobaciones identificadas; causa correlacionada con reinicio y DNS del VPS. El diagnóstico se basa en los registros descritos por Antigravity y suministrados por el propietario; no hubo acceso SSH desde esta sesión.

- Consulta del informe: `db.py:233-256`, `get_recent_uptime_stats(limit=200)`, sobre `uptime_checks ORDER BY id DESC LIMIT 200`.
- Fallo **3813**, `2026-12-29T14:29:25.500250-07:00`: `https://novotec.mx/`, `status_code=NULL`, `ok=0`, `response_ms=20030.43`. `NameResolutionError`: `[Errno -3] Temporary failure in name resolution`.
- Fallo **3814**, misma hora: `https://novotec.mx/nvda-expert/`, `status_code=NULL`, `ok=0`, `response_ms=20036.24`. Mismo error DNS.
- `uptime -s` y `last reboot`: reinicio del VPS a `2026-12-29 22:27:23 CET` (14:27:23 Hermosillo), kernel `6.8.0-147-generic` a `6.8.0-155-generic`.
- Registros de `systemd-resolved`: modo de resolución DNS degradado durante el arranque; la prueba fallida se ejecutó aproximadamente dos minutos después del reinicio.
- Antes del reinicio (`id=3811/3812`, 14:26 MST) ambas URLs entregaron HTTP 200; siguiente ciclo (`id=3815/3816`, 14:44 MST) HTTP 200.
- Las dos duraciones suman **40066.67 ms**; distribuidas entre 200 observaciones, explican aproximadamente **200.33 ms** del promedio anómalo. No demuestra lentitud persistente del sitio.
- El umbral `alert_consecutive_failures=3` no se alcanzó: una falla por URL en un único ciclo.
- `/administrator/indexphp` proviene de `commercial_events`, no de `uptime_checks`. Es compatible con exploración automatizada, sin evidencia aquí de compromiso.

### Omisión de respaldo en el reporte

El informe remoto inspeccionó `reporter.py`, `analyzer.py`, `db.py` y `cli.py` del monitor instalado: la Sección 9 actualmente agrupa alertas NVDA, SEO e indexación, **pero no verifica respaldos**. Por ello su frase "No se detectaron problemas tecnicos criticos" **no cubre** `novotec-seo-backup.service`.

- Archivos inválidos: `novotec_seo_20261220_030051.db` y `novotec_seo_20261227_030007.db`, tamaño 0 bytes.
- Última copia válida reportada: `novotec_seo_20261217_111243.db`, aproximadamente 388 KiB, con trece días de antigüedad al corte.
- Después del reinicio `systemctl is-active novotec-seo-backup.service` puede mostrar `inactive` aunque el último ciclo semanal falló. **No usar solo la actividad de systemd como indicador de salud del respaldo.**

### Cambios propuestos, todavía NO aplicados

1. **Uptime:** documentar en los reportes los fallos individuales recientes con fecha, URL, error clasificado y latencia. Se recomienda evaluar `After=network-online.target systemd-resolved.service` y `Wants=network-online.target` del checker, pero estas dependencias **no garantizan** una resolución DNS estable después del arranque; agregar un control de disponibilidad DNS o reintento acotado que distinga `DNS_LOCAL` de `HTTP_5XX` sin borrar el hecho del fallo.
2. **Respaldos:** añadir vigilancia persistente de la fecha de última copia **verificada**, tamaño positivo, integridad y SHA-256 cuando corresponda; marcar copias vacías dentro de los últimos catorce días y alertar si no hay copia útil en ocho días (ciclo semanal + margen). Registrar intentos y errores de `cmd_backup()` para no perder el historial tras reinicios.
3. **Reporte:** la sección de problemas debe diferenciar disponibilidad del sitio, problema DNS local del monitor e **incidente de recuperación/respaldos**. No proclamar "sin problemas críticos" si faltan respaldos útiles recientes.
4. **Implementación segura:** el código real de `novotec_seo_monitor` está en Contabo y no en el repositorio web. Primero crear parche sobre una copia versionada de ese proyecto, ensayar en sandbox y luego solicitar autorización independiente para tocar producción. El PR #30 es solo preparación; TalkBack sigue al final.


## Prototipo probado de alerta de respaldos (sin despliegue)

El repositorio web contiene `scripts/seo_backup_health_reference.py` y `tests/test_seo_backup_health_reference.py`. La función `check_backup_health(folder, now=...)` **solo inspecciona archivos**, no abre SQLite, no consulta systemd y no crea archivos de salida. Sus controles son:

- directorio ausente, ninguna copia, copias vacías recientes (ventana de 14 días), hash SHA-256 malformado o que no coincide;
- última copia cuyo SHA-256 pudo verificarse con antigüedad mayor a 8 días;
- copias históricas sin manifiesto: `unverified`, **no afirmar corrupción**, pero tampoco afirmar que hay respaldo íntegro comprobado;
- resultado `checksum_verified_only` NO es certificación de integridad SQLite ni de recuperabilidad, que requiere `PRAGMA integrity_check` y restauración sobre copia aislada.

**Integración futura:** el monitor real `novotec_seo_monitor` reside en el VPS y no forma parte de este repositorio. No insertar directamente el módulo de referencia en el servicio de producción. Primero revisar el código de `reporter.py` y reproducir los estados en un entorno aislado; posteriormente, aprobar por separado el parche de la Sección 9. La comprobación de archivos no sustituye un registro persistente de cada ejecución exitosa o fallida del timer.


## Revisión defensiva del prototipo de alerta (30-dic-2026)

La rutina de referencia ya detecta el caso de un archivo con `mtime` más de **cinco minutos en el futuro** mediante `BACKUP_FUTURE_TIMESTAMP`, y **no usa esos archivos para establecer frescura del último respaldo verificado**. Las pruebas cubren asimismo que una copia reciente de cero bytes siga disparando alerta incluso si existe otra copia con hash correcto, y que un manifiesto SHA-256 que apunte a otro nombre de archivo sea inválido.

**Límite:** el monitor de referencia se basa en `mtime` y SHA-256, no valida `PRAGMA integrity_check` ni prueba una recuperación. Un `mtime` puede cambiar con copias o restauraciones y no equivale necesariamente a fecha de ejecución; cuando el CLI real incorpore un registro persistente de corridas, preferir ese registro para calcular antigüedad y cruzarlo con manifiestos e integridad.

### Ensayo de aceptación en un entorno aislado del monitor real

1. En Contabo, confirmar ruta y versión de los archivos reales `cli.py`, `reporter.py`, `db.py`, `monitors.py` y de la unidad `novotec-seo-backup.service`. Copiar **solo fuentes de código y configuración sanitizada** a un directorio de trabajo separado; nunca subir base real, secretos o credenciales a GitHub.
2. Preparar una SQLite ficticia con WAL activo y sin `-shm` preexistente; reproducir exactamente la cuenta, permisos y restricciones `ProtectSystem=strict`/`ReadWritePaths` del servicio mediante `systemd-run` **en una ruta aislada que no comparta la base de producción**. Primero observar que falla como la configuración anterior y después confirmar que la configuración propuesta funciona.
3. Aplicar `safe_backup` a esa SQLite ficticia; comprobar archivo final privado 0600, hash coincidente, `integrity_check=ok` y restauración solo a otro directorio ficticio. Forzar error durante `sqlite3.Connection.backup` y validar ausencia de copias finales de cero bytes.
4. Introducir copias ficticias de 0 B, desactualizadas, sin hash y con hash incorrecto; demostrar que `check_backup_health` marca alerta. Probar Sección 9 del reporte en **modo de pruebas** e inspeccionar que no se anuncie «No hay problemas» si la última copia válida ha expirado.
5. Verificar que nada se escribe ni se reinicia fuera del entorno ficticio, y presentar evidencias y un diff revisable antes de considerar cambios en la unidad real. No habilitar en producción ni el servicio comercial ni el nuevo monitor durante el ensayo.

**Puerta de autorización:** ejecutar estas acciones de sandbox solo con acceso aprobado al VPS y rutas confirmadas; la documentación y los commits de GitHub no autorizan modificar servicios ni directorios de producción. La decisión sobre arreglar el servicio real se trata por separado y debe preservar los datos actuales.
