"""Geo layer unit tests — including source never modified."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from stateverge.geo.confidence import band, may_emit_as_fact
from stateverge.geo.db import GeoDB
from stateverge.geo.identity import asset_id_for
from stateverge.geo.ocr_normalize import normalize_ocr_text
from stateverge.geo.route_inference import enforce_continuity
from stateverge.geo.safety import SourceSafetyError, assert_derived_output, fingerprint_source, assert_unchanged
from stateverge.autonomous.config import repo_root
from stateverge.autonomous.media_probe import asset_id_for as auto_id


class TestConfidence(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(band(0.9), "CONFIRMED")
        self.assertEqual(band(0.7), "LIKELY")
        self.assertEqual(band(0.5), "UNCERTAIN")
        self.assertEqual(band(0.2), "UNKNOWN")
        self.assertFalse(may_emit_as_fact(0.5))
        self.assertTrue(may_emit_as_fact(0.7))


class TestIdentity(unittest.TestCase):
    def test_matches_autonomous(self):
        p = Path("/Volumes/SV_CACHE/DJI_素材库/foo.mp4")
        self.assertEqual(asset_id_for(p), auto_id(p))


class TestOCR(unittest.TestCase):
    def test_route(self):
        n = normalize_ocr_text("I-278 EAST")
        self.assertEqual(n["detection_type"], "route_number")
        self.assertIn("278", n["normalized_text"])

    def test_street_is_candidate(self):
        n = normalize_ocr_text("Atlantic Ave")
        self.assertLess(n["confidence"], 0.85)


class TestContinuity(unittest.TestCase):
    def test_jump_penalty(self):
        segs = [
            {"start_sec": 0, "end_sec": 10, "borough": "Manhattan", "confidence": 0.8, "evidence": {}},
            {"start_sec": 10, "end_sec": 20, "borough": "Staten Island", "confidence": 0.8, "evidence": {}},
        ]
        out = enforce_continuity(segs)
        self.assertLess(float(out[1]["confidence"]), 0.5)


class TestSafety(unittest.TestCase):
    def test_fail_safe_same_path(self):
        root = repo_root()
        p = root / "data" / "geo" / "sidecars" / "x.json"
        with self.assertRaises(SourceSafetyError):
            # fabricate source equal output
            assert_derived_output(p, p, repo=root)

    def test_source_never_modified(self):
        """Copy a tiny sample if available; else skip."""
        # Find a real short media under DJI lib or use synthetic non-media file for safety-only
        # Use a tiny tempfile that we treat as "source" — pipeline won't rewrite it.
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "clip.mp4"
            # create minimal fake file (not a real mp4) — process_asset will fail probe but must not mutate
            src.write_bytes(b"\x00" * 1024)
            before = fingerprint_source(src)
            from stateverge.geo.pipeline import process_asset
            from stateverge.geo.db import GeoDB

            db = GeoDB(Path(td) / "g.db")
            # Point pipeline derived roots still under repo — process_asset writes under repo data/geo
            # For this test we only verify our synthetic file is unchanged after failed/partial run
            try:
                process_asset(src, db=db, force=True, sample=False, enable_ocr=False)
            except Exception:
                pass
            assert_unchanged(before, src)


class TestDB(unittest.TestCase):
    def test_upsert(self):
        with tempfile.TemporaryDirectory() as td:
            db = GeoDB(Path(td) / "t.sqlite")
            db.upsert_asset(
                {
                    "asset_id": "abc",
                    "source_path": "/tmp/x.mp4",
                    "file_size": 10,
                    "mtime": 1.0,
                    "scan_status": "DONE",
                    "geo_status": "LIKELY",
                    "pipeline_version": "geo_understand_v1",
                }
            )
            row = db.get_asset("abc")
            self.assertEqual(row["geo_status"], "LIKELY")


if __name__ == "__main__":
    unittest.main()
