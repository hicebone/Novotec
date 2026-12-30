#!/usr/bin/env bash
# NOVOTEC FASE 6 - preflight de SOLO LECTURA.
# No imprime claves, contenido de bases de datos, ni configuración íntegra.
# No usa sudo ni modifica servicios, permisos, Nginx o SQLite.
set -u
# Convertir CRLF si se ejecuta desde Windows: sed 's/\r$//' < archivo | bash
# No modificar este archivo sobre el VPS durante una comprobación de solo lectura.
printf 'NOVOTEC FASE 6 | preflight lectura | %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
printf 'Host: %s\n' "$(hostname 2>/dev/null || printf 'no disponible')"

section() { printf '\n== %s ==\n' "$1"; }
report_status() { local name="$1" result="$2"; printf '%s: %s\n' "$name" "$result"; }
stat_if_exists() {
  local path="$1"
  if [ -e "$path" ]; then
    stat -c '%A (%a) %U:%G %n' "$path" 2>/dev/null || report_status "$path" 'sin permisos para inspeccionar'
  else
    report_status "$path" 'no existe'
  fi
}

section 'Servicios disponibles (solo estado)'
if command -v systemctl >/dev/null 2>&1; then
  for svc in nginx.service novotec-seo-stats.service novotec-seo-backup.timer novotec-seo-backup.service novotec-comercial.service; do
    installed="$(systemctl show "$svc" -p LoadState --value 2>/dev/null || true)"
    if [ "$installed" = "not-found" ] || [ -z "$installed" ]; then
      report_status "$svc" 'unidad no instalada o no accesible'
    else
      st="$(systemctl is-active "$svc" 2>/dev/null || true)"
      printf '%s: %s (unidad=%s)\n' "$svc" "${st:-desconocido}" "$installed"
    fi
  done
else
  report_status 'systemctl' 'no disponible'
fi

section 'Rutas y permisos (sin leer contenido)'
stat_if_exists /opt/novotec-seo-monitor
stat_if_exists /opt/novotec-seo-monitor/data
stat_if_exists /opt/novotec-seo-monitor/data/novotec_seo.db
stat_if_exists /opt/novotec-seo-monitor/data/novotec_commercial.db
stat_if_exists /opt/novotec-seo-monitor/backups/commercial
stat_if_exists /opt/novotec-seo-monitor/secrets/stats_panel.env
stat_if_exists /etc/nginx/sites-available/stats.novotec.mx.conf

section 'Nginx: verificación de sintaxis'
if command -v nginx >/dev/null 2>&1; then
  # Nginx -t es no destructivo. Se omite su salida para evitar mostrar rutas sensibles.
  if nginx -t >/dev/null 2>&1; then report_status 'nginx -t' 'correcto'
  else report_status 'nginx -t' 'no validado o requiere privilegios'; fi
else
  report_status 'nginx' 'no disponible'
fi

section 'Puertos de escucha (solo loopback Fase 6)'
if command -v ss >/dev/null 2>&1; then
  if ss -ltnH '( sport = :8075 )' 2>/dev/null | grep -q .; then
    report_status 'Puerto 8075' 'ocupado; inspeccionar localmente si corresponde al servicio comercial'
  else
    report_status 'Puerto 8075' 'sin escucha detectable'
  fi
else
  report_status 'ss' 'no disponible'
fi

section 'Estado de sandbox del respaldo SEO (sin contenido ni secretos)'
if command -v systemctl >/dev/null 2>&1; then
  sandbox="$(systemctl show novotec-seo-backup.service -p ProtectSystem -p ReadWritePaths --no-pager 2>/dev/null || true)"
  if [ -n "$sandbox" ]; then printf '%s\n' "$sandbox"; else report_status 'backup sandbox' 'sin datos'; fi
fi

section 'Seguridad de configuración'
printf '%s\n' 'No se inspecciona ni muestra el contenido de stats_panel.env.'
printf '%s\n' 'No se abren bases SQLite ni se ejecutan migraciones.'
printf '%s\n' 'No se modifica la configuración Nginx ni servicios.'
printf '%s\n' 'No se ha instalado Fase 6 por ejecutar esta prueba.'
