import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from stateverge.media_identity import (History, MediaIndex, fingerprints, review_legacy,
                                       safe_path, sample)

HD = (1920, 1080, 8)


class IdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'source'
        self.root.mkdir()
        self.old = self.base / 'a.mp4'
        self.new = self.root / 'a.mp4'
        self.old.write_bytes(b'left')
        self.new.write_bytes(b'next')
        self.db = sqlite3.connect(self.base / 'test.sqlite')
        self.addCleanup(self.db.close)
        self.index = MediaIndex(self.db)

    def check_media(self, history, meta=HD):
        return History(history).classify(self.new, self.root, meta)

    def test_same_name_and_size_different_bytes(self):
        self.assertEqual(self.check_media([self.old]), 'AVAILABLE')

    def test_same_bytes_renamed(self):
        other = self.base / 'renamed.mov'
        other.write_bytes(self.new.read_bytes())
        self.assertEqual(self.check_media([other]), 'DUPLICATE_BLOCKED')

    def test_link(self):
        alias = self.root / 'alias.mov'
        alias.symlink_to(self.new)
        self.assertEqual(self.check_media([alias]), 'DUPLICATE_BLOCKED')

    def test_escape(self):
        alias = self.root / 'escape.mov'
        alias.symlink_to(self.old)
        with self.assertRaises(ValueError):
            safe_path(alias, self.root)

    def test_short(self):
        self.assertEqual(self.check_media([], (1920, 1080, 3.99)), 'FILE_INVALID')

    def test_vertical(self):
        self.assertEqual(self.check_media([], (720, 1280, 4)), 'PORTRAIT')

    def test_bad_duration(self):
        self.assertEqual(self.check_media([], (720, 400, float('nan'))), 'FILE_INVALID')

    def test_missing_is_not_duplicate(self):
        self.assertEqual(self.check_media([self.base/'missing/a.mp4']), 'LEGACY_UNVERIFIED')

    def register(self, path):
        return self.index.register(path, self.root, 'fixture', 'CLEARED',
            [{'visual_quality': 80}], lambda p: dict(duration_seconds=4, width=720,
            height=400, fps=24), lambda p,t: fingerprints([bytes(range(72))], bytes(3200)))

    def test_published_content(self):
        mid = self.register(self.new)
        self.index.record(mid, 'PUBLISHED', 'fixture')
        self.assertEqual(History([], known_hashes=self.index.protected()).classify(
            self.new, self.root, HD), 'DUPLICATE_BLOCKED')
        self.assertEqual(self.index.health(1)['used'], 1)

    def test_alias_and_history(self):
        mid = self.register(self.new)
        second = self.root / 'b.mp4'
        second.write_bytes(self.new.read_bytes())
        self.assertEqual(self.register(second), mid)
        self.assertEqual(self.db.execute('SELECT count(*) FROM media_alias').fetchone()[0], 2)
        self.assertEqual(self.index.health(1)['estimated_videos'], 1)
        self.index.record(mid, 'USED', 'fixture')
        self.assertEqual(MediaIndex(self.db).protected(), {mid.split(':')[1]})

    def test_inventory(self):
        review_legacy(self.index, [(self.new,self.base/'gone')], self.root, History([]), lambda x:x)
        result = self.index.health(3)
        self.assertEqual((result['unverified'], result['broken_paths'], result['render_retries'],
                          result['replenish_clips']), (1,1,0,6))

    def test_fingerprints(self):
        with patch('stateverge.media_identity.subprocess.run',
                   side_effect=[Mock(stdout=bytes(72)) for _ in range(3)] +
                               [Mock(stdout=b'1'),Mock(stdout=bytes(3200))]):
            v, a = sample(self.new, 4)
        self.assertTrue(v.startswith('dhash-v1:'))
        self.assertEqual(a, 'energy-v1:0')

    def test_real_scanner_with_fixtures(self):
        import sys
        with patch.dict(sys.modules, {'stateverge_music.config': Mock()}):
            from mv_overlay.stateverge_music import footage as f
        spec = [{'path': str(self.root), 'root_only': True}]
        with patch.multiple(f, load_config=lambda: {}, _load_published_paths=lambda: {str(self.old)},
             _load_ledger_footage_paths=lambda:set(), _load_mv_artifact_paths=lambda cfg:set(),
             _load_forbidden_roots=lambda cfg:[], _normalize_source_roots=lambda cfg:spec,
             resolve_media_path=lambda p:p, _ffprobe_json=lambda p:{'streams':[
                dict(codec_type='video', width=1280, height=720, duration=6)]}):
            self.assertEqual(len(f.scan_landscape_clips()), 1)
            self.old.write_bytes(self.new.read_bytes())
            self.assertEqual(f.scan_landscape_clips(), [])

    def test_hold_survives_reopen_and_alias(self):
        review_legacy(self.index, [(self.new, self.base/'lost')], self.root, History([]), lambda x:x)
        alias = self.root/'alias.mp4'
        alias.symlink_to(self.new)
        with sqlite3.connect(self.base/'test.sqlite') as conn:
            new_index = MediaIndex(conn)
            self.assertTrue(new_index.on_hold(alias.resolve()))
            self.assertIn('VERIFY_LEGACY',new_index.health(2)['tasks'])
        conn.close()
        with self.assertRaises(ValueError):
            self.register(alias)

    def test_rights_default_and_no_audio(self):
        mid = self.index.register(self.new, self.root, 'fixture',
              probe_fn=lambda p: dict(duration_sec=6,width=1280,height=720,fps=30),
              sample_fn=lambda p,t: fingerprints([bytes(72)]))
        self.assertEqual(self.index.health(1)['rights_hold'], 1)
        self.assertEqual(self.db.execute('SELECT audio_fp FROM media_identity WHERE media_id=?',
                                        (mid,)).fetchone(),(None,))

    def test_invalid_history_blocks(self):
        import sys
        with patch.dict(sys.modules, {'stateverge_music.config': Mock(),
                    'stateverge_music.ledger': Mock(ledger_path=lambda:self.old)}):
            from mv_overlay.stateverge_music import footage as f
            with self.assertRaises(ValueError):
                f._load_ledger_footage_paths()

    def test_derived_and_outside_paths(self):
        import sys
        with patch.dict(sys.modules, {'stateverge_music.config': Mock()}):
            from mv_overlay.stateverge_music import footage as f
        self.assertTrue(f._is_burned_in_footage(self.root/'movie_subtitled.mp4'))
        self.assertTrue(f._is_under_forbidden_root(self.new,[self.root]))

    def test_read_only_inventory(self):
        from stateverge.media_identity import inventory_report
        self.register(self.new)
        self.assertEqual(inventory_report(self.base/'test.sqlite', 2)['replenish_clips'],3)
        with self.assertRaises(FileNotFoundError):
            inventory_report(self.base/'absent.sqlite', 1)
