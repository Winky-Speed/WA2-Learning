"""No Windows SDK, compiler or game files are needed for these boundary tests."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build
from src import components
from src.installer import package, recipe


class ComponentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(components, 'LOCAL', self.root))

    def fixture(self, edition):
        folder = components.workspace(edition)
        (folder/'build').mkdir(parents=True)
        (folder/'recipe.gz').write_bytes(b'index')
        (folder/'build/WA2Text.dll').write_bytes(edition.encode())
        _, _, installed, database, _ = recipe.edition_info(edition)
        components.record(edition, 'profile', 'recipe.gz', edits=[200, 1, 10, [[1, 9]]],
                          installed=installed, database=database)
        components.record(edition, 'renderer', 'build/WA2Text.dll')
        return folder

    def test_no_game_lookup(self):
        with (patch.object(build, 'resolve_games', side_effect=AssertionError),
              patch.object(build, 'cmake_target') as target):
            build.main(['--engine', '--edition', 'ckgal'])
            target.assert_called_once_with('engine', 'ckgal', False)
            for key in components.EDITIONS:
                self.fixture(key)
            with patch.object(package, 'package_installer') as emit:
                build.main(['--package-only'])
                self.assertEqual(len(emit.call_args.args[1]), 3)
                build.main(['--package-only', '--edition', 'refined'])
                self.assertEqual(len(emit.call_args.args[1]), 1)
            build.main(['--installer'])
            target.assert_called_with('installer', None)

    def test_strict_pack_rejects_incomplete_components(self):
        folder = self.fixture('refined')
        with patch.object(package, 'package_installer') as emit, redirect_stderr(io.StringIO()):
            for name in ['recipe.gz', 'profile.json', 'build/WA2Text.dll', 'renderer.json']:
                path = folder/name
                data = path.read_bytes()
                path.write_bytes(b'wrong')
                with self.assertRaises(SystemExit) as err:
                    build.main(['--package-only', '--edition', 'refined'])
                self.assertEqual(err.exception.code, 2)
                path.write_bytes(data)
            with self.assertRaises(SystemExit):
                build.main(['--package-only'])
            emit.assert_not_called()

    def test_stale_inputs_and_crossed_editions(self):
        a = self.fixture('refined')
        b = self.fixture('ckgal')
        with patch.object(components, 'inputs', return_value={}):
            with self.assertRaisesRegex(ValueError, '源文件已变化'):
                package.profile('refined')
        (b/'renderer.json').write_bytes((a/'renderer.json').read_bytes())
        with self.assertRaisesRegex(ValueError, '版本信息'):
            package.profile('ckgal')

    def test_only_request_missing_engine(self):
        self.fixture('refined')
        self.fixture('ultimate')
        ck = self.fixture('ckgal')
        (ck/'build/WA2Text.dll').unlink()
        with (patch.object(build, 'resolve_games', side_effect=AssertionError),
              patch.object(build, 'cmake_target') as target):
            build.main(['--installer'])
            self.assertEqual([c.args for c in target.call_args_list if not c.kwargs.get('check')],
                             [('engine', 'ckgal'), ('installer', None)])

    def test_subtitle_only_dispatch(self):
        paths = {'refined': self.root/'r', 'ckgal': self.root/'c'}
        with (patch.object(build, 'resolve_games', return_value=paths),
              patch.object(build.refined, 'build') as first, patch.object(build.ck, 'build') as second,
              patch.object(build, 'cmake_target', side_effect=AssertionError)):
            build.main(['--subtitles'])
            first.assert_called_once_with(paths['refined'], subtitles_only=True)
            second.assert_called_once_with(paths['ckgal'], subtitles_only=True)

    def test_only_integers_in_profile(self):
        for values in [None, [200, 1, 10, [[1, '0']]], [200, 1, 10, [[-1, 3]]],
                       [200, 1, 10, [[True, 0]]], [200, 1, 10, [[0, 256]]]]:
            with self.assertRaises(ValueError):
                recipe.render_edits(values)
