"""Cálculo exacto de los 9 indicadores comerciales reales de Fase 6 para stats.novotec.mx.

Separación estricta garantizada: opera únicamente sobre novotec_commercial.db
(NOVOTEC_COMMERCIAL_REGISTRY_V2) y jamás consulta ni mezcla clics o eventos web.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from .storage import (
    ALLOWED_ORIGINS_CATALOG,
    OFFICIAL_SERVICES,
    REGISTRY_MARKER,
    InvalidDatabaseIdentityError,
    ValidationError,
    cents_to_mxn_str,
    format_mxn,
    validate_iso_date,
)


def _assert_commercial_connection(conn: sqlite3.Connection) -> None:
    try:
        row = conn.execute(
            "SELECT marker FROM commercial_registry_identity WHERE id = 1"
        ).fetchone()
    except sqlite3.Error as exc:
        raise InvalidDatabaseIdentityError(
            "Conexión inválida: la base de datos no pertenece al registro comercial de Fase 6."
        ) from exc
    if not row or row[0] != REGISTRY_MARKER:
        raise InvalidDatabaseIdentityError(
            "Marcador de identidad comercial inválido; se bloqueó el cálculo para evitar mezclar métricas web."
        )


def _build_where(
    date_col: str,
    service_col: str,
    date_from: str | None,
    date_to: str | None,
    service_slug: str | None,
    extra_clauses: list[str] | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = list(extra_clauses or [])
    params: list[Any] = []
    if date_from:
        clauses.append(f"{date_col} >= ?")
        params.append(date_from)
    if date_to:
        clauses.append(f"{date_col} <= ?")
        params.append(date_to)
    if service_slug:
        clauses.append(f"{service_col} = ?")
        params.append(service_slug)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def get_commercial_indicators(
    conn: sqlite3.Connection,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
) -> dict[str, Any]:
    """Calcula los 9 indicadores comerciales obligatorios con filtrado coherente por fechas y servicio."""
    _assert_commercial_connection(conn)

    clean_from = validate_iso_date(date_from, "date_from", "Fecha inicial") if date_from else None
    clean_to = validate_iso_date(date_to, "date_to", "Fecha final") if date_to else None
    if clean_from and clean_to and clean_from > clean_to:
        raise ValidationError(
            "«Fecha inicial» no puede ser posterior a «Fecha final».",
            field="date_from",
        )

    clean_service: str | None = None
    if service_slug and str(service_slug).strip() not in ("", "todos"):
        candidate = str(service_slug).strip()
        if candidate not in OFFICIAL_SERVICES:
            raise ValidationError(
                f"Servicio no reconocido en el filtro: {candidate}.",
                field="service_slug",
            )
        clean_service = candidate

    # 1) Prospectos registrados (fecha de referencia: contact_date)
    w_pros, p_pros = _build_where("p.contact_date", "p.service_slug", clean_from, clean_to, clean_service)
    prospects_registered = int(
        conn.execute(f"SELECT COUNT(*) FROM prospects p {w_pros}", p_pros).fetchone()[0] or 0
    )

    # 2) Cotizaciones generadas y 3) Cotizaciones aceptadas (fecha de referencia: quote_date)
    w_quotes, p_quotes = _build_where("q.quote_date", "p.service_slug", clean_from, clean_to, clean_service)
    q_row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_quotes,
            COALESCE(SUM(CASE WHEN q.acceptance_status = 'aceptada' THEN 1 ELSE 0 END), 0) AS accepted_quotes
        FROM quotes q
        JOIN prospects p ON p.id = q.prospect_id
        {w_quotes}
        """,
        p_quotes,
    ).fetchone()
    quotes_generated = int(q_row[0] or 0)
    quotes_accepted = int(q_row[1] or 0)

    # 4) Servicios en proceso y 5) Servicios terminados (fecha de referencia: received_date)
    w_ord_active, p_ord_active = _build_where(
        "so.received_date", "so.service_slug", clean_from, clean_to, clean_service
    )
    ord_row = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN so.status = 'en_proceso' THEN 1 ELSE 0 END), 0) AS in_progress,
            COALESCE(SUM(CASE WHEN so.status = 'terminado' THEN 1 ELSE 0 END), 0) AS completed
        FROM service_orders so
        {w_ord_active}
        """,
        p_ord_active,
    ).fetchone()
    services_in_progress = int(ord_row[0] or 0)
    services_completed = int(ord_row[1] or 0)

    # 6) Servicios entregados (fecha de referencia: delivered_date, con respaldo a received_date)
    w_ord_deliv, p_ord_deliv = _build_where(
        "COALESCE(so.delivered_date, so.received_date)",
        "so.service_slug",
        clean_from,
        clean_to,
        clean_service,
        extra_clauses=["so.status = 'entregado'"],
    )
    services_delivered = int(
        conn.execute(
            f"SELECT COUNT(*) FROM service_orders so {w_ord_deliv}",
            p_ord_deliv,
        ).fetchone()[0]
        or 0
    )

    # 7) Ingresos realmente cobrados (fecha de referencia: payment_date; solo parcial y pagado)
    w_pay, p_pay = _build_where(
        "pay.payment_date",
        "so.service_slug",
        clean_from,
        clean_to,
        clean_service,
        extra_clauses=["pay.payment_status IN ('parcial', 'pagado')"],
    )
    real_revenue_cents = int(
        conn.execute(
            f"""
            SELECT COALESCE(SUM(pay.amount_cents), 0)
            FROM payments pay
            JOIN service_orders so ON so.id = pay.service_order_id
            {w_pay}
            """,
            p_pay,
        ).fetchone()[0]
        or 0
    )

    # 8) Conversiones comerciales verificadas (coherencia temporal estricta con los indicadores 3..7):
    # Prospectos únicos que registraron al menos un hito comercial verificado DENTRO del rango y servicio filtrados:
    # - Cotización aceptada en quote_date, O
    # - Orden en_proceso / terminado en received_date, O
    # - Orden entregada en COALESCE(delivered_date, received_date), O
    # - Ingreso efectivamente cobrado (parcial / pagado) en payment_date.
    w_q_acc, p_q_acc = _build_where(
        "q.quote_date",
        "p.service_slug",
        clean_from,
        clean_to,
        clean_service,
        extra_clauses=["q.acceptance_status = 'aceptada'"],
    )
    w_so_active_conv, p_so_active_conv = _build_where(
        "so.received_date",
        "so.service_slug",
        clean_from,
        clean_to,
        clean_service,
        extra_clauses=["so.status IN ('en_proceso', 'terminado')"],
    )
    w_so_deliv_conv, p_so_deliv_conv = _build_where(
        "COALESCE(so.delivered_date, so.received_date)",
        "so.service_slug",
        clean_from,
        clean_to,
        clean_service,
        extra_clauses=["so.status = 'entregado'"],
    )

    conv_union_sql = f"""
        SELECT q.prospect_id AS prospect_id
        FROM quotes q
        JOIN prospects p ON p.id = q.prospect_id
        {w_q_acc}
        UNION
        SELECT so.prospect_id AS prospect_id
        FROM service_orders so
        {w_so_active_conv}
        UNION
        SELECT so.prospect_id AS prospect_id
        FROM service_orders so
        {w_so_deliv_conv}
        UNION
        SELECT so.prospect_id AS prospect_id
        FROM payments pay
        JOIN service_orders so ON so.id = pay.service_order_id
        {w_pay}
    """
    conv_union_params = [*p_q_acc, *p_so_active_conv, *p_so_deliv_conv, *p_pay]

    verified_conversions = int(
        conn.execute(
            f"SELECT COUNT(DISTINCT prospect_id) FROM ({conv_union_sql})",
            conv_union_params,
        ).fetchone()[0]
        or 0
    )

    # 9) Desglose por origen de cada prospecto
    pros_by_origin: dict[str, int] = {
        str(r[0]): int(r[1])
        for r in conn.execute(
            f"SELECT p.origin, COUNT(*) FROM prospects p {w_pros} GROUP BY p.origin",
            p_pros,
        ).fetchall()
    }
    conv_by_origin: dict[str, int] = {
        str(r[0]): int(r[1])
        for r in conn.execute(
            f"""
            SELECT p.origin, COUNT(DISTINCT c.prospect_id)
            FROM ({conv_union_sql}) c
            JOIN prospects p ON p.id = c.prospect_id
            GROUP BY p.origin
            """,
            conv_union_params,
        ).fetchall()
    }
    rev_by_origin: dict[str, int] = {
        str(r[0]): int(r[1] or 0)
        for r in conn.execute(
            f"""
            SELECT p.origin, COALESCE(SUM(pay.amount_cents), 0)
            FROM payments pay
            JOIN service_orders so ON so.id = pay.service_order_id
            JOIN prospects p ON p.id = so.prospect_id
            {w_pay}
            GROUP BY p.origin
            """,
            p_pay,
        ).fetchall()
    }

    active_origins = set(pros_by_origin) | set(conv_by_origin) | set(rev_by_origin)
    by_origin: list[dict[str, Any]] = []
    for origin_key in ALLOWED_ORIGINS_CATALOG:
        if origin_key not in active_origins:
            continue
        rev_c = rev_by_origin.get(origin_key, 0)
        by_origin.append(
            {
                "origin": origin_key,
                "origin_label": ALLOWED_ORIGINS_CATALOG[origin_key],
                "prospects_count": pros_by_origin.get(origin_key, 0),
                "verified_conversions": conv_by_origin.get(origin_key, 0),
                "revenue_cents": rev_c,
                "revenue_mxn": cents_to_mxn_str(rev_c),
                "revenue_formatted": format_mxn(rev_c),
            }
        )
    by_origin.sort(
        key=lambda item: (
            -item["revenue_cents"],
            -item["verified_conversions"],
            -item["prospects_count"],
            item["origin"],
        )
    )

    return {
        "filters": {
            "date_from": clean_from,
            "date_to": clean_to,
            "service_slug": clean_service,
            "service_label": OFFICIAL_SERVICES[clean_service] if clean_service else "Todos los servicios",
        },
        "methodology": {
            "prospects_registered": "contact_date",
            "quotes_generated": "quote_date",
            "quotes_accepted": "quote_date",
            "services_in_progress": "received_date",
            "services_completed": "received_date",
            "services_delivered": "delivered_date",
            "real_revenue": "payment_date (solo parcial y pagado)",
            "verified_conversions": "prospectos unicos con hito verificado dentro del rango filtrado",
        },
        "prospects_registered": prospects_registered,
        "quotes_generated": quotes_generated,
        "quotes_accepted": quotes_accepted,
        "services_in_progress": services_in_progress,
        "services_completed": services_completed,
        "services_delivered": services_delivered,
        "real_revenue_cents": real_revenue_cents,
        "real_revenue_mxn": cents_to_mxn_str(real_revenue_cents),
        "real_revenue_formatted": format_mxn(real_revenue_cents),
        "verified_conversions": verified_conversions,
        "by_origin": by_origin,
    }
