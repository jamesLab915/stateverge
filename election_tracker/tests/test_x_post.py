import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from election_tracker import db
from election_tracker.tests.helpers import built_db_copy
from election_tracker.validate import ValidationError
from election_tracker.x_post import X_IMAGE_SIZE, X_LIMIT, build_package, compose, x_weight


class WeightTests(unittest.TestCase):
    def test_latin_counts_one_cjk_two(self):
        self.assertEqual(x_weight("abc"), 3)
        self.assertEqual(x_weight("参议院"), 6)
        self.assertEqual(x_weight("—·"), 2)

    def test_compose_keeps_footer_last_and_drops_what_does_not_fit(self):
        t = compose(["head", "footer"], ["x" * 300, "opt"])
        self.assertEqual(t.split("\n"), ["head", "opt", "footer"])

    def test_compose_core_too_long_fails(self):
        with self.assertRaises(ValidationError):
            compose(["x" * 281], [])


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.connect(built_db_copy())
        cls.out = Path(tempfile.mkdtemp())
        cls.pkgs = {k: build_package(cls.conn, *k, out_root=cls.out)
                    for k in [("national", None), ("state", "GA"), ("state", "MI"), ("history", "PA")]}

    def test_files_and_limits(self):
        for key, d in self.pkgs.items():
            for f in ("image.png", "post_en.txt", "post_zh.txt", "sources.json"):
                self.assertTrue((d / f).exists(), (key, f))
            with Image.open(d / "image.png") as im:
                self.assertEqual(im.size, X_IMAGE_SIZE)
            meta = json.loads((d / "sources.json").read_text())
            self.assertTrue(meta["publishable"])
            self.assertTrue(meta["sources"])
            for lang in ("en", "zh"):
                text = (d / f"post_{lang}.txt").read_text().strip()
                self.assertLessEqual(x_weight(text), X_LIMIT, (key, lang))
                for label in meta["data_types"]:
                    self.assertIn(label if lang == "en" else "数据", text)
            en = (d / "post_en.txt").read_text()
            self.assertIn("Updated Oct 15, 2026", en)
            self.assertIn("Source:", en)

    def test_numbers_come_from_db(self):
        en = (self.pkgs[("national", None)] / "post_en.txt").read_text()
        q = lambda sql: self.conn.execute(sql).fetchone()[0]
        sen_r = q("SELECT COUNT(*) FROM officeholders WHERE office='senate' AND party='R'")
        house_d = q("SELECT COUNT(*) FROM officeholders WHERE office='house' AND party='D'")
        sen_up = q("SELECT COUNT(*) FROM races WHERE office='senate' AND cycle_year=2026")
        self.assertIn(f"Senate: R {sen_r},", en)
        self.assertIn(f"D {house_d},", en.split("House:")[1])
        self.assertIn(f"{sen_up} seats up", en)
        pa = (self.pkgs[("history", "PA")] / "post_en.txt").read_text()
        self.assertIn("3,543,308", pa)

    def test_unverified_governor_party_never_stated(self):
        en = (self.pkgs[("national", None)] / "post_en.txt").read_text()
        self.assertNotIn("D-held, ", en.split("House:")[1])      # no governor party split
        ga = (self.pkgs[("state", "GA")] / "post_en.txt").read_text()
        self.assertIn("Governor (inc. Kemp)", ga)                 # name only, no party

    def test_validation_failure_blocks_post(self):
        conn = db.connect(built_db_copy())
        conn.execute("DELETE FROM races WHERE race_id='2026-HOU-TX-07'")
        with self.assertRaises(ValidationError):
            build_package(conn, "national", None, out_root=Path(tempfile.mkdtemp()))


if __name__ == "__main__":
    unittest.main()
