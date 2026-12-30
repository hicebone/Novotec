"""Interfaz de línea de comandos (CLI) para gestión privada de Fase 6 (Novotec Hermosillo).

Comandos soportados:
  - init
  - migrate-up
  - migrate-down
  - backup
  - restore
  - indicators
  - serve (enlazado por defecto a 127.0.0.1)
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

from .indicators import get_commercial_indicators
from .server import PanelAuthConfig, create_commercial_server
from .storage import (
    CommercialRegistryError,
    create_backup,
    get_current_schema_version,
    migrate_down,
    migrate_up,
    open_commercial_db,
    restore_backup,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="novotec_comercial",
        description="CLI privado de gestión comercial Fase 6 para Novotec Hermosillo.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Inicializa y migra la base SQLite comercial dedicada.")
    p_init.add_argument("--db", required=True, help="Ruta del archivo novotec_commercial.db")

    p_up = sub.add_parser("migrate-up", help="Aplica migraciones pendientes hasta la versión indicada.")
    p_up.add_argument("--db", required=True, help="Ruta del archivo novotec_commercial.db")
    p_up.add_argument("--to", type=int, default=None, help="Versión destino opcional")

    p_down = sub.add_parser("migrate-down", help="Revierte migraciones de forma transaccional.")
    p_down.add_argument("--db", required=True, help="Ruta del archivo novotec_commercial.db")
    p_down.add_argument("--to", type=int, required=True, help="Versión destino (>= 0)")

    p_bkp = sub.add_parser("backup", help="Crea respaldo consistente con verificación SHA-256 e integrity_check.")
    p_bkp.add_argument("--db", required=True, help="Ruta de la base comercial origen")
    p_bkp.add_argument("--out-dir", required=True, help="Directorio de salida para respaldos")

    p_res = sub.add_parser("restore", help="Restaura un respaldo verificado sobre la ruta destino.")
    p_res.add_argument("--backup", required=True, help="Ruta del archivo .db de respaldo")
    p_res.add_argument("--target-db", required=True, help="Ruta destino de novotec_commercial.db")

    p_ind = sub.add_parser("indicators", help="Imprime en JSON los 9 indicadores comerciales filtrados.")
    p_ind.add_argument("--db", required=True, help="Ruta del archivo novotec_commercial.db")
    p_ind.add_argument("--desde", default=None, help="Fecha inicial AAAA-MM-DD")
    p_ind.add_argument("--hasta", default=None, help="Fecha final AAAA-MM-DD")
    p_ind.add_argument("--servicio", default=None, help="Slug oficial de servicio")

    p_srv = sub.add_parser("serve", help="Inicia el servidor HTTP privado del panel comercial (127.0.0.1).")
    p_srv.add_argument("--db", required=True, help="Ruta del archivo novotec_commercial.db")
    p_srv.add_argument("--host", default="127.0.0.1", help="Interfaz local de escucha (por defecto 127.0.0.1)")
    p_srv.add_argument("--port", type=int, default=8075, help="Puerto TCP local (0 para puerto libre)")
    p_srv.add_argument("--env-file", default=None, help="Ruta opcional a stats_panel.env")
    p_srv.add_argument("--seo-db", default=None, help="Ruta opcional de solo lectura a novotec_seo.db")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            with contextlib.closing(open_commercial_db(args.db, auto_migrate=True)) as conn:
                ver = get_current_schema_version(conn)
            print(json.dumps({"ok": True, "db": str(Path(args.db)), "schema_version": ver}, ensure_ascii=False))
            return 0

        if args.command == "migrate-up":
            with contextlib.closing(open_commercial_db(args.db, auto_migrate=False)) as conn:
                ver = migrate_up(conn, target_version=args.to)
            print(json.dumps({"ok": True, "schema_version": ver}, ensure_ascii=False))
            return 0

        if args.command == "migrate-down":
            with contextlib.closing(open_commercial_db(args.db, auto_migrate=False)) as conn:
                ver = migrate_down(conn, target_version=args.to)
            print(json.dumps({"ok": True, "schema_version": ver}, ensure_ascii=False))
            return 0

        if args.command == "backup":
            info = create_backup(args.db, args.out_dir)
            print(
                json.dumps(
                    {
                        "ok": True,
                        "backup_path": str(info["backup_path"]),
                        "sha256_path": str(info["sha256_path"]),
                        "sha256": info["sha256"],
                        "size_bytes": info["size_bytes"],
                    },
                    ensure_ascii=False,
                )
            )
            return 0

        if args.command == "restore":
            info = restore_backup(args.backup, args.target_db)
            print(
                json.dumps(
                    {
                        "ok": True,
                        "restored_path": str(info["restored_path"]),
                        "sha256": info["sha256"],
                        "sha256_verified": info["sha256_verified"],
                        "pre_restore_backup": str(info["pre_restore_backup"]) if info["pre_restore_backup"] else None,
                    },
                    ensure_ascii=False,
                )
            )
            return 0

        if args.command == "indicators":
            with contextlib.closing(open_commercial_db(args.db, auto_migrate=False)) as conn:
                data = get_commercial_indicators(
                    conn,
                    date_from=args.desde,
                    date_to=args.hasta,
                    service_slug=args.servicio,
                )
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return 0

        if args.command == "serve":
            if args.host not in ("127.0.0.1", "localhost", "::1"):
                print(
                    "Error de seguridad: el servidor comercial debe enlazarse exclusivamente a 127.0.0.1/localhost.",
                    file=sys.stderr,
                )
                return 2
            auth_cfg = PanelAuthConfig.from_env_and_file(args.env_file)
            if not auth_cfg.admin_pass:
                print(
                    "Error de seguridad: PANEL_PASS no está configurado en el entorno ni en --env-file.",
                    file=sys.stderr,
                )
                return 2
            server = create_commercial_server(
                args.db,
                host=args.host,
                port=args.port,
                auth_config=auth_cfg,
                seo_db_path=args.seo_db,
            )
            bound_host, bound_port = server.server_address[:2]
            print(
                json.dumps(
                    {
                        "status": "listening",
                        "host": bound_host,
                        "port": bound_port,
                        "url": f"http://{bound_host}:{bound_port}/comercial",
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
            return 0

    except CommercialRegistryError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
