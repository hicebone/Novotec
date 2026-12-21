#!/usr/bin/env python3
"""Registro privado de oportunidades Novotec. Prototipo local, NO servidor web.

SQLite independiente: nunca abre ni modifica la base histórica de telemetría.
Sin nombres, teléfonos, correos ni contenido de conversaciones.
"""
import argparse
import csv
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

STATES = ("nuevo", "contactado", "cotizado", "ganado", "perdido")
SOURCES = ("whatsapp", "telefono", "formulario", "google_business", "referido", "otro")
TRANSITIONS = {
    "nuevo": {"contactado", "perdido"},
    "contactado": {"cotizado", "perdido"},
    "cotizado": {"ganado", "perdido"},
    "ganado": set(),
    "perdido": set(),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS commercial_registry_identity (
 id INTEGER PRIMARY KEY CHECK(id=1), marker TEXT NOT NULL
);
INSERT OR IGNORE INTO commercial_registry_identity (id, marker)
VALUES (1,'NOVOTEC_COMMERCIAL_REGISTRY_V1');
CREATE TABLE IF NOT EXISTS opportunities (
 id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 origin TEXT NOT NULL CHECK(origin IN ('whatsapp','telefono','formulario','google_business','referido','otro')),
 service TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('nuevo','contactado','cotizado','ganado','perdido')),
 quoted_cents INTEGER NOT NULL DEFAULT 0 CHECK(quoted_cents>=0),
 paid_cents INTEGER NOT NULL DEFAULT 0 CHECK(paid_cents>=0),
 CHECK(paid_cents <= quoted_cents)
);
CREATE TABLE IF NOT EXISTS opportunity_audit (
 audit_id INTEGER PRIMARY KEY AUTOINCREMENT, opportunity_id TEXT NOT NULL,
 at TEXT NOT NULL, old_status TEXT, new_status TEXT NOT NULL,
 old_quoted_cents INTEGER NOT NULL DEFAULT 0, new_quoted_cents INTEGER NOT NULL DEFAULT 0,
 old_paid_cents INTEGER NOT NULL DEFAULT 0, new_paid_cents INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_opportunities_created ON opportunities(created_at);
"""
def now():
    return datetime.now(ZoneInfo("America/Hermosillo")).isoformat(timespec="seconds")

def cents(value):
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n < 0 or n.as_tuple().exponent < -2:
            raise ValueError("Importe inválido; usar hasta dos decimales.")
        return int(n * 100)
    except InvalidOperation as e:
        raise ValueError("Importe inválido.") from e

def connect(path):
    path = Path(path).expanduser()
    if path.exists() and path.is_symlink():
        raise ValueError("Se rechaza archivo de base de datos simbólico.")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    created = not path.exists()
    if created:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    else:
        if os.name == "posix" and (path.stat().st_mode & 0o077):
            raise PermissionError("La base existente tiene permisos demasiado amplios; usar chmod 600.")
    db = sqlite3.connect(path)
    if not created:
        try:
            marker = db.execute("SELECT marker FROM commercial_registry_identity WHERE id=1").fetchone()
            if marker != ("NOVOTEC_COMMERCIAL_REGISTRY_V1",):
                raise ValueError("No es una base exclusiva del registro comercial Novotec.")
        except sqlite3.Error as e:
            db.close()
            raise ValueError("Base SQLite existente sin identificador comercial: acceso bloqueado.") from e
        except ValueError:
            db.close()
            raise
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=3000")
    db.executescript(SCHEMA)
    return db

def add(db, origin, service):
    if origin not in SOURCES: raise ValueError("Origen inválido.")
    service = service.strip()
    if not service or len(service) > 90: raise ValueError("Servicio requerido (máximo 90 caracteres).")
    oid, timestamp = uuid.uuid4().hex, now()
    with db:
        db.execute("INSERT INTO opportunities (id,created_at,updated_at,origin,service,status) VALUES (?,?,?,?,?,?)",
                   (oid,timestamp,timestamp,origin,service,"nuevo"))
        db.execute("INSERT INTO opportunity_audit (opportunity_id,at,new_status) VALUES (?,?,?)",
                   (oid,timestamp,"nuevo"))
    return oid

def update(db, oid, status, quoted, paid):
    if status not in STATES: raise ValueError("Estado inválido.")
    with db:
        row = db.execute("SELECT status, quoted_cents, paid_cents FROM opportunities WHERE id=?", (oid,)).fetchone()
        if row is None: raise ValueError("Oportunidad inexistente.")
        old, q0, p0 = row
        if status != old and status not in TRANSITIONS[old]: raise ValueError("Transición de estado no permitida.")
        q = q0 if quoted is None else cents(quoted)
        p = p0 if paid is None else cents(paid)
        if p > q: raise ValueError("Cobro no puede superar cotización.")
        if status != "ganado" and p != 0: raise ValueError("Solo oportunidades ganadas admiten pagos.")
        if status == "ganado" and q == 0: raise ValueError("Una venta requiere cotización positiva.")
        if status != old or q != q0 or p != p0:
            ts = now()
            db.execute("UPDATE opportunities SET updated_at=?, status=?, quoted_cents=?, paid_cents=? WHERE id=?",
                       (ts,status,q,p,oid))
            db.execute("""INSERT INTO opportunity_audit
               (opportunity_id,at,old_status,new_status,old_quoted_cents,new_quoted_cents,old_paid_cents,new_paid_cents)
               VALUES (?,?,?,?,?,?,?,?)""", (oid,ts,old,status,q0,q,p0,p))

def report(db):
    rows = db.execute("SELECT status, COUNT(*), SUM(quoted_cents), SUM(paid_cents) FROM opportunities GROUP BY status").fetchall()
    result = {k: {"count":0,"quoted_mxn":"0.00","paid_mxn":"0.00"} for k in STATES}
    for state,count,q,p in rows:
        result[state] = {"count":count,"quoted_mxn":f"{q/100:.2f}","paid_mxn":f"{p/100:.2f}"}
    result["total_paid_mxn"] = f"{sum(p for _,_,_,p in rows)/100:.2f}"
    return result

def main():
    parser = argparse.ArgumentParser(description="Prototipo local de registro comercial Novotec, sin datos personales.")
    parser.add_argument("--db", required=True, help="Ruta EXCLUSIVA para base comercial nueva (NO telemetría).")
    sub = parser.add_subparsers(dest="action", required=True)
    a = sub.add_parser("add"); a.add_argument("--origin",choices=SOURCES,required=True); a.add_argument("--service",required=True)
    u = sub.add_parser("update"); u.add_argument("id"); u.add_argument("--status",choices=STATES,required=True)
    u.add_argument("--quoted");u.add_argument("--paid")
    sub.add_parser("report")
    exp = sub.add_parser("export");exp.add_argument("--output",required=True)
    args=parser.parse_args()
    try:
        with connect(args.db) as db:
            if args.action=="add": print(add(db,args.origin,args.service))
            elif args.action=="update": update(db,args.id,args.status,args.quoted,args.paid);print("Actualizado")
            elif args.action=="report": print(json.dumps(report(db),ensure_ascii=False,indent=2))
            elif args.action=="export":
                out=Path(args.output)
                if out.exists(): raise ValueError("No se sobrescribe un archivo de exportación existente.")
                with out.open("x",newline="",encoding="utf-8-sig") as f:
                    wr=csv.writer(f);wr.writerow(("id","created_at","origin","service","status","quoted_mxn","paid_mxn"))
                    for oid,ts,origin,service,status,q,p in db.execute(
                      "SELECT id,created_at,origin,service,status,quoted_cents,paid_cents FROM opportunities ORDER BY created_at"):
                        wr.writerow((oid,ts,origin,service,status,f"{q/100:.2f}",f"{p/100:.2f}"))
                if os.name=="posix":out.chmod(0o600)
                print(str(out))
    except (ValueError,PermissionError,sqlite3.Error) as e:
        print(f"Error: {e}",file=sys.stderr);sys.exit(2)

if __name__=="__main__": main()
