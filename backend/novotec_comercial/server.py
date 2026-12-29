"""Servidor HTTP privado y panel HTML SSR accesible WCAG 2.2 AA para Fase 6 (stats.novotec.mx).

Incluye:
- Autenticación HTTP Basic en tiempo constante (hmac.compare_digest).
- Autorización por roles del lado del servidor: admin (lectura/escritura) y viewer (solo lectura).
- Protección anti-CSRF con tokens HMAC-SHA256 ligados al usuario + verificación estricta Origin/Host.
- Limitador SlidingWindowRateLimiter en memoria sin persistir direcciones IP (HTTP 429).
- Cabeceras estrictas de seguridad y privacidad (Cache-Control: no-store, X-Robots-Tag, CSP, XFO).
- Vistas SSR accesibles sin requerir JavaScript (patrón POST -> 303 See Other -> GET).
"""

from __future__ import annotations

import base64
import contextlib
import dataclasses
import hashlib
import hmac
import html
import json
import os
import secrets
import sqlite3
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from .indicators import get_commercial_indicators
from .privacy_guard import SensitiveDataError
from .storage import (
    ALLOWED_ORIGINS_CATALOG,
    OFFICIAL_SERVICES,
    ORDER_STATUSES,
    PAYMENT_STATUSES,
    PROSPECT_STATUSES,
    QUOTE_STATUSES,
    DuplicateRecordError,
    NotFoundError,
    ValidationError,
    create_payment,
    create_prospect,
    create_quote,
    create_service_order,
    format_mxn,
    get_hermosillo_tz,
    get_payment,
    get_prospect,
    get_quote,
    get_service_order,
    list_payments,
    list_prospects,
    list_quotes,
    list_service_orders,
    open_commercial_db,
    today_iso,
    update_payment,
    update_prospect,
    update_quote,
    update_service_order,
    validate_iso_date,
)

SECURITY_HEADERS: dict[str, str] = {
    "Cache-Control": "no-store",
    "X-Robots-Tag": "noindex, nofollow",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; "
        "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
}

OK_MESSAGES: dict[str, str] = {
    "prospect_created": "Prospecto registrado correctamente en el expediente comercial.",
    "prospect_updated": "Prospecto actualizado correctamente.",
    "quote_created": "Cotización registrada correctamente.",
    "quote_updated": "Cotización actualizada correctamente.",
    "order_created": "Orden de servicio creada correctamente.",
    "order_updated": "Orden de servicio actualizada correctamente.",
    "payment_created": "Ingreso registrado correctamente.",
    "payment_updated": "Ingreso actualizado correctamente.",
}


class SlidingWindowRateLimiter:
    """Limitador de tasa por ventana deslizante en memoria sin almacenar IPs en disco."""

    def __init__(self, limit: int = 60, window_seconds: int = 60, max_keys: int = 4096) -> None:
        self.limit = int(limit)
        self.window_seconds = int(window_seconds)
        self.max_keys = int(max_keys)
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_seconds
        with self._lock:
            if len(self._buckets) >= self.max_keys:
                stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] < cutoff]
                for k in stale:
                    del self._buckets[k]
                if len(self._buckets) >= self.max_keys:
                    self._buckets.clear()
            dq = self._buckets.setdefault(key, deque())
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.limit:
                return False
            dq.append(ts)
            return True


@dataclasses.dataclass(frozen=True)
class AuthenticatedUser:
    username: str
    role: str  # "admin" | "viewer"

    @property
    def can_write(self) -> bool:
        return self.role == "admin"


@dataclasses.dataclass
class PanelAuthConfig:
    admin_user: str
    admin_pass: str
    viewer_user: str = ""
    viewer_pass: str = ""
    csrf_secret: bytes = dataclasses.field(default_factory=lambda: secrets.token_bytes(32))

    @classmethod
    def from_env_and_file(cls, env_file: str | Path | None = None) -> "PanelAuthConfig":
        values: dict[str, str] = {}
        if env_file:
            p = Path(env_file)
            if p.exists() and not p.is_symlink():
                for line in p.read_text(encoding="utf-8").splitlines():
                    clean = line.strip()
                    if not clean or clean.startswith("#") or "=" not in clean:
                        continue
                    k, v = clean.split("=", 1)
                    values[k.strip()] = v.strip().strip('"').strip("'")
        for key in (
            "PANEL_USER",
            "PANEL_PASS",
            "PANEL_VIEWER_USER",
            "PANEL_VIEWER_PASS",
            "PANEL_CSRF_SECRET",
        ):
            if key in os.environ and os.environ[key]:
                values[key] = os.environ[key]

        raw_secret = values.get("PANEL_CSRF_SECRET", "")
        secret_bytes = (
            hashlib.sha256(raw_secret.encode("utf-8")).digest()
            if raw_secret
            else secrets.token_bytes(32)
        )
        return cls(
            admin_user=values.get("PANEL_USER", "novotec"),
            admin_pass=values.get("PANEL_PASS", ""),
            viewer_user=values.get("PANEL_VIEWER_USER", ""),
            viewer_pass=values.get("PANEL_VIEWER_PASS", ""),
            csrf_secret=secret_bytes,
        )

    def authenticate_basic_header(self, auth_header: str) -> AuthenticatedUser | None:
        if not auth_header or not auth_header.startswith("Basic "):
            return None
        try:
            raw = base64.b64decode(auth_header[6:].strip(), validate=True).decode("utf-8")
            req_user, req_pass = raw.split(":", 1)
        except Exception:
            return None

        req_u_b = req_user.encode("utf-8")
        req_p_b = req_pass.encode("utf-8")

        if self.admin_pass:
            adm_u_ok = hmac.compare_digest(req_u_b, self.admin_user.encode("utf-8"))
            adm_p_ok = hmac.compare_digest(req_p_b, self.admin_pass.encode("utf-8"))
            if adm_u_ok and adm_p_ok:
                return AuthenticatedUser(username=self.admin_user, role="admin")

        if self.viewer_user and self.viewer_pass:
            vw_u_ok = hmac.compare_digest(req_u_b, self.viewer_user.encode("utf-8"))
            vw_p_ok = hmac.compare_digest(req_p_b, self.viewer_pass.encode("utf-8"))
            if vw_u_ok and vw_p_ok:
                return AuthenticatedUser(username=self.viewer_user, role="viewer")

        return None


def generate_csrf_token(secret: bytes, username: str, now_ts: int | None = None) -> str:
    ts = int(now_ts if now_ts is not None else time.time())
    nonce = secrets.token_hex(12)
    msg = f"{username}:{ts}:{nonce}".encode("utf-8")
    sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return f"{ts}.{nonce}.{sig}"


def verify_csrf_token(
    secret: bytes,
    username: str,
    token: str,
    *,
    max_age_seconds: int = 14400,
    now_ts: int | None = None,
) -> bool:
    if not token or not isinstance(token, str):
        return False
    parts = token.strip().split(".")
    if len(parts) != 3:
        return False
    ts_str, nonce, sig = parts
    if not ts_str.isdigit() or not nonce or len(sig) != 64:
        return False
    ts = int(ts_str)
    current = int(now_ts if now_ts is not None else time.time())
    if ts > current + 5 or (current - ts) > max_age_seconds:
        return False
    expected = hmac.new(
        secret, f"{username}:{ts}:{nonce}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(sig.lower(), expected.lower())


def verify_same_origin_headers(
    host_header: str,
    origin_header: str,
    referer_header: str,
    sec_fetch_site: str = "",
    forwarded_proto: str = "",
) -> bool:
    """Verifica que Origin/Referer/Sec-Fetch-Site coincidan estrictamente con Host y X-Forwarded-Proto.

    - Exige que exista al menos una cabecera de mismo origen válida (`Origin`, `Referer`
      o `Sec-Fetch-Site: same-origin`) en toda petición POST.
    - Si `X-Forwarded-Proto` está presente (ej. `https` inyectado por Nginx en stats.novotec.mx),
      exige que el esquema de `Origin` o `Referer` coincida estrictamente con dicho protocolo.
    - Nota técnica W3C Fetch/HTML: cuando el documento sirve `Referrer-Policy: no-referrer`,
      Chromium serializa `Origin: null` en envíos `<form method="post">` del mismo origen,
      acompañado de `Sec-Fetch-Site: same-origin` (cabecera protegida por el navegador).
    """
    host = (host_header or "").strip().lower()
    if not host:
        return False
    proto = (forwarded_proto or "").split(",")[0].strip().lower()
    if proto and proto not in ("http", "https"):
        return False
    sfs = (sec_fetch_site or "").strip().lower()
    if sfs and sfs not in ("same-origin", "none"):
        return False

    if origin_header:
        raw_origin = origin_header.strip()
        if raw_origin.lower() == "null":
            return sfs == "same-origin"
        parsed = urlparse(raw_origin)
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https") or parsed.netloc.lower() != host:
            return False
        if proto and scheme != proto:
            return False
        return True

    if referer_header:
        parsed_ref = urlparse(referer_header.strip())
        ref_scheme = parsed_ref.scheme.lower()
        if ref_scheme not in ("http", "https") or parsed_ref.netloc.lower() != host:
            return False
        if proto and ref_scheme != proto:
            return False
        return True

    return sfs == "same-origin"


def _extract_safe_filters(data: dict[str, str], query_string: str) -> tuple[str | None, str | None, str | None]:
    """Extrae y valida de forma segura los filtros activos (desde, hasta, servicio) para preservarlos tras POST."""
    qs = parse_qs(query_string, keep_blank_values=False)
    raw_from = (data.get("filter_desde") or qs.get("desde", [""])[0]).strip()
    raw_to = (data.get("filter_hasta") or qs.get("hasta", [""])[0]).strip()
    raw_srv = (data.get("filter_servicio") or qs.get("servicio", [""])[0]).strip()

    clean_from: str | None = None
    clean_to: str | None = None
    clean_srv: str | None = None
    if raw_from:
        with contextlib.suppress(ValidationError):
            clean_from = validate_iso_date(raw_from, "date_from", "Fecha inicial")
    if raw_to:
        with contextlib.suppress(ValidationError):
            clean_to = validate_iso_date(raw_to, "date_to", "Fecha final")
    if clean_from and clean_to and clean_from > clean_to:
        clean_from, clean_to = None, None
    if raw_srv and raw_srv in OFFICIAL_SERVICES:
        clean_srv = raw_srv
    return clean_from, clean_to, clean_srv


def _read_optional_web_summary(seo_db_path: Path | None, date_from: str | None, date_to: str | None) -> dict[str, int] | None:
    """Lee en modo estrictamente de solo lectura métricas web de novotec_seo.db si se proporciona."""
    if not seo_db_path or not seo_db_path.exists() or seo_db_path.is_symlink():
        return None
    uri = f"file:{seo_db_path.resolve().as_posix()}?mode=ro"
    try:
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=3.0)) as conn:
            tbl = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='commercial_events'"
            ).fetchone()
            if not tbl:
                return None
            clauses: list[str] = []
            params: list[str] = []
            if date_from:
                clauses.append("event_date >= ?")
                params.append(date_from)
            if date_to:
                clauses.append("event_date <= ?")
                params.append(date_to)
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            row = conn.execute(
                f"""
                SELECT
                    COALESCE(SUM(CASE WHEN event_type = 'page_view' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN event_type = 'whatsapp_click' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN event_type = 'phone_click' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN event_type = 'form_submit' THEN 1 ELSE 0 END), 0)
                FROM commercial_events
                {where_sql}
                """,
                params,
            ).fetchone()
            return {
                "page_views": int(row[0] or 0),
                "whatsapp_clicks": int(row[1] or 0),
                "phone_clicks": int(row[2] or 0),
                "form_submits": int(row[3] or 0),
            }
    except sqlite3.Error:
        return None


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_options(catalog: dict[str, str], selected: str, empty_label: str | None = None) -> str:
    chunks: list[str] = []
    if empty_label is not None:
        sel_attr = ' selected="selected"' if not selected else ""
        chunks.append(f'<option value=""{sel_attr}>{_esc(empty_label)}</option>')
    for key, label in catalog.items():
        sel_attr = ' selected="selected"' if key == selected else ""
        chunks.append(f'<option value="{_esc(key)}"{sel_attr}>{_esc(label)}</option>')
    return "".join(chunks)


