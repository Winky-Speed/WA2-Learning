"""Prepare local script references and validate edition-specific reconstruction data."""
import gzip
import hashlib
import io
import json
import re
import struct

from src.components import checked, record, workspace
from src.editions.ckgal import adapter as ck
from src.editions.refined.version import MOD_SHA, original_exe
from src.editions.refined.adapter import HASHES, ROUND2_SHA
from src.editions.ultimate import version as ultimate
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


def make_recipe(work):
    cn, jp = references('cn'), references('jp')
    data = (work / 'build/WA2Text.dat').read_bytes()
    rows = json.loads((work / 'raw.json').read_text('utf8'))
    write_recipe(data, rows, cn, jp, work / 'recipe.gz', 76534)


def write_recipe(data, rows, cn, jp, destination, expected_count, *, cn_fields=None):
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
        if cn_fields is None:
            source_ref(out, cn[name], a)
        else:
            # CK variants share BNR field numbers, even where byte offsets or
            # duplicate strings differ. Never infer this number by text search.
            out.write(struct.pack('<HI', cn[name][0], cn_fields[name, seq]))
        source_ref(out, jp[name], b)
        annotate(out, original, annotated.decode('cp932'), readings)

    with gzip.open(destination, 'wb', compresslevel=6) as f:
        # The CK payload length depends on the player's local translation.
        signature, length = (b'WA2R', size) if cn_fields is None else (b'WA2F', 0)
        f.write(struct.pack('<4sIIH', signature, count, length, len(readings)))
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
    base = original + original[src:src+length] + bytes(1024-length)
    changes = [[i, b] for i, (a, b) in enumerate(zip(base, modified, strict=True)) if a != b]
    assert len(changes) < 254
    return [n, src, length, changes]


def render_edits(values):
    """Only substitute checked integers into the existing C# template."""
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError('invalid edition metadata')
    n, src, length, changes = values
    if not (all(type(v) is int for v in (n, src, length)) and
            0 < length <= 1024 and 0 <= src <= n-length and n < 2**31-1024 and
            isinstance(changes, list) and 0 < len(changes) < 254):
        raise ValueError('invalid edition bounds')
    code = ['Array.Resize(ref exe, %d);' % (n + 1024),
            'Buffer.BlockCopy(exe, %d, exe, %d, %d);' % (src, n, length)]
    for pair in changes:
        if not (isinstance(pair, list) and len(pair) == 2 and all(type(v) is int for v in pair)
                and 0 <= pair[0] < n + 1024 and 0 <= pair[1] <= 255):
            raise ValueError('invalid edition entry')
        code.append('exe[%d] = %d;' % tuple(pair))
    return '\n        '.join(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def edition_info(edition):
    if edition == 'ultimate':
        return ultimate.HASHES, 'WA2.exe', ultimate.MOD_SHA, ultimate.ROUND2_SHA, 76534
    if edition == 'ckgal':
        return ck.HASHES, ck.GAME, ck.MOD_SHA, ck.DATA_SHA, ck.COUNT
    if edition == 'refined':
        return HASHES, 'WA2.exe', MOD_SHA, ROUND2_SHA, 76534
    raise ValueError(edition)


def valid_database(edition, actual, primary):
    return actual == primary or (edition == 'ckgal' and actual == ck.REVISION_DATA_SHA)


def prepare_profile(edition, original):
    """Only preparation reads the game. Never persist an executable or source in JSON."""
    folder = workspace(edition)
    hashes, game, installed_hash, data_hash, count = edition_info(edition)
    modified = (folder/'build/WA2-Learn.exe').read_bytes()
    data = (folder/'build/WA2Text.dat').read_bytes()
    actual = sha(data)
    if (sha(original) != hashes[game] or sha(modified) != installed_hash or
            not valid_database(edition, actual, data_hash) or struct.unpack_from('<I', data)[0] != count):
        raise ValueError(f'{edition} 游戏版本或字幕数据不匹配')
    edits = local_edits(original, modified)
    render_edits(edits)
    record(edition, 'profile', 'recipe.gz', edits=edits, database=actual, installed=installed_hash)


def read_edits(edition):
    meta = checked(edition, 'profile', 'recipe.gz')
    _, _, installed_hash, data_hash, _ = edition_info(edition)
    if not valid_database(edition, meta.get('database'), data_hash) or meta.get('installed') != installed_hash:
        raise ValueError(f'{edition} 版本已变化，请重新生成字幕组件。')
    return render_edits(meta.get('edits'))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Build verification requires Python assertions')
    from src.subtitles.pak import g
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('edition', nargs='?', default='refined', choices=('refined', 'ultimate'))
    edition = parser.parse_args().edition
    make_recipe(workspace(edition))
    resolve = ultimate.original_exe if edition == 'ultimate' else original_exe
    prepare_profile(edition, resolve(g).read_bytes())
