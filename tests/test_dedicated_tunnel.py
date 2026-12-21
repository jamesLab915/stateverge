import json
import tempfile
import unittest
from pathlib import Path

from stateverge_super_agent.core.dedicated_tunnel import (
    PROFILE, build_profile, read_readonly_id, write_profile,
)

RO = 'tunnel_' + 'a' * 32
SB = 'tunnel_' + 'b' * 32
RESOURCE = 'https://localhost:18784/mcp'
ISSUER = 'https://auth.example.test/'


class DedicatedTunnelTests(unittest.TestCase):
    def test_scoped_profile(self):
        profile = build_profile(SB, RO, RESOURCE, ISSUER)
        self.assertEqual(profile['control_plane']['tunnel_id'], SB)
        self.assertEqual(profile['control_plane']['api_key'], 'env:CONTROL_PLANE_API_KEY')
        self.assertEqual(profile['health']['listen_addr'], '127.0.0.1:18785')
        self.assertEqual(profile['mcp']['server_urls'], [{'channel': 'main', 'url': RESOURCE}])
        self.assertEqual(profile['mcp']['oauth_trusted_origins'], ['https://auth.example.test'])

    def test_shared_or_invalid_identity_denied(self):
        with self.assertRaises(PermissionError):
            build_profile(RO, RO, RESOURCE, ISSUER)
        with self.assertRaises(ValueError):
            build_profile('foo', RO, RESOURCE, ISSUER)

    def test_external_or_readonly_endpoint_denied(self):
        for endpoint in ('https://remote.test:18784/mcp', 'https://localhost:18764/mcp',
                         'http://localhost:18784/mcp', RESOURCE + '?x=1'):
            with self.subTest(endpoint=endpoint), self.assertRaises(PermissionError):
                build_profile(SB, RO, endpoint, ISSUER)

    def test_private_profile_id_and_ambiguous_input(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'readonly.yaml'
            path.write_text(f'control_plane:\n  tunnel_id: "{RO}"\n')
            path.chmod(0o600)
            self.assertEqual(read_readonly_id(path), RO)
            path.write_text(f'tunnel_id: {RO}\ntunnel_id: {SB}\n')
            with self.assertRaises(ValueError):
                read_readonly_id(path)

    def test_idempotence_and_no_overwrite(self):
        profile = build_profile(SB, RO, RESOURCE, ISSUER)
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d) / 'profiles'
            path = write_profile(directory, profile)
            self.assertEqual(path.name, PROFILE + '.yaml')
            self.assertEqual(json.loads(path.read_text()), profile)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(write_profile(directory, profile), path)
            other = build_profile('tunnel_' + 'c' * 32, RO, RESOURCE, ISSUER)
            with self.assertRaises(PermissionError):
                write_profile(directory, other)
            self.assertEqual(json.loads(path.read_text()), profile)

    def test_symlink_denied(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d) / 'profiles'
            directory.mkdir(mode=0o700)
            target = Path(d) / 'target'
            target.write_text('untouched')
            target.chmod(0o600)
            (directory / (PROFILE + '.yaml')).symlink_to(target)
            with self.assertRaises(PermissionError):
                write_profile(directory, build_profile(SB, RO, RESOURCE, ISSUER))
            self.assertEqual(target.read_text(), 'untouched')
