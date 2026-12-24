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
SETUP = 'WA2-Learning-Setup.exe'
BACKUP = 'WA2.exe.wa2-original'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def test(game):
    hashes = json.loads((ROOT / 'hashes.json').read_text('utf8'))
    with tempfile.TemporaryDirectory(dir=OUT, prefix='MOD 测试 ') as tmp:
        folder = Path(tmp)
        with zipfile.ZipFile(OUT / 'WA2-Learning-Mod.zip') as z:
            assert z.namelist() == [SETUP]
            z.extract(SETUP, folder)
        for name, expected in hashes.items():
            if name == 'WA2Text.dat':
                continue
            src = game / name
            if name == 'WA2.exe' and digest(src) != expected:
                src = game / BACKUP
            assert digest(src) == expected, src
            shutil.copyfile(src, folder / name)
        (folder / 'untouched.sav').write_bytes(b'preserve')
        (folder / 'feedback.jsonl').write_bytes(b'{"action":"unsure"}\r\n')

        def run(action, expected=0):
            result = subprocess.run([folder / SETUP, '--' + action], cwd=folder, timeout=60)
            assert result.returncode == expected, action

        def snapshot():
            return {p.name: digest(p) for p in folder.iterdir()}

        initial = snapshot()
        run('install')
        run('verify')
        assert digest(folder / BACKUP) == hashes['WA2.exe']
        for name in ('WA2.exe', 'WA2Text.dll', 'WA2Text.dat'):
            ref = 'WA2-Learn.exe' if name == 'WA2.exe' else name
            assert digest(folder / name) == digest(OUT / 'WA2-Native/engine' / ref)
        installed = snapshot()
        run('install', 1)
        assert snapshot() == installed
        run('restore')
        assert snapshot() == initial
        for name in ('WA2Text.dat', 'WA2Text.dll', BACKUP, 'WA2.exe', 'script_cn.pak', 'script_jp.pak'):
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
        print('MOD installation, reconstruction, conflict protection and restore verified.')


if __name__ == '__main__':
    if len(sys.argv) != 2 or not __debug__:
        sys.exit('python -X utf8 tools/test_mod.py "game directory" (without -O)')
    test(Path(sys.argv[1]).resolve())
