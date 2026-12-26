"""Guardas de privacidad del lado del servidor para bloquear datos prohibidos en Fase 6.

Impide almacenar en SQLite contraseñas/PIN de equipos de clientes, números de tarjetas
bancarias reales (IIN/BIN bancarios validados con algoritmo de Luhn), CLABE interbancaria
(18 dígitos continuos) o códigos CVV/CVC, evitando falsos positivos en prosa técnica
legítima (ej. "sin clave de Windows", "licencia digital en BIOS") y en IMEIs de 15 dígitos.
"""

from __future__ import annotations

import re
from typing import Any


class CommercialRegistryError(Exception):
    """Excepción base del sistema privado de gestión comercial de Novotec."""


class SensitiveDataError(CommercialRegistryError, ValueError):
    """Se lanza cuando un campo contiene datos personales o financieros prohibidos."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


FIELD_LABELS: dict[str, str] = {
    "full_name": "Nombre del prospecto",
    "contact": "Dato de contacto",
    "notes": "Observaciones",
    "diagnosis": "Diagnóstico de cotización",
    "concept": "Concepto cotizado",
    "equipment": "Equipo recibido",
    "reported_issue": "Problema reportado",
    "technical_diagnosis": "Diagnóstico técnico",
    "work_performed": "Trabajo realizado",
    "order_code": "Folio de orden de servicio",
}

# CLABE interbancaria en México: 18 dígitos continuos
_CLABE_RE = re.compile(r"(?<!\d)\d{18}(?!\d)")

# Candidatos a tarjeta bancaria: 13 a 19 dígitos permitiendo espacios o guiones simples
_CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")

# Prefijo contextual inmediato de IMEI para descartar identificadores celulares/WWAN de 15 dígitos
_IMEI_CONTEXT_RE = re.compile(r"\bimei\s*(?:[:#=-]\s*)?$", re.IGNORECASE)

# Códigos de seguridad bancarios explícitos
_BANK_SECURITY_RE = re.compile(
    r"\b(?:cvv2?|cvc2?|nip\s+bancario|c[oó]digo\s+de\s+seguridad\s+(?:de\s+)?(?:la\s+)?tarjeta)\b",
    re.IGNORECASE,
)

# 1) Asignación directa explícita de clave/contraseña/PIN mediante ":" o "="
_DIRECT_SECRET_ASSIGN_RE = re.compile(
    r"\b(?:contrase[ñn]a|contra|password|passwd|passcode|pass|pwd|clave|pin)\s*[:=]",
    re.IGNORECASE,
)

# 2) Expresiones compuestas con secreto asignado ([:=#], "es <valor>" o secuencia numérica),
#    excluyendo menciones precedidas por "sin " o descripciones de licencia digital en placa/BIOS.
_NEGATED_PREFIX_RE = re.compile(r"\bsin\s+$", re.IGNORECASE)
_DIGITAL_LICENSE_RE = re.compile(
    r"^\s*(?:digital|oem|original|integrada|vinculada)(?:\s+en\s+(?:bios|uefi|placa|tarjeta\s+madre|equipo))?\b",
    re.IGNORECASE,
)

_COMPOUND_DEVICE_SECRET_RE = re.compile(
    r"\b(?P<phrase>"
    r"(?:contrase[ñn]a|contra|password|passwd|pwd)\s+(?:de(?:l)?\s+)?(?:equipo|windows|inicio|usuario|laptop|pc|mac|bios|uefi|sistema|cuenta|desbloqueo)"
    r"|pass\s+de(?:l)?\s+equipo"
    r"|pin\s+(?:de(?:l)?\s+)?(?:inicio|desbloqueo|equipo|windows|acceso|pantalla|usuario|laptop|pc)"
    r"|clave\s+(?:de(?:l)?\s+)?(?:windows|bios|uefi|equipo|inicio|acceso|usuario|administrador|desbloqueo|laptop|pc|mac)"
    r")"
    r"(?P<tail>\s*(?:[:=#]\s*\S+|\bes\s+\S+|\d{3,}\b))",
    re.IGNORECASE,
)

_BITLOCKER_SECRET_RE = re.compile(
    r"\bbitlocker\s*(?:[:=#]\s*\S+|(?:key|clave|recuperaci[oó]n)\s*(?:[:=#]\s*\S+|\d{4,})|\d{4,})",
    re.IGNORECASE,
)


def passes_luhn(digits: str) -> bool:
    """Comprueba si una cadena numérica de 13 a 19 dígitos cumple el algoritmo de Luhn."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    if len(set(digits)) == 1 and digits[0] == "0":
        return False
    total = 0
    for idx, ch in enumerate(digits[::-1]):
        n = ord(ch) - 48
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def is_probable_payment_card_iin(digits: str) -> bool:
    """Verifica si la longitud y el prefijo IIN/BIN coinciden con redes de tarjetas bancarias reales.

    Evita confundir números IMEI estándar de 15 dígitos (ej. TAC 35..., 49..., 86...) con tarjetas:
    - Visa: prefijo 4 con longitud estricta de 13, 16 o 19 dígitos (jamás 15).
    - Mastercard: 16 dígitos con prefijo 51-55 o 2221-2720.
    - American Express: 15 dígitos con prefijo 34 o 37.
    - Diners Club: 14 dígitos con prefijo 300-305, 36, 38 o 39.
    - Discover / Carnet / UnionPay: 16 a 19 dígitos con prefijo 6 (o 506).
    - JCB: 16 a 19 dígitos con prefijo 3528-3589.
    """
    length = len(digits)
    if not digits.isdigit():
        return False
    if digits.startswith("4"):
        return length in (13, 16, 19)
    if length == 15:
        return digits[:2] in ("34", "37")
    if length == 14:
        p3 = int(digits[:3])
        return (300 <= p3 <= 305) or digits[:2] in ("36", "38", "39")
    if length == 16:
        p2 = int(digits[:2])
        p4 = int(digits[:4])
        if (51 <= p2 <= 55) or (2221 <= p4 <= 2720):
            return True
    if 16 <= length <= 19:
        p4 = int(digits[:4])
        if digits.startswith("6") or digits.startswith("506") or (3528 <= p4 <= 3589):
            return True
    return False


