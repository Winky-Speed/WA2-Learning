"""Use tiny local fixtures for the real scheduler, receipts and packaging checks."""
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src import components as c, incremental as inc
from src.installer import package, recipe


class IncrementalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        src = root/'src'
        self.enterContext(patch.multiple(c, ROOT=root, SRC=src, LOCAL=root/'.local'))
        self.enterContext(patch.dict(os.environ, SystemRoot=str(root)))
        self.enterContext(redirect_stdout(io.StringIO()))
        for name in ('requirements.txt', 'tests/verify_script.py', 'tests/test_mod.py',
                     'tests/layout_test.c', 'tests/hotkey_test.c', 'readings/round1.csv',
                     'readings/round2.csv', 'src/engine/compiler.py', 'src/engine/text.c',
                     'src/lookup/ui.inc', 'src/subtitles/latin.py', 'src/subtitles/prepare.py',
                     'src/editions/refined/version.py', 'src/editions/refined/adapter.py',
                     'src/editions/refined/hashes.json', 'src/editions/ckgal/ckgal.inc',
                     'src/editions/ckgal/adapter.py', 'src/editions/ckgal/hashes.json',
                     'src/editions/ultimate/version.py', 'src/editions/ultimate/adapter.py',
                     'src/editions/ultimate/hashes.json',
                     'src/installer/recipe.py', 'src/installer/ModSetup.cs', 'src/installer/package.py',
                     'src/installer/Guide.txt', 'src/installer/Learning.ico', 'src/installer/WA2-Learning.ini',
                     'Microsoft.NET/Framework64/v4.0.30319/csc.exe'):
            file = root/name
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text(name, encoding='ascii')
        (root/'requirements.txt').write_text('Pillow==1\npefile==1\n', encoding='ascii')
        self.games = {key: root/key for key in reversed(c.EDITIONS)}
        self.events = []
        self.enterContext(patch.object(inc.ck, 'BASELINE', c.workspace('refined')/'build/WA2Text.dat'))
        self.enterContext(patch.object(inc.ck, 'ROUND2_SHA', recipe.sha(b'refined')))
        self.enterContext(patch.object(recipe, 'edition_info', self.info))
        self.enterContext(patch.object(inc.ck, 'variant', return_value=({}, recipe.sha(b'ckgal'))))
        for adapter in (inc.ck, inc.refined, inc.ultimate):
            self.enterContext(patch.object(adapter, 'build', self.prepare))
        self.enterContext(patch.object(inc, 'make_fonts', self.fonts))
        self.enterContext(patch.object(inc, 'compile_engine', self.compile))
        self.enterContext(patch.object(package, 'destination', self.destination))
        self.enterContext(patch.object(package, 'package_installer', self.emit))
        self.enterContext(patch.object(inc.subprocess, 'run', self.verify))

    def info(self, key):
        game = 'WA2_chs.exe' if key == 'ckgal' else 'WA2.exe'
        return {}, game, recipe.sha(b'exe'), recipe.sha(key.encode()), 1

    def fonts(self, folder):
        self.events.append('fonts')
        folder.mkdir(exist_ok=True)
        (folder/'latin.h').write_bytes(b'glyph')

    def prepare(self, game, *, subtitles_only):
        self.assertTrue(subtitles_only)
        key = game.name
        self.events.append(key+' data')
        folder = c.workspace(key)
        (folder/'build').mkdir(exist_ok=True, parents=True)
        (folder/'build/WA2Text.dat').write_bytes(key.encode())
        (folder/'build/WA2-Learn.exe').write_bytes(b'exe')
        (folder/'recipe.gz').write_bytes(key.encode())
        _, _, installed, database, _ = self.info(key)
        c.record(key, 'profile', 'recipe.gz', edits=[200, 1, 10, [[1, 9]]],
                 installed=installed, database=database)

    def compile(self, folder, *, ckgal, ultimate, target):
        key = folder.parent.name
        self.assertEqual(ckgal, key == 'ckgal')
        self.assertEqual(ultimate, key == 'ultimate')
        self.events.append(key+' '+target)
        if target == 'engine':
            data = c.checksum(c.inputs(key, 'renderer'))
            (folder/'build/WA2Text.dll').write_bytes(data.encode())
            c.record(key, 'renderer', 'build/WA2Text.dll')

    def destination(self, key):
        return c.LOCAL/(key or 'universal'), 'setup', 'mod'

    def emit(self, folder, profiles, setup, archive):
        self.events.append(folder.name+' pack')
        folder.mkdir(exist_ok=True)
        data = c.checksum([code for code, _ in profiles]).encode()
        (folder/(setup+'.exe')).write_bytes(data)
        (folder/(archive+'.zip')).write_bytes(data)

    def verify(self, cmd, check):
        self.assertTrue(check)
        self.events.append('verify '+str(cmd[-1]))

    def run_build(self, **kwargs):
        self.events.clear()
        inc.build(self.games, **kwargs)
        return list(self.events)

    def test_cold_warm_and_full(self):
        cold = self.run_build()
        self.assertEqual(cold, ['fonts', 'refined data', 'refined engine', 'refined hotkeys',
                                'refined layout', 'ckgal data', 'ckgal engine', 'ckgal hotkeys',
                                'ckgal layout', 'ultimate data', 'ultimate engine', 'ultimate hotkeys',
                                'ultimate layout', 'refined pack', 'universal pack', 'verify --universal'])
        (c.SRC/'lookup/ui.inc').touch()
        self.assertEqual(self.run_build(), [])
        self.assertEqual(self.run_build(force=True), cold)
        self.assertEqual(self.run_build(), [])

    def test_scoped_changes(self):
        self.run_build()
        (c.SRC/'editions/ckgal/ckgal.inc').write_bytes(b'legacy')
        self.assertEqual(self.run_build(), ['ckgal engine', 'ckgal hotkeys', 'ckgal layout',
                                            'universal pack', 'verify --universal'])
        (c.SRC/'lookup/ui.inc').write_bytes(b'F8')
        events = self.run_build()
        for key in c.EDITIONS:
            self.assertIn(key+' engine', events)
            self.assertNotIn(key+' data', events)
        (c.SRC/'installer/Guide.txt').write_bytes(b'guide')
        self.assertEqual(self.run_build(), ['refined pack', 'universal pack'])
        (c.ROOT/'readings/round2.csv').write_bytes(b'reviewed')
        self.assertEqual(self.run_build(), ['refined data', 'ckgal data', 'ultimate data'])
        (c.ROOT/'tests/layout_test.c').write_bytes(b'layout')
        self.assertEqual(self.run_build(), ['refined layout', 'ckgal layout', 'ultimate layout'])
        (c.ROOT/'tests/test_mod.py').write_bytes(b'installer')
        self.assertEqual(self.run_build(), ['verify --universal'])

    def test_damage_or_tool_change(self):
        self.run_build()
        (c.LOCAL/'universal/mod.zip').write_bytes(b'truncated')
        self.assertEqual(self.run_build(), ['universal pack'])
        (c.workspace('refined')/'build/WA2Text.dat').unlink()
        (c.workspace('ckgal')/'profile.json').write_bytes(b'{')
        self.assertEqual(self.run_build(), ['refined data', 'ckgal data'])
        (c.ROOT/'requirements.txt').write_text('Pillow==1\npefile==2\n', encoding='ascii')
        self.assertEqual(self.run_build(), ['refined data', 'ckgal data', 'ultimate data'])
        (c.ROOT/'Fonts').mkdir()
        (c.ROOT/'Fonts/YuGothB.ttc').write_bytes(b'changed')
        events = self.run_build()
        self.assertIn('fonts', events)
        self.assertIn('ckgal engine', events)
        self.assertNotIn('refined data', events)

    def test_failed_test_does_not_become_a_hit(self):
        self.run_build()
        with patch.object(inc.subprocess, 'run', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.run_build(force=True)
        self.assertEqual(self.run_build(), ['verify --universal'])
        self.assertEqual(self.run_build(), [])

    def test_partial_build_and_changed_backup(self):
        self.run_build()
        folder = self.games['ckgal']
        folder.mkdir()
        (folder/'WA2_chs.exe.wa2-original').write_bytes(b'new backup')
        self.assertEqual(self.run_build(), ['verify --universal'])
        self.games = {'ckgal': folder}
        self.assertEqual(self.run_build(), ['ckgal pack', 'verify --ck-only'])
        self.assertEqual(self.run_build(), [])
        inc.ck.BASELINE.unlink()
        with self.assertRaises(SystemExit):
            self.run_build()

    def test_ultimate_standalone_and_two_profile_subset(self):
        self.games.pop('ckgal')
        self.assertNotIn('ckgal data', self.run_build())
        (c.SRC/'editions/ultimate/version.py').write_bytes(b'new version')
        self.assertEqual(self.run_build(), ['ultimate data'])
        self.games.pop('refined')
        self.assertIn('ultimate pack', self.run_build())
        self.assertEqual(self.run_build(), [])