def render_commercial_section_fragment(
    conn: sqlite3.Connection,
    *,
    user: AuthenticatedUser,
    csrf_token: str,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    action_base: str = "/comercial",
    ok_code: str | None = None,
    error_info: dict[str, str] | None = None,
    form_values: dict[str, str] | None = None,
    edit_targets: dict[str, int] | None = None,
    web_summary: dict[str, int] | None = None,
) -> str:
    """Renderiza el bloque HTML accesible WCAG 2.2 AA de Fase 6 (reutilizable en stats.novotec.mx)."""
    fv = form_values or {}
    edits = edit_targets or {}
    default_today = today_iso()

    indicators = get_commercial_indicators(
        conn, date_from=date_from, date_to=date_to, service_slug=service_slug
    )
    # Privacidad por defecto: viewer recibe únicamente agregados, nunca registros nominales.
    # Evitar incluso consultar filas privadas desde el renderizado de este rol.
    prospects = list_prospects(conn, date_from=date_from, date_to=date_to, service_slug=service_slug, limit=100) if user.can_write else []
    quotes = list_quotes(conn, date_from=date_from, date_to=date_to, service_slug=service_slug, limit=100) if user.can_write else []
    orders = list_service_orders(conn, date_from=date_from, date_to=date_to, service_slug=service_slug, limit=100) if user.can_write else []
    payments = list_payments(conn, date_from=date_from, date_to=date_to, service_slug=service_slug, limit=100) if user.can_write else []

    # Selectores relacionales exclusivamente para el administrador.
    all_prospects = list_prospects(conn, limit=200) if user.can_write else []
    all_quotes = list_quotes(conn, limit=200) if user.can_write else []
    all_orders = list_service_orders(conn, limit=200) if user.can_write else []

    # Los identificadores de edición en la URL jamás deben revelar expedientes a viewer.
    if not user.can_write:
        edits = {}
    edit_prospect = None
    if edits.get("prospect"):
        with contextlib.suppress(NotFoundError):
            edit_prospect = get_prospect(conn, edits["prospect"])
    edit_quote = None
    if edits.get("quote"):
        with contextlib.suppress(NotFoundError):
            edit_quote = get_quote(conn, edits["quote"])
    edit_order = None
    if edits.get("order"):
        with contextlib.suppress(NotFoundError):
            edit_order = get_service_order(conn, edits["order"])
    edit_payment = None
    if edits.get("payment"):
        with contextlib.suppress(NotFoundError):
            edit_payment = get_payment(conn, edits["payment"])

    err_form = (error_info or {}).get("form", "")
    err_field = (error_info or {}).get("field_id", "")
    err_msg = (error_info or {}).get("message", "")

    def _val(form_key: str, key: str, edit_obj: dict[str, Any] | None, fallback: str = "") -> str:
        if err_form == form_key and key in fv:
            return fv[key]
        if edit_obj and key in edit_obj and edit_obj[key] is not None:
            return str(edit_obj[key])
        return fallback

    def _aria_attrs(html_id: str, help_id: str | None = None) -> str:
        is_err = err_field == html_id
        desc_ids: list[str] = []
        if help_id:
            desc_ids.append(help_id)
        if is_err:
            desc_ids.append(f"{html_id}-error")
        parts: list[str] = []
        if is_err:
            parts.append('aria-invalid="true"')
        if desc_ids:
            parts.append(f'aria-describedby="{" ".join(desc_ids)}"')
        return (" " + " ".join(parts)) if parts else ""

    def _field_err_html(html_id: str) -> str:
        if err_field == html_id and err_msg:
            return f'<span id="{_esc(html_id)}-error" class="field-error">{_esc(err_msg)}</span>'
        return ""

    banners_html = ""
    if error_info and err_msg:
        target_href = f"#{_esc(err_field)}" if err_field else "#contenido"
        link_html = (
            f' <a href="{target_href}" class="alert-jump-link">Ir al campo por corregir</a>'
            if err_field
            else ""
        )
        banners_html += (
            '<div id="resumen-errores" class="alert-banner" role="alert">'
            "<h2>Revisa la información antes de guardar</h2>"
            f"<p>{_esc(err_msg)}{link_html}</p>"
            "</div>"
        )
    elif ok_code and ok_code in OK_MESSAGES:
        banners_html += (
            '<div id="estado-operacion" class="status-banner" role="status" aria-live="polite">'
            f"<p><strong>Operación confirmada:</strong> {_esc(OK_MESSAGES[ok_code])}</p>"
            "</div>"
        )

    # Bloque opcional de separación metodológica con eventos web (solo lectura)
    web_compare_html = ""
    if web_summary is not None:
        pot = web_summary["whatsapp_clicks"] + web_summary["phone_clicks"] + web_summary["form_submits"]
        web_compare_html = f"""
        <div class="note" role="note">
          <strong>Separación metodológica verificada:</strong>
          En el mismo rango, la telemetría web del navegador registra
          <strong>{web_summary['page_views']}</strong> cargas de página y
          <strong>{pot}</strong> intenciones de contacto web (clics en WhatsApp, teléfono o formulario).
          Esos clics web <strong>nunca</strong> se suman como prospectos confirmados ni como ingresos reales.
        </div>"""
    else:
        web_compare_html = """
        <p class="note" role="note">
          <strong>Separación metodológica estricta:</strong> Los indicadores de esta sección provienen
          exclusivamente de expedientes comerciales verificados (<code>novotec_commercial.db</code>).
          Los clics en WhatsApp, teléfono o eventos web se contabilizan por separado y nunca se mezclan con ingresos reales.
        </p>"""

    # Tabla 9: Desglose por origen de cada prospecto
    origin_rows = ""
    for item in indicators["by_origin"]:
        origin_rows += (
            "<tr>"
            f'<th scope="row">{_esc(item["origin_label"])}</th>'
            f'<td>{item["prospects_count"]}</td>'
            f'<td>{item["verified_conversions"]}</td>'
            f'<td>{_esc(item["revenue_formatted"])}</td>'
            "</tr>"
        )
    if not origin_rows:
        origin_rows = (
            '<tr><th scope="row">Sin registros en el filtro</th>'
            '<td colspan="3">Aún no hay prospectos ni conversiones registradas para este filtro.</td></tr>'
        )

    # Opciones de filtros y relaciones
    filter_service_options = '<option value="todos">Todos los servicios</option>' + _render_options(
        OFFICIAL_SERVICES, service_slug or ""
    )
    filter_qs_keep = urlencode(
        {
            k: v
            for k, v in [("desde", date_from or ""), ("hasta", date_to or ""), ("servicio", service_slug or "")]
            if v
        }
    )
    base_with_qs = f"{action_base}?{filter_qs_keep}&" if filter_qs_keep else f"{action_base}?"

    # Formularios de operación (solo visibles para rol admin)
    forms_section_html = ""
    if user.can_write:
        pros_options = '<option value="">Selecciona un prospecto registrado</option>'
        sel_cot_pros = _val("quote", "prospect_id", edit_quote)
        sel_ord_pros = _val("order", "prospect_id", edit_order)
        for pr in all_prospects:
            lbl = f"{pr['prospect_code']} — {pr['full_name']} ({pr['service_label']})"
            s1 = ' selected="selected"' if str(pr["id"]) == sel_cot_pros else ""
            pros_options += f'<option value="{pr["id"]}"{s1}>{_esc(lbl)}</option>'

        ord_pros_options = '<option value="">Selecciona un prospecto registrado</option>'
        for pr in all_prospects:
            lbl = f"{pr['prospect_code']} — {pr['full_name']} ({pr['service_label']})"
            s2 = ' selected="selected"' if str(pr["id"]) == sel_ord_pros else ""
            ord_pros_options += f'<option value="{pr["id"]}"{s2}>{_esc(lbl)}</option>'

        sel_ord_quote = _val("order", "quote_id", edit_order)
        quote_options = '<option value="">Sin cotización vinculada (opcional)</option>'
        for qt in all_quotes:
            lbl = f"{qt['quote_code']} — {qt['prospect_name']} (${qt['amount_mxn']} MXN · {qt['acceptance_label']})"
            sq = ' selected="selected"' if str(qt["id"]) == sel_ord_quote else ""
            quote_options += f'<option value="{qt["id"]}"{sq}>{_esc(lbl)}</option>'

        sel_pay_ord = _val("payment", "service_order_id", edit_payment)
        order_options = '<option value="">Selecciona una orden de servicio</option>'
        for od in all_orders:
            lbl = f"{od['order_code']} — {od['prospect_name']} ({od['equipment']} · {od['status_label']})"
            so_attr = ' selected="selected"' if str(od["id"]) == sel_pay_ord else ""
            order_options += f'<option value="{od["id"]}"{so_attr}>{_esc(lbl)}</option>'

        pros_hidden_id = (
            f'<input type="hidden" name="prospect_id" value="{edit_prospect["id"]}">'
            if edit_prospect
            else (
                f'<input type="hidden" name="prospect_id" value="{_esc(fv["prospect_id"])}">'
                if err_form == "prospect" and fv.get("prospect_id")
                else ""
            )
        )
        cot_hidden_id = (
            f'<input type="hidden" name="quote_id" value="{edit_quote["id"]}">'
            if edit_quote
            else (
                f'<input type="hidden" name="quote_id" value="{_esc(fv["quote_id"])}">'
                if err_form == "quote" and fv.get("quote_id")
                else ""
            )
        )
        ord_hidden_id = (
            f'<input type="hidden" name="order_id" value="{edit_order["id"]}">'
            if edit_order
            else (
                f'<input type="hidden" name="order_id" value="{_esc(fv["order_id"])}">'
                if err_form == "order" and fv.get("order_id")
                else ""
            )
        )
        ing_hidden_id = (
            f'<input type="hidden" name="payment_id" value="{edit_payment["id"]}">'
            if edit_payment
            else (
                f'<input type="hidden" name="payment_id" value="{_esc(fv["payment_id"])}">'
                if err_form == "payment" and fv.get("payment_id")
                else ""
            )
        )

        filter_hidden_inputs = ""
        if date_from:
            filter_hidden_inputs += f'<input type="hidden" name="filter_desde" value="{_esc(date_from)}">'
        if date_to:
            filter_hidden_inputs += f'<input type="hidden" name="filter_hasta" value="{_esc(date_to)}">'
        if service_slug and service_slug != "todos":
            filter_hidden_inputs += f'<input type="hidden" name="filter_servicio" value="{_esc(service_slug)}">'

        cot_prospect_field_html = (
            f"""
          <div class="field">
            <label for="cot-prospect_id">Prospecto asociado (asociación fija del expediente)</label>
            <input type="hidden" name="prospect_id" value="{edit_quote['prospect_id']}">
            <select id="cot-prospect_id" disabled aria-describedby="cot-prospect-fixed-note">
              {pros_options}
            </select>
            <span id="cot-prospect-fixed-note" class="field-help">Asociación fija del expediente; para otro prospecto registra una nueva cotización.</span>
          </div>"""
            if edit_quote
            else f"""
          <div class="field">
            <label for="cot-prospect_id">Prospecto asociado (obligatorio)</label>
            <select id="cot-prospect_id" name="prospect_id" required{_aria_attrs('cot-prospect_id')}>
              {pros_options}
            </select>
            {_field_err_html('cot-prospect_id')}
          </div>"""
        )

        ord_prospect_field_html = (
            f"""
          <div class="field">
            <label for="ord-prospect_id">Cliente / Prospecto (asociación fija del expediente)</label>
            <input type="hidden" name="prospect_id" value="{edit_order['prospect_id']}">
            <select id="ord-prospect_id" disabled aria-describedby="ord-prospect-fixed-note">
              {ord_pros_options}
            </select>
            <span id="ord-prospect-fixed-note" class="field-help">Asociación fija del expediente; el cliente titular de la orden no cambia.</span>
          </div>"""
            if edit_order
            else f"""
          <div class="field">
            <label for="ord-prospect_id">Cliente / Prospecto (obligatorio)</label>
            <select id="ord-prospect_id" name="prospect_id" required{_aria_attrs('ord-prospect_id')}>
              {ord_pros_options}
            </select>
            {_field_err_html('ord-prospect_id')}
          </div>"""
        )

        ing_order_field_html = (
            f"""
          <div class="field">
            <label for="ing-service_order_id">Orden de servicio vinculada (asociación fija del expediente)</label>
            <input type="hidden" name="service_order_id" value="{edit_payment['service_order_id']}">
            <select id="ing-service_order_id" disabled aria-describedby="ing-order-fixed-note">
              {order_options}
            </select>
            <span id="ing-order-fixed-note" class="field-help">Asociación fija del expediente; la orden vinculada a este ingreso no cambia.</span>
          </div>"""
            if edit_payment
            else f"""
          <div class="field">
            <label for="ing-service_order_id">Orden de servicio vinculada (obligatorio)</label>
            <select id="ing-service_order_id" name="service_order_id" required{_aria_attrs('ing-service_order_id')}>
              {order_options}
            </select>
            {_field_err_html('ing-service_order_id')}
          </div>"""
        )

        forms_section_html = f"""
    <section aria-labelledby="operacion-forms-title">
      <h2 id="operacion-forms-title">Registro y actualización de operaciones comerciales</h2>
      <p>Todos los campos obligatorios se indican con texto explícito. Por seguridad y privacidad del cliente, el servidor rechaza automáticamente contraseñas de equipos, claves BitLocker/BIOS, tarjetas bancarias y cuentas CLABE.</p>

      <div class="forms-grid">
        <!-- 1. Formulario de Prospectos -->
        <form id="form-prospecto" class="panel-form" method="post" action="{_esc(action_base)}/prospectos">
          <h3>{'Actualizar prospecto ' + _esc(edit_prospect['prospect_code']) if edit_prospect else '1. Registrar prospecto'}</h3>
          <input type="hidden" name="csrf_token" value="{_esc(csrf_token)}">
          {filter_hidden_inputs}
          {pros_hidden_id}

          <div class="field">
            <label for="pros-full_name">Nombre del prospecto (obligatorio)</label>
            <input id="pros-full_name" name="full_name" type="text" required maxlength="140"
              value="{_esc(_val('prospect', 'full_name', edit_prospect))}"{_aria_attrs('pros-full_name')}>
            {_field_err_html('pros-full_name')}
          </div>

          <div class="field">
            <label for="pros-contact">Teléfono, WhatsApp o correo (obligatorio)</label>
            <input id="pros-contact" name="contact" type="text" required maxlength="140"
              value="{_esc(_val('prospect', 'contact', edit_prospect))}"{_aria_attrs('pros-contact')}>
            {_field_err_html('pros-contact')}
          </div>

          <div class="field">
            <label for="pros-service_slug">Servicio solicitado (obligatorio)</label>
            <select id="pros-service_slug" name="service_slug" required{_aria_attrs('pros-service_slug')}>
              {_render_options(OFFICIAL_SERVICES, _val('prospect', 'service_slug', edit_prospect, 'reparacion-de-laptops'))}
            </select>
            {_field_err_html('pros-service_slug')}
          </div>

          <div class="field">
            <label for="pros-contact_date">Fecha de contacto (obligatorio)</label>
            <input id="pros-contact_date" name="contact_date" type="date" required
              value="{_esc(_val('prospect', 'contact_date', edit_prospect, default_today))}"{_aria_attrs('pros-contact_date')}>
            {_field_err_html('pros-contact_date')}
          </div>

          <div class="field">
            <label for="pros-origin">Origen del contacto (obligatorio)</label>
            <select id="pros-origin" name="origin" required{_aria_attrs('pros-origin')}>
              {_render_options(ALLOWED_ORIGINS_CATALOG, _val('prospect', 'origin', edit_prospect, 'whatsapp'))}
            </select>
            {_field_err_html('pros-origin')}
          </div>

          <div class="field">
            <label for="pros-status">Estado de seguimiento</label>
            <select id="pros-status" name="status"{_aria_attrs('pros-status')}>
              {_render_options(PROSPECT_STATUSES, _val('prospect', 'status', edit_prospect, 'nuevo'))}
            </select>
            {_field_err_html('pros-status')}
          </div>

          <div class="field">
            <label for="pros-notes">Observaciones y motivo de descarte (opcional)</label>
            <textarea id="pros-notes" name="notes" rows="2" maxlength="1000"{_aria_attrs('pros-notes', 'pros-notes-help')}>{_esc(_val('prospect', 'notes', edit_prospect))}</textarea>
            <span id="pros-notes-help" class="field-help">Si el estado es «Descartado», anota la razón al principio: Distancia, Precio, Refacción no disponible, Eligió otro negocio u Otro. Ejemplo: «Distancia: solicitó batería para laptop, buscará un negocio más cercano. Sin cotización ni venta». No ingresar contraseñas del equipo ni números de tarjeta o CLABE.</span>
            {_field_err_html('pros-notes')}
          </div>

          <button type="submit" class="btn-primary">{'Guardar cambios de prospecto' if edit_prospect else 'Guardar prospecto'}</button>
        </form>

        <!-- 2. Formulario de Cotizaciones -->
        <form id="form-cotizacion" class="panel-form" method="post" action="{_esc(action_base)}/cotizaciones">
          <h3>{'Actualizar cotización ' + _esc(edit_quote['quote_code']) if edit_quote else '2. Registrar cotización'}</h3>
          <input type="hidden" name="csrf_token" value="{_esc(csrf_token)}">
          {filter_hidden_inputs}
          {cot_hidden_id}
          {cot_prospect_field_html}

          <div class="field">
            <label for="cot-diagnosis">Diagnóstico preliminar o técnico (obligatorio)</label>
            <textarea id="cot-diagnosis" name="diagnosis" rows="2" required maxlength="600"{_aria_attrs('cot-diagnosis', 'cot-diagnosis-help')}>{_esc(_val('quote', 'diagnosis', edit_quote))}</textarea>
            <span id="cot-diagnosis-help" class="field-help">Describe la causa detectada sin incluir contraseñas ni datos bancarios.</span>
            {_field_err_html('cot-diagnosis')}
          </div>

          <div class="field">
            <label for="cot-concept">Concepto cotizado (obligatorio)</label>
            <input id="cot-concept" name="concept" type="text" required maxlength="300"
              value="{_esc(_val('quote', 'concept', edit_quote))}"{_aria_attrs('cot-concept')}>
            {_field_err_html('cot-concept')}
          </div>

          <div class="field">
            <label for="cot-amount_mxn">Monto cotizado en MXN (obligatorio)</label>
            <input id="cot-amount_mxn" name="amount_mxn" type="text" inputmode="decimal" required
              placeholder="Ej. 650.00" value="{_esc(_val('quote', 'amount_mxn', edit_quote))}"{_aria_attrs('cot-amount_mxn')}>
            {_field_err_html('cot-amount_mxn')}
          </div>

          <div class="field">
            <label for="cot-quote_date">Fecha de cotización (obligatorio)</label>
            <input id="cot-quote_date" name="quote_date" type="date" required
              value="{_esc(_val('quote', 'quote_date', edit_quote, default_today))}"{_aria_attrs('cot-quote_date')}>
            {_field_err_html('cot-quote_date')}
          </div>

          <div class="field">
            <label for="cot-acceptance_status">Estado de aceptación</label>
            <select id="cot-acceptance_status" name="acceptance_status"{_aria_attrs('cot-acceptance_status')}>
              {_render_options(QUOTE_STATUSES, _val('quote', 'acceptance_status', edit_quote, 'pendiente'))}
            </select>
            {_field_err_html('cot-acceptance_status')}
          </div>

          <button type="submit" class="btn-primary">{'Guardar cambios de cotización' if edit_quote else 'Guardar cotización'}</button>
        </form>

        <!-- 3. Formulario de Órdenes de Servicio -->
        <form id="form-orden" class="panel-form" method="post" action="{_esc(action_base)}/ordenes">
          <h3>{'Actualizar orden ' + _esc(edit_order['order_code']) if edit_order else '3. Crear orden de servicio'}</h3>
          <input type="hidden" name="csrf_token" value="{_esc(csrf_token)}">
          {filter_hidden_inputs}
          {ord_hidden_id}
          {ord_prospect_field_html}

          <div class="field">
            <label for="ord-quote_id">Cotización vinculada (opcional)</label>
            <select id="ord-quote_id" name="quote_id"{_aria_attrs('ord-quote_id')}>
              {quote_options}
            </select>
            {_field_err_html('ord-quote_id')}
          </div>

          <div class="field">
            <label for="ord-service_slug">Servicio técnico (obligatorio)</label>
            <select id="ord-service_slug" name="service_slug" required{_aria_attrs('ord-service_slug')}>
              {_render_options(OFFICIAL_SERVICES, _val('order', 'service_slug', edit_order, 'reparacion-de-laptops'))}
            </select>
            {_field_err_html('ord-service_slug')}
          </div>

          <div class="field">
            <label for="ord-equipment">Equipo recibido: tipo, marca y modelo (obligatorio)</label>
            <input id="ord-equipment" name="equipment" type="text" required maxlength="240"
              value="{_esc(_val('order', 'equipment', edit_order))}"{_aria_attrs('ord-equipment', 'ord-equipment-help')}>
            <span id="ord-equipment-help" class="field-help">No anotar contraseñas de inicio, PIN ni claves BitLocker.</span>
            {_field_err_html('ord-equipment')}
          </div>

          <div class="field">
            <label for="ord-reported_issue">Problema reportado (obligatorio)</label>
            <textarea id="ord-reported_issue" name="reported_issue" rows="2" required maxlength="600"{_aria_attrs('ord-reported_issue')}>{_esc(_val('order', 'reported_issue', edit_order))}</textarea>
            {_field_err_html('ord-reported_issue')}
          </div>

          <div class="field">
            <label for="ord-technical_diagnosis">Diagnóstico técnico (opcional)</label>
            <textarea id="ord-technical_diagnosis" name="technical_diagnosis" rows="2" maxlength="1000"{_aria_attrs('ord-technical_diagnosis')}>{_esc(_val('order', 'technical_diagnosis', edit_order))}</textarea>
            {_field_err_html('ord-technical_diagnosis')}
          </div>

          <div class="field">
            <label for="ord-work_performed">Trabajo realizado (opcional)</label>
            <textarea id="ord-work_performed" name="work_performed" rows="2" maxlength="1000"{_aria_attrs('ord-work_performed')}>{_esc(_val('order', 'work_performed', edit_order))}</textarea>
            {_field_err_html('ord-work_performed')}
          </div>

          <div class="field">
            <label for="ord-received_date">Fecha de recepción (obligatorio)</label>
            <input id="ord-received_date" name="received_date" type="date" required
              value="{_esc(_val('order', 'received_date', edit_order, default_today))}"{_aria_attrs('ord-received_date')}>
            {_field_err_html('ord-received_date')}
          </div>

          <div class="field">
            <label for="ord-status">Estado de la orden</label>
            <select id="ord-status" name="status"{_aria_attrs('ord-status')}>
              {_render_options(ORDER_STATUSES, _val('order', 'status', edit_order, 'en_proceso'))}
            </select>
            {_field_err_html('ord-status')}
          </div>

          <div class="field">
            <label for="ord-delivered_date">Fecha de entrega (obligatoria si el estado es Entregado)</label>
            <input id="ord-delivered_date" name="delivered_date" type="date"
              value="{_esc(_val('order', 'delivered_date', edit_order))}"{_aria_attrs('ord-delivered_date')}>
            {_field_err_html('ord-delivered_date')}
          </div>

          <button type="submit" class="btn-primary">{'Guardar cambios de orden' if edit_order else 'Guardar orden de servicio'}</button>
        </form>

        <!-- 4. Formulario de Ingresos -->
        <form id="form-ingreso" class="panel-form" method="post" action="{_esc(action_base)}/ingresos">
          <h3>{'Actualizar ingreso ' + _esc(edit_payment['payment_code']) if edit_payment else '4. Registrar ingreso'}</h3>
          <input type="hidden" name="csrf_token" value="{_esc(csrf_token)}">
          {filter_hidden_inputs}
          {ing_hidden_id}
          {ing_order_field_html}

          <div class="field">
            <label for="ing-amount_mxn">Monto cobrado en MXN (obligatorio)</label>
            <input id="ing-amount_mxn" name="amount_mxn" type="text" inputmode="decimal" required
              placeholder="Ej. 299.00" value="{_esc(_val('payment', 'amount_mxn', edit_payment))}"{_aria_attrs('ing-amount_mxn')}>
            {_field_err_html('ing-amount_mxn')}
          </div>

          <div class="field">
            <label for="ing-payment_date">Fecha de cobro (obligatorio)</label>
            <input id="ing-payment_date" name="payment_date" type="date" required
              value="{_esc(_val('payment', 'payment_date', edit_payment, default_today))}"{_aria_attrs('ing-payment_date')}>
            {_field_err_html('ing-payment_date')}
          </div>

          <div class="field">
            <label for="ing-payment_status">Estado de pago</label>
            <select id="ing-payment_status" name="payment_status"{_aria_attrs('ing-payment_status')}>
              {_render_options(PAYMENT_STATUSES, _val('payment', 'payment_status', edit_payment, 'pagado'))}
            </select>
            {_field_err_html('ing-payment_status')}
          </div>

          <div class="field">
            <label for="ing-notes">Referencia breve (opcional)</label>
            <input id="ing-notes" name="notes" type="text" maxlength="500"
              value="{_esc(_val('payment', 'notes', edit_payment))}"{_aria_attrs('ing-notes', 'ing-notes-help')}>
            <span id="ing-notes-help" class="field-help">Ejemplo: Efectivo o transferencia. Nunca ingreses números de tarjeta, CVV ni CLABE.</span>
            {_field_err_html('ing-notes')}
          </div>

          <button type="submit" class="btn-primary">{'Guardar cambios de ingreso' if edit_payment else 'Guardar ingreso'}</button>
        </form>
      </div>
    </section>"""
    else:
        forms_section_html = """
    <section aria-labelledby="operacion-readonly-title">
      <h2 id="operacion-readonly-title">Modo de consulta de solo lectura</h2>
      <p class="note" role="note">Tu sesión tiene rol de consulta (<code>viewer</code>). Puedes filtrar y revisar indicadores, pero la creación o edición de expedientes requiere rol administrador.</p>
    </section>"""

    # Tablas de seguimiento
    pros_rows = ""
    for pr in prospects:
        edit_cell = (
            f'<td><a class="table-action" href="{_esc(base_with_qs)}editar_prospecto={pr["id"]}#form-prospecto">'
            f'Editar {_esc(pr["prospect_code"])}</a></td>'
            if user.can_write
            else ""
        )
        pros_rows += (
            "<tr>"
            f'<th scope="row">{_esc(pr["prospect_code"])}</th>'
            f'<td>{_esc(pr["contact_date"])}</td>'
            f'<td>{_esc(pr["full_name"])}</td>'
            f'<td>{_esc(pr["contact"])}</td>'
            f'<td>{_esc(pr["service_label"])}</td>'
            f'<td>{_esc(pr["origin_label"])}</td>'
            f'<td>{_esc(pr["status_label"])}</td>'
            f"{edit_cell}"
            "</tr>"
        )
    if not pros_rows:
        span_p = 7 if user.can_write else 6
        pros_rows = f'<tr><th scope="row">Sin registros</th><td colspan="{span_p}">No hay prospectos en el filtro actual.</td></tr>'

    quote_rows = ""
    for qt in quotes:
        edit_cell = (
            f'<td><a class="table-action" href="{_esc(base_with_qs)}editar_cotizacion={qt["id"]}#form-cotizacion">'
            f'Editar {_esc(qt["quote_code"])}</a></td>'
            if user.can_write
            else ""
        )
        quote_rows += (
            "<tr>"
            f'<th scope="row">{_esc(qt["quote_code"])}</th>'
            f'<td>{_esc(qt["quote_date"])}</td>'
            f'<td>{_esc(qt["prospect_name"])} ({_esc(qt["prospect_code"])})</td>'
            f'<td>{_esc(qt["concept"])}</td>'
            f'<td>{_esc(format_mxn(qt["amount_cents"]))}</td>'
            f'<td>{_esc(qt["acceptance_label"])}</td>'
            f"{edit_cell}"
            "</tr>"
        )
    if not quote_rows:
        span_q = 6 if user.can_write else 5
        quote_rows = f'<tr><th scope="row">Sin registros</th><td colspan="{span_q}">No hay cotizaciones en el filtro actual.</td></tr>'

    order_rows = ""
    for od in orders:
        edit_cell = (
            f'<td><a class="table-action" href="{_esc(base_with_qs)}editar_orden={od["id"]}#form-orden">'
            f'Editar {_esc(od["order_code"])}</a></td>'
            if user.can_write
            else ""
        )
        order_rows += (
            "<tr>"
            f'<th scope="row">{_esc(od["order_code"])}</th>'
            f'<td>{_esc(od["received_date"])}</td>'
            f'<td>{_esc(od["prospect_name"])}</td>'
            f'<td>{_esc(od["equipment"])}</td>'
            f'<td>{_esc(od["service_label"])}</td>'
            f'<td>{_esc(od["status_label"])}</td>'
            f'<td>{_esc(od["delivered_date"] or "Pendiente")}</td>'
            f"{edit_cell}"
            "</tr>"
        )
    if not order_rows:
        span_o = 7 if user.can_write else 6
        order_rows = f'<tr><th scope="row">Sin registros</th><td colspan="{span_o}">No hay órdenes de servicio en el filtro actual.</td></tr>'

    pay_rows = ""
    for py in payments:
        edit_cell = (
            f'<td><a class="table-action" href="{_esc(base_with_qs)}editar_ingreso={py["id"]}#form-ingreso">'
            f'Editar {_esc(py["payment_code"])}</a></td>'
            if user.can_write
            else ""
        )
        pay_rows += (
            "<tr>"
            f'<th scope="row">{_esc(py["payment_code"])}</th>'
            f'<td>{_esc(py["payment_date"])}</td>'
            f'<td>{_esc(py["order_code"])} — {_esc(py["prospect_name"])}</td>'
            f'<td>{_esc(py["service_label"])}</td>'
            f'<td>{_esc(format_mxn(py["amount_cents"]))}</td>'
            f'<td>{_esc(py["status_label"])}</td>'
            f"{edit_cell}"
            "</tr>"
        )
    if not pay_rows:
        span_i = 6 if user.can_write else 5
        pay_rows = f'<tr><th scope="row">Sin registros</th><td colspan="{span_i}">No hay ingresos en el filtro actual.</td></tr>'

    action_th = '<th scope="col">Acción</th>' if user.can_write else ""

    fragment = f"""
    {banners_html}
    <section aria-labelledby="filtros-comerciales-title">
      <h2 id="filtros-comerciales-title">Filtros de periodo y servicio</h2>
      {web_compare_html}
      <form class="filter-form" method="get" action="{_esc(action_base)}">
        <div class="filter-grid">
          <div class="field">
            <label for="filtro-desde">Fecha inicial (desde)</label>
            <input id="filtro-desde" name="desde" type="date" value="{_esc(date_from or '')}">
          </div>
          <div class="field">
            <label for="filtro-hasta">Fecha final (hasta)</label>
            <input id="filtro-hasta" name="hasta" type="date" value="{_esc(date_to or '')}">
          </div>
          <div class="field">
            <label for="filtro-servicio">Servicio técnico</label>
            <select id="filtro-servicio" name="servicio">
              {filter_service_options}
            </select>
          </div>
          <div class="filter-actions">
            <button type="submit" class="btn-primary">Aplicar filtros</button>
            <a href="{_esc(action_base)}" class="btn-secondary">Limpiar filtros</a>
          </div>
        </div>
      </form>
    </section>

    <section aria-labelledby="indicadores-fase6-title">
      <h2 id="indicadores-fase6-title">Operación comercial real verificada (Fase 6)</h2>
      <p>Filtro activo: <strong>{_esc(indicators['filters']['service_label'])}</strong>
         · Desde: <strong>{_esc(indicators['filters']['date_from'] or 'Inicio histórico')}</strong>
         · Hasta: <strong>{_esc(indicators['filters']['date_to'] or 'Actualidad')}</strong>.</p>
      <p class="note" role="note">
        <strong>Criterio temporal por indicador:</strong> prospectos por fecha de contacto; cotizaciones por fecha de emisión;
        servicios en proceso o terminados por fecha de recepción; servicios entregados por fecha de entrega; ingresos cobrados
        por fecha de cobro (estados parcial o pagado); y conversiones comerciales verificadas por prospectos únicos con al menos
        un hito comercial verificado dentro del periodo filtrado.
      </p>
      <dl class="cards" id="kpi-cards">
        <div class="card"><dt>1. Prospectos registrados</dt><dd id="kpi-prospects">{indicators['prospects_registered']}</dd></div>
        <div class="card"><dt>2. Cotizaciones generadas</dt><dd id="kpi-quotes-gen">{indicators['quotes_generated']}</dd></div>
        <div class="card"><dt>3. Cotizaciones aceptadas</dt><dd id="kpi-quotes-acc">{indicators['quotes_accepted']}</dd></div>
        <div class="card"><dt>4. Servicios en proceso</dt><dd id="kpi-srv-progress">{indicators['services_in_progress']}</dd></div>
        <div class="card"><dt>5. Servicios terminados</dt><dd id="kpi-srv-completed">{indicators['services_completed']}</dd></div>
        <div class="card"><dt>6. Servicios entregados</dt><dd id="kpi-srv-delivered">{indicators['services_delivered']}</dd></div>
        <div class="card"><dt>7. Ingresos realmente cobrados</dt><dd id="kpi-real-revenue">{_esc(indicators['real_revenue_formatted'])}</dd></div>
        <div class="card"><dt>8. Conversiones comerciales verificadas</dt><dd id="kpi-verified-conv">{indicators['verified_conversions']}</dd></div>
      </dl>

      <h3 id="origen-prospectos-title">9. Origen de cada prospecto y conversión real</h3>
      <div class="table-wrap" role="region" aria-labelledby="origen-prospectos-title" tabindex="0">
        <table id="tabla-origen-prospectos">
          <caption>Prospectos registrados, conversiones comerciales verificadas e ingresos realmente cobrados por canal de origen</caption>
          <thead>
            <tr>
              <th scope="col">Canal de origen</th>
              <th scope="col">Prospectos registrados</th>
              <th scope="col">Conversiones verificadas</th>
              <th scope="col">Ingresos cobrados</th>
            </tr>
          </thead>
          <tbody>{origin_rows}</tbody>
        </table>
      </div>
    </section>

    {forms_section_html}

    <section aria-labelledby="expedientes-title">
      <h2 id="expedientes-title">Expedientes y seguimiento operativo</h2>

      <h3 id="tabla-prospectos-title">Prospectos registrados</h3>
      <div class="table-wrap" role="region" aria-labelledby="tabla-prospectos-title" tabindex="0">
        <table>
          <caption>Listado de prospectos reales filtrados por fecha y servicio</caption>
          <thead>
            <tr>
              <th scope="col">Folio</th>
              <th scope="col">Fecha</th>
              <th scope="col">Prospecto</th>
              <th scope="col">Contacto</th>
              <th scope="col">Servicio</th>
              <th scope="col">Origen</th>
              <th scope="col">Estado</th>
              {action_th}
            </tr>
          </thead>
          <tbody>{pros_rows}</tbody>
        </table>
      </div>

      <h3 id="tabla-cotizaciones-title">Cotizaciones registradas</h3>
      <div class="table-wrap" role="region" aria-labelledby="tabla-cotizaciones-title" tabindex="0">
        <table>
          <caption>Cotizaciones emitidas y su estado de aceptación</caption>
          <thead>
            <tr>
              <th scope="col">Folio</th>
              <th scope="col">Fecha</th>
              <th scope="col">Prospecto</th>
              <th scope="col">Concepto</th>
              <th scope="col">Monto</th>
              <th scope="col">Aceptación</th>
              {action_th}
            </tr>
          </thead>
          <tbody>{quote_rows}</tbody>
        </table>
      </div>

      <h3 id="tabla-ordenes-title">Órdenes de servicio</h3>
      <div class="table-wrap" role="region" aria-labelledby="tabla-ordenes-title" tabindex="0">
        <table>
          <caption>Órdenes de servicio técnico con estado operativo y fecha de entrega</caption>
          <thead>
            <tr>
              <th scope="col">Folio</th>
              <th scope="col">Recepción</th>
              <th scope="col">Cliente</th>
              <th scope="col">Equipo</th>
              <th scope="col">Servicio</th>
              <th scope="col">Estado</th>
              <th scope="col">Entrega</th>
              {action_th}
            </tr>
          </thead>
          <tbody>{order_rows}</tbody>
        </table>
      </div>

      <h3 id="tabla-ingresos-title">Ingresos registrados</h3>
      <div class="table-wrap" role="region" aria-labelledby="tabla-ingresos-title" tabindex="0">
        <table>
          <caption>Pagos vinculados a órdenes de servicio (solo parcial y pagado suman a ingresos cobrados)</caption>
          <thead>
            <tr>
              <th scope="col">Folio</th>
              <th scope="col">Fecha cobro</th>
              <th scope="col">Orden y cliente</th>
              <th scope="col">Servicio</th>
              <th scope="col">Monto</th>
              <th scope="col">Estado de pago</th>
              {action_th}
            </tr>
          </thead>
          <tbody>{pay_rows}</tbody>
        </table>
      </div>
    </section>
    """
    if user.can_write:
        return fragment
    # El rol viewer no debe recibir expedientes ni siquiera ocultos en HTML.
    marker = '    <section aria-labelledby="expedientes-title">'
    if marker not in fragment:
        raise RuntimeError("Sección de expedientes no localizada para aislamiento del rol viewer.")
    return fragment.split(marker, 1)[0] + """
    <section aria-labelledby="consulta-privada-title">
      <h2 id="consulta-privada-title">Consulta de indicadores agregados</h2>
      <p>Los expedientes, nombres y contactos de clientes solo están disponibles para administradores.</p>
    </section>
    """


