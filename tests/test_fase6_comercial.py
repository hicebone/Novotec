"""Suite integral de pruebas unitarias y de integración para Fase 6 (Gestión Comercial Privada).

Compatible tanto con `python -m unittest discover -s tests -p "test_*.py" -v` como con `pytest -v`.
Todas las bases SQLite se crean exclusivamente en `tempfile.TemporaryDirectory()` fuera del repositorio
y utilizan credenciales sintéticas generadas en memoria.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import http.client
import json
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import backend.novotec_comercial as nc
from backend.novotec_comercial import cli as nc_cli


def _basic_auth_header(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


class TestPrivacyGuardAndStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="novotec_f6_unit_")
        self.tmp_dir = Path(self._tmp.name)
        self.db_path = self.tmp_dir / "novotec_commercial.db"
        self.conn = nc.open_commercial_db(self.db_path)

    def tearDown(self) -> None:
        with contextlib.suppress(Exception):
            self.conn.close()
        self._tmp.cleanup()

    def test_viewer_never_receives_customer_records_in_html(self) -> None:
        """La vista agregada no debe revelar datos nominales ni siquiera con ?editar_..."""
        customer = nc.create_prospect(
            self.conn,
            full_name="PersonaPrivadaSentinela",
            contact="6625554321",
            service_slug="reparacion-de-laptops",
            contact_date="2026-12-26",
            origin="whatsapp",
            actor="prueba",
        )
        nc.create_service_order(
            self.conn,
            prospect_id=customer["id"],
            equipment="EquipoPrivadoSentinela",
            reported_issue="No enciende",
            received_date="2026-12-26",
            actor="prueba",
        )
        viewer = nc.AuthenticatedUser(username="viewer_prueba", role="viewer")
        admin = nc.AuthenticatedUser(username="admin_prueba", role="admin")
        viewer_html = nc.render_commercial_panel(
            self.conn, user=viewer, csrf_token="token_ficticio",
            edit_targets={"prospect": customer["id"]},
        )
        for private_value in (
            "PersonaPrivadaSentinela", "6625554321", "EquipoPrivadoSentinela",
        ):
            self.assertNotIn(private_value, viewer_html)
        self.assertNotIn('id="expedientes-title"', viewer_html)
        self.assertNotIn('id="form-prospecto"', viewer_html)
        self.assertIn('id="kpi-prospects"', viewer_html)
        self.assertIn('id="consulta-privada-title"', viewer_html)

        admin_html = nc.render_commercial_panel(
            self.conn, user=admin, csrf_token="token_ficticio"
        )
        self.assertIn("PersonaPrivadaSentinela", admin_html)
        self.assertIn("6625554321", admin_html)
        self.assertIn("EquipoPrivadoSentinela", admin_html)

    def test_crud_full_lifecycle_and_audit_log(self) -> None:
        prospect = nc.create_prospect(
            self.conn,
            full_name="Cliente Sintetico Prueba",
            contact="+52 662 000 0001",
            service_slug="reparacion-de-laptops",
            contact_date="2026-12-26",
            origin="whatsapp",
            notes="Equipo de prueba sin encender.",
            actor="admin_test",
        )
        self.assertTrue(prospect["prospect_code"].startswith("PROS-2026-"))
        self.assertEqual(prospect["status"], "nuevo")

        prospect_upd = nc.update_prospect(
            self.conn,
            prospect["id"],
            notes="Equipo recibido con cargador original para valoracion.",
            status="en_seguimiento",
            actor="admin_test",
        )
        self.assertEqual(prospect_upd["status"], "en_seguimiento")

        quote = nc.create_quote(
            self.conn,
            prospect_id=prospect["id"],
            diagnosis="Falso contacto en conector DC de carga",
            concept="Sustitucion de arnes de carga y limpieza interna",
            amount_mxn="780.50",
            quote_date="2026-12-26",
            acceptance_status="pendiente",
            actor="admin_test",
        )
        self.assertEqual(quote["amount_cents"], 78050)
        self.assertEqual(nc.get_prospect(self.conn, prospect["id"])["status"], "cotizado")

        quote_acc = nc.update_quote(
            self.conn,
            quote["id"],
            acceptance_status="aceptada",
            actor="admin_test",
        )
        self.assertEqual(quote_acc["acceptance_status"], "aceptada")
        self.assertEqual(nc.get_prospect(self.conn, prospect["id"])["status"], "convertido")

        # Orden en estado entregado sin fecha de entrega debe fallar con ValidationError
        with self.assertRaises(nc.ValidationError):
            nc.create_service_order(
                self.conn,
                prospect_id=prospect["id"],
                quote_id=quote["id"],
                equipment="Laptop Sintetica Serie A",
                reported_issue="No carga al conectar eliminador",
                received_date="2026-12-26",
                status="entregado",
                delivered_date=None,
            )

        order = nc.create_service_order(
            self.conn,
            prospect_id=prospect["id"],
            quote_id=quote["id"],
            equipment="Laptop Sintetica Serie A",
            reported_issue="No carga al conectar eliminador",
            technical_diagnosis="Arnes interno abierto",
            received_date="2026-12-26",
            status="en_proceso",
            actor="admin_test",
        )
        self.assertTrue(order["order_code"].startswith("OS-2026-"))

        # Fecha de entrega anterior a recepcion debe fallar
        with self.assertRaises(nc.ValidationError):
            nc.update_service_order(
                self.conn,
                order["id"],
                status="entregado",
                delivered_date="2026-12-25",
            )

        order_done = nc.update_service_order(
            self.conn,
            order["id"],
            work_performed="Cambio de arnes y prueba de carga 2 horas",
            status="entregado",
            delivered_date="2026-12-26",
            actor="admin_test",
        )
        self.assertEqual(order_done["status"], "entregado")
        self.assertEqual(order_done["delivered_date"], "2026-12-26")

        pay1 = nc.create_payment(
            self.conn,
            service_order_id=order["id"],
            amount_mxn="300.00",
            payment_date="2026-12-26",
            payment_status="parcial",
            notes="Anticipo autorizado",
            actor="admin_test",
        )
        pay2 = nc.create_payment(
            self.conn,
            service_order_id=order["id"],
            amount_mxn="480.50",
            payment_date="2026-12-26",
            payment_status="pagado",
            notes="Liquidacion contra entrega",
            actor="admin_test",
        )
        self.assertNotEqual(pay1["payment_code"], pay2["payment_code"])

        audit_entries = nc.list_audit_log(self.conn, limit=20)
        self.assertGreaterEqual(len(audit_entries), 7)

    def test_duplicate_prevention_across_all_entities(self) -> None:
        p1 = nc.create_prospect(
            self.conn,
            full_name="Cliente Sintetico Uno",
            contact="+52 (662) 000-0002",
            service_slug="optimizacion-de-computadoras",
            contact_date="2026-12-26",
            origin="telefono",
        )
        # Mismo telefono con formato distinto, mismo servicio y misma fecha -> DuplicateRecordError
        with self.assertRaises(nc.DuplicateRecordError):
            nc.create_prospect(
                self.conn,
                full_name="Cliente Sintetico Uno Repetido",
                contact="6620000002",
                service_slug="optimizacion-de-computadoras",
                contact_date="2026-12-26",
                origin="whatsapp",
            )

        q1 = nc.create_quote(
            self.conn,
            prospect_id=p1["id"],
            diagnosis="Inicio saturado en Windows 11",
            concept="Optimizacion basica Windows 11",
            amount_mxn="299.00",
            quote_date="2026-12-26",
            acceptance_status="aceptada",
        )
        with self.assertRaises(nc.DuplicateRecordError):
            nc.create_quote(
                self.conn,
                prospect_id=p1["id"],
                diagnosis="Otro texto pero misma cotizacion",
                concept="  optimizacion   basica windows 11 ",
                amount_mxn="299",
                quote_date="2026-12-26",
            )

        o1 = nc.create_service_order(
            self.conn,
            prospect_id=p1["id"],
            quote_id=q1["id"],
            equipment="PC Escritorio Sintetica B",
            reported_issue="Tarda 5 minutos en iniciar Windows",
            received_date="2026-12-26",
            order_code="OS-2026-0900",
        )
        # Folio repetido
        with self.assertRaises(nc.DuplicateRecordError):
            nc.create_service_order(
                self.conn,
                prospect_id=p1["id"],
                equipment="Otro equipo distinto",
                reported_issue="Otra falla distinta reportada",
                received_date="2026-12-26",
                order_code="OS-2026-0900",
            )
        # Misma combinacion (prospecto, equipo, fecha, problema)
        with self.assertRaises(nc.DuplicateRecordError):
            nc.create_service_order(
                self.conn,
                prospect_id=p1["id"],
                equipment="pc   escritorio sintetica b",
                reported_issue="tarda 5 minutos en iniciar windows",
                received_date="2026-12-26",
            )

        nc.create_payment(
            self.conn,
            service_order_id=o1["id"],
            amount_mxn="299.00",
            payment_date="2026-12-26",
            payment_status="pagado",
            notes="Pago unico en mostrador",
        )
        with self.assertRaises(nc.DuplicateRecordError):
            nc.create_payment(
                self.conn,
                service_order_id=o1["id"],
                amount_mxn="299.00",
                payment_date="2026-12-26",
                payment_status="pagado",
                notes="  pago UNICO en mostrador ",
            )

    def test_privacy_guard_blocks_passwords_cards_and_clabe(self) -> None:
        # Construir secuencias sinteticas Luhn en tiempo de ejecucion (Visa 16 y Amex 15)
        prefix15_visa = "400000000000002"
        cd_visa = next(
            str(d) for d in range(10) if nc.passes_luhn(prefix15_visa + str(d))
        )
        synthetic_visa_spaced = f"4000 0000 0000 002{cd_visa}"

        prefix14_amex = "37828224631000"
        cd_amex = next(
            str(d) for d in range(10) if nc.passes_luhn(prefix14_amex + str(d))
        )
        synthetic_amex = f"{prefix14_amex}{cd_amex}"
        synthetic_clabe = "000" + ("1" * 15)  # 18 digitos continuos sinteticos

        forbidden_samples = [
            "Cliente dejo contraseña: NoGuardar123",
            "password=SecretoEquipo",
            "clave: MiPassword2026",
            "pass: MiPassword2026",
            "pwd: MiPassword2026",
            "contra: MiPassword2026",
            "PIN de inicio 4589",
            "clave windows: Sol2026",
            "clave bios #9988",
            "BitLocker: 111111-222222",
            "pass de equipo: 1234",
            f"Tarjeta Visa {synthetic_visa_spaced}",
            f"Tarjeta Amex {synthetic_amex}",
            f"Deposito desde CLABE {synthetic_clabe}",
            "Codigo CVV 999",
        ]
        for sample in forbidden_samples:
            with self.subTest(blocked_sample=sample):
                with self.assertRaises(nc.SensitiveDataError):
                    nc.create_prospect(
                        self.conn,
                        full_name="Cliente Sintetico Privacidad",
                        contact="6620000099",
                        service_slug="reparacion-de-laptops",
                        contact_date="2026-12-26",
                        origin="whatsapp",
                        notes=sample,
                    )

        # Falsos positivos operativos legitimos que NO deben bloquearse (prosa Windows + IMEIs Luhn de 15 digitos)
        allowed_samples = [
            "Instalación limpia sin clave de Windows",
            "Cliente cuenta con clave de Windows digital en BIOS",
            "ThinkPad X1 LTE IMEI 490154203237518",
            "Modem WWAN LTE TAC 356938035643809",
        ]
        for idx, allowed_note in enumerate(allowed_samples, start=1):
            with self.subTest(allowed_sample=allowed_note):
                rec = nc.create_prospect(
                    self.conn,
                    full_name=f"Cliente Legitimo {idx}",
                    contact=f"66200090{idx:02d}",
                    service_slug="instalacion-de-windows",
                    contact_date="2026-12-26",
                    origin="whatsapp",
                    notes=allowed_note,
                )
                self.assertEqual(rec["notes"], allowed_note)

    def test_protects_foreign_seo_database_byte_for_byte(self) -> None:
        fake_seo_db = self.tmp_dir / "novotec_seo.db"
        seo_conn = sqlite3.connect(str(fake_seo_db))
        seo_conn.execute(
            """
            CREATE TABLE commercial_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_date TEXT NOT NULL,
                event_type TEXT NOT NULL,
                path TEXT NOT NULL
            )
            """
        )
        for _ in range(25):
            seo_conn.execute(
                "INSERT INTO commercial_events (event_date, event_type, path) VALUES ('2026-12-26', 'whatsapp_click', '/')"
            )
        seo_conn.commit()
        seo_conn.close()

        sha_before = hashlib.sha256(fake_seo_db.read_bytes()).hexdigest()

        with self.assertRaises(nc.InvalidDatabaseIdentityError):
            nc.open_commercial_db(fake_seo_db)

        # Tampoco permite pasar una conexion abierta de novotec_seo.db a get_commercial_indicators
        raw_seo_conn = sqlite3.connect(str(fake_seo_db))
        try:
            with self.assertRaises(nc.InvalidDatabaseIdentityError):
                nc.get_commercial_indicators(raw_seo_conn)
        finally:
            raw_seo_conn.close()

        sha_after = hashlib.sha256(fake_seo_db.read_bytes()).hexdigest()
        self.assertEqual(sha_before, sha_after, "novotec_seo.db no debe alterarse ni un solo byte")

    def test_nine_indicators_math_and_combined_filters(self) -> None:
        # Prospecto 1 (dic 10, laptops, whatsapp) -> cotizacion aceptada + orden entregada + pago pagado $900
        p1 = nc.create_prospect(
            self.conn,
            full_name="Prospecto Sintetico 1",
            contact="6620000101",
            service_slug="reparacion-de-laptops",
            contact_date="2026-12-10",
            origin="whatsapp",
        )
        q1 = nc.create_quote(
            self.conn,
            prospect_id=p1["id"],
            diagnosis="Pantalla fracturada",
            concept="Cambio de display FHD",
            amount_mxn="900.00",
            quote_date="2026-12-10",
            acceptance_status="aceptada",
        )
        o1 = nc.create_service_order(
            self.conn,
            prospect_id=p1["id"],
            quote_id=q1["id"],
            equipment="Laptop Sintetica 1",
            reported_issue="Display quebrado",
            received_date="2026-12-10",
            status="entregado",
            delivered_date="2026-12-12",
        )
        nc.create_payment(
            self.conn,
            service_order_id=o1["id"],
            amount_mxn="400.00",
            payment_date="2026-12-10",
            payment_status="parcial",
            notes="Anticipo",
        )
        nc.create_payment(
            self.conn,
            service_order_id=o1["id"],
            amount_mxn="500.00",
            payment_date="2026-12-12",
            payment_status="pagado",
            notes="Liquidacion",
        )

        # Prospecto 2 (dic 20, optimizacion, google_search) -> orden en proceso + pago pendiente (NO suma ingreso real)
        p2 = nc.create_prospect(
            self.conn,
            full_name="Prospecto Sintetico 2",
            contact="6620000102",
            service_slug="optimizacion-de-computadoras",
            contact_date="2026-12-20",
            origin="google_search",
        )
        nc.create_quote(
            self.conn,
            prospect_id=p2["id"],
            diagnosis="Inicio saturado",
            concept="Optimizacion Windows 10",
            amount_mxn="299.00",
            quote_date="2026-12-20",
            acceptance_status="pendiente",
        )
        o2 = nc.create_service_order(
            self.conn,
            prospect_id=p2["id"],
            equipment="PC Sintetica 2",
            reported_issue="Lentitud general al iniciar",
            received_date="2026-12-20",
            status="en_proceso",
        )
        nc.create_payment(
            self.conn,
            service_order_id=o2["id"],
            amount_mxn="299.00",
            payment_date="2026-12-20",
            payment_status="pendiente",
            notes="Por cobrar al entregar",
        )

        # Prospecto 3 (dic 22, laptops, recomendacion) -> orden terminada + pago reembolsado (NO suma ingreso real)
        p3 = nc.create_prospect(
            self.conn,
            full_name="Prospecto Sintetico 3",
            contact="6620000103",
            service_slug="reparacion-de-laptops",
            contact_date="2026-12-22",
            origin="recomendacion",
        )
        o3 = nc.create_service_order(
            self.conn,
            prospect_id=p3["id"],
            equipment="Laptop Sintetica 3",
            reported_issue="Teclado con teclas sin respuesta",
            received_date="2026-12-22",
            status="terminado",
        )
        nc.create_payment(
            self.conn,
            service_order_id=o3["id"],
            amount_mxn="350.00",
            payment_date="2026-12-22",
            payment_status="reembolsado",
            notes="Reembolso total acordado",
        )

        # Prospecto 4 (dic 23, redes-wifi, formulario_web) -> cotizacion rechazada (0 conversiones)
        p4 = nc.create_prospect(
            self.conn,
            full_name="Prospecto Sintetico 4",
            contact="6620000104",
            service_slug="redes-wifi",
            contact_date="2026-12-23",
            origin="formulario_web",
        )
        nc.create_quote(
            self.conn,
            prospect_id=p4["id"],
            diagnosis="Cableado estructurado externo",
            concept="Tendido de red",
            amount_mxn="1200.00",
            quote_date="2026-12-23",
            acceptance_status="rechazada",
        )

        all_kpis = nc.get_commercial_indicators(self.conn)
        self.assertEqual(all_kpis["prospects_registered"], 4)
        self.assertEqual(all_kpis["quotes_generated"], 3)
        self.assertEqual(all_kpis["quotes_accepted"], 1)
        self.assertEqual(all_kpis["services_in_progress"], 1)
        self.assertEqual(all_kpis["services_completed"], 1)
        self.assertEqual(all_kpis["services_delivered"], 1)
        self.assertEqual(all_kpis["real_revenue_cents"], 90000)
        self.assertEqual(all_kpis["real_revenue_mxn"], "900.00")
        # p1 (aceptada+entregada+pagada), p2 (orden en_proceso), p3 (orden terminado); p4 NO convirtio
        self.assertEqual(all_kpis["verified_conversions"], 3)
        self.assertEqual(sum(x["prospects_count"] for x in all_kpis["by_origin"]), 4)
        self.assertEqual(sum(x["revenue_cents"] for x in all_kpis["by_origin"]), 90000)

        # Filtro combinado: solo reparacion-de-laptops entre 2026-12-01 y 2026-12-15
        f_kpis = nc.get_commercial_indicators(
            self.conn,
            date_from="2026-12-01",
            date_to="2026-12-15",
            service_slug="reparacion-de-laptops",
        )
        self.assertEqual(f_kpis["prospects_registered"], 1)
        self.assertEqual(f_kpis["quotes_accepted"], 1)
        self.assertEqual(f_kpis["services_delivered"], 1)
        self.assertEqual(f_kpis["services_completed"], 0)
        self.assertEqual(f_kpis["real_revenue_cents"], 90000)
        self.assertEqual(f_kpis["verified_conversions"], 1)
        self.assertEqual(len(f_kpis["by_origin"]), 1)
        self.assertEqual(f_kpis["by_origin"][0]["origin"], "whatsapp")
        self.assertIn("methodology", f_kpis)

        # Coherencia temporal estricta (P2-1): una orden recibida en nov y entregada en dic
        # no debe inflar verified_conversions al filtrar nov si en nov ya no esta en_proceso/terminada ni tiene pagos/cotizaciones
        p5 = nc.create_prospect(
            self.conn,
            full_name="Prospecto Noviembre Entregado Diciembre",
            contact="6620000105",
            service_slug="recuperacion-de-datos",
            contact_date="2026-11-28",
            origin="telefono",
        )
        nc.create_service_order(
            self.conn,
            prospect_id=p5["id"],
            equipment="Disco Externo Sintetico 2TB",
            reported_issue="Particion RAW sin formato",
            received_date="2026-11-28",
            status="entregado",
            delivered_date="2026-12-03",
        )
        nov_kpis = nc.get_commercial_indicators(
            self.conn,
            date_from="2026-11-01",
            date_to="2026-11-30",
            service_slug="recuperacion-de-datos",
        )
        self.assertEqual(nov_kpis["prospects_registered"], 1)
        self.assertEqual(nov_kpis["services_delivered"], 0)
        self.assertEqual(nov_kpis["verified_conversions"], 0)

        dec_rec_kpis = nc.get_commercial_indicators(
            self.conn,
            date_from="2026-12-01",
            date_to="2026-12-10",
            service_slug="recuperacion-de-datos",
        )
        self.assertEqual(dec_rec_kpis["services_delivered"], 1)
        self.assertEqual(dec_rec_kpis["verified_conversions"], 1)

    def test_isolated_disaster_recovery_and_rollback_preserves_records(self) -> None:
        """Simula recuperación y reversión con SQLite temporal y registros sintéticos."""
        first = nc.create_prospect(
            self.conn,
            full_name="Prospecto Original Recuperable",
            contact="6620000711",
            service_slug="reparacion-de-laptops",
            contact_date="2026-12-26",
            origin="whatsapp",
        )
        self.conn.close()
        self.conn = None

        backup_dir = self.tmp_dir / "disaster_backups"
        baseline = nc.create_backup(self.db_path, backup_dir, prefix="baseline")
        self.assertTrue(baseline["sha256_path"].exists())

        with contextlib.closing(nc.open_commercial_db(self.db_path)) as conn:
            second = nc.create_prospect(
                conn,
                full_name="Prospecto Posterior a Respaldo",
                contact="6620000712",
                service_slug="redes-wifi",
                contact_date="2026-12-26",
                origin="telefono",
            )
            self.assertEqual(nc.get_commercial_indicators(conn)["prospects_registered"], 2)

        # Un respaldo con checksum alterado debe abortar antes de tocar destino.
        original_sha = baseline["sha256_path"].read_text(encoding="utf-8")
        baseline["sha256_path"].write_text(
            "0" * 64 + "  " + baseline["backup_path"].name + "\n", encoding="utf-8"
        )
        with self.assertRaises(nc.CommercialRegistryError):
            nc.restore_backup(baseline["backup_path"], self.db_path)
        with contextlib.closing(nc.open_commercial_db(self.db_path)) as conn:
            self.assertEqual(nc.get_commercial_indicators(conn)["prospects_registered"], 2)
            self.assertEqual(nc.get_prospect(conn, second["id"])["full_name"], "Prospecto Posterior a Respaldo")

        baseline["sha256_path"].write_text(original_sha, encoding="utf-8")

        # Recuperación: volver al punto inicial A y guardar preventivamente B.
        recovery = nc.restore_backup(baseline["backup_path"], self.db_path)
        self.assertTrue(recovery["sha256_verified"])
        self.assertIsNotNone(recovery["pre_restore_backup"])
        with contextlib.closing(nc.open_commercial_db(self.db_path)) as conn:
            self.assertEqual(nc.get_commercial_indicators(conn)["prospects_registered"], 1)
            self.assertEqual(nc.get_prospect(conn, first["id"])["full_name"], "Prospecto Original Recuperable")
            with self.assertRaises(nc.NotFoundError):
                nc.get_prospect(conn, second["id"])

        # Rollback: restaurar copia preventiva B y recuperar todos los registros.
        rollback = nc.restore_backup(recovery["pre_restore_backup"], self.db_path)
        self.assertTrue(rollback["sha256_verified"])
        with contextlib.closing(nc.open_commercial_db(self.db_path)) as conn:
            self.assertEqual(nc.get_commercial_indicators(conn)["prospects_registered"], 2)
            self.assertEqual(nc.get_prospect(conn, first["id"])["full_name"], "Prospecto Original Recuperable")
            self.assertEqual(nc.get_prospect(conn, second["id"])["full_name"], "Prospecto Posterior a Respaldo")
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_reversible_migrations_backup_and_restore_cli(self) -> None:
        # Probar migraciones reversibles hacia abajo y hacia arriba
        self.assertEqual(nc.get_current_schema_version(self.conn), 2)
        self.assertEqual(nc.migrate_down(self.conn, target_version=1), 1)
        self.assertEqual(nc.migrate_down(self.conn, target_version=0), 0)
        tables_at_zero = {
            r[0]
            for r in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        self.assertIn("commercial_registry_identity", tables_at_zero)
        self.assertNotIn("prospects", tables_at_zero)

        self.assertEqual(nc.migrate_up(self.conn), 2)
        p = nc.create_prospect(
            self.conn,
            full_name="Prospecto Respaldo Sintetico",
            contact="6620000555",
            service_slug="instalacion-de-windows",
            contact_date="2026-12-26",
            origin="whatsapp",
        )
        self.conn.close()

        bkp_dir = self.tmp_dir / "backups"
        bkp = nc.create_backup(self.db_path, bkp_dir)
        self.assertTrue(bkp["backup_path"].exists())
        self.assertTrue(bkp["sha256_path"].exists())

        # Si el archivo .sha256 no coincide, restore_backup debe abortar
        tampered_bkp = self.tmp_dir / "tampered.db"
        tampered_sha = Path(f"{tampered_bkp}.sha256")
        tampered_bkp.write_bytes(bkp["backup_path"].read_bytes())
        tampered_sha.write_text("0" * 64 + f"  {tampered_bkp.name}\n", encoding="utf-8")
        with self.assertRaises(nc.CommercialRegistryError):
            nc.restore_backup(tampered_bkp, self.tmp_dir / "never_created.db")

        # Restauracion valida sobre una base comercial existente (crea respaldo preventivo)
        restored_target = self.tmp_dir / "target_commercial.db"
        self.assertEqual(nc_cli.main(["init", "--db", str(restored_target)]), 0)
        res_info = nc.restore_backup(bkp["backup_path"], restored_target)
        self.assertTrue(res_info["sha256_verified"])
        self.assertIsNotNone(res_info["pre_restore_backup"])
        self.assertTrue(Path(res_info["pre_restore_backup"]).exists())

        with contextlib.closing(nc.open_commercial_db(restored_target, auto_migrate=False)) as rconn:
            loaded = nc.get_prospect(rconn, p["id"])
            self.assertEqual(loaded["full_name"], "Prospecto Respaldo Sintetico")


class TestCommercialHttpServerSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="novotec_f6_srv_")
        self.tmp_dir = Path(self._tmp.name)
        self.db_path = self.tmp_dir / "novotec_commercial.db"

        # Credenciales 100% sinteticas generadas en memoria
        self.admin_user = "admin_sintetico"
        self.admin_pass = secrets.token_urlsafe(18)
        self.viewer_user = "viewer_sintetico"
        self.viewer_pass = secrets.token_urlsafe(18)

        self.auth_cfg = nc.PanelAuthConfig(
            admin_user=self.admin_user,
            admin_pass=self.admin_pass,
            viewer_user=self.viewer_user,
            viewer_pass=self.viewer_pass,
            csrf_secret=secrets.token_bytes(32),
        )
        self.fail_limiter = nc.SlidingWindowRateLimiter(limit=4, window_seconds=60)
        self.server = nc.create_commercial_server(
            self.db_path,
            host="127.0.0.1",
            port=0,
            auth_config=self.auth_cfg,
            auth_failure_limiter=self.fail_limiter,
        )
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=3)
        self._tmp.cleanup()

    def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            raw = resp.read()
            hdrs = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, hdrs, raw
        finally:
            conn.close()

    def test_auth_roles_csrf_headers_and_rate_limiting(self) -> None:
        # 1) /health disponible con cabeceras de seguridad
        st, hdrs, raw = self._request("GET", "/health")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw.decode("utf-8")), {"ok": True})
        self.assertEqual(hdrs.get("cache-control"), "no-store")
        self.assertEqual(hdrs.get("x-robots-tag"), "noindex, nofollow")
        self.assertEqual(hdrs.get("x-frame-options"), "DENY")
        self.assertIn("default-src 'none'", hdrs.get("content-security-policy", ""))

        # 2) Sin credenciales -> 401
        st401, hdrs401, _ = self._request("GET", "/comercial", headers={"X-Real-IP": "127.0.0.10"})
        self.assertEqual(st401, 401)
        self.assertIn("basic", hdrs401.get("www-authenticate", "").lower())

        # 3) Rol viewer puede consultar GET pero recibe 403 en POST
        viewer_hdr = {"Authorization": _basic_auth_header(self.viewer_user, self.viewer_pass)}
        st_vw_get, _, raw_vw = self._request("GET", "/api/comercial/indicators", headers=viewer_hdr)
        self.assertEqual(st_vw_get, 200)
        self.assertEqual(json.loads(raw_vw.decode("utf-8"))["prospects_registered"], 0)

        viewer_csrf = nc.generate_csrf_token(self.auth_cfg.csrf_secret, self.viewer_user)
        post_payload = urlencode(
            {
                "csrf_token": viewer_csrf,
                "full_name": "Intento Viewer",
                "contact": "6620000888",
                "service_slug": "redes-wifi",
                "contact_date": "2026-12-26",
                "origin": "whatsapp",
            }
        ).encode("utf-8")
        st_vw_post, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **viewer_hdr,
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            body=post_payload,
        )
        self.assertEqual(st_vw_post, 403)

        # 4) Admin: extraer token CSRF real del formulario SSR
        admin_hdr = {"Authorization": _basic_auth_header(self.admin_user, self.admin_pass)}
        st_adm, _, html_bytes = self._request("GET", "/comercial", headers=admin_hdr)
        self.assertEqual(st_adm, 200)
        html_str = html_bytes.decode("utf-8")
        m_csrf = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_str)
        self.assertIsNotNone(m_csrf)
        csrf_token = m_csrf.group(1)

        # 5) Admin POST sin CSRF -> 403
        st_no_csrf, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={**admin_hdr, "Content-Type": "application/json"},
            body=json.dumps(
                {
                    "full_name": "Sin Token",
                    "contact": "6620000777",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_no_csrf, 403)

        # 6) Admin POST con Origin externo malicioso -> 403
        st_bad_origin, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Origin": "https://sitio-externo.example",
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "Origen Cruzado",
                    "contact": "6620000777",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_bad_origin, 403)

        # 6b) Admin POST sin ninguna cabecera Origin / Referer / Sec-Fetch-Site -> 403
        st_missing_origin, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "Sin Cabeceras Origen",
                    "contact": "6620000776",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_missing_origin, 403)

        # 6c) X-Forwarded-Proto: https con Origin degradado http:// -> 403; con https:// -> 201
        st_proto_downgrade, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Host": "stats.novotec.mx",
                "X-Forwarded-Proto": "https",
                "Origin": "http://stats.novotec.mx",
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "Downgrade Scheme",
                    "contact": "6620000775",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_proto_downgrade, 403)

        st_proto_ok, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Host": "stats.novotec.mx",
                "X-Forwarded-Proto": "https",
                "Origin": "https://stats.novotec.mx",
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "HTTPS Scheme Coherente",
                    "contact": "6620000774",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_proto_ok, 201)

        # 7) Admin POST con dato prohibido (password:) -> 400, prefijo Error en <title> y NO refleja secreto
        bad_secret_body = urlencode(
            {
                "csrf_token": csrf_token,
                "full_name": "Cliente Sintetico Secreto",
                "contact": "6620000333",
                "service_slug": "reparacion-de-laptops",
                "contact_date": "2026-12-26",
                "origin": "whatsapp",
                "notes": "password: ClaveProhibidaNoReflejar99",
            }
        ).encode("utf-8")
        st_sec, _, sec_html = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Origin": f"http://127.0.0.1:{self.port}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=bad_secret_body,
        )
        self.assertEqual(st_sec, 400)
        sec_doc = sec_html.decode("utf-8")
        self.assertNotIn("ClaveProhibidaNoReflejar99", sec_doc)
        self.assertIn("<title>Error en formulario: ", sec_doc)

        # 8) Admin POST valido -> 303 See Other (SSR) y duplicado posterior -> 409 Conflict
        valid_form = urlencode(
            {
                "csrf_token": csrf_token,
                "full_name": "Cliente Sintetico Valido",
                "contact": "6620000444",
                "service_slug": "reparacion-de-computadoras",
                "contact_date": "2026-12-26",
                "origin": "google_business",
                "notes": "Solicita revision de fuente de poder.",
            }
        ).encode("utf-8")
        st_303, hdrs_303, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Origin": f"http://127.0.0.1:{self.port}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=valid_form,
        )
        self.assertEqual(st_303, 303)
        self.assertEqual(hdrs_303.get("location"), "/comercial?ok=prospect_created")

        st_409, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Accept": "application/json",
                "Origin": f"http://127.0.0.1:{self.port}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=valid_form,
        )
        self.assertEqual(st_409, 409)

        # 9) Origin: null con Sec-Fetch-Site: cross-site -> 403, pero same-origin + CSRF valido -> permitido
        st_null_cross, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Origin": "null",
                "Sec-Fetch-Site": "cross-site",
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "Cross Site Null",
                    "contact": "6620000778",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_null_cross, 403)

        st_null_same, _, _ = self._request(
            "POST",
            "/comercial/prospectos",
            headers={
                **admin_hdr,
                "Origin": "null",
                "Sec-Fetch-Site": "same-origin",
                "X-CSRF-Token": csrf_token,
                "Content-Type": "application/json",
            },
            body=json.dumps(
                {
                    "full_name": "Same Origin NoReferrer",
                    "contact": "6620000779",
                    "service_slug": "redes-wifi",
                    "contact_date": "2026-12-26",
                    "origin": "whatsapp",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(st_null_same, 201)

        # 10) Rate limiting (429 Too Many Requests) ante rafaga de fallos de autenticacion
        bad_hdr = {
            "Authorization": _basic_auth_header("intruso", "clave_erronea"),
            "X-Real-IP": "127.0.0.99",
        }
        statuses = [self._request("GET", "/comercial", headers=bad_hdr)[0] for _ in range(6)]
        self.assertIn(401, statuses)
        self.assertEqual(statuses[-1], 429)

    def test_strict_separation_when_optional_seo_db_is_attached_readonly(self) -> None:
        seo_db = self.tmp_dir / "novotec_seo_readonly.db"
        sconn = sqlite3.connect(str(seo_db))
        sconn.execute(
            """
            CREATE TABLE commercial_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_date TEXT NOT NULL,
                event_type TEXT NOT NULL,
                path TEXT NOT NULL
            )
            """
        )
        for _ in range(40):
            sconn.execute(
                "INSERT INTO commercial_events (event_date, event_type, path) VALUES ('2026-12-26', 'page_view', '/')"
            )
        for _ in range(12):
            sconn.execute(
                "INSERT INTO commercial_events (event_date, event_type, path) VALUES ('2026-12-26', 'whatsapp_click', '/')"
            )
        sconn.commit()
        sconn.close()

        srv2 = nc.create_commercial_server(
            self.db_path,
            host="127.0.0.1",
            port=0,
            auth_config=self.auth_cfg,
            seo_db_path=seo_db,
        )
        t2 = threading.Thread(target=srv2.serve_forever, daemon=True)
        t2.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", srv2.server_address[1], timeout=5)
            admin_hdr = {"Authorization": _basic_auth_header(self.admin_user, self.admin_pass)}
            conn.request("GET", "/api/comercial/indicators", headers=admin_hdr)
            resp = conn.getresponse()
            kpis = json.loads(resp.read().decode("utf-8"))
            conn.close()
            self.assertEqual(resp.status, 200)
            # Los 12 clics de WhatsApp y 40 vistas web JAMAS se suman a prospectos ni ingresos reales
            self.assertEqual(kpis["prospects_registered"], 0)
            self.assertEqual(kpis["real_revenue_cents"], 0)
            self.assertEqual(kpis["verified_conversions"], 0)
        finally:
            srv2.shutdown()
            srv2.server_close()
            t2.join(timeout=3)

    def test_ssr_edit_mode_coherence_error_title_and_filter_preservation(self) -> None:
        admin_hdr = {"Authorization": _basic_auth_header(self.admin_user, self.admin_pass)}
        origin_hdr = {"Origin": f"http://127.0.0.1:{self.port}"}

        with contextlib.closing(nc.open_commercial_db(self.db_path, auto_migrate=False)) as conn:
            pr = nc.create_prospect(
                conn,
                full_name="Cliente Edicion SSR",
                contact="6620000611",
                service_slug="reparacion-de-laptops",
                contact_date="2026-12-26",
                origin="whatsapp",
            )
            qt = nc.create_quote(
                conn,
                prospect_id=pr["id"],
                diagnosis="Bisagra izquierda fracturada",
                concept="Reconstruccion de anclaje de bisagra",
                amount_mxn="700.00",
                quote_date="2026-12-26",
                acceptance_status="aceptada",
            )
            od = nc.create_service_order(
                conn,
                prospect_id=pr["id"],
                quote_id=qt["id"],
                equipment="Laptop Sintetica Edicion 14",
                reported_issue="Carcasa se abre al levantar pantalla",
                received_date="2026-12-26",
                status="en_proceso",
            )

        # 1) GET en modo edicion con filtros activos: prospect_id deshabilitado + hidden + h3 Actualizar
        edit_url = (
            f"/comercial?desde=2026-12-25&hasta=2026-12-26&servicio=reparacion-de-laptops"
            f"&editar_orden={od['id']}"
        )
        st_get, _, raw_get = self._request("GET", edit_url, headers=admin_hdr)
        self.assertEqual(st_get, 200)
        doc_get = raw_get.decode("utf-8")
        self.assertIn(f"<h3>Actualizar orden {od['order_code']}</h3>", doc_get)
        self.assertIn('id="ord-prospect_id" disabled', doc_get)
        self.assertIn('name="filter_desde" value="2026-12-25"', doc_get)
        csrf = re.search(r'name="csrf_token"\s+value="([^"]+)"', doc_get).group(1)

        # 2) POST de actualizacion con error 400 (entregado sin fecha de entrega):
        #    DEBE conservar h3 "Actualizar orden ...", select disabled, filtros y prefijo en <title>
        err_update_body = urlencode(
            {
                "csrf_token": csrf,
                "order_id": str(od["id"]),
                "prospect_id": str(pr["id"]),
                "quote_id": str(qt["id"]),
                "service_slug": "reparacion-de-laptops",
                "equipment": "Laptop Sintetica Edicion 14",
                "reported_issue": "Carcasa se abre al levantar pantalla",
                "received_date": "2026-12-26",
                "status": "entregado",
                "delivered_date": "",
                "filter_desde": "2026-12-25",
                "filter_hasta": "2026-12-26",
                "filter_servicio": "reparacion-de-laptops",
            }
        ).encode("utf-8")
        st_err, _, raw_err = self._request(
            "POST",
            "/comercial/ordenes",
            headers={**admin_hdr, **origin_hdr, "Content-Type": "application/x-www-form-urlencoded"},
            body=err_update_body,
        )
        self.assertEqual(st_err, 400)
        doc_err = raw_err.decode("utf-8")
        self.assertIn("<title>Error en formulario: ", doc_err)
        self.assertIn(f"<h3>Actualizar orden {od['order_code']}</h3>", doc_err)
        self.assertNotIn("<h3>3. Crear orden de servicio</h3>", doc_err)
        self.assertIn('id="ord-prospect_id" disabled', doc_err)
        csrf2 = re.search(r'name="csrf_token"\s+value="([^"]+)"', doc_err).group(1)

        # 3) POST de actualizacion valido (actualizando tambien received_date y delivered_date):
        #    DEBE redirigir 303 conservando los filtros activos en Location
        ok_update_body = urlencode(
            {
                "csrf_token": csrf2,
                "order_id": str(od["id"]),
                "prospect_id": str(pr["id"]),
                "quote_id": str(qt["id"]),
                "service_slug": "reparacion-de-laptops",
                "equipment": "Laptop Sintetica Edicion 14",
                "reported_issue": "Carcasa se abre al levantar pantalla",
                "technical_diagnosis": "Postes de laton desprendidos",
                "work_performed": "Reconstruccion estructural y ajuste de par de bisagra",
                "received_date": "2026-12-25",
                "status": "entregado",
                "delivered_date": "2026-12-26",
                "filter_desde": "2026-12-25",
                "filter_hasta": "2026-12-26",
                "filter_servicio": "reparacion-de-laptops",
            }
        ).encode("utf-8")
        st_ok, hdrs_ok, _ = self._request(
            "POST",
            "/comercial/ordenes",
            headers={**admin_hdr, **origin_hdr, "Content-Type": "application/x-www-form-urlencoded"},
            body=ok_update_body,
        )
        self.assertEqual(st_ok, 303)
        self.assertEqual(
            hdrs_ok.get("location"),
            "/comercial?ok=order_updated&desde=2026-12-25&hasta=2026-12-26&servicio=reparacion-de-laptops",
        )
        with contextlib.closing(nc.open_commercial_db(self.db_path, auto_migrate=False)) as conn:
            updated_od = nc.get_service_order(conn, od["id"])
            self.assertEqual(updated_od["received_date"], "2026-12-25")
            self.assertEqual(updated_od["delivered_date"], "2026-12-26")
            self.assertEqual(updated_od["status"], "entregado")


if __name__ == "__main__":
    unittest.main()
