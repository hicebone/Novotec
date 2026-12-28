"""Pruebas aisladas del respaldo SEO de referencia (sin acceso al VPS)."""
from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.seo_backup_safe_reference import safe_backup


class SafeSEOBackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root / "novotec_seo.db"
        self.folder = self.root / "backups"
        self.folder.mkdir()
        with sqlite3.connect(self.db) as c:
            c.execute("CREATE TABLE demo (id INTEGER PRIMARY KEY, value TEXT)")
            c.execute("INSERT INTO demo(value) VALUES ('ficticio')")
            c.execute("PRAGMA journal_mode=WAL")

    def test_backup_restorable_and_checksum(self):
        result = safe_backup(self.db, self.folder, name="novotec_seo_20261228_000000.db")
        b = Path(result["backup"])
        self.assertGreater(b.stat().st_size, 0)
        self.assertEqual(hashlib.sha256(b.read_bytes()).hexdigest(), result["sha256"])
        self.assertIn(result["sha256"], Path(result["sha256_file"]).read_text())
        with sqlite3.connect(b) as c:
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(c.execute("SELECT value FROM demo").fetchone()[0], "ficticio")

    def test_source_failure_does_not_publish_partial_backup(self):
        with patch("scripts.seo_backup_safe_reference.sqlite3.Connection.backup", side_effect=sqlite3.OperationalError("unable to open database file")):
            with self.assertRaises(sqlite3.OperationalError):
                safe_backup(self.db, self.folder, name="novotec_seo_20261228_000001.db")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_does_not_overwrite_previous_backup(self):
        safe_backup(self.db, self.folder, name="novotec_seo_20261228_000002.db")
        with self.assertRaises(FileExistsError):
            safe_backup(self.db, self.folder, name="novotec_seo_20261228_000002.db")

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            safe_backup(self.db, self.folder, name="novotec_seo_../wrong.db")


if __name__ == "__main__":
    unittest.main()
