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
CONFIG = 'WA2-Learning.ini'
sys.path.insert(0, str(ROOT))
from src.editions.ckgal import adapter as build_ck
from src.editions.refined import adapter as refined_build
from src.editions.ultimate import version as ultimate_version
from src.components import workspace


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def test(game, ck=False, cross=False, universal=False, ultimate=False):
    hashes, database = build_ck.variant(game) if ck else (refined_build.HASHES, None)
    target = build_ck.GAME if ck else 'WA2.exe'
    backup = target + '.wa2-original'
    engine = build_ck.BUILD if ck else refined_build.WORK / 'build'
    packages = [(refined_build.OUT / 'WA2-Learning-Mod.zip', 'WA2-Learning-Setup.exe'),
                (build_ck.WORK.parent / (build_ck.PACKAGE+'.zip'), build_ck.SETUP+'.exe')]
    if ultimate:
        hashes, database = ultimate_version.HASHES, ultimate_version.ROUND2_SHA
        engine = workspace('ultimate') / 'build'
        packages[0] = (engine.parents[1]/'WA2-Learning-Ultimate.zip', 'WA2-Learning-Setup.exe')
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

        if ultimate:
            (folder/'mpdyn.ini').write_bytes(b'[mpdyn]\\ndynamic=0')
            (folder/'WA2_JP.exe').write_bytes(b'untouched JP entry')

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
        ini = (folder / CONFIG).read_text('utf-8-sig')
        assert ini == (ROOT / 'src/installer' / CONFIG).read_text('utf-8-sig')
        assert 'Bilingual=false' in ini and 'Language=F5,XButton1' in ini and 'F1 至 F24' in ini
        assert raw.startswith(b'\xef\xbb\xbf') and b'\n' not in raw.replace(b'\r\n', b'')
        guide = raw.decode('utf-8-sig')
        assert ('动态立绘' in guide) == ultimate
        assert ('终极整合版' if ultimate else 'CK-GAL 旧版汉化' if ck else '2026-12-14 汉化精修版') in guide
        assert ('电弧之雨修正版' in guide) == (database == build_ck.REVISION_DATA_SHA)
        assert '双击 '+target in guide and backup in guide and setup in guide
        assert 'feedback.jsonl' in guide and '{0}' not in guide
        assert digest(folder / backup) == hashes[target]
        for name in (target, 'WA2Text.dll', 'WA2Text.dat'):
            ref = 'WA2-Learn.exe' if name == target else name
            expected = database if database and name == 'WA2Text.dat' else digest(engine / ref)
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
        custom = ini.replace('Bilingual=false', 'Bilingual=true').encode('utf-8')
        (folder/CONFIG).write_bytes(custom)
        notes = digest(folder/GUIDE)
        run('restore')
        assert snapshot() == {**initial, GUIDE:notes}
        run('install')
        assert digest(folder/GUIDE) == notes
        assert (folder/CONFIG).read_text('utf-8-sig') == ini
        run('restore')
        assert snapshot() == {**initial, GUIDE:notes}
        (folder/CONFIG).write_bytes(custom)
        run('install')
        assert (folder/CONFIG).read_bytes() == custom
        run('restore-delete-config')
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


