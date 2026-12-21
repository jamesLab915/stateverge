import json
import os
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
        self.cfg = {
            'materials_dir': self.root,
            'allow_network_collect': False,
            'authorized_local_sources': [
                {'id': 'local-lesson', 'path': src, 'dest_name': 'lesson.md'}
            ],
        }
        self.flag = self.root / 'GED_WRITE'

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

    def test_write_requires_permission(self):
        with self.assertRaises(g.GedDenied):
            g.write_material('note.md', 'hello', allow_write=False, config=self.cfg, write_flag=self.flag)
        with self.assertRaises(g.GedDenied):
            g.write_material('note.md', 'hello', allow_write=True, config=self.cfg, write_flag=self.flag)
        self.flag.write_text('', encoding='utf-8')
        os.chmod(self.flag, 0o600)
        result = g.write_material('note.md', 'hello', allow_write=True, config=self.cfg, write_flag=self.flag)
        self.assertTrue(result['written'])
        self.assertEqual((self.root / 'note.md').read_text(encoding='utf-8'), 'hello')

    def test_collect_allowlist_and_audit(self):
        self.flag.write_text('', encoding='utf-8')
        os.chmod(self.flag, 0o600)
        with self.assertRaises(g.GedDenied):
            g.collect_local('https://ged.com/', allow_write=True, config=self.cfg, write_flag=self.flag)
        collected = g.collect_local('local-lesson', allow_write=True, config=self.cfg, write_flag=self.flag)
        self.assertEqual(collected['name'], 'lesson.md')
        lines = (self.root / 'audit.jsonl').read_text(encoding='utf-8').strip().splitlines()
        actions = [json.loads(line)['action'] for line in lines]
        self.assertIn('collect', actions)
        denied = [json.loads(line) for line in lines if not json.loads(line)['allowed']]
        self.assertTrue(denied)
