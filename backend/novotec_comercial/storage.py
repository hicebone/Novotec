"""Motor SQLite privado de Fase 6: almacenamiento, migraciones reversibles, anti-duplicados y respaldos."""

from __future__ import annotations

import contextlib
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .privacy_guard import (
    CommercialRegistryError,
    SensitiveDataError,
    validate_no_prohibited_data,
)

REGISTRY_MARKER = "NOVOTEC_COMMERCIAL_REGISTRY_V2"


class InvalidDatabaseIdentityError(CommercialRegistryError):
    """Se lanza si se intenta abrir una base SQLite que no posee el marcador comercial V2."""


class DatabasePermissionError(CommercialRegistryError):
    """Se lanza si la ruta es un enlace simbólico o tiene permisos inseguros."""


class ValidationError(CommercialRegistryError, ValueError):
    """Error de validación de campos del dominio comercial."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class DuplicateRecordError(CommercialRegistryError):
    """Error controlado (HTTP 409) al detectar un registro comercial duplicado."""


class NotFoundError(CommercialRegistryError):
    """Se lanza cuando no existe el registro solicitado."""


OFFICIAL_SERVICES: dict[str, str] = {
    "reparacion-de-laptops": "Reparación de laptops",
    "reparacion-de-computadoras": "Reparación y soporte de PC",
    "optimizacion-de-computadoras": "SSD y optimización de PC",
    "eliminacion-de-virus": "Eliminación de virus",
    "instalacion-de-windows": "Instalación de Windows",
    "recuperacion-de-datos": "Recuperación de datos",
    "soporte-tecnico-remoto": "Soporte técnico remoto",
    "redes-wifi": "Redes Wi-Fi y conectividad",
    "nvda-expert": "Soporte y capacitación NVDA",
    "software-a-medida": "Software a tu medida",
    "otro-servicio": "Otro servicio de cómputo",
}

ALLOWED_ORIGINS_CATALOG: dict[str, str] = {
    "whatsapp": "WhatsApp directo",
    "telefono": "Llamada telefónica",
    "formulario_web": "Formulario del sitio web",
    "google_search": "Búsqueda en Google",
    "google_business": "Ficha de Google Maps / Business",
    "recomendacion": "Recomendación de cliente",
    "nvda_comunidad": "Comunidad NVDA / Accesibilidad",
    "redes_sociales": "Redes sociales",
    "otro": "Otro canal",
}

PROSPECT_STATUSES: dict[str, str] = {
    "nuevo": "Nuevo",
    "en_seguimiento": "En seguimiento",
    "cotizado": "Cotizado",
    "convertido": "Convertido en servicio",
    "descartado": "Descartado",
}

QUOTE_STATUSES: dict[str, str] = {
    "pendiente": "Pendiente de respuesta",
    "aceptada": "Aceptada",
    "rechazada": "Rechazada",
}

ORDER_STATUSES: dict[str, str] = {
    "en_proceso": "En proceso",
    "terminado": "Terminado",
    "entregado": "Entregado",
    "cancelado": "Cancelado",
}

PAYMENT_STATUSES: dict[str, str] = {
    "pendiente": "Pendiente de cobro",
    "parcial": "Anticipo / Pago parcial",
    "pagado": "Pagado (Liquidado)",
    "reembolsado": "Reembolsado",
}


def get_hermosillo_tz() -> datetime.tzinfo:
    """Obtiene la zona horaria de Hermosillo, Sonora (UTC-7 permanente sin horario de verano)."""
    try:
        return ZoneInfo("America/Hermosillo")
    except ZoneInfoNotFoundError:
        return datetime.timezone(datetime.timedelta(hours=-7), name="MST")


def now_iso() -> str:
    return datetime.datetime.now(get_hermosillo_tz()).isoformat(timespec="seconds")


def today_iso() -> str:
    return datetime.datetime.now(get_hermosillo_tz()).date().isoformat()


def validate_iso_date(value: Any, field_name: str, field_label: str) -> str:
    raw = str(value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        raise ValidationError(
            f"«{field_label}» debe tener formato de fecha AAAA-MM-DD.",
            field=field_name,
        )
    try:
        datetime.date.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError(
            f"«{field_label}» no es una fecha válida del calendario.",
            field=field_name,
        ) from exc
    return raw


def parse_amount_to_cents(
    value: str | int | Decimal,
    *,
    field_name: str = "amount_mxn",
    field_label: str = "Importe (MXN)",
    allow_zero: bool = False,
) -> int:
    """Convierte un importe en MXN a centavos enteros usando Decimal sin pérdida de precisión."""
    raw = str(value if value is not None else "").strip().replace(",", "").replace("$", "")
    if not raw:
        raise ValidationError(f"«{field_label}» es obligatorio.", field=field_name)
    try:
        dec = Decimal(raw)
    except InvalidOperation as exc:
        raise ValidationError(
            f"«{field_label}» debe ser un número válido en pesos (ejemplo: 299.00).",
            field=field_name,
        ) from exc
    if not dec.is_finite():
        raise ValidationError(f"«{field_label}» no es un importe finito válido.", field=field_name)
    quantized = dec.quantize(Decimal("0.01"))
    if dec != quantized:
        raise ValidationError(
            f"«{field_label}» admite como máximo 2 decimales.",
            field=field_name,
        )
    cents = int((quantized * 100).to_integral_value())
    if allow_zero:
        if cents < 0:
            raise ValidationError(
                f"«{field_label}» no puede ser negativo.",
                field=field_name,
            )
    else:
        if cents <= 0:
            raise ValidationError(
                f"«{field_label}» debe ser mayor a $0.00 MXN.",
                field=field_name,
            )
    if cents > 50_000_000_00:
        raise ValidationError(f"«{field_label}» excede el límite operativo permitido.", field=field_name)
    return cents


def cents_to_mxn_str(cents: int) -> str:
    return f"{Decimal(int(cents)) / Decimal(100):.2f}"


def format_mxn(cents: int) -> str:
    return f"${Decimal(int(cents)) / Decimal(100):,.2f} MXN"


def normalize_contact(contact: str) -> str:
    """Normaliza teléfono o correo para detección consistente de prospectos duplicados."""
    cleaned = " ".join(contact.strip().lower().split())
    if "@" in cleaned:
        return cleaned
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) >= 10:
        return digits[-10:]
    if len(digits) >= 7:
        return digits
    return cleaned


def normalize_text_key(value: str) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _clean_required_text(value: Any, field_name: str, field_label: str, min_len: int = 2, max_len: int = 240) -> str:
    text = " ".join(str(value or "").strip().split())
    if len(text) < min_len:
        raise ValidationError(
            f"«{field_label}» es obligatorio (mínimo {min_len} caracteres).",
            field=field_name,
        )
    if len(text) > max_len:
        raise ValidationError(
            f"«{field_label}» no debe exceder {max_len} caracteres.",
            field=field_name,
        )
    return text


def _clean_optional_text(value: Any, field_name: str, field_label: str, max_len: int = 1000) -> str:
    text = str(value if value is not None else "").strip()
    if len(text) > max_len:
        raise ValidationError(
            f"«{field_label}» no debe exceder {max_len} caracteres.",
            field=field_name,
        )
    return text


def _assert_not_symlink(path: Path) -> None:
    if path.is_symlink():
        raise DatabasePermissionError(f"No se permiten enlaces simbólicos: {path}")
    for parent in path.parents:
        if parent.is_symlink():
            raise DatabasePermissionError(f"El directorio ancestro es un enlace simbólico no permitido: {parent}")


def _enforce_private_permissions(path: Path, check_existing_strict: bool = False) -> None:
    if os.name != "posix" or not path.exists():
        return
    mode = path.stat().st_mode & 0o777
    if check_existing_strict and (mode & 0o077) != 0:
        raise DatabasePermissionError(
            f"Permisos inseguros ({oct(mode)}) en {path}. Se exige modo privado 0600."
        )
    os.chmod(path, 0o600)


def _create_private_empty_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_EXCL | os.O_RDWR
    fd = os.open(str(path), flags, 0o600)
    os.close(fd)
    _enforce_private_permissions(path, check_existing_strict=False)


def _verify_existing_db_identity_readonly(path: Path) -> None:
    """Comprueba en modo estrictamente de solo lectura que la base sea NOVOTEC_COMMERCIAL_REGISTRY_V2."""
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    except sqlite3.Error as exc:
        raise InvalidDatabaseIdentityError(f"No fue posible inspeccionar la base SQLite: {exc}") from exc
    try:
        table_row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='commercial_registry_identity'"
        ).fetchone()
        if not table_row:
            raise InvalidDatabaseIdentityError(
                "La base SQLite existente no contiene la tabla 'commercial_registry_identity'. "
                "Operación abortada para proteger otras bases de datos (como novotec_seo.db)."
            )
        marker_row = conn.execute(
            "SELECT marker FROM commercial_registry_identity WHERE id = 1"
        ).fetchone()
        if not marker_row or marker_row[0] != REGISTRY_MARKER:
            raise InvalidDatabaseIdentityError(
                "El marcador de identidad de la base SQLite no coincide con NOVOTEC_COMMERCIAL_REGISTRY_V2."
            )
    except sqlite3.DatabaseError as exc:
        raise InvalidDatabaseIdentityError(
            f"Archivo inválido o base SQLite incompatible: {exc}"
        ) from exc
    finally:
        conn.close()


# Definición de migraciones reversibles (ejecutadas sentencia por sentencia dentro de BEGIN IMMEDIATE)
MIGRATIONS: list[tuple[int, str, list[str], list[str]]] = [
    (
        1,
        "001_core_commercial_tables",
        [
            """
            CREATE TABLE prospects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prospect_code TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                contact TEXT NOT NULL,
                contact_norm TEXT NOT NULL,
                service_slug TEXT NOT NULL,
                contact_date TEXT NOT NULL,
                origin TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'nuevo'
                    CHECK (status IN ('nuevo', 'en_seguimiento', 'cotizado', 'convertido', 'descartado')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (contact_norm, service_slug, contact_date)
            )
            """,
            """
            CREATE TABLE quotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quote_code TEXT NOT NULL UNIQUE,
                prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE RESTRICT,
                diagnosis TEXT NOT NULL,
                concept TEXT NOT NULL,
                concept_norm TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
                quote_date TEXT NOT NULL,
                acceptance_status TEXT NOT NULL DEFAULT 'pendiente'
                    CHECK (acceptance_status IN ('pendiente', 'aceptada', 'rechazada')),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (prospect_id, concept_norm, amount_cents, quote_date)
            )
            """,
            """
            CREATE TABLE service_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT NOT NULL UNIQUE,
                prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE RESTRICT,
                quote_id INTEGER REFERENCES quotes(id) ON DELETE SET NULL,
                service_slug TEXT NOT NULL,
                equipment TEXT NOT NULL,
                equipment_norm TEXT NOT NULL,
                reported_issue TEXT NOT NULL,
                reported_issue_norm TEXT NOT NULL,
                technical_diagnosis TEXT NOT NULL DEFAULT '',
                work_performed TEXT NOT NULL DEFAULT '',
                received_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'en_proceso'
                    CHECK (status IN ('en_proceso', 'terminado', 'entregado', 'cancelado')),
                delivered_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                CHECK (status != 'entregado' OR (delivered_date IS NOT NULL AND delivered_date >= received_date)),
                CHECK (delivered_date IS NULL OR delivered_date >= received_date),
                UNIQUE (prospect_id, equipment_norm, received_date, reported_issue_norm)
            )
            """,
            """
            CREATE TABLE payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                payment_code TEXT NOT NULL UNIQUE,
                service_order_id INTEGER NOT NULL REFERENCES service_orders(id) ON DELETE RESTRICT,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                payment_date TEXT NOT NULL,
                payment_status TEXT NOT NULL DEFAULT 'pagado'
                    CHECK (payment_status IN ('pendiente', 'parcial', 'pagado', 'reembolsado')),
                notes TEXT NOT NULL DEFAULT '',
                notes_norm TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (service_order_id, amount_cents, payment_date, payment_status, notes_norm)
            )
            """,
            """
            CREATE TABLE commercial_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                occurred_at TEXT NOT NULL,
                actor TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id INTEGER NOT NULL,
                entity_code TEXT NOT NULL,
                action TEXT NOT NULL,
                summary_json TEXT NOT NULL
            )
            """,
        ],
        [
            "DROP TABLE IF EXISTS commercial_audit_log",
            "DROP TABLE IF EXISTS payments",
            "DROP TABLE IF EXISTS service_orders",
            "DROP TABLE IF EXISTS quotes",
            "DROP TABLE IF EXISTS prospects",
        ],
    ),
    (
        2,
        "002_reporting_indexes",
        [
            "CREATE INDEX idx_prospects_date_service ON prospects(contact_date, service_slug)",
            "CREATE INDEX idx_prospects_origin ON prospects(origin, contact_date)",
            "CREATE INDEX idx_quotes_date_status ON quotes(quote_date, acceptance_status)",
            "CREATE INDEX idx_quotes_prospect ON quotes(prospect_id)",
            "CREATE INDEX idx_orders_date_service_status ON service_orders(received_date, service_slug, status)",
            "CREATE INDEX idx_orders_delivered_date ON service_orders(delivered_date, service_slug, status)",
            "CREATE INDEX idx_payments_date_status ON payments(payment_date, payment_status)",
            "CREATE INDEX idx_payments_order ON payments(service_order_id)",
        ],
        [
            "DROP INDEX IF EXISTS idx_payments_order",
            "DROP INDEX IF EXISTS idx_payments_date_status",
            "DROP INDEX IF EXISTS idx_orders_delivered_date",
            "DROP INDEX IF EXISTS idx_orders_date_service_status",
            "DROP INDEX IF EXISTS idx_quotes_prospect",
            "DROP INDEX IF EXISTS idx_quotes_date_status",
            "DROP INDEX IF EXISTS idx_prospects_origin",
            "DROP INDEX IF EXISTS idx_prospects_date_service",
        ],
    ),
]


def _ensure_migrations_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def get_current_schema_version(conn: sqlite3.Connection) -> int:
    _ensure_migrations_table(conn)
    row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    return int(row[0] if row and row[0] is not None else 0)


def migrate_up(conn: sqlite3.Connection, target_version: int | None = None) -> int:
    """Aplica migraciones pendientes de forma atómica hasta target_version (o la última)."""
    _ensure_migrations_table(conn)
    max_defined = MIGRATIONS[-1][0]
    goal = max_defined if target_version is None else int(target_version)
    if goal < 0 or goal > max_defined:
        raise ValidationError(f"Versión de esquema destino fuera de rango: {goal}")

    applied = {
        int(r[0]) for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
    }
    for version, name, up_stmts, _ in MIGRATIONS:
        if version > goal or version in applied:
            continue
        conn.execute("BEGIN IMMEDIATE")
        try:
            for stmt in up_stmts:
                conn.execute(stmt)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (version, name, now_iso()),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return get_current_schema_version(conn)


def migrate_down(conn: sqlite3.Connection, target_version: int = 0) -> int:
    """Revierte migraciones aplicadas en orden inverso de forma atómica hasta target_version."""
    _ensure_migrations_table(conn)
    goal = int(target_version)
    max_defined = MIGRATIONS[-1][0]
    if goal < 0 or goal > max_defined:
        raise ValidationError(f"Versión de reversión fuera de rango: {goal}")

    applied = {
        int(r[0]) for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
    }
    for version, _, _, down_stmts in reversed(MIGRATIONS):
        if version <= goal or version not in applied:
            continue
        conn.execute("BEGIN IMMEDIATE")
        try:
            for stmt in down_stmts:
                conn.execute(stmt)
            conn.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    return get_current_schema_version(conn)


def open_commercial_db(db_path: str | Path, *, auto_migrate: bool = True) -> sqlite3.Connection:
    """Abre de forma segura la base comercial dedicada verificando identidad, symlinks y permisos."""
    path = Path(db_path)
    _assert_not_symlink(path)

    is_new = False
    if path.exists():
        # Verificar primero la identidad en solo lectura; un archivo ajeno jamás
        # debe recibir cambios de permisos ni ser tratado como base comercial.
        if path.stat().st_size > 0:
            _verify_existing_db_identity_readonly(path)
        else:
            is_new = True
        _enforce_private_permissions(path, check_existing_strict=True)
    else:
        _create_private_empty_file(path)
        is_new = True

    # isolation_level=None permite controlar transacciones BEGIN IMMEDIATE / COMMIT explícitas
    conn = sqlite3.connect(str(path), timeout=10.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        if is_new:
            conn.execute("BEGIN IMMEDIATE")
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS commercial_registry_identity (
                        id INTEGER PRIMARY KEY CHECK (id = 1),
                        marker TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "INSERT INTO commercial_registry_identity (id, marker) VALUES (1, ?)",
                    (REGISTRY_MARKER,),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        _ensure_migrations_table(conn)
        if auto_migrate:
            migrate_up(conn)
        for suffix in ("-wal", "-shm"):
            aux = Path(f"{path}{suffix}")
            if aux.exists():
                _enforce_private_permissions(aux, check_existing_strict=False)
        return conn
    except Exception:
        conn.close()
        raise


def _next_entity_code(conn: sqlite3.Connection, table: str, column: str, prefix: str, ref_date: str) -> str:
    year = ref_date[:4]
    full_prefix = f"{prefix}-{year}-"
    start_pos = len(full_prefix) + 1
    row = conn.execute(
        f"SELECT COALESCE(MAX(CAST(SUBSTR({column}, ?) AS INTEGER)), 0) "
        f"FROM {table} WHERE {column} LIKE ?",
        (start_pos, f"{full_prefix}%"),
    ).fetchone()
    seq = int(row[0] if row and row[0] is not None else 0) + 1
    return f"{full_prefix}{seq:04d}"


def _record_audit(
    conn: sqlite3.Connection,
    *,
    actor: str,
    entity_type: str,
    entity_id: int,
    entity_code: str,
    action: str,
    summary: dict[str, Any],
) -> None:
    conn.execute(
        """
        INSERT INTO commercial_audit_log
        (occurred_at, actor, entity_type, entity_id, entity_code, action, summary_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            now_iso(),
            (actor or "system")[:80],
            entity_type,
            int(entity_id),
            entity_code,
            action,
            json.dumps(summary, ensure_ascii=False, sort_keys=True),
        ),
    )


