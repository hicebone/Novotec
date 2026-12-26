"""Guardas de privacidad del lado del servidor para bloquear datos prohibidos en Fase 6.

Impide almacenar en SQLite contraseñas/PIN de equipos de clientes, números de tarjetas
bancarias (validados con algoritmo de Luhn), CLABE interbancaria (18 dígitos) o códigos CVV/CVC.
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


# Etiquetas legibles en español para mensajes de error accesibles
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

# Candidatos a número de tarjeta bancaria: 13 a 19 dígitos permitiendo espacios o guiones simples
_CARD_CANDIDATE_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")

# Códigos de seguridad bancarios explícitos
_BANK_SECURITY_RE = re.compile(
    r"\b(?:cvv2?|cvc2?|nip\s+bancario|c[oó]digo\s+de\s+seguridad\s+(?:de\s+)?(?:la\s+)?tarjeta)\b",
    re.IGNORECASE,
)

# Contraseñas, claves o PIN de desbloqueo de equipos
_DEVICE_SECRET_RE = re.compile(
    r"(?:"
    r"\b(?:contrase[ñn]a|password|passwd|passcode|pin)\s*[:=]"
    r"|\b(?:contrase[ñn]a|password|passwd)\s+(?:del?\s+)?(?:equipo|windows|inicio|usuario|laptop|pc|mac|bios|sistema|cuenta|desbloqueo)\b"
    r"|\bpass\s+de(?:l)?\s+equipo\b"
    r"|\bpin\s+(?:de\s+)?(?:inicio|desbloqueo|equipo|windows|acceso|pantalla|usuario|laptop|pc)\b"
    r"|\bclave\s+(?:de\s+|del\s+)?(?:windows|bios|uefi|equipo|inicio|acceso|usuario|administrador|desbloqueo|laptop|pc|mac)\b"
    r"|\bbitlocker(?:\s*[:=]|\s+(?:key|clave|recuperaci[oó]n|\d{4,}))"
    r")",
    re.IGNORECASE,
)


def passes_luhn(digits: str) -> bool:
    """Comprueba si una cadena numérica de 13 a 19 dígitos cumple el algoritmo de Luhn."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    if len(set(digits)) == 1 and digits[0] == "0":
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = ord(ch) - 48
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def _label_for(field_name: str) -> str:
    return FIELD_LABELS.get(field_name, field_name)


def validate_no_prohibited_data(fields: dict[str, Any]) -> None:
    """Valida que ningún campo de texto incluya contraseñas de equipos o datos bancarios.

    Lanza SensitiveDataError con explicación clara en español si detecta algún patrón prohibido.
    """
    for field_name, raw_value in fields.items():
        if raw_value is None:
            continue
        text = str(raw_value).strip()
        if not text:
            continue
        label = _label_for(field_name)

        if _DEVICE_SECRET_RE.search(text):
            raise SensitiveDataError(
                f"Privacidad protegida en «{label}»: no se permite registrar contraseñas, "
                "claves de BIOS/BitLocker ni PIN de desbloqueo de equipos.",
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
            if 13 <= len(digits) <= 19 and passes_luhn(digits):
                raise SensitiveDataError(
                    f"Privacidad protegida en «{label}»: se detectó una numeración compatible "
                    "con tarjeta bancaria. Nunca almacenes números de tarjeta.",
                    field=field_name,
                )
