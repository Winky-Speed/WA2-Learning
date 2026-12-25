"""Windows-only MOD round trip. Never install into the input game directory."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.local'
sys.path.insert(0, str(ROOT))
import build_ck


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def test(game, ck=False, cross=False):
    hashes = build_ck.HASHES if ck else json.loads((ROOT / 'hashes.json').read_text('utf8'))
    target = build_ck.GAME if ck else 'WA2.exe'
    backup = target + '.wa2-original'
    engine = build_ck.BUILD if ck else OUT / 'WA2-Native/engine'
    packages = [(OUT / 'WA2-Learning-Mod.zip', 'WA2-Learning-Setup.exe'),
                (build_ck.WORK.parent / (build_ck.PACKAGE+'.zip'), build_ck.SETUP+'.exe')]
    setup = packages[ck][1]
    with tempfile.TemporaryDirectory(dir=OUT, prefix='MOD 测试 ') as tmp:
        folder = Path(tmp)
        for package, installer in packages if cross else [packages[ck]]:
            with zipfile.ZipFile(package) as z:
                assert z.namelist() == [installer]
                z.extract(installer, folder)
        for name, expected in hashes.items():
            if name == 'WA2Text.dat':
                continue
            src = game / name
            if name == target and digest(src) != expected:
                src = game / backup
            assert digest(src) == expected, src
            shutil.copyfile(src, folder / name)
        (folder / 'untouched.sav').write_bytes(b'preserve')
        (folder / 'feedback.jsonl').write_bytes(b'{"action":"unsure"}\r\n')

        def run(action, expected=0, installer=setup):
            result = subprocess.run([folder / installer, '--' + action], cwd=folder, timeout=60)
            assert result.returncode == expected, action

        def snapshot():
            return {p.name: digest(p) for p in folder.iterdir()}

        initial = snapshot()
        if cross:
            run('install', 1, packages[not ck][1])
            assert snapshot() == initial
        run('install')
        run('verify')
        assert digest(folder / backup) == hashes[target]
        for name in (target, 'WA2Text.dll', 'WA2Text.dat'):
            ref = 'WA2-Learn.exe' if name == target else name
            assert digest(folder / name) == digest(engine / ref)
        installed = snapshot()
        assert all(installed[name] == value for name, value in initial.items() if name != target)
        if cross:
            run('restore', 1, packages[not ck][1])
            assert snapshot() == installed
        run('install', 1)
        assert snapshot() == installed
        run('restore')
        assert snapshot() == initial
        for name in ('WA2Text.dll', backup, 'WA2Text.dat', *(k for k in hashes if k != 'WA2Text.dat')):
            path = folder / name
            saved = folder / 'saved'
            if path.exists():
                path.rename(saved)
            path.write_bytes(b'foreign file')
            before = snapshot()
            run('install', 1)
            assert snapshot() == before
            path.unlink()
            if saved.exists():
                saved.rename(path)
        assert snapshot() == initial
        print(target, 'installation, reconstruction, conflict protection and restore verified. Cross checks:', cross)


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3) or not __debug__:
        sys.exit('python -X utf8 tools/test_mod.py "refined directory" ["CK-GAL directory"] (without -O)')
    test(Path(sys.argv[1]).resolve(), cross=len(sys.argv)==3)
    if len(sys.argv)==3:
        test(Path(sys.argv[2]).resolve(), ck=True, cross=True)
