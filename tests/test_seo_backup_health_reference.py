"""Pruebas para salud de respaldo SEO sin tocar producción ni abrir SQLite."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import os
import tempfile
import unittest

from scripts.seo_backup_health_reference import check_backup_health

NOW = datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)


class BackupHealthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def write_backup(self, name: str, content: bytes, age_days: int = 0,
                     digest: bool = False, incorrect_hash: bool = False):
        p = self.folder / name
        p.write_bytes(content)
        timestamp = (NOW - timedelta(days=age_days)).timestamp()
        os.utime(p, (timestamp, timestamp))
        if digest:
            val = "0" * 64 if incorrect_hash else sha256(content).hexdigest()
            (self.folder / (name + ".sha256")).write_text(
                f"{val}  {name}\n", encoding="ascii")
        return p

    def test_empty_backup_reports_incident_without_writing(self):
        p = self.write_backup("novotec_seo_20261227_030007.db", b"", 3)
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("BACKUP_EMPTY_RECENT", report["alerts"])
        self.assertEqual(p.stat().st_size, 0)

    def test_stale_checksum_verified_backup(self):
        self.write_backup("novotec_seo_20261217_111243.db", b"synthetic", 13, digest=True)
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("VERIFIED_BACKUP_STALE", report["alerts"])

    def test_good_checksum_is_not_equivalent_to_sqlite_integrity(self):
        self.write_backup("novotec_seo_20261230_111243.db", b"synthetic", 0, digest=True)
        report = check_backup_health(self.folder, now=NOW)
        self.assertEqual(report["status"], "checksum_verified_only")
        self.assertEqual(report["alerts"], [])
        self.assertEqual(report["last_verified"]["verification"], "verified_checksum")

    def test_hash_mismatch_is_reported(self):
        self.write_backup("novotec_seo_20261229_111243.db", b"synthetic", 1,
                          digest=True, incorrect_hash=True)
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("BACKUP_CHECKSUM_INVALID", report["alerts"])

    def test_old_backup_without_checksum_is_not_assumed_corrupt(self):
        self.write_backup("novotec_seo_20261217_111243.db", b"old", 13)
        report = check_backup_health(self.folder, now=NOW)
        self.assertEqual(report["entries"][0]["verification"], "unverified")
        self.assertIn("NO_CHECKSUM_VERIFIED_BACKUP", report["alerts"])

    def test_future_dated_checksum_cannot_count_as_current_backup(self):
        self.write_backup("novotec_seo_20270102_111243.db", b"synthetic",
                          age_days=-3, digest=True)
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("BACKUP_FUTURE_TIMESTAMP", report["alerts"])
        self.assertIn("NO_CHECKSUM_VERIFIED_BACKUP", report["alerts"])
        self.assertIsNone(report["last_verified"])

    def test_invalid_recent_backup_is_not_masked_by_valid_older_one(self):
        self.write_backup("novotec_seo_20261230_111243.db", b"good", 0, digest=True)
        self.write_backup("novotec_seo_20261227_030007.db", b"", 3)
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("BACKUP_EMPTY_RECENT", report["alerts"])
        self.assertEqual(report["status"], "critical")

    def test_checksum_manifest_wrong_filename(self):
        p = self.write_backup("novotec_seo_20261229_111243.db", b"synthetic",
                              1, digest=True)
        (self.folder / (p.name + ".sha256")).write_text(
            f"{sha256(b'synthetic').hexdigest()}  novotec_seo_20261220_030051.db\\n",
            encoding="ascii")
        report = check_backup_health(self.folder, now=NOW)
        self.assertIn("BACKUP_CHECKSUM_INVALID", report["alerts"])

    def test_missing_directory(self):
        report = check_backup_health(self.folder / "missing", now=NOW)
        self.assertIn("BACKUP_DIR_MISSING", report["alerts"])


if __name__ == "__main__":
    unittest.main()
