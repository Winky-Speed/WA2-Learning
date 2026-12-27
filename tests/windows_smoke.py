"""Exercise the Windows builds without distributing game files or test binaries."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.engine.compiler import ROOT, SRC, compile_engine
from src import components, incremental
from src.installer.package import package_installer
from src.installer.recipe import sha, write_recipe


def fixture(folder, key):
    folder.mkdir()
    ck = key == 'ck'
    exe = 'WA2_chs.exe' if ck else 'WA2.exe'
    cn, jp = ('ck-gal.pak', 'script.pak') if ck else ('script_cn.pak', 'script_jp.pak')
    original, modified = key.encode(), key.encode() + b'!'
    (folder/exe).write_bytes(original)
    if key == 'ultimate':
        (folder/'mpdyn.dll').write_bytes(b'fixture')
        (folder/'mpdyn.ini').write_bytes(b'dynamic=0')
    # One uncompressed record, hand-authored for this test.
    def archive(name, word):
        data = bytes(52) + struct.pack('<II', 60, len(word)) + word
        (folder/name).write_bytes(data)
        return sha(data)
    a, b = key.encode(), '雪'.encode('cp932')
    def database(text):
        row = text + b'\0' + '[雪|yuki/ゆき]'.encode('cp932') + b'\0' + b + b'\0'
        return struct.pack('<II16sII', 1, len(row), b'one', 1, 0) + row
    # Duplicate words in the base translation diverge in the revision.
    revision = ''
    if ck:
        h = archive('revision.pak', b'long prefix,,updated')
        revision = f'RevisionHash="{h}", RevisionDataHash="{sha(database(b"updated"))}",'
    original_cn = a+b',,'+a if ck else a
    files = cn + '|' + archive(cn, original_cn) + '\n' + jp + '|' + archive(jp, b)
    data = database(a)
    recipe, renderer = folder/'recipe.gz', folder/'renderer'
    write_recipe(data, [('one', 1, 1, a.hex(), '雪')], {'one': (0, original_cn)},
                 {'one': (0, b)}, recipe, 1, cn_fields={('one', 1): 2} if ck else None)
    renderer.write_bytes(key.encode())
    code = f'''new ModSetup {{
        Prefix="{key}", Edition="{key}", Count=1, Game="{exe}",
        Chinese="{cn}", Japanese="{jp}", Files=@"{files}",
        OriginalHash="{sha(original)}", InstalledHash="{sha(modified)}",
        DataHash="{sha(data)}", DllHash="{sha(renderer.read_bytes())}",
        {revision}
        PreviousDllHashes=new string[] {{ "{sha(b'legacy-'+a)}", "{sha(b'preview-'+a)}" }},
        Patch=delegate(byte[] bytes) {{ return new byte[] {{ {','.join(map(str, modified))} }}; }}
    }}'''
    return code, {key+'.recipe': recipe, key+'.renderer': renderer}


def test_installer(root):
    hosts = [root/'refined', root/'ck', root/'ultimate']
    profiles = [fixture(f, f.name) for f in hosts]
    archive = root/'WA2-Learning-Mod.zip'
    exe = root/'WA2-Learning-Setup.exe'

    def build():
        package_installer(root, profiles)

    # Keep synthetic receipts inside this temporary test directory.
    with patch.object(components, 'LOCAL', root):
        def cached():
            return incremental.step('smoke', {}, [exe, archive], build)
        assert cached()
        assert not cached()
        archive.write_bytes(b'truncated')
        assert cached()
        assert not cached()
        with zipfile.ZipFile(archive) as z:
            assert z.read(exe.name) == exe.read_bytes()
    for folder in hosts:
        setup = folder/'WA2-Learning-Setup.exe'
        shutil.copyfile(root/setup.name, setup)
        (folder/'feedback.jsonl').write_bytes(b'{}\n')
        def snapshot():
            return {p.name: p.read_bytes() for p in folder.iterdir()}
        def run(action, expected=0):
            r = subprocess.run([setup, '--'+action], cwd=root, timeout=30)
            assert r.returncode == expected, (folder, action, r.returncode)
        initial = snapshot()
        run('install')
        run('verify')
        installed = snapshot()
        run('install', 1)
        assert snapshot() == installed
        target = 'WA2_chs.exe' if folder.name == 'ck' else 'WA2.exe'
        guide = (folder/'WA2-Learning-使用说明.txt').read_text('utf-8-sig')
        ini = (folder/'WA2-Learning.ini').read_text('utf-8-sig')
        assert 'Bilingual=false' in ini and 'Language=F5,XButton1' in ini
        assert target in guide and 'Magpie' in guide and 'releases/latest' in guide
        assert ('动态立绘' in guide) == (folder.name == 'ultimate')
        dll = folder/'WA2Text.dll'
        dll.write_bytes(b'preview-' + (b'ck' if folder.name == 'refined' else b'refined'))
        wrong = snapshot()
        run('restore', 1)
        assert snapshot() == wrong
        for prefix in [b'legacy-', b'preview-']:
            dll.write_bytes(prefix + folder.name.encode())
            run('verify')
        run('restore')
        assert snapshot() == initial
        config = folder/'WA2-Learning.ini'
        config.write_bytes(b'[Lookup]\nBilingual=true\n[Hotkeys]\nLanguage=F4,XButton1\n')
        custom = config.read_bytes()
        run('install')
        assert config.read_bytes() == custom
        run('restore')
        assert snapshot() == initial
        run('install')
        config.write_bytes(b';' + b'x'*8192)
        run('restore-delete-config')
        assert snapshot() == initial
        if folder.name == 'ck':
            cn = folder/'ck-gal.pak'
            cn.write_bytes((folder/'revision.pak').read_bytes())
            revised = snapshot()
            run('install')
            run('verify')
            assert '电弧之雨修正版' in (folder/'WA2-Learning-使用说明.txt').read_text('utf-8-sig')
            assert (folder/'WA2Text.dat').read_bytes()[32:].startswith(b'updated\0')
            cn.write_bytes(initial[cn.name])
            crossed = snapshot()
            run('verify', 1)
            run('restore', 1)
            assert snapshot() == crossed
            cn.write_bytes(revised[cn.name])
            run('restore')
            assert snapshot() == revised
            cn.write_bytes(b'unknown revision')
            bad = snapshot()
            run('install', 1)
            assert snapshot() == bad
            cn.write_bytes(initial[cn.name])
        (folder/('script_cn.pak' if folder.name == 'ck' else 'ck-gal.pak')).touch()
        mixed = snapshot()
        run('install', 1)
        assert snapshot() == mixed
    print('Synthetic installer round trips, mixed inputs and guide checks passed.')


if __name__ == '__main__':
    if not __debug__ or os.name != 'nt':
        sys.exit('Run on Windows with assertions enabled')
    # CSC resources are relative to the build directory, on the source drive.
    (ROOT/'.local').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/'.local') as temp:
        root = Path(temp)
        for key in ('refined', 'ck', 'ultimate'):
            work = root / ('compile-' + key)
            work.mkdir()
            # CI only verifies compilation and hotkeys. Real masks require local Japanese fonts.
            (work/'latin.h').write_text('static const unsigned char latin_fill[1]={0},'
                'latin_edge[1]={0},advance[128]={0},latin_index[128]={0};\n', encoding='ascii')
            compile_engine(work, ckgal=key == 'ck', ultimate=key == 'ultimate', smoke=True)
        test_installer(root)
        csc = Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        subprocess.run([csc, '/nologo', '/target:winexe', '/codepage:65001',
                        '/out:Launcher.exe', SRC/'launcher/Launcher.cs'], cwd=root, check=True,
                       env=dict(os.environ, TEMP=str(root), TMP=str(root)))
