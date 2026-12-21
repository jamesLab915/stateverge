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
            'authorized_local_sources': [
                {'id': 'local-lesson', 'path': src, 'dest_name': 'lesson.md'}
            ],
            'authorized_video_sources': [
                {'id': 'local-video', 'path': video, 'dest_name': 'sample.mp4'}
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
        bad = self.root / 'sources' / 'bad.txt'
        bad.write_text('not a video', encoding='utf-8')
        self.cfg['authorized_video_sources'].append({'id': 'bad-type', 'path': bad, 'dest_name': 'bad.mp4'})
        with self.assertRaises(g.GedDenied):
            g.collect_video('bad-type', allow_write=True, config=self.cfg)
