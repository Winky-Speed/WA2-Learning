"""Build a standalone installer. Only the player's local PAK files supply dialogue."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import zipfile

from src.editions.refined.version import MOD_SHA, original_exe
from src.editions.refined.adapter import HASHES, WORK as work

build = work / 'build'
mark = re.compile(r'\[([^|]+)\|([^/]+)/([^\]]+)\]')


def references(language):
    from src.subtitles.pak import pak
    return {name[:-4]: (i, data) for i, (name, data) in enumerate(pak('script_' + language))
            if name.endswith('.txt')}


def source_ref(out, entry, part):
    index, data = entry
    start = data.index(part)
    out.write(struct.pack('<HIH', index, start, len(part)))


def annotate(out, original, text, readings):
    """Store slices of the local JP line plus formatting and pronunciation IDs."""
    raw = original.decode('cp932')
    assert raw.encode('cp932') == original
    offsets = [0]
    for c in raw:
        offsets.append(offsets[-1] + len(c.encode('cp932')))
    cursor = 0

    def copy(s):
        nonlocal cursor
        i = 0
        while i < len(s):
            if s[i] in '\n\x01':
                out.write(b'\x02' if s[i] == '\n' else b'\x03')
                i += 1
                continue
            start = raw.index(s[i], cursor)
            cursor = start + 1
            i += 1
            while i < len(s) and cursor < len(raw) and raw[cursor] == s[i]:
                cursor += 1
                i += 1
            out.write(struct.pack('<BHH', 1, offsets[start], offsets[cursor] - offsets[start]))

    end = 0
    for m in mark.finditer(text):
        copy(text[end:m.start()])
        out.write(b'\x04')
        copy(m[1])
        sound = m[2] + '/' + m[3]
        if sound not in readings:
            assert re.fullmatch(r"[a-z' -]+/[ぁ-んー　 ]+", sound), sound
            readings[sound] = len(readings)
        out.write(struct.pack('<BH', 5, readings[sound]))
        end = m.end()
    copy(text[end:])
    out.write(b'\0')


def make_recipe():
    cn, jp = references('cn'), references('jp')
    data = (build / 'WA2Text.dat').read_bytes()
    rows = json.loads((work / 'raw.json').read_text('utf8'))
    write_recipe(data, rows, cn, jp, work / 'recipe.gz', 76534)


def write_recipe(data, rows, cn, jp, destination, expected_count):
    count, size = struct.unpack_from('<II', data)
    body = 8 + count * 24
    assert count == expected_count and len(data) == body + size
    records = sorted((offset, row, name.rstrip(b'\0').decode('ascii'), seq)
                     for row, (name, seq, offset) in enumerate(struct.iter_unpack('<16sII', data[8:body])))
    readings = {}
    out = io.BytesIO()
    for (offset, row, name, seq), (chapter, n, mode, c, j) in zip(records, rows, strict=True):
        assert (name, seq) == (chapter, n) and re.fullmatch('[A-Za-z0-9_]+', name)
        chinese, annotated, original = data[body+offset:body+offset+8192].split(b'\0', 3)[:3]
        a, b = bytes.fromhex(c), j.encode('cp932')
        if mode:
            assert (a, b) == (chinese, original)
        else:
            assert prev_cn + b'\\k' + a == chinese and prev_jp + b'\\k' + b == original
        prev_cn, prev_jp = chinese, original
        out.write(struct.pack('<I16sIB', row, name.encode('ascii'), n, not mode))
        source_ref(out, cn[name], a)
        source_ref(out, jp[name], b)
        annotate(out, original, annotated.decode('cp932'), readings)

    with gzip.open(destination, 'wb', compresslevel=6) as f:
        f.write(struct.pack('<4sIIH', b'WA2R', count, size, len(readings)))
        for sound in readings:
            value = sound.encode('cp932')
            f.write(struct.pack('B', len(value)) + value)
        f.write(out.getbuffer())
    print('MOD recipe:', count, 'local script references,', len(readings), 'distinct readings')


def local_edits(original, modified):
    """Encode just the changes from prepare.exe(), never the original PE or its imports."""
    import pefile
    pe = pefile.PE(data=original)
    imports = pe.OPTIONAL_HEADER.DATA_DIRECTORY[1]
    src = pe.get_offset_from_rva(imports.VirtualAddress)
    length = len(pe.DIRECTORY_ENTRY_IMPORT) * 20
    n = len(original)
    assert len(modified) == n + 1024 and modified[n:n+length] == original[src:src+length]
    code = ['Array.Resize(ref exe, %d);' % len(modified),
            'Buffer.BlockCopy(exe, %d, exe, %d, %d);' % (src, n, length)]
    base = original + original[src:src+length] + bytes(1024-length)
    for i, (a, b) in enumerate(zip(base, modified, strict=True)):
        if a != b:
            code.append('exe[%d] = %d;' % (i, b))
    assert len(code) < 256
    return '\n        '.join(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def refined_profile(folder):
    hashes = HASHES
    original = original_exe(folder).read_bytes()
    assert sha(original) == hashes['WA2.exe']
    for name, digest in hashes.items():
        if name not in ('WA2.exe', 'WA2Text.dat'):
            assert sha((folder / name).read_bytes()) == digest
    modified = (build / 'WA2-Learn.exe').read_bytes()
    assert sha(modified) == MOD_SHA
    return profile(original, modified, hashes, work)


def profile(original, modified, hashes, folder, legacy=False):
    artifacts = folder / 'build'
    # Only the two previously shipped renderer builds are accepted for migration.
    if legacy:
        key, title, count = 'ck', 'CK-GAL 旧版汉化', 71138
        game, cn, jp = 'WA2_chs.exe', 'ck-gal.pak', 'script.pak'
        previous = '0ce09b521492621fcb33ef87edd28cd0e8a62b77e90f46e46e97307736ed040e'
    else:
        key, title, count = 'refined', '2026-12-14 汉化精修版', 76534
        game, cn, jp = 'WA2.exe', 'script_cn.pak', 'script_jp.pak'
        previous = '552e5d6da758f1e4d24d5dabdd6f25ab8c30bd310a2a06bff071bd7068519dc8'
    assert sha(original) == hashes[game]
    files = '\n'.join(k+'|'+v for k, v in hashes.items() if k not in (game, 'WA2Text.dat'))
    dll = artifacts / 'WA2Text.dll'
    data = (artifacts / 'WA2Text.dat').read_bytes()
    assert struct.unpack_from('<I', data)[0] == count
    code = f'''new ModSetup {{
        Prefix = "{key}", Edition = "{title}", Count = {count},
        Game = "{game}", Chinese = "{cn}", Japanese = "{jp}", Files = @"{files}",
        OriginalHash = "{sha(original)}", InstalledHash = "{sha(modified)}",
        DataHash = "{sha(data)}", DllHash = "{sha(dll.read_bytes())}",
        PreviousDllHash = "{previous}",
        Patch = delegate(byte[] exe) {{
        {local_edits(original, modified)}
        return exe;
        }}
    }}'''
    return code, {key+'.recipe': folder/'recipe.gz', key+'.renderer': dll}


def package_installer(out, profiles, setup_name='WA2-Learning-Setup', zip_name='WA2-Learning-Mod'):
    out.mkdir(parents=True, exist_ok=True)
    cs = Path(__file__).with_name('ModSetup.cs').read_text('utf8')
    cs = cs.replace('@PROFILES@', ',\n'.join(code for code, _ in profiles))
    resources = {k: v for _, files in profiles for k, v in files.items()}
    assert len(resources) == 2 * len(profiles)
    resources['guide'] = Path(__file__).with_name('Guide.txt')
    generated = out / 'work'
    generated.mkdir(exist_ok=True)
    (generated / 'ModCompiled.cs').write_text(cs, 'utf8')
    compiler = Path(os.environ['SystemRoot']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    installer = out / (setup_name + '.exe')
    subprocess.run([str(compiler), '/nologo', '/target:winexe', '/optimize+', '/codepage:65001',
                    '/win32icon:' + str(Path(__file__).with_name('Learning.ico').resolve()),
                    *['/resource:' + os.path.relpath(path, generated) + ',' + name
                      for name, path in resources.items()],
                    '/out:' + str(installer), 'ModCompiled.cs'], cwd=generated, check=True)
    package = out / (zip_name + '.zip')
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(installer, installer.name)
    print(package, package.stat().st_size, 'bytes')


if __name__ == '__main__':
    from src.subtitles.pak import g
    if not __debug__:
        raise SystemExit('Build verification requires Python assertions')
    make_recipe()
    package_installer(work.parent, [refined_profile(g)])