def _validate_catalog(value: Any, catalog: dict[str, str], field_name: str, field_label: str) -> str:
    key = str(value or "").strip()
    if key not in catalog:
        allowed = ", ".join(catalog.keys())
        raise ValidationError(
            f"Valor inválido en «{field_label}». Valores permitidos: {allowed}.",
            field=field_name,
        )
    return key


# ==============================================================================
# 1. PROSPECTOS
# ==============================================================================

def get_prospect(conn: sqlite3.Connection, prospect_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM prospects WHERE id = ?", (int(prospect_id),)).fetchone()
    if not row:
        raise NotFoundError(f"No existe el prospecto con identificador {prospect_id}.")
    data = dict(row)
    data["service_label"] = OFFICIAL_SERVICES.get(data["service_slug"], data["service_slug"])
    data["origin_label"] = ALLOWED_ORIGINS_CATALOG.get(data["origin"], data["origin"])
    data["status_label"] = PROSPECT_STATUSES.get(data["status"], data["status"])
    return data


def create_prospect(
    conn: sqlite3.Connection,
    *,
    full_name: str,
    contact: str,
    service_slug: str,
    contact_date: str,
    origin: str,
    notes: str = "",
    status: str = "nuevo",
    actor: str = "system",
) -> dict[str, Any]:
    clean_name = _clean_required_text(full_name, "full_name", "Nombre del prospecto", min_len=2, max_len=140)
    clean_contact = _clean_required_text(contact, "contact", "Dato de contacto", min_len=5, max_len=140)
    clean_service = _validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio solicitado")
    clean_date = validate_iso_date(contact_date, "contact_date", "Fecha de contacto")
    clean_origin = _validate_catalog(origin, ALLOWED_ORIGINS_CATALOG, "origin", "Origen del prospecto")
    clean_status = _validate_catalog(status, PROSPECT_STATUSES, "status", "Estado del prospecto")
    clean_notes = _clean_optional_text(notes, "notes", "Observaciones", max_len=1000)

    validate_no_prohibited_data(
        {"full_name": clean_name, "contact": clean_contact, "notes": clean_notes}
    )

    contact_norm = normalize_contact(clean_contact)
    if len(contact_norm) < 5:
        raise ValidationError(
            "«Dato de contacto» debe contener un teléfono válido (mínimo 7 dígitos) o un correo electrónico.",
            field="contact",
        )
    if "@" not in clean_contact and len(re.sub(r"\D", "", clean_contact)) < 7:
        raise ValidationError(
            "«Dato de contacto» debe incluir al menos 7 dígitos telefónicos o un correo con @.",
            field="contact",
        )

    ts = now_iso()
    conn.execute("BEGIN IMMEDIATE")
    try:
        code = _next_entity_code(conn, "prospects", "prospect_code", "PROS", clean_date)
        cur = conn.execute(
            """
            INSERT INTO prospects
            (prospect_code, full_name, contact, contact_norm, service_slug, contact_date,
             origin, notes, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                clean_name,
                clean_contact,
                contact_norm,
                clean_service,
                clean_date,
                clean_origin,
                clean_notes,
                clean_status,
                ts,
                ts,
            ),
        )
        new_id = int(cur.lastrowid)
        _record_audit(
            conn,
            actor=actor,
            entity_type="prospect",
            entity_id=new_id,
            entity_code=code,
            action="create",
            summary={"service_slug": clean_service, "origin": clean_origin, "status": clean_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "Ya existe un prospecto registrado con el mismo contacto, servicio y fecha de contacto."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_prospect(conn, new_id)


def update_prospect(
    conn: sqlite3.Connection,
    prospect_id: int,
    *,
    full_name: str | None = None,
    contact: str | None = None,
    service_slug: str | None = None,
    contact_date: str | None = None,
    origin: str | None = None,
    notes: str | None = None,
    status: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    current = get_prospect(conn, prospect_id)
    new_name = (
        _clean_required_text(full_name, "full_name", "Nombre del prospecto", min_len=2, max_len=140)
        if full_name is not None
        else current["full_name"]
    )
    new_contact = (
        _clean_required_text(contact, "contact", "Dato de contacto", min_len=5, max_len=140)
        if contact is not None
        else current["contact"]
    )
    new_service = (
        _validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio solicitado")
        if service_slug is not None
        else current["service_slug"]
    )
    new_date = (
        validate_iso_date(contact_date, "contact_date", "Fecha de contacto")
        if contact_date is not None
        else current["contact_date"]
    )
    new_origin = (
        _validate_catalog(origin, ALLOWED_ORIGINS_CATALOG, "origin", "Origen del prospecto")
        if origin is not None
        else current["origin"]
    )
    new_status = (
        _validate_catalog(status, PROSPECT_STATUSES, "status", "Estado del prospecto")
        if status is not None
        else current["status"]
    )
    new_notes = (
        _clean_optional_text(notes, "notes", "Observaciones", max_len=1000)
        if notes is not None
        else current["notes"]
    )

    validate_no_prohibited_data(
        {"full_name": new_name, "contact": new_contact, "notes": new_notes}
    )
    contact_norm = normalize_contact(new_contact)
    if "@" not in new_contact and len(re.sub(r"\D", "", new_contact)) < 7:
        raise ValidationError(
            "«Dato de contacto» debe incluir al menos 7 dígitos telefónicos o un correo con @.",
            field="contact",
        )

    ts = now_iso()
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """
            UPDATE prospects
            SET full_name = ?, contact = ?, contact_norm = ?, service_slug = ?,
                contact_date = ?, origin = ?, notes = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_name,
                new_contact,
                contact_norm,
                new_service,
                new_date,
                new_origin,
                new_notes,
                new_status,
                ts,
                int(prospect_id),
            ),
        )
        _record_audit(
            conn,
            actor=actor,
            entity_type="prospect",
            entity_id=int(prospect_id),
            entity_code=current["prospect_code"],
            action="update",
            summary={"service_slug": new_service, "origin": new_origin, "status": new_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "La actualización coincide con otro prospecto ya registrado (mismo contacto, servicio y fecha)."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_prospect(conn, prospect_id)


def list_prospects(
    conn: sqlite3.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if date_from:
        clauses.append("contact_date >= ?")
        params.append(validate_iso_date(date_from, "date_from", "Fecha inicial"))
    if date_to:
        clauses.append("contact_date <= ?")
        params.append(validate_iso_date(date_to, "date_to", "Fecha final"))
    if service_slug and service_slug != "todos":
        clauses.append("service_slug = ?")
        params.append(_validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio"))
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 500)))
    rows = conn.execute(
        f"SELECT * FROM prospects {where_sql} ORDER BY contact_date DESC, id DESC LIMIT ?",
        params,
    ).fetchall()
    result: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
        d["origin_label"] = ALLOWED_ORIGINS_CATALOG.get(d["origin"], d["origin"])
        d["status_label"] = PROSPECT_STATUSES.get(d["status"], d["status"])
        result.append(d)
    return result


# ==============================================================================
# 2. COTIZACIONES
# ==============================================================================

def get_quote(conn: sqlite3.Connection, quote_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT q.*, p.prospect_code, p.full_name AS prospect_name, p.service_slug
        FROM quotes q
        JOIN prospects p ON p.id = q.prospect_id
        WHERE q.id = ?
        """,
        (int(quote_id),),
    ).fetchone()
    if not row:
        raise NotFoundError(f"No existe la cotización con identificador {quote_id}.")
    d = dict(row)
    d["amount_mxn"] = cents_to_mxn_str(d["amount_cents"])
    d["acceptance_label"] = QUOTE_STATUSES.get(d["acceptance_status"], d["acceptance_status"])
    d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
    return d


def create_quote(
    conn: sqlite3.Connection,
    *,
    prospect_id: int,
    diagnosis: str,
    concept: str,
    amount_mxn: str | int | Decimal,
    quote_date: str,
    acceptance_status: str = "pendiente",
    actor: str = "system",
) -> dict[str, Any]:
    prospect = get_prospect(conn, int(prospect_id))
    clean_diag = _clean_required_text(diagnosis, "diagnosis", "Diagnóstico de cotización", min_len=3, max_len=600)
    clean_concept = _clean_required_text(concept, "concept", "Concepto cotizado", min_len=3, max_len=300)
    amount_cents = parse_amount_to_cents(
        amount_mxn,
        field_name="amount_mxn",
        field_label="Importe cotizado (MXN)",
        allow_zero=True,
    )
    clean_date = validate_iso_date(quote_date, "quote_date", "Fecha de cotización")
    clean_status = _validate_catalog(acceptance_status, QUOTE_STATUSES, "acceptance_status", "Estado de aceptación")

    validate_no_prohibited_data({"diagnosis": clean_diag, "concept": clean_concept})
    concept_norm = normalize_text_key(clean_concept)
    ts = now_iso()

    conn.execute("BEGIN IMMEDIATE")
    try:
        code = _next_entity_code(conn, "quotes", "quote_code", "COT", clean_date)
        cur = conn.execute(
            """
            INSERT INTO quotes
            (quote_code, prospect_id, diagnosis, concept, concept_norm, amount_cents,
             quote_date, acceptance_status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                int(prospect["id"]),
                clean_diag,
                clean_concept,
                concept_norm,
                amount_cents,
                clean_date,
                clean_status,
                ts,
                ts,
            ),
        )
        new_id = int(cur.lastrowid)
        if clean_status == "aceptada" and prospect["status"] in ("nuevo", "en_seguimiento", "cotizado"):
            conn.execute(
                "UPDATE prospects SET status = 'convertido', updated_at = ? WHERE id = ?",
                (ts, int(prospect["id"])),
            )
        elif prospect["status"] in ("nuevo", "en_seguimiento"):
            conn.execute(
                "UPDATE prospects SET status = 'cotizado', updated_at = ? WHERE id = ?",
                (ts, int(prospect["id"])),
            )
        _record_audit(
            conn,
            actor=actor,
            entity_type="quote",
            entity_id=new_id,
            entity_code=code,
            action="create",
            summary={"amount_cents": amount_cents, "acceptance_status": clean_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "Ya existe una cotización idéntica para este prospecto (mismo concepto, importe y fecha)."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_quote(conn, new_id)


def update_quote(
    conn: sqlite3.Connection,
    quote_id: int,
    *,
    diagnosis: str | None = None,
    concept: str | None = None,
    amount_mxn: str | int | Decimal | None = None,
    quote_date: str | None = None,
    acceptance_status: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    current = get_quote(conn, quote_id)
    new_diag = (
        _clean_required_text(diagnosis, "diagnosis", "Diagnóstico de cotización", min_len=3, max_len=600)
        if diagnosis is not None
        else current["diagnosis"]
    )
    new_concept = (
        _clean_required_text(concept, "concept", "Concepto cotizado", min_len=3, max_len=300)
        if concept is not None
        else current["concept"]
    )
    new_cents = (
        parse_amount_to_cents(
            amount_mxn,
            field_name="amount_mxn",
            field_label="Importe cotizado (MXN)",
            allow_zero=True,
        )
        if amount_mxn is not None
        else int(current["amount_cents"])
    )
    new_date = (
        validate_iso_date(quote_date, "quote_date", "Fecha de cotización")
        if quote_date is not None
        else current["quote_date"]
    )
    new_status = (
        _validate_catalog(acceptance_status, QUOTE_STATUSES, "acceptance_status", "Estado de aceptación")
        if acceptance_status is not None
        else current["acceptance_status"]
    )

    validate_no_prohibited_data({"diagnosis": new_diag, "concept": new_concept})
    concept_norm = normalize_text_key(new_concept)
    ts = now_iso()

    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """
            UPDATE quotes
            SET diagnosis = ?, concept = ?, concept_norm = ?, amount_cents = ?,
                quote_date = ?, acceptance_status = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_diag,
                new_concept,
                concept_norm,
                new_cents,
                new_date,
                new_status,
                ts,
                int(quote_id),
            ),
        )
        if new_status == "aceptada":
            conn.execute(
                "UPDATE prospects SET status = 'convertido', updated_at = ? "
                "WHERE id = ? AND status IN ('nuevo', 'en_seguimiento', 'cotizado')",
                (ts, int(current["prospect_id"])),
            )
        _record_audit(
            conn,
            actor=actor,
            entity_type="quote",
            entity_id=int(quote_id),
            entity_code=current["quote_code"],
            action="update",
            summary={"amount_cents": new_cents, "acceptance_status": new_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "La actualización duplica otra cotización existente del mismo prospecto."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_quote(conn, quote_id)


def list_quotes(
    conn: sqlite3.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if date_from:
        clauses.append("q.quote_date >= ?")
        params.append(validate_iso_date(date_from, "date_from", "Fecha inicial"))
    if date_to:
        clauses.append("q.quote_date <= ?")
        params.append(validate_iso_date(date_to, "date_to", "Fecha final"))
    if service_slug and service_slug != "todos":
        clauses.append("p.service_slug = ?")
        params.append(_validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio"))
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 500)))
    rows = conn.execute(
        f"""
        SELECT q.*, p.prospect_code, p.full_name AS prospect_name, p.service_slug
        FROM quotes q
        JOIN prospects p ON p.id = q.prospect_id
        {where_sql}
        ORDER BY q.quote_date DESC, q.id DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["amount_mxn"] = cents_to_mxn_str(d["amount_cents"])
        d["acceptance_label"] = QUOTE_STATUSES.get(d["acceptance_status"], d["acceptance_status"])
        d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
        out.append(d)
    return out


# ==============================================================================
# 3. ÓRDENES DE SERVICIO
# ==============================================================================

def get_service_order(conn: sqlite3.Connection, order_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT so.*, p.prospect_code, p.full_name AS prospect_name, q.quote_code
        FROM service_orders so
        JOIN prospects p ON p.id = so.prospect_id
        LEFT JOIN quotes q ON q.id = so.quote_id
        WHERE so.id = ?
        """,
        (int(order_id),),
    ).fetchone()
    if not row:
        raise NotFoundError(f"No existe la orden de servicio con identificador {order_id}.")
    d = dict(row)
    d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
    d["status_label"] = ORDER_STATUSES.get(d["status"], d["status"])
    return d


def create_service_order(
    conn: sqlite3.Connection,
    *,
    prospect_id: int,
    equipment: str,
    reported_issue: str,
    received_date: str,
    quote_id: int | None = None,
    service_slug: str | None = None,
    technical_diagnosis: str = "",
    work_performed: str = "",
    status: str = "en_proceso",
    delivered_date: str | None = None,
    order_code: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    prospect = get_prospect(conn, int(prospect_id))
    resolved_quote_id: int | None = None
    if quote_id is not None and str(quote_id).strip() != "":
        quote = get_quote(conn, int(quote_id))
        if int(quote["prospect_id"]) != int(prospect["id"]):
            raise ValidationError(
                "La cotización seleccionada pertenece a un prospecto distinto.",
                field="quote_id",
            )
        resolved_quote_id = int(quote["id"])

    clean_service = (
        _validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio de la orden")
        if service_slug
        else prospect["service_slug"]
    )
    clean_equipment = _clean_required_text(equipment, "equipment", "Equipo recibido", min_len=3, max_len=240)
    clean_issue = _clean_required_text(reported_issue, "reported_issue", "Problema reportado", min_len=4, max_len=600)
    clean_tech_diag = _clean_optional_text(technical_diagnosis, "technical_diagnosis", "Diagnóstico técnico", max_len=1000)
    clean_work = _clean_optional_text(work_performed, "work_performed", "Trabajo realizado", max_len=1000)
    clean_received = validate_iso_date(received_date, "received_date", "Fecha de recepción")
    clean_status = _validate_catalog(status, ORDER_STATUSES, "status", "Estado de la orden")

    clean_delivered: str | None = None
    if delivered_date is not None and str(delivered_date).strip() != "":
        clean_delivered = validate_iso_date(delivered_date, "delivered_date", "Fecha de entrega")
    if clean_status == "entregado" and not clean_delivered:
        raise ValidationError(
            "«Fecha de entrega» es obligatoria cuando el estado de la orden es «Entregado».",
            field="delivered_date",
        )
    if clean_delivered and clean_delivered < clean_received:
        raise ValidationError(
            "«Fecha de entrega» no puede ser anterior a la fecha de recepción.",
            field="delivered_date",
        )

    custom_code: str | None = None
    if order_code is not None and str(order_code).strip() != "":
        raw_code = str(order_code).strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{3,29}", raw_code):
            raise ValidationError(
                "«Folio de orden de servicio» solo admite letras mayúsculas, números y guiones (4 a 30 caracteres).",
                field="order_code",
            )
        custom_code = raw_code

    validate_no_prohibited_data(
        {
            "equipment": clean_equipment,
            "reported_issue": clean_issue,
            "technical_diagnosis": clean_tech_diag,
            "work_performed": clean_work,
            "order_code": custom_code or "",
        }
    )

    ts = now_iso()
    conn.execute("BEGIN IMMEDIATE")
    try:
        final_code = custom_code or _next_entity_code(
            conn, "service_orders", "order_code", "OS", clean_received
        )
        cur = conn.execute(
            """
            INSERT INTO service_orders
            (order_code, prospect_id, quote_id, service_slug, equipment, equipment_norm,
             reported_issue, reported_issue_norm, technical_diagnosis, work_performed,
             received_date, status, delivered_date, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                final_code,
                int(prospect["id"]),
                resolved_quote_id,
                clean_service,
                clean_equipment,
                normalize_text_key(clean_equipment),
                clean_issue,
                normalize_text_key(clean_issue),
                clean_tech_diag,
                clean_work,
                clean_received,
                clean_status,
                clean_delivered,
                ts,
                ts,
            ),
        )
        new_id = int(cur.lastrowid)
        if clean_status != "cancelado" and prospect["status"] in ("nuevo", "en_seguimiento", "cotizado"):
            conn.execute(
                "UPDATE prospects SET status = 'convertido', updated_at = ? WHERE id = ?",
                (ts, int(prospect["id"])),
            )
        _record_audit(
            conn,
            actor=actor,
            entity_type="service_order",
            entity_id=new_id,
            entity_code=final_code,
            action="create",
            summary={"service_slug": clean_service, "status": clean_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "Folio de orden duplicado o ya existe una orden para el mismo prospecto, equipo, fecha y falla."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_service_order(conn, new_id)


_UNSET: Any = object()


def update_service_order(
    conn: sqlite3.Connection,
    order_id: int,
    *,
    quote_id: Any = _UNSET,
    service_slug: str | None = None,
    equipment: str | None = None,
    reported_issue: str | None = None,
    technical_diagnosis: str | None = None,
    work_performed: str | None = None,
    received_date: str | None = None,
    status: str | None = None,
    delivered_date: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    current = get_service_order(conn, order_id)
    if quote_id is _UNSET:
        new_quote_id = current["quote_id"]
    elif quote_id is None or str(quote_id).strip() == "":
        new_quote_id = None
    else:
        raw_q = str(quote_id).strip()
        if not raw_q.isdigit():
            raise ValidationError("Identificador de cotización inválido.", field="quote_id")
        quote_obj = get_quote(conn, int(raw_q))
        if int(quote_obj["prospect_id"]) != int(current["prospect_id"]):
            raise ValidationError(
                "La cotización seleccionada pertenece a un prospecto distinto.",
                field="quote_id",
            )
        new_quote_id = int(quote_obj["id"])

    new_service = (
        _validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio de la orden")
        if service_slug is not None
        else current["service_slug"]
    )
    new_equipment = (
        _clean_required_text(equipment, "equipment", "Equipo recibido", min_len=3, max_len=240)
        if equipment is not None
        else current["equipment"]
    )
    new_issue = (
        _clean_required_text(reported_issue, "reported_issue", "Problema reportado", min_len=4, max_len=600)
        if reported_issue is not None
        else current["reported_issue"]
    )
    new_tech_diag = (
        _clean_optional_text(technical_diagnosis, "technical_diagnosis", "Diagnóstico técnico", max_len=1000)
        if technical_diagnosis is not None
        else current["technical_diagnosis"]
    )
    new_work = (
        _clean_optional_text(work_performed, "work_performed", "Trabajo realizado", max_len=1000)
        if work_performed is not None
        else current["work_performed"]
    )
    new_received = (
        validate_iso_date(received_date, "received_date", "Fecha de recepción")
        if received_date is not None and str(received_date).strip() != ""
        else current["received_date"]
    )
    new_status = (
        _validate_catalog(status, ORDER_STATUSES, "status", "Estado de la orden")
        if status is not None
        else current["status"]
    )

    if delivered_date is None:
        new_delivered = current["delivered_date"]
    elif str(delivered_date).strip() == "":
        new_delivered = None
    else:
        new_delivered = validate_iso_date(delivered_date, "delivered_date", "Fecha de entrega")

    if new_status == "entregado" and not new_delivered:
        raise ValidationError(
            "«Fecha de entrega» es obligatoria cuando el estado de la orden es «Entregado».",
            field="delivered_date",
        )
    if new_delivered and new_delivered < new_received:
        raise ValidationError(
            "«Fecha de entrega» no puede ser anterior a la fecha de recepción.",
            field="delivered_date",
        )

    validate_no_prohibited_data(
        {
            "equipment": new_equipment,
            "reported_issue": new_issue,
            "technical_diagnosis": new_tech_diag,
            "work_performed": new_work,
        }
    )

    ts = now_iso()
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """
            UPDATE service_orders
            SET quote_id = ?, service_slug = ?, equipment = ?, equipment_norm = ?,
                reported_issue = ?, reported_issue_norm = ?,
                technical_diagnosis = ?, work_performed = ?,
                received_date = ?, status = ?, delivered_date = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_quote_id,
                new_service,
                new_equipment,
                normalize_text_key(new_equipment),
                new_issue,
                normalize_text_key(new_issue),
                new_tech_diag,
                new_work,
                new_received,
                new_status,
                new_delivered,
                ts,
                int(order_id),
            ),
        )
        _record_audit(
            conn,
            actor=actor,
            entity_type="service_order",
            entity_id=int(order_id),
            entity_code=current["order_code"],
            action="update",
            summary={
                "quote_id": new_quote_id,
                "received_date": new_received,
                "status": new_status,
                "delivered_date": new_delivered,
            },
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "La actualización coincide con otra orden de servicio ya registrada."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_service_order(conn, order_id)


def list_service_orders(
    conn: sqlite3.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if date_from:
        clauses.append("COALESCE(so.delivered_date, so.received_date) >= ?")
        params.append(validate_iso_date(date_from, "date_from", "Fecha inicial"))
    if date_to:
        clauses.append("so.received_date <= ?")
        params.append(validate_iso_date(date_to, "date_to", "Fecha final"))
    if service_slug and service_slug != "todos":
        clauses.append("so.service_slug = ?")
        params.append(_validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio"))
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 500)))
    rows = conn.execute(
        f"""
        SELECT so.*, p.prospect_code, p.full_name AS prospect_name, q.quote_code
        FROM service_orders so
        JOIN prospects p ON p.id = so.prospect_id
        LEFT JOIN quotes q ON q.id = so.quote_id
        {where_sql}
        ORDER BY so.received_date DESC, so.id DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
        d["status_label"] = ORDER_STATUSES.get(d["status"], d["status"])
        out.append(d)
    return out


# ==============================================================================
# 4. INGRESOS / PAGOS
# ==============================================================================

def get_payment(conn: sqlite3.Connection, payment_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT pay.*, so.order_code, so.service_slug, so.equipment, p.full_name AS prospect_name
        FROM payments pay
        JOIN service_orders so ON so.id = pay.service_order_id
        JOIN prospects p ON p.id = so.prospect_id
        WHERE pay.id = ?
        """,
        (int(payment_id),),
    ).fetchone()
    if not row:
        raise NotFoundError(f"No existe el ingreso con identificador {payment_id}.")
    d = dict(row)
    d["amount_mxn"] = cents_to_mxn_str(d["amount_cents"])
    d["status_label"] = PAYMENT_STATUSES.get(d["payment_status"], d["payment_status"])
    d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
    return d


def create_payment(
    conn: sqlite3.Connection,
    *,
    service_order_id: int,
    amount_mxn: str | int | Decimal,
    payment_date: str,
    payment_status: str = "pagado",
    notes: str = "",
    actor: str = "system",
) -> dict[str, Any]:
    order = get_service_order(conn, int(service_order_id))
    amount_cents = parse_amount_to_cents(
        amount_mxn,
        field_name="amount_mxn",
        field_label="Monto cobrado (MXN)",
        allow_zero=False,
    )
    clean_date = validate_iso_date(payment_date, "payment_date", "Fecha de cobro")
    clean_status = _validate_catalog(payment_status, PAYMENT_STATUSES, "payment_status", "Estado de pago")
    clean_notes = _clean_optional_text(notes, "notes", "Referencia u observaciones de pago", max_len=500)

    validate_no_prohibited_data({"notes": clean_notes})
    notes_norm = normalize_text_key(clean_notes)
    ts = now_iso()

    conn.execute("BEGIN IMMEDIATE")
    try:
        code = _next_entity_code(conn, "payments", "payment_code", "ING", clean_date)
        cur = conn.execute(
            """
            INSERT INTO payments
            (payment_code, service_order_id, amount_cents, payment_date,
             payment_status, notes, notes_norm, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                int(order["id"]),
                amount_cents,
                clean_date,
                clean_status,
                clean_notes,
                notes_norm,
                ts,
                ts,
            ),
        )
        new_id = int(cur.lastrowid)
        if clean_status in ("parcial", "pagado"):
            conn.execute(
                "UPDATE prospects SET status = 'convertido', updated_at = ? "
                "WHERE id = ? AND status IN ('nuevo', 'en_seguimiento', 'cotizado')",
                (ts, int(order["prospect_id"])),
            )
        _record_audit(
            conn,
            actor=actor,
            entity_type="payment",
            entity_id=new_id,
            entity_code=code,
            action="create",
            summary={
                "order_code": order["order_code"],
                "amount_cents": amount_cents,
                "payment_status": clean_status,
            },
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "Ya existe un ingreso registrado con la misma orden de servicio, monto, fecha, estado y referencia."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_payment(conn, new_id)


def update_payment(
    conn: sqlite3.Connection,
    payment_id: int,
    *,
    amount_mxn: str | int | Decimal | None = None,
    payment_date: str | None = None,
    payment_status: str | None = None,
    notes: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    current = get_payment(conn, payment_id)
    new_cents = (
        parse_amount_to_cents(
            amount_mxn,
            field_name="amount_mxn",
            field_label="Monto cobrado (MXN)",
            allow_zero=False,
        )
        if amount_mxn is not None
        else int(current["amount_cents"])
    )
    new_date = (
        validate_iso_date(payment_date, "payment_date", "Fecha de cobro")
        if payment_date is not None
        else current["payment_date"]
    )
    new_status = (
        _validate_catalog(payment_status, PAYMENT_STATUSES, "payment_status", "Estado de pago")
        if payment_status is not None
        else current["payment_status"]
    )
    new_notes = (
        _clean_optional_text(notes, "notes", "Referencia u observaciones de pago", max_len=500)
        if notes is not None
        else current["notes"]
    )

    validate_no_prohibited_data({"notes": new_notes})
    notes_norm = normalize_text_key(new_notes)
    ts = now_iso()

    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(
            """
            UPDATE payments
            SET amount_cents = ?, payment_date = ?, payment_status = ?,
                notes = ?, notes_norm = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_cents,
                new_date,
                new_status,
                new_notes,
                notes_norm,
                ts,
                int(payment_id),
            ),
        )
        _record_audit(
            conn,
            actor=actor,
            entity_type="payment",
            entity_id=int(payment_id),
            entity_code=current["payment_code"],
            action="update",
            summary={"amount_cents": new_cents, "payment_status": new_status},
        )
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as exc:
        conn.execute("ROLLBACK")
        raise DuplicateRecordError(
            "La actualización duplica otro ingreso registrado en la misma orden de servicio."
        ) from exc
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return get_payment(conn, payment_id)


def list_payments(
    conn: sqlite3.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if date_from:
        clauses.append("pay.payment_date >= ?")
        params.append(validate_iso_date(date_from, "date_from", "Fecha inicial"))
    if date_to:
        clauses.append("pay.payment_date <= ?")
        params.append(validate_iso_date(date_to, "date_to", "Fecha final"))
    if service_slug and service_slug != "todos":
        clauses.append("so.service_slug = ?")
        params.append(_validate_catalog(service_slug, OFFICIAL_SERVICES, "service_slug", "Servicio"))
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(max(1, min(int(limit), 500)))
    rows = conn.execute(
        f"""
        SELECT pay.*, so.order_code, so.service_slug, so.equipment, p.full_name AS prospect_name
        FROM payments pay
        JOIN service_orders so ON so.id = pay.service_order_id
        JOIN prospects p ON p.id = so.prospect_id
        {where_sql}
        ORDER BY pay.payment_date DESC, pay.id DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["amount_mxn"] = cents_to_mxn_str(d["amount_cents"])
        d["status_label"] = PAYMENT_STATUSES.get(d["payment_status"], d["payment_status"])
        d["service_label"] = OFFICIAL_SERVICES.get(d["service_slug"], d["service_slug"])
        out.append(d)
    return out


def list_audit_log(conn: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM commercial_audit_log ORDER BY id DESC LIMIT ?",
        (max(1, min(int(limit), 500)),),
    ).fetchall()
    return [dict(r) for r in rows]


# ==============================================================================
# 5. RESPALDOS Y RESTAURACIÓN VERIFICABLES
# ==============================================================================

def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def create_backup(db_path: str | Path, backup_dir: str | Path, *, prefix: str = "novotec_commercial") -> dict[str, Any]:
    """Crea una copia caliente consistente con sqlite3.backup(), verifica integridad y genera .sha256."""
    src_path = Path(db_path)
    out_dir = Path(backup_dir)
    _assert_not_symlink(src_path)
    _assert_not_symlink(out_dir)
    if not src_path.exists():
        raise NotFoundError(f"La base comercial origen no existe: {src_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(get_hermosillo_tz()).strftime("%Y%m%d_%H%M%S")
    token = secrets.token_hex(2)
    backup_path = out_dir / f"{prefix}_{stamp}_{token}.db"
    sha_path = Path(f"{backup_path}.sha256")
    _assert_not_symlink(backup_path)
    _assert_not_symlink(sha_path)

    with contextlib.closing(open_commercial_db(src_path, auto_migrate=False)) as src_conn:
        _create_private_empty_file(backup_path)
        dst_conn = sqlite3.connect(str(backup_path), timeout=10.0)
        try:
            src_conn.backup(dst_conn)
            chk = dst_conn.execute("PRAGMA integrity_check").fetchone()
            if not chk or str(chk[0]).lower() != "ok":
                raise CommercialRegistryError(
                    f"El respaldo generado falló PRAGMA integrity_check: {chk}"
                )
        finally:
            dst_conn.close()

    _enforce_private_permissions(backup_path, check_existing_strict=False)
    digest = _file_sha256(backup_path)
    fd = os.open(str(sha_path), os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"{digest}  {backup_path.name}\n")
    _enforce_private_permissions(sha_path, check_existing_strict=False)

    return {
        "backup_path": backup_path,
        "sha256_path": sha_path,
        "sha256": digest,
        "size_bytes": backup_path.stat().st_size,
    }


def restore_backup(
    backup_path: str | Path,
    target_db_path: str | Path,
    *,
    pre_restore_backup_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Valida SHA-256, integridad e identidad V2 de un respaldo y lo restaura de forma segura."""
    b_path = Path(backup_path)
    t_path = Path(target_db_path)
    _assert_not_symlink(b_path)
    _assert_not_symlink(t_path)
    if not b_path.exists():
        raise NotFoundError(f"El archivo de respaldo no existe: {b_path}")

    sha_candidate = Path(f"{b_path}.sha256")
    verified_sha256 = False
    actual_digest = _file_sha256(b_path)
    if sha_candidate.exists():
        _assert_not_symlink(sha_candidate)
        raw_sha = sha_candidate.read_text(encoding="utf-8").strip().split()[0].lower()
        if not hmac.compare_digest(raw_sha, actual_digest.lower()):
            raise CommercialRegistryError(
                "Verificación SHA-256 fallida: el archivo de respaldo fue alterado o está corrupto."
            )
        verified_sha256 = True

    # Validar identidad comercial V2 e integridad en modo solo lectura
    _verify_existing_db_identity_readonly(b_path)
    ro_uri = f"file:{b_path.resolve().as_posix()}?mode=ro"
    with contextlib.closing(sqlite3.connect(ro_uri, uri=True, timeout=10.0)) as ro_conn:
        chk = ro_conn.execute("PRAGMA integrity_check").fetchone()
        if not chk or str(chk[0]).lower() != "ok":
            raise CommercialRegistryError(f"El respaldo origen falló integrity_check: {chk}")
        fk_errors = ro_conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise CommercialRegistryError(
                f"El respaldo origen contiene violaciones de llaves foráneas: {len(fk_errors)}"
            )

    pre_backup_info: dict[str, Any] | None = None
    if t_path.exists() and t_path.stat().st_size > 0:
        # Impide sobrescribir bases de datos ajenas como novotec_seo.db
        _verify_existing_db_identity_readonly(t_path)
        safety_dir = Path(pre_restore_backup_dir) if pre_restore_backup_dir else (t_path.parent / "pre_restore_backups")
        pre_backup_info = create_backup(t_path, safety_dir, prefix="pre_restore_commercial")
    elif not t_path.exists():
        _create_private_empty_file(t_path)

    # Restauración consistente con WAL mediante sqlite3.Connection.backup()
    with contextlib.closing(sqlite3.connect(ro_uri, uri=True, timeout=10.0)) as src_conn:
        dst_conn = sqlite3.connect(str(t_path), timeout=10.0)
        try:
            src_conn.backup(dst_conn)
            dst_conn.execute("PRAGMA foreign_keys = ON")
            chk_after = dst_conn.execute("PRAGMA integrity_check").fetchone()
            if not chk_after or str(chk_after[0]).lower() != "ok":
                raise CommercialRegistryError("Fallo de integrity_check posterior a la restauración.")
            fk_after = dst_conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk_after:
                raise CommercialRegistryError("Fallo de foreign_key_check posterior a la restauración.")
        finally:
            dst_conn.close()

    _enforce_private_permissions(t_path, check_existing_strict=False)
    for suffix in ("-wal", "-shm"):
        aux = Path(f"{t_path}{suffix}")
        if aux.exists():
            _enforce_private_permissions(aux, check_existing_strict=False)

    return {
        "restored_path": t_path,
        "sha256": actual_digest,
        "sha256_verified": verified_sha256,
        "pre_restore_backup": pre_backup_info["backup_path"] if pre_backup_info else None,
    }
