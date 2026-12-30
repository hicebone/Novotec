"""Pruebas aisladas del respaldo SEO de referencia (sin acceso al VPS)."""
from __future__ import annotations

import contextlib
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
        with contextlib.closing(sqlite3.connect(self.db)) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("CREATE TABLE demo (id INTEGER PRIMARY KEY, value TEXT)")
            c.execute("INSERT INTO demo(value) VALUES ('ficticio')")
            c.commit()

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
        with patch("scripts.seo_backup_safe_reference.sqlite3.connect", side_effect=sqlite3.OperationalError("unable to open database file")):
            with self.assertRaises(sqlite3.OperationalError):
                safe_backup(self.db, self.folder, name="novotec_seo_20261228_000001.db")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_failure_during_sqlite_backup_does_not_publish_partial(self):
        """Reproduce el fallo justo en src_conn.backup(dst_conn), tras crear el destino."""
        real_connect = sqlite3.connect

        class FailDuringBackup:
            def __init__(self, original):
                self.original = original

            def backup(self, destination):
                destination.execute("CREATE TABLE partial (id INTEGER)")
                destination.commit()
                raise sqlite3.OperationalError("unable to open database file")

            def close(self):
                self.original.close()

        def connect_with_mid_copy_error(*args, **kwargs):
            conn = real_connect(*args, **kwargs)
            if kwargs.get("uri") is True:
                return FailDuringBackup(conn)
            return conn

        with patch(
            "scripts.seo_backup_safe_reference.sqlite3.connect",
            side_effect=connect_with_mid_copy_error,
        ):
            with self.assertRaises(sqlite3.OperationalError):
                safe_backup(self.db, self.folder, name="novotec_seo_20261228_000003.db")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_wal_reader_without_preexisting_shm_in_writable_sandbox(self):
        """Prueba funcional WAL sin shm; no simula las restricciones de systemd."""
        self.assertFalse(Path(str(self.db) + "-shm").exists())
        self.assertFalse(Path(str(self.db) + "-wal").exists())
        result = safe_backup(self.db, self.folder, name="novotec_seo_20261228_000004.db")
        with contextlib.closing(sqlite3.connect(result["backup"])) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM demo").fetchone()[0], 1)

    def test_does_not_overwrite_previous_backup(self):
        safe_backup(self.db, self.folder, name="novotec_seo_20261228_000002.db")
        with self.assertRaises(FileExistsError):
            safe_backup(self.db, self.folder, name="novotec_seo_20261228_000002.db")

    def test_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            safe_backup(self.db, self.folder, name="novotec_seo_../wrong.db")


if __name__ == "__main__":
    unittest.main()
