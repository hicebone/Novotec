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
