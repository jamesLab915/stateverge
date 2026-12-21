import json
import tempfile
import unittest
from pathlib import Path
from stateverge_super_agent.core import ged_materials as g


class GedMaterials(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'ged-materials'
        self.root.mkdir()
        sources = self.root / 'sources'
        sources.mkdir()
        src = sources / 'lesson.md'
        src.write_text('local lesson', encoding='utf-8')
        video = sources / 'sample.mp4'
        video.write_bytes(b'\x00\x00\x00\x18ftypisom' + b'\x00' * 32)
        self.video_dir = self.root / 'videos'
        self.cfg = {
            'materials_dir': self.root,
            'video_dir': self.video_dir,
            'allow_network_collect': False,
            'max_video_bytes': 1024,
            'max_download_bytes': 1024,
            'authorized_local_sources': [
                {'id': 'local-lesson', 'path': src, 'dest_name': 'lesson.md', 'title': 'local lesson'}
            ],
            'authorized_video_sources': [
                {'id': 'local-video', 'path': video, 'dest_name': 'sample.mp4'}
            ],
            'authorized_public_downloads': [
                {'id': 'allowed-pdf', 'url': 'https://www.collectedny.org/example.pdf',
                 'license': 'CC BY-NC 4.0', 'filename': 'example.pdf', 'title': 'example'}
            ],
        }

    def test_path_escape_denied(self):
        for name in ('../secret.md', '..', 'a/b.md', '/tmp/x', 'foo\\bar'):
            with self.assertRaises(g.GedDenied):
                g.resolve_material(self.root, name)

    def test_symlink_escape_denied(self):
        outside = Path(self.root).parent / 'outside.md'
        outside.write_text('nope', encoding='utf-8')
        link = self.root / 'escape.md'
        link.symlink_to(outside)
        with self.assertRaises(g.GedDenied):
            g.read_material('escape.md', config=self.cfg)

    def test_write_requires_authorization(self):
        with self.assertRaises(g.GedDenied):
            g.write_material('note.md', 'hello', allow_write=False, config=self.cfg)
        result = g.write_material('note.md', 'hello', allow_write=True, config=self.cfg)
        self.assertTrue(result['written'])
        self.assertEqual((self.root / 'note.md').read_text(encoding='utf-8'), 'hello')

    def test_collect_allowlist_and_audit(self):
        with self.assertRaises(g.GedDenied):
            g.collect_local('https://ged.com/', allow_write=True, config=self.cfg)
        collected = g.collect_local('local-lesson', allow_write=True, config=self.cfg)
        self.assertEqual(collected['name'], 'lesson.md')
        lines = (self.root / 'audit.jsonl').read_text(encoding='utf-8').strip().splitlines()
        actions = [json.loads(line)['action'] for line in lines]
        self.assertIn('collect', actions)
        denied = [json.loads(line) for line in lines if not json.loads(line)['allowed']]
        self.assertTrue(denied)

    def test_video_allow_and_deny(self):
        with self.assertRaises(g.GedDenied):
            g.collect_video('local-video', allow_write=False, config=self.cfg)
        with self.assertRaises(g.GedDenied):
            g.collect_video('not-authorized', allow_write=True, config=self.cfg)
        collected = g.collect_video('local-video', allow_write=True, config=self.cfg)
        self.assertEqual(collected['name'], 'sample.mp4')
        self.assertTrue((self.video_dir / 'sample.mp4').is_file())

    def test_search_checksum_classify_progress(self):
        g.collect_local('local-lesson', allow_write=True, config=self.cfg)
        hits = g.search_materials('lesson', config=self.cfg)
        self.assertTrue(hits['hits'])
        digest = g.checksum_material('lesson.md', config=self.cfg)
        self.assertEqual(len(digest['sha256']), 64)
        classified = g.classify_material('lesson.md', allow_write=True, config=self.cfg)
        self.assertEqual(classified['category'], 'ged-notes')
        self.assertEqual(g.task_progress(config=self.cfg)['state'], 'CLASSIFIED')

    def test_download_deny_and_stop(self):
        with self.assertRaises(g.GedDenied):
            g.download_public('allowed-pdf', allow_write=False, config=self.cfg)
        with self.assertRaises(g.GedDenied):
            g.download_public('ged-com', allow_write=True, config=self.cfg)
        g.engage_stop(config=self.cfg)
        with self.assertRaises(g.GedDenied):
            g.write_material('note.md', 'hello', allow_write=True, config=self.cfg)
        with self.assertRaises(g.GedDenied):
            g.download_public('allowed-pdf', allow_write=True, config=self.cfg)
        g.clear_stop(config=self.cfg)
        report = g.error_report(config=self.cfg)
        self.assertTrue(report['errors'])
        self.assertFalse(report['stopped'])
