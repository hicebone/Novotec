import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import commercial_registry as registry

class CommercialRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = registry.connect(Path(self.tmp.name) / "comercial-test.sqlite")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_sale_requires_confirmed_process_and_separates_paid_amount(self):
        oid = registry.add(self.db, "whatsapp", "optimizacion-windows")
        self.assertEqual(registry.report(self.db)["nuevo"]["count"], 1)
        with self.assertRaises(ValueError):
            registry.update(self.db, oid, "ganado", "299", "299")
        registry.update(self.db, oid, "contactado", None, None)
        registry.update(self.db, oid, "cotizado", "299.00", None)
        with self.assertRaises(ValueError):
            registry.update(self.db, oid, "ganado", None, "300")
        self.assertEqual(registry.report(self.db)["total_paid_mxn"], "0.00")
        registry.update(self.db, oid, "ganado", None, "299.00")
        self.assertEqual(registry.report(self.db)["total_paid_mxn"], "299.00")
        with self.assertRaises(ValueError):
            registry.update(self.db, oid, "contactado", None, None)
        self.assertEqual(self.db.execute("select count(*) from opportunity_audit").fetchone()[0], 4)

    def test_no_personal_data_and_zero_sales_from_clicks(self):
        registry.add(self.db, "whatsapp", "reparacion-laptops")
        report = registry.report(self.db)
        self.assertEqual(report["total_paid_mxn"], "0.00")
        columns = {r[1] for r in self.db.execute("pragma table_info(opportunities)")}
        self.assertFalse(columns.intersection({"phone", "email", "name", "message"}))

    def test_existing_unrelated_sqlite_is_never_modified(self):
        import sqlite3
        other = Path(self.tmp.name) / "historical-analytics.sqlite"
        with sqlite3.connect(other) as db:
            db.execute("CREATE TABLE existing_events (value TEXT)")
            db.execute("INSERT INTO existing_events VALUES ('original')")
        import os
        if os.name == "posix":
            other.chmod(0o600)
        with self.assertRaises(ValueError):
            registry.connect(other)
        with sqlite3.connect(other) as db:
            self.assertEqual(db.execute("SELECT value FROM existing_events").fetchone()[0], "original")
            self.assertNotIn("opportunities", [r[0] for r in db.execute("SELECT name FROM sqlite_master")])

    def test_invalid_origin_or_amount_is_rejected(self):
        with self.assertRaises(ValueError):
            registry.add(self.db, "unknown", "optimizacion")
        for invalid in ("-1", "1.001", "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                registry.cents(invalid)

if __name__ == "__main__":
    unittest.main()
