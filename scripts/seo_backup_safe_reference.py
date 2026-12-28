"""Referencia aislada para validar respaldos SQLite SEO; NO se despliega automáticamente.

La integración debe hacerse sobre el CLI real del monitor en Contabo,
que no forma parte del repositorio público de la web.
"""
from __future__ import annotations

import contextlib
import hashlib
import os
import secrets
import sqlite3
from pathlib import Path


def safe_backup(source: str | Path, output_dir: str | Path, *, name: str) -> dict[str, str]:
    """Crea copia SQLite consistente; evita publicar archivos finales inválidos.

    Requiere un directorio existente y un origen válido. No cambia datos del origen.
    Los permisos del sandbox systemd deben permitir los archivos auxiliares WAL.
    """
    src = Path(source)
    folder = Path(output_dir)
    if not src.is_file() or not folder.is_dir():
        raise FileNotFoundError("Base origen o directorio destino inexistentes")
    if not name.startswith("novotec_seo_") or not name.endswith(".db") or "/" in name or "\\" in name:
        raise ValueError("Nombre de respaldo inválido")
    final = folder / name
    checksum_path = folder / (name + ".sha256")
    if final.exists() or checksum_path.exists():
        raise FileExistsError("El respaldo ya existe; nunca se sobrescribe")
    stem = "." + name + "." + secrets.token_hex(10)
    temp = folder / (stem + ".tmp")
    temp_hash = folder / (stem + ".sha256.tmp")
    completed = False
    try:
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        ro_uri = src.resolve().as_uri() + "?mode=ro"
        with contextlib.closing(sqlite3.connect(ro_uri, uri=True, timeout=30)) as sc:
            with contextlib.closing(sqlite3.connect(str(temp), timeout=30)) as dc:
                sc.backup(dc)
                dc.commit()
                if dc.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Integrity check no válido")
                if dc.execute("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("Foreign key check fallido")
        if temp.stat().st_size <= 0:
            raise RuntimeError("El respaldo está vacío")
        digest = hashlib.sha256(temp.read_bytes()).hexdigest()
        fd = os.open(temp_hash, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as out:
            out.write(f"{digest}  {name}\n")
            out.flush()
            os.fsync(out.fileno())
        with temp.open("rb") as read_back:
            os.fsync(read_back.fileno())
        # No sobrescribir deliberadamente un backup existente. La unicidad
        # incluye timestamp de llamada en el nombre oficial controlado arriba.
        if final.exists() or checksum_path.exists():
            raise FileExistsError("Destino ya existe")
        os.replace(temp, final)
        os.replace(temp_hash, checksum_path)
        completed = True
        return {"backup": str(final), "sha256_file": str(checksum_path), "sha256": digest}
    finally:
        temp.unlink(missing_ok=True)
        temp_hash.unlink(missing_ok=True)
        # Si falla tras la primera publicación, retirar el par incompleto
        # para no anunciar un respaldo sin checksum.
        if not completed and final.exists() and not checksum_path.exists():
            final.unlink(missing_ok=True)