def render_commercial_panel(
    conn: sqlite3.Connection,
    *,
    user: AuthenticatedUser,
    csrf_token: str,
    date_from: str | None = None,
    date_to: str | None = None,
    service_slug: str | None = None,
    periodo: str | None = None,
    action_base: str = "/comercial",
    ok_code: str | None = None,
    error_info: dict[str, str] | None = None,
    form_values: dict[str, str] | None = None,
    edit_targets: dict[str, int] | None = None,
    web_summary: dict[str, int] | None = None,
) -> str:
    """Documento HTML5 SSR completo 100% accesible WCAG 2.2 AA para stats.novotec.mx."""
    fragment = render_commercial_section_fragment(
        conn,
        user=user,
        csrf_token=csrf_token,
        date_from=date_from,
        date_to=date_to,
        service_slug=service_slug,
        action_base=action_base,
        ok_code=ok_code,
        error_info=error_info,
        form_values=form_values,
        edit_targets=edit_targets,
        web_summary=web_summary,
    )
    cur_hoy = ' aria-current="page"' if periodo == "hoy" else ""
    cur_7d = ' aria-current="page"' if periodo == "7d" else ""
    cur_30d = ' aria-current="page"' if periodo == "30d" else ""
    cur_todo = ' aria-current="page"' if (not periodo or periodo == "todo") and not date_from and not date_to else ""
    base_title = "Gestión Comercial Privada e Indicadores (Fase 6) | Novotec Hermosillo"
    page_title = (
        f"Error en formulario: {base_title}"
        if (error_info and error_info.get("message"))
        else base_title
    )

    return f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="robots" content="noindex, nofollow">
  <title>{_esc(page_title)}</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      line-height: 1.55;
      color: #0b1220;
      background: #ffffff;
      margin: 0;
      padding: 1.25rem;
      max-width: 1200px;
      margin-inline: auto;
    }}
    .skip-link {{
      position: absolute;
      left: -9999px;
      top: 0.5rem;
    }}
    .skip-link:focus {{
      position: static;
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0.6rem 1.1rem;
      background: #0b1220;
      color: #ffffff;
      font-weight: 700;
      text-decoration: underline;
      margin-bottom: 1rem;
    }}
    a:focus, button:focus, input:focus, select:focus, textarea:focus,
    .table-wrap:focus, main:focus {{
      outline: 3px solid #1d4ed8;
      outline-offset: 2px;
    }}
    main:focus {{ outline: none; }}
    header {{
      border-bottom: 2px solid #0b1220;
      padding-bottom: 1rem;
      margin-bottom: 1.5rem;
    }}
    h1 {{ font-size: clamp(1.5rem, 3vw, 2rem); margin: 0 0 0.5rem 0; color: #0b1220; }}
    h2 {{ font-size: clamp(1.25rem, 2.4vw, 1.55rem); margin: 2rem 0 0.75rem 0; color: #0b1220; }}
    h3 {{ font-size: 1.12rem; margin: 1.25rem 0 0.6rem 0; color: #0b1220; }}
    .period-nav {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-top: 0.85rem;
    }}
    .period-nav a {{
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0.45rem 0.9rem;
      border: 2px solid #0b1220;
      border-radius: 6px;
      color: #0b1220;
      background: #ffffff;
      text-decoration: none;
      font-weight: 700;
    }}
    .period-nav a[aria-current="page"] {{
      background: #0b1220;
      color: #ffffff;
    }}
    .note {{
      border-left: 4px solid #0b1220;
      padding: 0.85rem 1rem;
      background: #f1f5f9;
      color: #0b1220;
      margin: 0.85rem 0 1.25rem 0;
    }}
    .alert-banner {{
      border: 2px solid #991b1b;
      background: #fef2f2;
      color: #7f1d1d;
      padding: 1rem 1.25rem;
      border-radius: 8px;
      margin: 1rem 0 1.5rem 0;
    }}
    .alert-banner h2 {{ margin: 0 0 0.4rem 0; color: #7f1d1d; font-size: 1.2rem; }}
    .alert-banner p {{ margin: 0; }}
    .alert-jump-link {{
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0.35rem 0.75rem;
      margin-left: 0.35rem;
      color: #7f1d1d;
      font-weight: 700;
      text-decoration: underline;
    }}
    .status-banner {{
      border: 2px solid #065f46;
      background: #ecfdf5;
      color: #064e3b;
      padding: 1rem 1.25rem;
      border-radius: 8px;
      margin: 1rem 0 1.5rem 0;
    }}
    .status-banner p {{ margin: 0; }}
    .filter-form {{
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 1rem;
      background: #f8fafc;
    }}
    .filter-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 1rem;
      align-items: end;
    }}
    .filter-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
    }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 1rem;
      margin: 1rem 0 1.75rem 0;
    }}
    .card {{
      border: 2px solid #0b1220;
      border-radius: 8px;
      padding: 0.95rem 1rem;
      background: #ffffff;
    }}
    .card dt {{ font-weight: 700; color: #1e293b; margin-bottom: 0.35rem; font-size: 0.95rem; }}
    .card dd {{ margin: 0; font-size: 1.35rem; font-weight: 800; color: #0b1220; }}
    .forms-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 460px), 1fr));
      gap: 1.5rem;
      margin-top: 1rem;
    }}
    .panel-form {{
      border: 2px solid #1e293b;
      border-radius: 8px;
      padding: 1.15rem;
      background: #ffffff;
    }}
    .panel-form h3 {{ margin-top: 0; border-bottom: 1px solid #cbd5e1; padding-bottom: 0.5rem; }}
    .field {{ margin-bottom: 0.9rem; }}
    .field label {{
      display: block;
      font-weight: 700;
      color: #0b1220;
      margin-bottom: 0.3rem;
    }}
    .field input, .field select, .field textarea {{
      width: 100%;
      min-height: 44px;
      padding: 0.55rem 0.7rem;
      font-size: 1rem;
      font-family: inherit;
      color: #0b1220;
      background: #ffffff;
      border: 2px solid #334155;
      border-radius: 6px;
    }}
    .field input[aria-invalid="true"],
    .field select[aria-invalid="true"],
    .field textarea[aria-invalid="true"] {{
      border-color: #991b1b;
      background: #fef2f2;
    }}
    .field input:disabled,
    .field select:disabled,
    .field textarea:disabled {{
      background: #f1f5f9;
      color: #1e293b;
      border-color: #64748b;
      cursor: not-allowed;
    }}
    .field-help {{
      display: block;
      font-size: 0.86rem;
      color: #1e293b;
      margin-top: 0.25rem;
    }}
    .field-error {{
      display: block;
      font-size: 0.9rem;
      font-weight: 700;
      color: #7f1d1d;
      margin-top: 0.3rem;
    }}
    .btn-primary, .btn-secondary {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 44px;
      padding: 0.55rem 1.1rem;
      font-size: 1rem;
      font-weight: 700;
      border-radius: 6px;
      cursor: pointer;
      text-decoration: none;
    }}
    .btn-primary {{
      background: #0b1220;
      color: #ffffff;
      border: 2px solid #0b1220;
    }}
    .btn-secondary {{
      background: #ffffff;
      color: #0b1220;
      border: 2px solid #0b1220;
    }}
    .table-wrap {{
      overflow-x: auto;
      margin: 0.65rem 0 1.75rem 0;
      border: 1px solid #334155;
      border-radius: 6px;
    }}
    table {{ width: 100%; border-collapse: collapse; margin: 0; }}
    caption {{
      text-align: left;
      font-weight: 700;
      padding: 0.65rem 0.75rem;
      background: #f8fafc;
      color: #0b1220;
      border-bottom: 1px solid #334155;
    }}
    th, td {{
      border: 1px solid #475569;
      padding: 0.55rem 0.7rem;
      text-align: left;
      vertical-align: middle;
    }}
    thead th {{ background: #e2e8f0; color: #0b1220; }}
    tbody th[scope="row"] {{ background: #f8fafc; font-weight: 700; }}
    .table-action {{
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      padding: 0.35rem 0.65rem;
      color: #0f296b;
      font-weight: 700;
      text-decoration: underline;
    }}
    footer {{
      margin-top: 2.5rem;
      padding-top: 1rem;
      border-top: 1px solid #cbd5e1;
      font-size: 0.9rem;
      color: #1e293b;
    }}
  </style>
</head>
<body>
  <a href="#contenido" class="skip-link">Saltar al contenido principal</a>
  <header>
    <h1>Panel Comercial Privado e Indicadores — Novotec Hermosillo</h1>
    <p>Sesión autenticada: <strong>{_esc(user.username)}</strong> (rol: <strong>{_esc(user.role)}</strong>) · Almacenamiento privado independiente de eventos web.</p>
    <nav class="period-nav" aria-label="Atajos de periodo">
      <a href="{_esc(action_base)}?periodo=hoy"{cur_hoy}>Hoy</a>
      <a href="{_esc(action_base)}?periodo=7d"{cur_7d}>Últimos 7 días</a>
      <a href="{_esc(action_base)}?periodo=30d"{cur_30d}>Últimos 30 días</a>
      <a href="{_esc(action_base)}?periodo=todo"{cur_todo}>Histórico completo</a>
    </nav>
  </header>
  <main id="contenido" tabindex="-1">
    {fragment}
  </main>
  <footer>
    <p>Novotec Hermosillo · Sistema privado de gestión comercial Fase 6 · Acceso restringido (noindex, no-store).</p>
  </footer>
</body>
</html>"""


_FORM_FIELD_ID_MAP: dict[tuple[str, str], str] = {
    ("prospect", "full_name"): "pros-full_name",
    ("prospect", "contact"): "pros-contact",
    ("prospect", "service_slug"): "pros-service_slug",
    ("prospect", "contact_date"): "pros-contact_date",
    ("prospect", "origin"): "pros-origin",
    ("prospect", "status"): "pros-status",
    ("prospect", "notes"): "pros-notes",
    ("quote", "prospect_id"): "cot-prospect_id",
    ("quote", "diagnosis"): "cot-diagnosis",
    ("quote", "concept"): "cot-concept",
    ("quote", "amount_mxn"): "cot-amount_mxn",
    ("quote", "quote_date"): "cot-quote_date",
    ("quote", "acceptance_status"): "cot-acceptance_status",
    ("order", "prospect_id"): "ord-prospect_id",
    ("order", "quote_id"): "ord-quote_id",
    ("order", "service_slug"): "ord-service_slug",
    ("order", "equipment"): "ord-equipment",
    ("order", "reported_issue"): "ord-reported_issue",
    ("order", "technical_diagnosis"): "ord-technical_diagnosis",
    ("order", "work_performed"): "ord-work_performed",
    ("order", "received_date"): "ord-received_date",
    ("order", "status"): "ord-status",
    ("order", "delivered_date"): "ord-delivered_date",
    ("order", "order_code"): "ord-equipment",
    ("payment", "service_order_id"): "ing-service_order_id",
    ("payment", "amount_mxn"): "ing-amount_mxn",
    ("payment", "payment_date"): "ing-payment_date",
    ("payment", "payment_status"): "ing-payment_status",
    ("payment", "notes"): "ing-notes",
}

_DEFAULT_FORM_FIRST_FIELD: dict[str, str] = {
    "prospect": "pros-full_name",
    "quote": "cot-prospect_id",
    "order": "ord-prospect_id",
    "payment": "ing-service_order_id",
}


def _resolve_period_dates(periodo: str | None, date_from: str | None, date_to: str | None) -> tuple[str | None, str | None]:
    if date_from or date_to or not periodo or periodo == "todo":
        return date_from, date_to
    import datetime as _dt

    today_d = _dt.datetime.now(get_hermosillo_tz()).date()
    if periodo == "hoy":
        iso = today_d.isoformat()
        return iso, iso
    if periodo == "7d":
        return (today_d - _dt.timedelta(days=6)).isoformat(), today_d.isoformat()
    if periodo == "30d":
        return (today_d - _dt.timedelta(days=29)).isoformat(), today_d.isoformat()
    return date_from, date_to


def make_commercial_handler(
    db_path: str | Path,
    *,
    auth_config: PanelAuthConfig,
    seo_db_path: str | Path | None = None,
    request_limiter: SlidingWindowRateLimiter | None = None,
    auth_failure_limiter: SlidingWindowRateLimiter | None = None,
):
    comm_db = Path(db_path)
    # Inicializar/validar base comercial al arrancar
    with contextlib.closing(open_commercial_db(comm_db)) as _init_conn:
        pass

    opt_seo_db = Path(seo_db_path) if seo_db_path else None
    req_lim = request_limiter or SlidingWindowRateLimiter(limit=180, window_seconds=60)
    fail_lim = auth_failure_limiter or SlidingWindowRateLimiter(limit=15, window_seconds=60)

    class CommercialHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _client_key(self) -> str:
            real_ip = self.headers.get("X-Real-IP", "").strip()
            if real_ip:
                return real_ip[:64]
            xff = self.headers.get("X-Forwarded-For", "").split(",")[0].strip()
            if xff:
                return xff[:64]
            return str(self.client_address[0])

        def _wants_json(self) -> bool:
            accept = self.headers.get("Accept", "").lower()
            ctype = self.headers.get("Content-Type", "").lower()
            return "application/json" in accept or "application/json" in ctype

        def _apply_security_headers(self, extra: dict[str, str] | None = None) -> None:
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            if extra:
                for k, v in extra.items():
                    self.send_header(k, v)

        def _send_bytes(
            self,
            status: int,
            body: bytes,
            content_type: str,
            *,
            send_body: bool = True,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self._apply_security_headers(extra_headers)
            self.end_headers()
            if send_body:
                self.wfile.write(body)

        def _send_json(
            self,
            status: int,
            payload: dict[str, Any],
            *,
            send_body: bool = True,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(
                status,
                raw,
                "application/json; charset=utf-8",
                send_body=send_body,
                extra_headers=extra_headers,
            )

        def _send_html(self, status: int, doc: str, *, send_body: bool = True) -> None:
            self._send_bytes(
                status,
                doc.encode("utf-8"),
                "text/html; charset=utf-8",
                send_body=send_body,
            )

        def _authenticate(self, *, send_body: bool = True, drain_on_fail: bool = False) -> AuthenticatedUser | None:
            client_key = self._client_key()
            if not req_lim.allow(f"req:{client_key}"):
                if drain_on_fail:
                    self._drain_bounded_body()
                self._send_json(
                    429,
                    {"error": "rate_limited", "message": "Demasiadas solicitudes. Intenta más tarde."},
                    send_body=send_body,
                    extra_headers={"Retry-After": "60"},
                )
                return None

            user = auth_config.authenticate_basic_header(self.headers.get("Authorization", ""))
            if user is None:
                if drain_on_fail:
                    self._drain_bounded_body()
                if not fail_lim.allow(f"authfail:{client_key}"):
                    self._send_json(
                        429,
                        {"error": "rate_limited", "message": "Demasiados intentos fallidos de autenticación."},
                        send_body=send_body,
                        extra_headers={"Retry-After": "60"},
                    )
                    return None
                self._send_bytes(
                    401,
                    "Autenticación requerida para acceder al panel comercial privado.".encode("utf-8"),
                    "text/plain; charset=utf-8",
                    send_body=send_body,
                    extra_headers={"WWW-Authenticate": 'Basic realm="Novotec Panel Comercial"'},
                )
                return None
            return user

        def _handle_get_or_head(self, *, send_body: bool) -> None:
            parsed = urlparse(self.path)
            path = parsed.path.rstrip("/") or "/"

            if path == "/health":
                self._send_json(200, {"ok": True}, send_body=send_body)
                return
            if path == "/robots.txt":
                self._send_bytes(
                    200,
                    b"User-agent: *\nDisallow: /\n",
                    "text/plain; charset=utf-8",
                    send_body=send_body,
                )
                return

            user = self._authenticate(send_body=send_body)
            if user is None:
                return

            qs = parse_qs(parsed.query, keep_blank_values=False)
            periodo = qs.get("periodo", [None])[0]
            raw_from = qs.get("desde", [None])[0]
            raw_to = qs.get("hasta", [None])[0]
            raw_service = qs.get("servicio", [None])[0]
            ok_code = qs.get("ok", [None])[0]
            eff_from, eff_to = _resolve_period_dates(periodo, raw_from, raw_to)

            if path == "/api/comercial/indicators":
                with contextlib.closing(open_commercial_db(comm_db, auto_migrate=False)) as conn:
                    try:
                        data = get_commercial_indicators(
                            conn, date_from=eff_from, date_to=eff_to, service_slug=raw_service
                        )
                    except ValidationError as exc:
                        self._send_json(
                            400,
                            {"error": "validation_error", "field": exc.field, "message": str(exc)},
                            send_body=send_body,
                        )
                        return
                self._send_json(200, data, send_body=send_body)
                return

            if path in ("/", "/comercial"):
                edit_targets: dict[str, int] = {}
                for q_param, t_key in (
                    ("editar_prospecto", "prospect"),
                    ("editar_cotizacion", "quote"),
                    ("editar_orden", "order"),
                    ("editar_ingreso", "payment"),
                ):
                    raw_id = qs.get(q_param, [""])[0]
                    if raw_id.isdigit():
                        edit_targets[t_key] = int(raw_id)

                csrf = generate_csrf_token(auth_config.csrf_secret, user.username)
                with contextlib.closing(open_commercial_db(comm_db, auto_migrate=False)) as conn:
                    error_info: dict[str, str] | None = None
                    try:
                        web_sum = _read_optional_web_summary(opt_seo_db, eff_from, eff_to)
                        doc = render_commercial_panel(
                            conn,
                            user=user,
                            csrf_token=csrf,
                            date_from=eff_from,
                            date_to=eff_to,
                            service_slug=raw_service,
                            periodo=periodo,
                            action_base="/comercial",
                            ok_code=ok_code,
                            edit_targets=edit_targets,
                            web_summary=web_sum,
                        )
                        status_code = 200
                    except ValidationError as exc:
                        fld_map = {
                            "date_from": "filtro-desde",
                            "date_to": "filtro-hasta",
                            "service_slug": "filtro-servicio",
                        }
                        error_info = {
                            "form": "filter",
                            "field_id": fld_map.get(exc.field or "", "filtro-desde"),
                            "message": str(exc),
                        }
                        doc = render_commercial_panel(
                            conn,
                            user=user,
                            csrf_token=csrf,
                            action_base="/comercial",
                            error_info=error_info,
                        )
                        status_code = 400
                self._send_html(status_code, doc, send_body=send_body)
                return

            self._send_json(404, {"error": "not_found"}, send_body=send_body)

        def do_GET(self) -> None:
            self._handle_get_or_head(send_body=True)

        def do_HEAD(self) -> None:
            self._handle_get_or_head(send_body=False)

        def _parse_post_body(self) -> tuple[dict[str, str], bool] | None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "invalid_content_length"})
                return None
            if length <= 0 or length > 65536:
                self._send_json(400, {"error": "invalid_content_length"})
                return None
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            ctype = self.headers.get("Content-Type", "").lower()
            if "application/json" in ctype:
                try:
                    parsed_json = json.loads(raw)
                    if not isinstance(parsed_json, dict):
                        raise ValueError("JSON root must be object")
                except Exception:
                    self._send_json(400, {"error": "malformed_json"})
                    return None
                flat = {str(k): ("" if v is None else str(v)) for k, v in parsed_json.items()}
                return flat, True
            parsed_form = parse_qs(raw, keep_blank_values=True)
            flat_form = {k: (vals[0] if vals else "") for k, vals in parsed_form.items()}
            return flat_form, False

        def _drain_bounded_body(self) -> None:
            """Drena cuerpos pequeños (<= 64 KiB) antes de respuestas de rechazo temprano para evitar TCP RST."""
            with contextlib.suppress(Exception):
                length = int(self.headers.get("Content-Length", "0"))
                if 0 < length <= 65536:
                    _ = self.rfile.read(length)

        def do_POST(self) -> None:
            user = self._authenticate(send_body=True, drain_on_fail=True)
            if user is None:
                return

            if not user.can_write:
                self._drain_bounded_body()
                self._send_json(
                    403,
                    {
                        "error": "forbidden_role",
                        "message": "Permiso denegado: tu rol de solo lectura no tiene autorización para modificar registros.",
                    },
                )
                return

            if not verify_same_origin_headers(
                self.headers.get("Host", ""),
                self.headers.get("Origin", ""),
                self.headers.get("Referer", ""),
                self.headers.get("Sec-Fetch-Site", ""),
                self.headers.get("X-Forwarded-Proto", ""),
            ):
                self._drain_bounded_body()
                self._send_json(
                    403,
                    {
                        "error": "csrf_origin_mismatch",
                        "message": "Solicitud rechazada por validación de origen anti-CSRF.",
                    },
                )
                return

            parsed_body = self._parse_post_body()
            if parsed_body is None:
                return
            data, is_json = parsed_body
            wants_json = is_json or self._wants_json()

            csrf_token = self.headers.get("X-CSRF-Token", "") or data.get("csrf_token", "")
            if not verify_csrf_token(auth_config.csrf_secret, user.username, csrf_token):
                self._send_json(
                    403,
                    {
                        "error": "invalid_csrf_token",
                        "message": "Token de seguridad anti-CSRF ausente, inválido o expirado.",
                    },
                )
                return

            parsed_url = urlparse(self.path)
            route_path = parsed_url.path.rstrip("/")
            route_map = {
                "/comercial/prospectos": "prospect",
                "/comercial/cotizaciones": "quote",
                "/comercial/ordenes": "order",
                "/comercial/ingresos": "payment",
            }
            form_kind = route_map.get(route_path)
            if not form_kind:
                self._send_json(404, {"error": "not_found"})
                return

            f_desde, f_hasta, f_servicio = _extract_safe_filters(data, parsed_url.query)

            with contextlib.closing(open_commercial_db(comm_db, auto_migrate=False)) as conn:
                try:
                    record, ok_code, is_created = self._dispatch_mutation(
                        conn, form_kind, data, actor=user.username
                    )
                    if wants_json:
                        self._send_json(201 if is_created else 200, {"status": ok_code, "record": record})
                        return
                    redir_params: list[tuple[str, str]] = [("ok", ok_code)]
                    if f_desde:
                        redir_params.append(("desde", f_desde))
                    if f_hasta:
                        redir_params.append(("hasta", f_hasta))
                    if f_servicio:
                        redir_params.append(("servicio", f_servicio))
                    self.send_response(303)
                    self.send_header("Location", f"/comercial?{urlencode(redir_params)}")
                    self._apply_security_headers()
                    self.end_headers()
                    return
                except SensitiveDataError as exc:
                    status = 400
                    err_code = "sensitive_data_prohibited"
                    err_field_name = exc.field or ""
                    # Jamás reflejar de vuelta en el HTML el campo que contenía datos sensibles prohibidos
                    safe_values = dict(data)
                    if err_field_name in safe_values:
                        safe_values[err_field_name] = ""
                    err_msg = str(exc)
                except ValidationError as exc:
                    status = 400
                    err_code = "validation_error"
                    err_field_name = exc.field or ""
                    safe_values = dict(data)
                    err_msg = str(exc)
                except NotFoundError as exc:
                    status = 404
                    err_code = "not_found"
                    err_field_name = ""
                    safe_values = dict(data)
                    err_msg = str(exc)
                except DuplicateRecordError as exc:
                    status = 409
                    err_code = "duplicate_record"
                    err_field_name = ""
                    safe_values = dict(data)
                    err_msg = str(exc)

                if wants_json:
                    self._send_json(
                        status,
                        {"error": err_code, "field": err_field_name or None, "message": err_msg},
                    )
                    return

                post_edit_targets: dict[str, int] = {}
                for id_field, target_key in (
                    ("prospect_id", "prospect"),
                    ("quote_id", "quote"),
                    ("order_id", "order"),
                    ("payment_id", "payment"),
                ):
                    if form_kind == target_key:
                        raw_eid = data.get(id_field, "").strip()
                        if raw_eid.isdigit():
                            post_edit_targets[target_key] = int(raw_eid)

                safe_values.pop("csrf_token", None)
                html_field_id = _FORM_FIELD_ID_MAP.get(
                    (form_kind, err_field_name), _DEFAULT_FORM_FIRST_FIELD[form_kind]
                )
                fresh_csrf = generate_csrf_token(auth_config.csrf_secret, user.username)
                web_sum = _read_optional_web_summary(opt_seo_db, f_desde, f_hasta)
                doc = render_commercial_panel(
                    conn,
                    user=user,
                    csrf_token=fresh_csrf,
                    date_from=f_desde,
                    date_to=f_hasta,
                    service_slug=f_servicio,
                    action_base="/comercial",
                    error_info={
                        "form": form_kind,
                        "field_id": html_field_id,
                        "message": err_msg,
                    },
                    form_values=safe_values,
                    edit_targets=post_edit_targets,
                    web_summary=web_sum,
                )
                self._send_html(status, doc)

        def _dispatch_mutation(
            self,
            conn: sqlite3.Connection,
            form_kind: str,
            data: dict[str, str],
            *,
            actor: str,
        ) -> tuple[dict[str, Any], str, bool]:
            if form_kind == "prospect":
                pid = data.get("prospect_id", "").strip()
                if pid:
                    if not pid.isdigit():
                        raise ValidationError("Identificador de prospecto inválido.", field="full_name")
                    rec = update_prospect(
                        conn,
                        int(pid),
                        full_name=data.get("full_name", ""),
                        contact=data.get("contact", ""),
                        service_slug=data.get("service_slug", ""),
                        contact_date=data.get("contact_date", ""),
                        origin=data.get("origin", ""),
                        notes=data.get("notes", ""),
                        status=data.get("status", "nuevo"),
                        actor=actor,
                    )
                    return rec, "prospect_updated", False
                rec = create_prospect(
                    conn,
                    full_name=data.get("full_name", ""),
                    contact=data.get("contact", ""),
                    service_slug=data.get("service_slug", ""),
                    contact_date=data.get("contact_date", ""),
                    origin=data.get("origin", ""),
                    notes=data.get("notes", ""),
                    status=data.get("status", "nuevo"),
                    actor=actor,
                )
                return rec, "prospect_created", True

            if form_kind == "quote":
                qid = data.get("quote_id", "").strip()
                raw_pid = data.get("prospect_id", "").strip()
                if not qid and not raw_pid.isdigit():
                    raise ValidationError("Selecciona un prospecto válido para la cotización.", field="prospect_id")
                if qid:
                    if not qid.isdigit():
                        raise ValidationError("Identificador de cotización inválido.", field="prospect_id")
                    rec = update_quote(
                        conn,
                        int(qid),
                        diagnosis=data.get("diagnosis", ""),
                        concept=data.get("concept", ""),
                        amount_mxn=data.get("amount_mxn", ""),
                        quote_date=data.get("quote_date", ""),
                        acceptance_status=data.get("acceptance_status", "pendiente"),
                        actor=actor,
                    )
                    return rec, "quote_updated", False
                rec = create_quote(
                    conn,
                    prospect_id=int(raw_pid),
                    diagnosis=data.get("diagnosis", ""),
                    concept=data.get("concept", ""),
                    amount_mxn=data.get("amount_mxn", ""),
                    quote_date=data.get("quote_date", ""),
                    acceptance_status=data.get("acceptance_status", "pendiente"),
                    actor=actor,
                )
                return rec, "quote_created", True

            if form_kind == "order":
                oid = data.get("order_id", "").strip()
                raw_pid = data.get("prospect_id", "").strip()
                if not oid and not raw_pid.isdigit():
                    raise ValidationError("Selecciona un prospecto válido para la orden de servicio.", field="prospect_id")
                raw_qid = data.get("quote_id", "").strip()
                parsed_qid: int | None = None
                if raw_qid:
                    if not raw_qid.isdigit():
                        raise ValidationError("Identificador de cotización inválido.", field="quote_id")
                    parsed_qid = int(raw_qid)
                if oid:
                    if not oid.isdigit():
                        raise ValidationError("Identificador de orden inválido.", field="equipment")
                    rec = update_service_order(
                        conn,
                        int(oid),
                        quote_id=parsed_qid,
                        service_slug=data.get("service_slug") or None,
                        equipment=data.get("equipment", ""),
                        reported_issue=data.get("reported_issue", ""),
                        technical_diagnosis=data.get("technical_diagnosis", ""),
                        work_performed=data.get("work_performed", ""),
                        received_date=data.get("received_date") or None,
                        status=data.get("status", "en_proceso"),
                        delivered_date=data.get("delivered_date", ""),
                        actor=actor,
                    )
                    return rec, "order_updated", False
                rec = create_service_order(
                    conn,
                    prospect_id=int(raw_pid),
                    quote_id=parsed_qid,
                    service_slug=data.get("service_slug") or None,
                    equipment=data.get("equipment", ""),
                    reported_issue=data.get("reported_issue", ""),
                    technical_diagnosis=data.get("technical_diagnosis", ""),
                    work_performed=data.get("work_performed", ""),
                    received_date=data.get("received_date", ""),
                    status=data.get("status", "en_proceso"),
                    delivered_date=data.get("delivered_date") or None,
                    order_code=data.get("order_code") or None,
                    actor=actor,
                )
                return rec, "order_created", True

            # form_kind == "payment"
            pay_id = data.get("payment_id", "").strip()
            raw_oid = data.get("service_order_id", "").strip()
            if not pay_id and not raw_oid.isdigit():
                raise ValidationError("Selecciona una orden de servicio válida para el ingreso.", field="service_order_id")
            if pay_id:
                if not pay_id.isdigit():
                    raise ValidationError("Identificador de ingreso inválido.", field="amount_mxn")
                rec = update_payment(
                    conn,
                    int(pay_id),
                    amount_mxn=data.get("amount_mxn", ""),
                    payment_date=data.get("payment_date", ""),
                    payment_status=data.get("payment_status", "pagado"),
                    notes=data.get("notes", ""),
                    actor=actor,
                )
                return rec, "payment_updated", False
            rec = create_payment(
                conn,
                service_order_id=int(raw_oid),
                amount_mxn=data.get("amount_mxn", ""),
                payment_date=data.get("payment_date", ""),
                payment_status=data.get("payment_status", "pagado"),
                notes=data.get("notes", ""),
                actor=actor,
            )
            return rec, "payment_created", True

        def do_PUT(self) -> None:
            self._send_json(405, {"error": "method_not_allowed"}, extra_headers={"Allow": "GET, HEAD, POST"})

        def do_DELETE(self) -> None:
            self._send_json(405, {"error": "method_not_allowed"}, extra_headers={"Allow": "GET, HEAD, POST"})

        def do_PATCH(self) -> None:
            self._send_json(405, {"error": "method_not_allowed"}, extra_headers={"Allow": "GET, HEAD, POST"})

    return CommercialHandler


def create_commercial_server(
    db_path: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8075,
    auth_config: PanelAuthConfig | None = None,
    env_file: str | Path | None = None,
    seo_db_path: str | Path | None = None,
    request_limiter: SlidingWindowRateLimiter | None = None,
    auth_failure_limiter: SlidingWindowRateLimiter | None = None,
) -> ThreadingHTTPServer:
    resolved_auth = auth_config or PanelAuthConfig.from_env_and_file(env_file)
    handler_cls = make_commercial_handler(
        db_path,
        auth_config=resolved_auth,
        seo_db_path=seo_db_path,
        request_limiter=request_limiter,
        auth_failure_limiter=auth_failure_limiter,
    )
    return ThreadingHTTPServer((host, int(port)), handler_cls)
