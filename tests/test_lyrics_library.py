"""Tests for lyrics_library."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agents.lyrics_library import (
    add_lyrics,
    find_lyrics_in_library,
    import_lyrics_from_library,
    library_dest_for_slug,
    load_lyrics_index,
    resolve_lyrics_for_music,
    run_lyrics_build,
    run_lyrics_report,
    song_slug_for_music,
)


class TestLyricsLibrary(unittest.TestCase):
    def _cfg(self, tmp: str) -> dict:
        lib = Path(tmp) / "lyrics_lib"
        review = Path(tmp) / "review"
        return {
            "music_dir": str(Path(tmp) / "music"),
            "lyrics_library_dir": str(lib),
            "lyrics_library_index": str(lib / "lyrics_library_index.json"),
            "missing_lyrics_csv": str(review / "missing_lyrics.csv"),
            "lyrics_report_json": str(review / "lyrics_report.json"),
            "lyrics_report_csv": str(review / "lyrics_report.csv"),
            "review_queue_dir": str(review),
        }

    def _track(self, cfg: dict, name: str = "city_lights_001.mp3", lyrics: str | None = None) -> Path:
        root = Path(cfg["music_dir"]) / "james_sv_city_lights"
        root.mkdir(parents=True, exist_ok=True)
        music = root / name
        music.write_bytes(b"fake")
        if lyrics:
            (root / f"{Path(name).stem}.txt").write_text(lyrics, encoding="utf-8")
        return music

    def test_import_copies_to_library(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            music = self._track(cfg, lyrics="line one\nline two\n")
            report = import_lyrics_from_library(Path(cfg["music_dir"]), cfg=cfg)
            self.assertEqual(report["imported"], 1)
            slug = song_slug_for_music(music)
            dest = library_dest_for_slug(slug, ".txt", cfg)
            self.assertTrue(dest.is_file())
            index = load_lyrics_index(cfg)
            self.assertIn(slug, index)

    def test_add_lyrics_to_library_and_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            music = self._track(cfg)
            lyrics_src = Path(tmp) / "external.txt"
            lyrics_src.write_text("hello world\nsecond line\n", encoding="utf-8")
            res = add_lyrics(music_file=music, lyrics_file=lyrics_src, cfg=cfg)
            self.assertEqual(res["status"], "ok")
            slug = res["song_slug"]
            self.assertTrue(Path(res["library_file"]).is_file())
            self.assertTrue(Path(res["sidecar_file"]).is_file())
            path, source = resolve_lyrics_for_music(music, cfg)
            self.assertIsNotNone(path)
            self.assertIn(source, ("sidecar", "library"))

    def test_library_lookup_when_no_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            music = self._track(cfg)
            slug = song_slug_for_music(music)
            dest = library_dest_for_slug(slug, ".txt", cfg)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("a\nb\nc\n", encoding="utf-8")
            index = {slug: {"lyrics_file": str(dest), "source_file": str(dest), "imported_at": "t"}}
            Path(cfg["lyrics_library_index"]).parent.mkdir(parents=True, exist_ok=True)
            Path(cfg["lyrics_library_index"]).write_text(json.dumps(index), encoding="utf-8")
            found = find_lyrics_in_library(music, cfg)
            self.assertEqual(found, dest)
            path, source = resolve_lyrics_for_music(music, cfg)
            self.assertEqual(source, "library")

    def test_build_missing_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            self._track(cfg)
            self._track(cfg, name="hope_song_001.mp3", lyrics="one\ntwo\n")
            report = run_lyrics_build(Path(cfg["music_dir"]), cfg=cfg)
            self.assertEqual(report["total_tracks"], 2)
            self.assertEqual(report["tracks_with_lyrics"], 1)
            csv_path = Path(report["missing_lyrics_csv"])
            self.assertTrue(csv_path.is_file())

    def test_coverage_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            self._track(cfg, lyrics="x\ny\n")
            report = run_lyrics_report(Path(cfg["music_dir"]), cfg=cfg)
            self.assertEqual(report["total_tracks"], 1)
            self.assertEqual(report["tracks_with_lyrics"], 1)
            self.assertTrue(Path(report["report_json"]).is_file())
            self.assertTrue(Path(report["report_csv"]).is_file())
            self.assertIn("breakdown_by_album", report)

    def test_never_overwrites_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            music = self._track(cfg, lyrics="original one\noriginal two\n")
            import_lyrics_from_library(Path(cfg["music_dir"]), cfg=cfg)
            slug = song_slug_for_music(music)
            dest = library_dest_for_slug(slug, ".txt", cfg)
            original = dest.read_text(encoding="utf-8")
            new_src = Path(tmp) / "new.txt"
            new_src.write_text("new one\nnew two\n", encoding="utf-8")
            add_lyrics(music_file=music, lyrics_file=new_src, cfg=cfg)
            self.assertEqual(dest.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
