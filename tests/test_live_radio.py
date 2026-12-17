"""Tests for StateVerge Music live radio module."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from stateverge.live_radio.config import LiveRadioConfig, LiveRadioError, load_config
from stateverge.live_radio.ffmpeg_runner import build_ffmpeg_command, command_summary
from stateverge.live_radio.health import HealthLevel, run_health
from stateverge.live_radio.playlist import write_playlist
from stateverge.live_radio.scanner import MediaItem, scan_music, scan_videos, select_video


def _fake_probe(*, duration: float = 1200.0, width: int = 1920, height: int = 1080, audio_only: bool = False) -> str:
    if audio_only:
        payload = {
            "format": {"duration": str(duration)},
            "streams": [{"codec_type": "audio", "duration": str(duration)}],
        }
    else:
        payload = {
            "format": {"duration": str(duration)},
            "streams": [{"codec_type": "video", "width": width, "height": height, "duration": str(duration)}],
        }
    return json.dumps(payload)


class TestLiveRadioConfig(unittest.TestCase):
    def test_stream_key_missing_raises(self) -> None:
        cfg = LiveRadioConfig()
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(LiveRadioError) as ctx:
                cfg.stream_key()
        self.assertIn("YOUTUBE_STREAM_KEY", str(ctx.exception))

    def test_rtmp_url_masks_key_in_summary_only(self) -> None:
        cfg = LiveRadioConfig()
        with mock.patch.dict(os.environ, {"YOUTUBE_STREAM_KEY": "secret-key-123"}):
            self.assertTrue(cfg.rtmp_url().endswith("/secret-key-123"))

    def test_load_config_from_repo(self) -> None:
        cfg = load_config()
        self.assertEqual(cfg.channel, "stateverge_music")
        self.assertEqual(cfg.channel_title, "StateVerge Music")
        self.assertFalse(cfg.recursive_scan)
        self.assertEqual(cfg.video_pool_dir.name, "iphone air")


class TestScanner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.video_dir = self.root / "iphone air"
        self.music_dir = self.root / "music"
        self.video_dir.mkdir()
        self.music_dir.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _cfg(self) -> LiveRadioConfig:
        return LiveRadioConfig(
            video_pool_dir=self.video_dir,
            recursive_scan=False,
            music_dir=self.music_dir,
            output_dir=self.root / "out",
            video_min_size_mb=0.001,
            video_min_duration_sec=10,
            video_min_width=640,
            video_min_height=360,
            audio_min_size_mb=0.001,
            audio_min_duration_sec=1,
        )

    def test_scan_videos_root_only(self) -> None:
        good = self.video_dir / "night.mp4"
        good.write_bytes(b"x" * 2000)
        sub = self.video_dir / "nested"
        sub.mkdir()
        (sub / "hidden.mp4").write_bytes(b"x" * 2000)

        cfg = self._cfg()
        with mock.patch(
            "stateverge.live_radio.scanner._ffprobe",
            side_effect=lambda p: json.loads(_fake_probe(duration=900)),
        ):
            videos = scan_videos(cfg)
        self.assertEqual(len(videos), 1)
        self.assertEqual(videos[0].path.name, "night.mp4")

    def test_recursive_scan_rejected(self) -> None:
        cfg = self._cfg()
        cfg.recursive_scan = True
        with self.assertRaises(LiveRadioError):
            scan_videos(cfg)

    def test_scan_music_recursive(self) -> None:
        deep = self.music_dir / "album"
        deep.mkdir()
        track = deep / "song.mp3"
        track.write_bytes(b"x" * 2000)
        cfg = self._cfg()
        with mock.patch(
            "stateverge.live_radio.scanner._ffprobe",
            side_effect=lambda p: json.loads(_fake_probe(duration=60, audio_only=True)),
        ):
            tracks = scan_music(cfg)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].path.name, "song.mp3")

    def test_select_video_prefers_largest(self) -> None:
        cfg = self._cfg()
        cfg.shuffle_video = False
        a = MediaItem(path=Path("/a.mp4"), duration_sec=100, size_bytes=1, width=1920, height=1080)
        b = MediaItem(path=Path("/b.mp4"), duration_sec=100, size_bytes=1, width=1280, height=720)
        chosen = select_video(cfg, [a, b])
        self.assertEqual(chosen.path, Path("/a.mp4"))


class TestPlaylist(unittest.TestCase):
    def test_write_playlist_escapes_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            cfg = LiveRadioConfig(output_dir=out, shuffle_music=False)
            tracks = [
                MediaItem(path=Path("/tmp/a song.mp3"), duration_sec=60, size_bytes=1000),
                MediaItem(path=Path("/tmp/b.mp3"), duration_sec=60, size_bytes=1000),
            ]
            path = write_playlist(cfg, tracks)
            text = path.read_text(encoding="utf-8")
            self.assertIn("a song.mp3", text)
            self.assertEqual(len(text.strip().splitlines()), 2)


class TestFfmpegRunner(unittest.TestCase):
    def test_command_summary_hides_rtmp_key(self) -> None:
        cmd = ["ffmpeg", "-f", "flv", "rtmp://a.rtmp.youtube.com/live2/secret"]
        summary = command_summary(cmd)
        self.assertIn("rtmp://***", summary)
        self.assertNotIn("secret", summary)

    def test_build_ffmpeg_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "v.mp4"
            playlist = root / "live_music_playlist.txt"
            video.write_bytes(b"v")
            playlist.write_text("file '/tmp/a.mp3'\n", encoding="utf-8")
            cfg = LiveRadioConfig()
            with mock.patch.dict(os.environ, {"YOUTUBE_STREAM_KEY": "abc"}):
                with mock.patch("stateverge.live_radio.ffmpeg_runner.shutil.which", return_value="/usr/bin/ffmpeg"):
                    cmd = build_ffmpeg_command(
                        cfg,
                        video=MediaItem(path=video, duration_sec=100, size_bytes=1, width=1920, height=1080),
                        playlist=playlist,
                    )
            self.assertIn("-stream_loop", cmd)
            self.assertIn("-1", cmd)
            self.assertTrue(any(part.startswith("rtmp://") for part in cmd))


class TestHealth(unittest.TestCase):
    def test_health_fails_without_stream_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video_dir = root / "videos"
            music_dir = root / "music"
            video_dir.mkdir()
            music_dir.mkdir()
            (video_dir / "night.mp4").write_bytes(b"x" * 2000)
            (music_dir / "a.mp3").write_bytes(b"x" * 2000)
            cfg = LiveRadioConfig(
                video_pool_dir=video_dir,
                music_dir=music_dir,
                output_dir=root / "out",
                video_min_size_mb=0.001,
                video_min_duration_sec=10,
                video_min_width=640,
                video_min_height=360,
                audio_min_size_mb=0.001,
                audio_min_duration_sec=1,
            )
            probe = _fake_probe(duration=900)
            audio_probe = _fake_probe(duration=60, audio_only=True)
            with mock.patch.dict(os.environ, {}, clear=True):
                with mock.patch("stateverge.live_radio.health._tool_ok", return_value=(True, "ffmpeg ok")):
                    with mock.patch(
                        "stateverge.live_radio.scanner._ffprobe",
                        side_effect=lambda p: json.loads(audio_probe if p.suffix == ".mp3" else probe),
                    ):
                        report = run_health(cfg, require_stream_key=True)
            self.assertEqual(report.overall, HealthLevel.FAIL)
            names = [c.name for c in report.checks if c.level == HealthLevel.FAIL]
            self.assertIn("stream_key", names)


if __name__ == "__main__":
    unittest.main()
