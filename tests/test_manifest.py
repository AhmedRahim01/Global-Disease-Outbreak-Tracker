
import unittest
import tempfile
from pathlib import Path

from src.manifest import (
    register_file,
    verify_manifest,
    read_manifest
)


class TestManifest(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.raw = Path(self.temp.name)

        self.file = self.raw / "sample.csv"
        self.file.write_text(
            "country,disease\nEgypt,Cholera\n",
            encoding="utf-8"
        )

        register_file(
            filename="sample.csv",
            source_url="https://example.com/test",
            rows=1,
            retrieved_at_utc="2026-12-14T18:00:00Z",
            notes="Test fixture only",
            raw_dir=self.raw
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_manifest_created(self):
        self.assertTrue(
            (self.raw / "MANIFEST.csv").exists()
        )

    def test_hash_verification(self):
        self.assertTrue(verify_manifest(self.raw))

    def test_modified_file(self):
        self.file.write_text(
            "Modified data",
            encoding="utf-8"
        )

        self.assertFalse(verify_manifest(self.raw))

    def test_missing_file(self):
        self.file.unlink()
        self.assertFalse(verify_manifest(self.raw))

    def test_duplicate_registration(self):
        register_file(
            filename="sample.csv",
            source_url="https://example.com/test",
            rows=1,
            retrieved_at_utc="2026-12-14T18:00:00Z",
            raw_dir=self.raw
        )

        self.assertEqual(
            len(read_manifest(self.raw)), 1
        )


if __name__ == "__main__":
    unittest.main()
