"""Windows-only MOD round trip. Never install into the input game directory."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '.local'
GUIDE = 'WA2-Learning-使用说明.txt'
sys.path.insert(0, str(ROOT))
from src.editions.ckgal import adapter as build_ck
from src.editions.refined import adapter as refined_build


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def test(game, ck=False, cross=False, universal=False):
    hashes, database = build_ck.variant(game) if ck else (refined_build.HASHES, None)
    target = build_ck.GAME if ck else 'WA2.exe'
    backup = target + '.wa2-original'
    engine = build_ck.BUILD if ck else refined_build.WORK / 'build'
    packages = [(refined_build.OUT / 'WA2-Learning-Mod.zip', 'WA2-Learning-Setup.exe'),
                (build_ck.WORK.parent / (build_ck.PACKAGE+'.zip'), build_ck.SETUP+'.exe')]
    if universal:
        selected = (build_ck.UNIVERSAL / (build_ck.UNIVERSAL_PACKAGE+'.zip'), 'WA2-Learning-Setup.exe')
    else:
        selected = packages[ck]
    setup = selected[1]
    with tempfile.TemporaryDirectory(dir=OUT, prefix='MOD 测试 ') as tmp:
        folder = Path(tmp)
        for package, installer in packages if cross else [selected]:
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
            result = subprocess.run([folder / installer, '--' + action], cwd=OUT, timeout=60,
                                    capture_output=True)
            assert result.returncode == expected, (action, result.stderr.decode('mbcs', errors='replace'))

        def snapshot():
            return {p.name: digest(p) for p in folder.iterdir()}

        initial = snapshot()
        if cross:
            run('install', 1, packages[not ck][1])
            assert snapshot() == initial
        run('install')
        run('verify')
        raw = (folder / GUIDE).read_bytes()
        assert raw.startswith(b'\xef\xbb\xbf') and b'\n' not in raw.replace(b'\r\n', b'')
        guide = raw.decode('utf-8-sig')
        assert ('CK-GAL 旧版汉化' if ck else '2026-12-14 汉化精修版') in guide
        assert ('电弧之雨修正版' in guide) == (database == build_ck.REVISION_DATA_SHA)
        assert '双击 '+target in guide and backup in guide and setup in guide
        assert 'feedback.jsonl' in guide and '{0}' not in guide
        assert digest(folder / backup) == hashes[target]
        for name in (target, 'WA2Text.dll', 'WA2Text.dat'):
            ref = 'WA2-Learn.exe' if name == target else name
            expected = database if ck and name == 'WA2Text.dat' else digest(engine / ref)
            assert digest(folder / name) == expected
        installed = snapshot()
        assert all(installed[name] == value for name, value in initial.items() if name != target)
        if cross:
            run('restore', 1, packages[not ck][1])
            assert snapshot() == installed
        run('install', 1)
        assert snapshot() == installed
        run('restore')
        assert snapshot() == initial
        # A saved note survives restoration and must not be overwritten on reinstall.
        run('install')
        (folder/GUIDE).write_bytes(raw + '我的笔记'.encode())
        notes = digest(folder/GUIDE)
        run('restore')
        assert snapshot() == {**initial, GUIDE:notes}
        run('install')
        assert digest(folder/GUIDE) == notes
        run('restore')
        assert snapshot() == {**initial, GUIDE:notes}
        (folder/GUIDE).unlink()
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
        print(target, 'installation, reconstruction, conflict protection and restore verified.')


def isolation(refined, ck):
    """Use the same installer in neighboring folders, including separate-installer backups."""
    setup = 'WA2-Learning-Setup.exe'
    archive = build_ck.UNIVERSAL / (build_ck.UNIVERSAL_PACKAGE+'.zip')
    targets = ['WA2.exe', build_ck.GAME]
    all_hashes = [refined_build.HASHES, build_ck.variant(ck)[0]]
    with tempfile.TemporaryDirectory(dir=OUT, prefix='双版本并存 ') as tmp:
        folders = [Path(tmp)/'精修版', Path(tmp)/'CK 旧版']
        def snapshot(i):
            return {f.name: digest(f) for f in folders[i].iterdir()}

        def run(i, action, reject=False):
            before = snapshot(1-i)
            own = snapshot(i)
            # A different current directory may never redirect the installer.
            r = subprocess.run([folders[i]/setup, '--'+action], cwd=folders[1-i],
                               capture_output=True, timeout=60)
            assert r.returncode == int(reject), (i, action, r.stderr.decode('mbcs', errors='replace'))
            assert before == snapshot(1-i)
            if reject or action == 'verify':
                assert own == snapshot(i)

        def conflict(i, name, data, action):
            f = folders[i]/name
            saved = f.read_bytes() if f.exists() else None
            f.write_bytes(data)
            run(i, action, True)
            if saved is None:
                f.unlink()
            else:
                f.write_bytes(saved)

        for i, game in enumerate([refined, ck]):
            folder, target = folders[i], targets[i]
            folder.mkdir()
            with zipfile.ZipFile(archive) as z:
                z.extract(setup, folder)
            for name, sha in all_hashes[i].items():
                if name == 'WA2Text.dat':
                    continue
                source = game/name
                if name == target and digest(source) != sha:
                    source = game/(target+'.wa2-original')
                assert digest(source) == sha
                shutil.copyfile(source, folder/name)
            if not i:
                # This is also present in the actual extended edition.
                (folder/'script.pak').write_bytes(b'not a CK-GAL marker')
            for name in ['save_00.sav','feedback.jsonl','SYSTEM.ini']:
                (folder/name).write_text(str(i))
        originals = [snapshot(i) for i in range(2)]
        for i in range(2):
            other_backup = targets[1-i]+'.wa2-original'
            conflict(i, other_backup, b'foreign', 'install')
            conflict(i, ['ck-gal.pak','script_cn.pak'][i], b'mixed', 'install')
            run(i, 'restore', True)
            run(i, 'install')
            run(i, 'verify')
        for i in range(2):
            conflict(i, targets[1-i]+'.wa2-original', b'wrong edition', 'restore')
            conflict(i, targets[i]+'.wa2-original', b'corrupt', 'restore')
            conflict(i, targets[i], b'unrecognized executable', 'restore')
            conflict(i, ['ck-gal.pak','script_jp.pak'][i], b'mixed', 'restore')
            for name in ['WA2Text.dat','WA2Text.dll']:
                conflict(i, name, (folders[1-i]/name).read_bytes(), 'restore')
        for i in (1,0):
            run(i, 'restore')
            assert snapshot(i) == originals[i]
        for i, game in enumerate([refined,ck]):
            backup = targets[i]+'.wa2-original'
            if (game/backup).is_file():
                for name in [backup, targets[i], 'WA2Text.dll', 'WA2Text.dat']:
                    shutil.copyfile(game/name, folders[i]/name)
                run(i, 'verify')
                run(i, 'restore')
                assert snapshot(i) == originals[i]
                print(targets[i], 'existing backup restored in sandbox')
        print('Isolation, mixed inputs, swapped components and backup validation passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('refined', type=Path)
    parser.add_argument('ck', type=Path, nargs='?')
    parser.add_argument('--universal', action='store_true')
    parser.add_argument('--ck-only', action='store_true', help='test only the CK-GAL installer')
    args = parser.parse_args()
    if not __debug__:
        parser.error('tests require Python assertions')
    if args.universal and not args.ck:
        parser.error('--universal requires both game directories')
    if args.ck_only and args.ck:
        parser.error('--ck-only takes just the CK-GAL game directory')
    cross = args.ck is not None and not args.universal
    test(args.refined, ck=args.ck_only, cross=cross, universal=args.universal)
    if args.ck:
        test(args.ck, ck=True, cross=cross, universal=args.universal)
    if args.universal:
        isolation(args.refined, args.ck)
