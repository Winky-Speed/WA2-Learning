"""Portable checks for the developer entry point and repository links."""
import contextlib
import hashlib
import io
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

import build


class BuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.refined = self.base / '精修 版'
        self.ck = self.base / 'CK-GAL'
        for folder in (self.refined, self.ck):
            folder.mkdir()
            (folder/'WA2.exe').touch()
            (folder/'script.pak').touch()
        (self.refined/'script_cn.pak').touch()
        (self.ck/'WA2_chs.exe').touch()

    def test_detection(self):
        self.assertEqual(build.detect(self.refined/'WA2.exe'), ('refined', self.refined))
        self.assertEqual(build.detect(self.ck), ('ckgal', self.ck))
        (self.ck/'script_jp.pak').touch()
        for p in (self.ck, self.base, self.base/'missing', build.ROOT):
            with self.assertRaises(ValueError):
                build.detect(p)

    def test_ultimate_uses_own_profile(self):
        (self.refined/'mpdyn.dll').touch()
        self.assertEqual(build.detect(self.refined/'WA2.exe'), ('ultimate', self.refined))
        with patch.object(build.ultimate, 'check') as check:
            build.main(['--check','--ultimate',str(self.refined)])
            check.assert_called_once_with(self.refined)
        (self.refined/'d3d9.dll').touch()
        (self.ck/'wa2s.dll').touch()
        for mixed in [self.refined, self.ck]:
            with self.assertRaises(ValueError):
                build.detect(mixed)

    def test_config_and_cli(self):
        config = self.base/'games.json'
        config.write_text('{"games":["CK-GAL","精修 版"]}', encoding='utf-8-sig')
        with (patch.object(build, 'CONFIG', config),
              patch.object(build.refined, 'check') as first,
              patch.object(build.ck, 'check') as second,
              patch.object(build.refined, 'build') as make_refined,
              patch.object(build.ck, 'build') as make_ck,
              patch('src.incremental.build') as incremental):
            build.main(['--check'])
            first.assert_called_once_with(self.refined)
            second.assert_called_once_with(self.ck)
            make_refined.assert_not_called()
            make_ck.assert_not_called()
            build.main(['--ckgal', str(self.ck)])
            make_refined.assert_not_called()
            make_ck.assert_not_called()
            incremental.assert_called_once_with({'ckgal': self.ck}, force=False)
            build.main([])
            games = {'ckgal': self.ck, 'refined': self.refined}
            incremental.assert_called_with(games, force=False)
            build.main(['--full'])
            incremental.assert_called_with(games, force=True)
            build.main([str(self.refined), '--launcher'])
            make_refined.assert_called_once_with(self.refined, baseline=False, pilot=False, launcher=True)
            self.assertEqual(incremental.call_count, 3)
        config.write_text('{"games":[]}', encoding='utf8')
        with self.assertRaises(ValueError):
            build.configured_games(config)

    def test_legacy_packaging_never_requires_ultimate(self):
        with patch('src.installer.package.pack') as pack:
            build.ck.build(self.ck, self.refined, package_only=True)
            pack.assert_called_once_with(selected=('refined', 'ckgal'))
            pack.reset_mock()
            build.ck.build(self.ck, package_only=True)
            pack.assert_called_once_with('ckgal')

    def test_translation_hashes_are_separate(self):
        pak = self.ck/'ck-gal.pak'
        original = hashlib.sha256(b'base').hexdigest()
        revised = hashlib.sha256(b'updated').hexdigest()
        with (patch.dict(build.ck.HASHES, {'ck-gal.pak': original}),
              patch.object(build.ck, 'REVISION_SHA', revised)):
            pak.write_bytes(b'base')
            hashes, data = build.ck.variant(self.ck)
            self.assertEqual((hashes['ck-gal.pak'], data), (original, build.ck.DATA_SHA))
            pak.write_bytes(b'updated')
            hashes, data = build.ck.variant(self.ck)
            self.assertEqual((hashes['ck-gal.pak'], data), (revised, build.ck.REVISION_DATA_SHA))
            self.assertEqual(build.ck.HASHES['ck-gal.pak'], original)
            pak.write_bytes(b'unknown')
            with self.assertRaisesRegex(ValueError, 'ck-gal'):
                build.ck.variant(self.ck)

    def test_invalid_inputs(self):
        first, second = str(self.refined), str(self.ck)
        with contextlib.redirect_stderr(io.StringIO()):
            for args in ([first, first], ['--ckgal', first], [second, '--baseline'],
                         [second, '--launcher'], [first, second, '--baseline']):
                with self.assertRaises(SystemExit) as err:
                    build.main(args)
                self.assertEqual(err.exception.code, 2)

    def test_missing_or_stale_refined_data(self):
        data = self.base/'test.dat'
        with patch.object(build.ck, 'BASELINE', data):
            for _ in range(2):
                with self.assertRaisesRegex(SystemExit, '精修版'):
                    build.ck.require_baseline()
                data.write_bytes(b'old')


class DocumentationTest(unittest.TestCase):
    def test_local_links(self):
        for file in ('README.md', 'AGENTS.md', 'proofreading/GLOSSARY.md'):
            doc = build.ROOT/file
            text = doc.read_text('utf8')
            links = re.findall(r'\]\(([^)\s]+)\)|<img\s+src="([^"]+)"', text)
            self.assertTrue(links)
            for link, img in links:
                dst = link or img
                if '://' in dst:
                    continue
                path, _, anchor = dst.partition('#')
                target = doc.parent/path if path else doc
                self.assertTrue(target.exists(), f'{file} -> {dst}')
                if anchor and target.name == 'README.md':
                    heads = re.findall(r'^#+ (.+)$', target.read_text('utf8'), re.M)
                    slugs = {re.sub(r'[^\w -]', '', h.lower()).replace(' ', '-') for h in heads}
                    self.assertIn(anchor, slugs, dst)