def isolation(refined, ck, ultimate=None):
    """Use the same installer in neighboring folders, including separate-installer backups."""
    setup = 'WA2-Learning-Setup.exe'
    archive = build_ck.UNIVERSAL / (build_ck.UNIVERSAL_PACKAGE+'.zip')
    inputs = [(refined, '精修版', 'WA2.exe', refined_build.HASHES),
              (ck, 'CK 旧版', build_ck.GAME, build_ck.variant(ck)[0] if ck else {}),
              (ultimate, '终极整合版', 'WA2.exe', ultimate_version.HASHES)]
    variants = [v for v in inputs if v[0]]
    games, names, targets, all_hashes = zip(*variants)
    indices = range(len(variants))
    with tempfile.TemporaryDirectory(dir=OUT, prefix='多版本并存 ') as tmp:
        folders = [Path(tmp)/name for name in names]
        def snapshot(i):
            return {f.name: digest(f) for f in folders[i].iterdir()}

        def run(i, action, reject=False):
            before = {j:snapshot(j) for j in indices if j != i}
            own = snapshot(i)
            # A different current directory may never redirect the installer.
            r = subprocess.run([folders[i]/setup, '--'+action], cwd=folders[i-1],
                               capture_output=True, timeout=60)
            assert r.returncode == int(reject), (i, action, r.stderr.decode('mbcs', errors='replace'))
            assert all(before[j] == snapshot(j) for j in before)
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

        for i, game in enumerate(games):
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
            if target == 'WA2.exe':
                # This is also present in the actual extended edition.
                (folder/'script.pak').write_bytes(b'not a CK-GAL marker')
            for name in ['save_00.sav','feedback.jsonl','SYSTEM.ini']:
                (folder/name).write_text(str(i))
        originals = [snapshot(i) for i in indices]
        for i in indices:
            other_backup = ('WA2_chs.exe' if targets[i]=='WA2.exe' else 'WA2.exe')+'.wa2-original'
            conflict(i, other_backup, b'foreign', 'install')
            conflict(i, ('ck-gal.pak' if targets[i]=='WA2.exe' else 'script_cn.pak'), b'mixed', 'install')
            if games[i] == ultimate:
                conflict(i, 'd3d9.dll', b'mixed', 'install')
            if games[i] == refined:
                conflict(i, 'mpdyn.dll', b'mixed', 'install')
            run(i, 'restore', True)
            run(i, 'install')
            run(i, 'verify')
        for i in indices:
            conflict(i, ('WA2_chs.exe' if targets[i]=='WA2.exe' else 'WA2.exe')+'.wa2-original', b'wrong edition', 'restore')
            conflict(i, targets[i]+'.wa2-original', b'corrupt', 'restore')
            conflict(i, targets[i], b'unrecognized executable', 'restore')
            conflict(i, ('ck-gal.pak' if targets[i]=='WA2.exe' else 'script_jp.pak'), b'mixed', 'restore')
            for j in indices:
                if i == j: continue
                for name in ['WA2Text.dat','WA2Text.dll']:
                    conflict(i, name, (folders[j]/name).read_bytes(), 'restore')
                if targets[i] == targets[j]:
                    for name in [targets[i]+'.wa2-original','script_cn.pak']:
                        conflict(i, name, (folders[j]/name).read_bytes(), 'restore')
        for i in reversed(indices):
            run(i, 'restore')
            assert snapshot(i) == originals[i]
        for i, game in enumerate(games):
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
    parser.add_argument('refined', type=Path, nargs='?')
    parser.add_argument('--ultimate', type=Path)
    parser.add_argument('ck', type=Path, nargs='?')
    parser.add_argument('--universal', action='store_true')
    parser.add_argument('--ck-only', action='store_true', help='test only the CK-GAL installer')
    args = parser.parse_args()
    if not __debug__:
        parser.error('tests require Python assertions')
    if args.ck_only:
        if args.ck or not args.refined:
            parser.error('--ck-only takes just the CK-GAL positional directory')
        args.ck, args.refined = args.refined, None
    n = sum(bool(f) for f in (args.refined,args.ck,args.ultimate))
    if not n or (args.universal and n < 2):
        parser.error('supply at least one game, or two for --universal')
    cross = bool(args.ck and args.refined and not args.universal)
    if args.refined:
        test(args.refined, cross=cross, universal=args.universal)
    if args.ck:
        test(args.ck, ck=True, cross=cross, universal=args.universal)
    if args.ultimate:
        test(args.ultimate, ultimate=True, universal=args.universal)
    if args.universal:
        isolation(args.refined, args.ck, args.ultimate)
