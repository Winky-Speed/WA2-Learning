"""Build the CK-GAL components and optionally combine both supported releases."""
import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

from src.editions.refined.adapter import ROUND2_SHA, WORK as REFINED_WORK
from src.engine.compiler import ROOT, SRC, compile_engine
WORK = ROOT / '.local/ckgal/work'
BUILD = WORK / 'build'
BASELINE = REFINED_WORK / 'build/WA2Text.dat'
GAME = 'WA2_chs.exe'
BACKUP = GAME + '.wa2-original'
SETUP = 'WA2-Learning-CK-Setup'
PACKAGE = 'WA2-Learning-CK-Mod'
COUNT = 71138
MOD_SHA = '02b6362439072eebe2a7df133614f1ef787b96e90f7f940e742682520722d7b8'
DATA_SHA = 'aeded18e04b84560dcc75356cf09e812415300bc6e43db440f0346278b4d351d'
UNIVERSAL = ROOT / '.local/universal'
UNIVERSAL_PACKAGE = 'WA2-Learning-Universal'
HASHES = json.loads(Path(__file__).with_name('hashes.json').read_text('utf8'))
CALLS = [
    (0x446500, (0x442ec6, 0x442f40)),
    (0x43b7a0, (0x4464f2,)),
    (0x449610, (0x418961, 0x425cee, 0x426536)),
    (0x437820, (0x4405be, 0x440ed6)),
]


def scripts(archive):
    from src.subtitles.pak import pak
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
    from src.installer import package as mod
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
    assert mod.sha(data) == DATA_SHA
    print('CK-GAL subtitle data', mod.sha(data), flush=True)
    (BUILD/'WA2Text.dat').write_bytes(data)
    mod.write_recipe(data, rows, cn_refs, jp_refs, WORK/'recipe.gz', COUNT)


def package(original, refined):
    from src.installer import package as mod
    modified = (BUILD/'WA2-Learn.exe').read_bytes()
    assert mod.sha(modified) == MOD_SHA
    assert mod.sha((BUILD/'WA2Text.dat').read_bytes()) == DATA_SHA
    ck = mod.profile(original, modified, HASHES, WORK, legacy=True)
    if refined:
        assert mod.sha(BASELINE.read_bytes()) == ROUND2_SHA
        mod.package_installer(UNIVERSAL, [mod.refined_profile(refined), ck],
                              zip_name=UNIVERSAL_PACKAGE)
    else:
        mod.package_installer(WORK.parent, [ck], SETUP, PACKAGE)


def check(folder):
    exe = folder/GAME
    if exe.is_file() and hashlib.sha256(exe.read_bytes()).hexdigest() == MOD_SHA:
        exe = folder/BACKUP
    for name, expected in HASHES.items():
        path = exe if name == GAME else folder/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            sys.exit('CK-GAL 旧版文件不匹配或缺少 '+name)
    print('CK-GAL inputs verified')


def require_baseline():
    if not BASELINE.is_file() or hashlib.sha256(BASELINE.read_bytes()).hexdigest() != ROUND2_SHA:
        sys.exit('缺少匹配的精修版第二轮 AI 精校数据。请先构建精修版，或同时提供两个游戏目录。')


def build(folder, refined=None, *, package_only=False):
    require_baseline()
    exe = folder/GAME
    if hashlib.sha256(exe.read_bytes()).hexdigest() == MOD_SHA:
        exe = folder/BACKUP
    BUILD.mkdir(parents=True, exist_ok=True)
    os.environ.update(WA2_GAME=str(folder), PYTHONDONTWRITEBYTECODE='1')
    sys.path.insert(0, str(SRC/'subtitles'))
    original = exe.read_bytes()
    if package_only:
        package(original, refined)
        return
    import prepare
    modified = prepare.link_renderer(original, HASHES[GAME], CALLS)
    assert hashlib.sha256(modified).hexdigest() == MOD_SHA
    print('CK-GAL executable', MOD_SHA, flush=True)
    (BUILD/'WA2-Learn.exe').write_bytes(modified)
    subtitles()
    shutil.copyfile(SRC/'subtitles/latin.py', WORK/'latin.py')
    subprocess.run([sys.executable, '-X', 'utf8', WORK/'latin.py'], check=True)
    compile_engine(WORK, ckgal=True)
    package(original, refined)