def _has_prohibited_device_secret(text: str) -> bool:
    if _DIRECT_SECRET_ASSIGN_RE.search(text):
        return True
    for match in _BITLOCKER_SECRET_RE.finditer(text):
        prefix = text[max(0, match.start() - 8) : match.start()]
        if not _NEGATED_PREFIX_RE.search(prefix):
            return True
    for match in _COMPOUND_DEVICE_SECRET_RE.finditer(text):
        prefix = text[max(0, match.start() - 8) : match.start()]
        if _NEGATED_PREFIX_RE.search(prefix):
            continue
        tail = match.group("tail") or ""
        if _DIGITAL_LICENSE_RE.search(tail):
            continue
        return True
    return False


def _label_for(field_name: str) -> str:
    return FIELD_LABELS.get(field_name, field_name)


def validate_no_prohibited_data(fields: dict[str, Any]) -> None:
    """Valida que ningún campo de texto incluya contraseñas de equipos o datos bancarios."""
    for field_name, raw_value in fields.items():
        if raw_value is None:
            continue
        text = str(raw_value).strip()
        if not text:
            continue
        label = _label_for(field_name)

        if _has_prohibited_device_secret(text):
            raise SensitiveDataError(
                f"Privacidad protegida en «{label}»: no se permite registrar contraseñas, "
                "claves asignadas de Windows/BIOS/BitLocker ni PIN de desbloqueo de equipos.",
                field=field_name,
            )

        if _BANK_SECURITY_RE.search(text):
            raise SensitiveDataError(
                f"Privacidad protegida en «{label}»: no se permite almacenar códigos CVV, CVC "
                "ni NIP bancarios.",
                field=field_name,
            )

        if _CLABE_RE.search(text):
            raise SensitiveDataError(
                f"Privacidad protegida en «{label}»: se detectó una secuencia de 18 dígitos "
                "compatible con CLABE interbancaria. No almacenes cuentas bancarias completas.",
                field=field_name,
            )

        for match in _CARD_CANDIDATE_RE.finditer(text):
            digits = re.sub(r"[ -]", "", match.group(0))
            if len(digits) == 15 and digits[:2] not in ("34", "37"):
                before = text[max(0, match.start() - 16) : match.start()]
                if _IMEI_CONTEXT_RE.search(before):
                    continue
            if 13 <= len(digits) <= 19 and is_probable_payment_card_iin(digits) and passes_luhn(digits):
                raise SensitiveDataError(
                    f"Privacidad protegida en «{label}»: se detectó una numeración compatible "
                    "con tarjeta bancaria. Nunca almacenes números de tarjeta.",
                    field=field_name,
                )
