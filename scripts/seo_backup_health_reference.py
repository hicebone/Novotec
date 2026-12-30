"""Comprobación de respaldos SEO por archivos, solo lectura, sin abrir SQLite.

Referencia para integrar en el monitor PRIVADO, nunca importar en GitHub Pages.
Un archivo con tamaño positivo no implica SQLite íntegro: estado 'unverified'
si falta manifiesto, y 'verified_checksum' solo asegura integridad de transporte,
no PRAGMA integrity_check ni restauración. Nunca reportar OK si faltan evidencias.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import re
from typing import Any

BACKUP_PATTERN = re.compile(r"^novotec_seo_\d{8}_\d{6}\.db$")
HASH_PATTERN = re.compile(r"^([a-fA-F0-9]{64})\s+\*?(novotec_seo_\d{8}_\d{6}\.db)$")


def check_backup_health(folder: str | Path, *, now: datetime,
                        max_age_days: int = 8,
                        invalid_window_days: int = 14) -> dict[str, Any]:
    """Revisa metadatos y .sha256; no crea, elimina ni abre conexiones SQLite."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now debe tener zona horaria")
    if max_age_days < 1 or invalid_window_days < 1:
        raise ValueError("ventanas inválidas")
    root = Path(folder)
    alerts: list[str] = []
    entries: list[dict[str, Any]] = []
    if not root.is_dir():
        return {"status": "critical", "alerts": ["BACKUP_DIR_MISSING"],
                "last_verified": None, "entries": []}
    try:
        backups = sorted((p for p in root.iterdir()
                          if BACKUP_PATTERN.fullmatch(p.name)), key=lambda p: p.name)
        for p in backups:
            if p.is_symlink() or not p.is_file():
                alerts.append("BACKUP_UNSAFE_ENTRY")
                continue
            file_stat = p.stat()
            file_time = datetime.fromtimestamp(file_stat.st_mtime, timezone.utc)
            age = now.astimezone(timezone.utc) - file_time
            recent = timedelta(0) <= age <= timedelta(days=invalid_window_days)
            # Una fecha futura puede hacer pasar una copia vieja por reciente.
            # Aceptar hasta 5 minutos de desfase de reloj entre sistemas.
            future_dated = age < -timedelta(minutes=5)
            if future_dated:
                alerts.append("BACKUP_FUTURE_TIMESTAMP")
            entry: dict[str, Any] = {"name": p.name, "bytes": file_stat.st_size,
                                     "timestamp": file_time.isoformat(),
                                     "verification": "unverified"}
            if file_stat.st_size == 0:
                entry["verification"] = "invalid_empty"
                if recent:
                    alerts.append("BACKUP_EMPTY_RECENT")
            elif file_stat.st_size < 0:
                entry["verification"] = "invalid_size"
                if recent:
                    alerts.append("BACKUP_INVALID_RECENT")
            else:
                checksum = root / (p.name + ".sha256")
                if checksum.is_symlink():
                    entry["verification"] = "invalid_checksum"
                    if recent:
                        alerts.append("BACKUP_CHECKSUM_INVALID")
                elif checksum.is_file():
                    match = HASH_PATTERN.fullmatch(checksum.read_text(encoding="ascii").strip())
                    if match is None or match.group(2) != p.name:
                        entry["verification"] = "invalid_checksum"
                        if recent:
                            alerts.append("BACKUP_CHECKSUM_INVALID")
                    else:
                        digest = sha256()
                        with p.open("rb") as stream:
                            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                                digest.update(chunk)
                        entry["verification"] = (
                            "verified_checksum" if digest.hexdigest() == match.group(1).lower()
                            else "invalid_checksum")
                        if entry["verification"] == "invalid_checksum" and recent:
                            alerts.append("BACKUP_CHECKSUM_INVALID")
            entries.append(entry)
    except (OSError, UnicodeError, ValueError):
        return {"status": "critical", "alerts": ["BACKUP_INSPECTION_ERROR"],
                "last_verified": None, "entries": entries}

    # Ni siquiera un checksum correcto demuestra frescura si el reloj es futuro.
    verified = [e for e in entries if e["verification"] == "verified_checksum"
                and datetime.fromisoformat(e["timestamp"]) <= now.astimezone(timezone.utc) + timedelta(minutes=5)]
    last_verified = max(verified, key=lambda e: e["timestamp"], default=None)
    if not last_verified:
        alerts.append("NO_CHECKSUM_VERIFIED_BACKUP")
    elif now.astimezone(timezone.utc) - datetime.fromisoformat(
            last_verified["timestamp"]) > timedelta(days=max_age_days):
        alerts.append("VERIFIED_BACKUP_STALE")

    # Un respaldo sin hash puede ser histórico y útil, pero no verificable con
    # esta rutina; no marcarlo como corrupto ni declarar salud positiva.
    if not backups:
        alerts.append("NO_BACKUPS_FOUND")
    return {"status": "critical" if alerts else "checksum_verified_only",
            "alerts": sorted(set(alerts)),
            "last_verified": last_verified,
            "entries": entries}
