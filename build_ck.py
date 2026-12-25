"""Build the separate CK-GAL installer from local scripts and the reviewed baseline."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORK = ROOT / '.local/ckgal/work'
BUILD = WORK / 'build'
BASELINE = ROOT / '.local/work/build/WA2Text.dat'
GAME = 'WA2_chs.exe'
BACKUP = GAME + '.wa2-original'
SETUP = 'WA2-Learning-CK-Setup'
PACKAGE = 'WA2-Learning-CK-Mod'
COUNT = 71138
HASHES = {
    'WA2.exe': 'c395d93f74695d2bb7a4fb2fe30486a5d37715b4c30bf20451883569bba3990b',
    GAME: '2f39343e7db7fc7e872687b1cef86d213d2e6902b22b36ef5517b7f6a115415f',
    'script.pak': '3445cf57d0c3b611380769a13745bde01e7557fd5467237a37d882be299f6d63',
    'ck-gal.pak': '8c52fd631008221216b983e005fb379dcaf1935355a504e1c2c88afdb4e1c7e0',
    'fnt.pak': '75a17acd297b09ab9abf41bb66baf3597201917821ce0b4153e2432537e1d6ab',
    'fon.pak': '4f6630ade3a2ae0c7326b2ae3f8aa5488871b2e9fc8eb5df128247c71e7198c0',
}
CALLS = [
    (0x446500, (0x442ec6, 0x442f40)),
    (0x43b7a0, (0x4464f2,)),
    (0x449610, (0x418961, 0x425cee, 0x426536)),
    (0x437820, (0x4405be, 0x440ed6)),
]


def scripts(archive):
    from pak import pak
    files = {k: (i, v) for i, (k, v) in enumerate(pak(archive))}
    refs, lines = {}, {}
    for file, entry in files.items():
        if not file.endswith('.txt') or file[:-4]+'.bnr' not in files:
            continue
        name = file[:-4]
        refs[name] = entry
        parts = entry[1].split(b',')
        commands = files[name+'.bnr'][1]
        a = struct.unpack('<%dI' % (len(commands)//4), commands)
        for i in range(9, len(a)-2):
            if (a[i] == 4 and a[i+1] in (130, 131, 133) and a[i+2] == 6 and
                    a[i-8] == 3 and a[i-6:i-4] == (5, 3) and a[i-3:i-1] == (5, 3)):
                key = name, a[i-4]
                assert key not in lines
                lines[key] = a[i-1], parts[a[i-7]]
    return lines, refs


def adapt(key, tags):
    # Old wording, an interjection moved across a page boundary and a numeral.
    # The Japanese display string always comes from the installed legacy script.
    if key == ('2030', 172):
        return tags.replace(']というか」', ']だというか」')
    if key == ('5002', 29):
        return tags + '\n「あち…」\x01'
    if key == ('5002', 48):
        return tags.replace('[二|ni/に][時間|', '[２|ni/に][時間|')
    return tags


def subtitles():
    import mod
    from build import ROUND2_SHA
    src = BASELINE.read_bytes()
    assert mod.sha(src) == ROUND2_SHA, '请先构建精修版第二轮 AI 精校数据'
    count, size = struct.unpack_from('<II', src)
    start = 8 + count * 24
    assert len(src) == start + size
    reviewed = {(name.rstrip(b'\0').decode(), n): start+offset
                for name, n, offset in struct.iter_unpack('<16sII', src[8:start])}
    cn, cn_refs = scripts('ck-gal')
    jp, jp_refs = scripts('script')
    assert jp.keys() == cn.keys()
    # LF3 consists of developer test strings with no published review counterpart.
    assert jp.keys()-reviewed.keys() == {('LF3', i) for i in range(35)}
    keys = sorted(jp.keys() & reviewed.keys())
    assert len(keys) == COUNT
    rows, index, blob = [], bytearray(), bytearray()
    changed = set()
    for key in keys:
        s, n = key
        mode, a = cn[key]
        m, b = jp[key]
        assert m == mode and a.count(b'\\k') == b.count(b'\\k'), key
        rows.append((s, n, mode, a.hex(), b.decode('cp932')))
        if not mode:
            assert prev == (s, n-1)
            a, b = last_cn+b'\\k'+a, last_jp+b'\\k'+b
        prev, last_cn, last_jp = key, a, b
        p = reviewed[key]
        _, labels, raw = src[p:p+8192].split(b'\0', 3)[:3]
        if raw != b:
            changed.add(key)
        text = adapt(key, labels.decode('cp932'))
        visible = re.sub(r'<R([^|]+)\|[^>]+>', r'\1', b.decode('cp932'))
        visible = re.sub(r'<[WwFS]\d+|>|\\k', '', visible).replace(r'\n', '\n')
        plain = re.sub(r'\[([^|]+)\|[^]]+\]', r'\1', text).replace('\x01', '')
        assert plain.rstrip('\n') == visible.rstrip('\n'), key
        labels = text.encode('cp932')
        assert len(a)<1024 and len(b)<2048 and len(labels)<4096
        index += struct.pack('<16sII', s.encode('ascii'), n, len(blob))
        blob += a+b'\0'+labels+b'\0'+b+b'\0'
    assert changed == {('2030', 172), *(('5002', i) for i in (29, 30, 31, 32, 48))}
    data = struct.pack('<II', COUNT, len(blob)) + index + blob
    assert mod.sha(data) == 'aeded18e04b84560dcc75356cf09e812415300bc6e43db440f0346278b4d351d'
    print('CK-GAL subtitle data', mod.sha(data), flush=True)
    (BUILD/'WA2Text.dat').write_bytes(data)
    mod.write_recipe(data, rows, cn_refs, jp_refs, WORK/'recipe.gz', COUNT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    folder = args.folder.resolve()
    if not __debug__ or ROOT == folder or ROOT in folder.parents or folder in ROOT.parents:
        sys.exit('需要启用 Python 断言，并将游戏和项目分开放置。')
    for name, expected in HASHES.items():
        path = folder/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            sys.exit('需要未安装 MOD 的 CK-GAL 旧版，版本不匹配或缺少 '+name)
    if args.check:
        print('CK-GAL inputs verified')
        return
    if not BASELINE.is_file():
        sys.exit('请先用 build.py 构建第二轮 AI 精校版。')
    BUILD.mkdir(parents=True, exist_ok=True)
    os.environ.update(WA2_GAME=str(folder), ZIG_GLOBAL_CACHE_DIR=str(WORK/'cache'),
                      ZIG_LOCAL_CACHE_DIR=str(WORK/'zig-local'))
    sys.path.insert(0, str(ROOT/'src'))
    import mod, prepare, ziglang
    original = (folder/GAME).read_bytes()
    modified = prepare.link_renderer(original, HASHES[GAME], CALLS)
    assert mod.sha(modified) == '02b6362439072eebe2a7df133614f1ef787b96e90f7f940e742682520722d7b8'
    print('CK-GAL executable', mod.sha(modified), flush=True)
    (BUILD/'WA2-Learn.exe').write_bytes(modified)
    subtitles()
    src = ROOT/'src'
    import shutil
    shutil.copyfile(src/'latin.py', WORK/'latin.py')
    subprocess.run([sys.executable, '-X', 'utf8', WORK/'latin.py'], check=True)
    cc = [Path(ziglang.__file__).with_name('zig.exe'), 'cc', '-target', 'x86-windows-gnu',
          '-O2', '-s', '-fno-strict-aliasing', '-DWA2_CKGAL', '-I', WORK, '-I', src,
          '-luser32', '-lcomctl32', '-lgdi32']
    for file in ('text', 'layout_test', 'hotkey_test'):
        out = BUILD/'WA2Text.dll' if file=='text' else WORK/(file+'.exe')
        subprocess.run(cc + (['-shared'] if file=='text' else []) +
                       [src/(file+'.c'), '-o', out], cwd=WORK, check=True)
        if file!='text':
            subprocess.run([out], cwd=BUILD, check=True)
    mod.package_installer(original, modified, HASHES, WORK, SETUP, PACKAGE, legacy=True)


if __name__ == '__main__':
    main()
