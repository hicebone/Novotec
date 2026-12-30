# Incidente de respaldo SEO previo a Fase 6 — reparación controlada

**Fecha:** 28-dic-2026. **Estado:** propuesta documentada, NO aplicada en producción. **Prioridad:** bloqueante antes de desplegar Fase 6. TalkBack permanece como última prueba de aceptación.

## Evidencias del diagnóstico remoto de solo lectura

El informe entregado por el propietario documenta:
- `novotec-seo-backup.service`: `ProtectSystem=strict` y `ReadWritePaths=/opt/novotec-seo-monitor/backups`, sin permitir escritura en `/opt/novotec-seo-monitor/data`.
- `novotec_seo.db`: formato WAL confirmado por bytes de encabezado 18–19 = 2/2; en la inspección no existían `-wal` ni `-shm`.
- El código de `cmd_backup` abre el origen en modo `ro` y usa `src_conn.backup(dst_conn)`. Los fallos del 20 y 27-dic-2026 se produjeron en esa llamada y dejaron copias de **0 bytes**.
- Dos respaldos del 11 y 13-dic funcionaron; el reporte describe un cambio en el cierre de conexiones del 17-dic, que puede explicar la ausencia posterior del `-shm`.

**Causa muy probable:** SQLite necesita acceder o crear archivos auxiliares WAL/SHM durante la lectura de una base viva, pero el namespace del servicio niega escritura al directorio `data/`. El resultado `SQLITE_CANTOPEN` es consistente con ello. **Falta prueba concluyente de `EROFS`** en el acceso al `-shm` (por ejemplo, reproducción aislada con el sandbox exacto); no afirmar que fue observado mediante `strace`.

## Corrección propuesta para evaluación y aprobación independiente

1. Conservar `ProtectSystem=strict`, `PrivateTmp=yes`, `NoNewPrivileges=yes` y usuario `novotec_seo`. Probar, en entorno replicado, permitir solamente el directorio de datos adicional:

   ```ini
   ReadWritePaths=/opt/novotec-seo-monitor/backups /opt/novotec-seo-monitor/data
   ```

   Esto **amplía la capacidad de escritura del servicio**: aunque el origen SQLite se abra con `mode=ro`, evaluar el código completo y sus dependencias antes de habilitarlo. No usar `immutable=1` con la base viva.

2. Corregir `cmd_backup()` en `/opt/novotec-seo-monitor/src/novotec_seo_monitor/cli.py` sobre una copia versionada y revisada:
   - Crear archivo temporal **único** de respaldo en el directorio autorizado; asegurar modo privado `0600` desde la creación (umask y apertura exclusiva), no solo después de copiar datos.
   - Cerrar explícitamente conexiones SQLite usando `contextlib.closing()`, incluso ante error.
   - Verificar tamaño positivo, `PRAGMA integrity_check = ok`, `PRAGMA foreign_key_check` sin errores y persistencia del contenido antes de publicar.
   - Publicar con `os.replace` a nombre final tras verificar y cerrar completamente las conexiones; calcular `sha256` y generar manifiesto consistente, sin publicar archivo final inválido. Considerar `fsync` de archivo y directorio según garantías de durabilidad requeridas.
   - En fallos eliminar temporales propios y mantener copias válidas anteriores intactas. Evitar colisiones de nombres en ejecuciones concurrentes.
   - Prohibir imprimir rutas con secretos o contenidos de registros del cliente.

3. Añadir pruebas automatizadas para: respaldo correcto; falla inducida sin archivo final de cero bytes; checksum correcto; `integrity_check`; restauración sobre **copia aislada**, nunca sobre la base SEO operativa; permisos privados del nuevo respaldo.

## Evidencia de pruebas aisladas de referencia

El repositorio web contiene `scripts/seo_backup_safe_reference.py` y `tests/test_seo_backup_safe_reference.py`. No sustituyen el CLI SEO real del VPS.

Las pruebas cubren ahora:
- Copia íntegra y restaurable, `sha256` y negativa a sobrescribir respaldos.
- Error al abrir SQLite y **error producido durante** `src_conn.backup(dst_conn)`, incluso con un archivo SQLite parcial ya escrito: el respaldo final no debe publicarse.
- Lectura de una base WAL tras cerrarse la última conexión, sin `-wal`/`-shm` preexistentes, en un **directorio de pruebas escribible**.

**Límite de cobertura:** ninguna de estas pruebas reproduce `ProtectSystem=strict` ni la política `ReadWritePaths` del VPS; una prueba WAL exitosa en el runner no elimina el bloqueante de Contabo. Para validación final se necesita ensayo bajo sandbox `systemd` equivalente y prueba de restauración.

## Puertas de seguridad para la reparación de Contabo

**ANTES DE CUALQUIER CAMBIO** (requiere autorización explícita de reparación operativa):
- Verificar unidad y script actuales, servicios activos, fuentes de respaldo válidas, permisos, uso de disco y fecha. Guardar copias verificadas con SHA-256 fuera de rutas públicas.
- Comprobar que no existen procesos de respaldo concurrentes y que la nueva intervención no toca `novotec_seo.db` ni modifica sus datos.
- Separar claramente *reparación del respaldo SEO existente* de *despliegue de Fase 6*. La autorización de una no implica la otra.

**ENSAYO AISLADO PRIMERO:** replicar el modo WAL con ausencia de `-shm` y el sandbox `systemd`; validar con prueba que falla antes de la modificación y pasa después. Si se opta por cambiar la unidad real, aplicar cambios mínimos con respaldo previo, `systemctl daemon-reload` y una ejecución única supervisada; no modificar otros servicios.

**ACEPTACIÓN DEL RESPALDO REAL** (solo tras autorización):
- `novotec-seo-backup.service` sale con éxito y genera archivo final de tamaño positivo con `0600`, SHA-256 comprobable e integridad SQLite `ok`.
- Verificar una restauración sobre una copia temporal aislada y controles de integridad y claves externas; preservar registros de referencia y comprobar continuidad de `novotec-seo-stats.service` y el endpoint local `/health`.
- Confirmar resultados en un siguiente ciclo automático. **No dar por reparado el timer solo con una ejecución manual exitosa**.
- Archivos anteriores de 0 bytes: etiquetarlos como inválidos; no eliminarlos ni moverlos hasta tener un nuevo respaldo íntegro y una política de retención confirmada.

**ROLLBACK:** si falla la corrección, restaurar únicamente unidad y script anteriores desde las copias con hash; `systemctl daemon-reload`; comprobar salud SEO. No restaurar `novotec_seo.db`, no revertir migraciones, no reiniciar Nginx por esta reparación. Documentar estado de respaldo fallido tras el rollback y no declarar incidente resuelto.

## Estado de Fase 6

La etapa de preparación está bloqueada hasta resolver el backup SEO. Luego verificar proxy, cabeceras, roles y preproducción. **TalkBack será la última prueba**, tal como pidió el propietario. PR #30 continúa draft y ningún despliegue está autorizado por este documento.
