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

import pefile
from pak import g, pak
from version import MOD_SHA, original_exe

root = Path(__file__).resolve().parents[1]
work = root / '.local/work'
build = work / 'build'
mark = re.compile(r'\[([^|]+)\|([^/]+)/([^\]]+)\]')


def references(language):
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


def main():
    if not __debug__:
        raise SystemExit('Build verification requires Python assertions')
    hashes = json.loads((root / 'hashes.json').read_text('utf8'))
    original = original_exe(g).read_bytes()
    assert sha(original) == hashes['WA2.exe']
    for name, digest in hashes.items():
        if name not in ('WA2.exe', 'WA2Text.dat'):
            assert sha((g / name).read_bytes()) == digest
    modified = (build / 'WA2-Learn.exe').read_bytes()
    assert sha(modified) == MOD_SHA
    make_recipe()
    package_installer(original, modified, hashes, work, 'WA2-Learning-Setup', 'WA2-Learning-Mod')


def package_installer(original, modified, hashes, work, setup_name, zip_name, legacy=False):
    build = work / 'build'
    cs = Path(__file__).with_name('ModSetup.cs').read_text('utf8')
    cs = cs.replace('@EDITS@', local_edits(original, modified))
    cs = cs.replace('@MOD@', sha(modified)).replace('@ORIGINAL@', sha(original))
    for name in ('WA2Text.dll', 'WA2Text.dat'):
        cs = cs.replace('@' + name + '@', sha((build / name).read_bytes()))
    game = 'WA2_chs.exe' if legacy else 'WA2.exe'
    cs = cs.replace('@FILES@', '\n'.join(k+'|'+v for k, v in hashes.items()
                                        if k not in (game, 'WA2Text.dat')))
    if legacy:
        cs = '#define CKGAL\n' + cs
    (work / 'ModCompiled.cs').write_text(cs, 'utf8')
    compiler = Path(os.environ['SystemRoot']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    installer = work.parent / (setup_name + '.exe')
    subprocess.run([str(compiler), '/nologo', '/target:winexe', '/optimize+', '/codepage:65001',
                    '/resource:recipe.gz,recipe', '/resource:build/WA2Text.dll,renderer',
                    '/out:' + str(installer), 'ModCompiled.cs'], cwd=work, check=True)
    package = work.parent / (zip_name + '.zip')
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(installer, installer.name)
    print(package, package.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
