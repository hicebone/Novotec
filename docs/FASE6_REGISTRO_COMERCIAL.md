# Fase 6: prototipo privado de oportunidades (NO desplegado)

Archivo `scripts/commercial_registry.py`: CLI de **pruebas con base SQLite nueva e independiente**, no está conectado a Contabo ni al sitio ni a stats.novotec.mx. No colocar el archivo .sqlite ni CSV en GitHub.

Ejecutar SOLO en entorno aislado de pruebas con Python 3.9+ y base temporal nueva:

```bash
python3 scripts/commercial_registry.py --db /tmp/novotec-commercial-test.sqlite add --origin whatsapp --service optimizacion-windows
python3 scripts/commercial_registry.py --db /tmp/novotec-commercial-test.sqlite report
```

Para actualizar, guardar el ID impreso, progresar `nuevo -> contactado -> cotizado -> ganado`; indicar `--quoted 299.00` en cotizado y `--paid 299.00` solo en ganado. `perdido` puede cerrarse desde nuevo, contactado o cotizado. Reporte diferencia monto cotizado y cobrado; no atribuye clics web a ventas. Exportar con `export --output /ruta/privada/reporte.csv`.

**Antes de desplegar:** verificar diseño real de la base comercial y servidor; crear backup y probar restauración; configurar autenticación y control de acceso para la interfaz privada; definir retención y cifrado/backups; probar con datos sintéticos; revisión NVDA/TalkBack; autorización de producción. Esta CLI no expone endpoints ni registra datos identificativos. No mezclar con la base histórica de eventos SEO. Sin automatización de importación desde WhatsApp.

**Rollback de esta propuesta:** eliminar únicamente la base comercial de pruebas creada expresamente para el prototipo después de respaldarla si interesa; no tocar `stats.novotec.mx` ni bases ya existentes. No ejecutar `--db` contra ninguna ruta de SQLite de producción.

## Maqueta accesible de interfaz (datos ficticios)

Abrir `docs/prototipo_panel_comercial_fase6.html` **solo como archivo local** para revisar estructura, flujo de teclado, mensajes mediante `role=status`, controles con etiqueta, tabla y validaciones de estados. No posee backend, inicio de sesión, almacenamiento o red. Nunca introducir datos personales; el navegador pierde los datos de prueba al recargar.

La maqueta **no** es el panel privado listo para operar. No publicarla en novotec.mx ni en GitHub Pages, ni usarla con clientes reales. Para producción falta conexión a backend autenticado, protección CSRF, autorización por usuario, registro de auditoría en servidor, pruebas de seguridad, accesibilidad manual NVDA/TalkBack y respaldo de datos. Las pruebas CI de Python no sustituyen estas validaciones.
