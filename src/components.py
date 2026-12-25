"""Component files shared by the Python and CMake entry points."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
LOCAL = ROOT / '.local'
EDITIONS = ('refined', 'ckgal')


def workspace(edition):
    if edition not in EDITIONS:
        raise ValueError(edition)
    return LOCAL / edition / 'work'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inputs(edition, kind):
    # Detect a stale hand-off. No timestamps or machine-specific absolute paths.
    if kind == 'renderer':
        paths = [SRC/'engine/compiler.py', SRC/'subtitles/latin.py', SRC/'engine/text.c',
                 *(SRC/'engine').glob('*.inc'), *(SRC/'lookup').glob('*.inc')]
        if edition == 'ckgal':
            paths.append(SRC/'editions/ckgal/ckgal.inc')
    elif kind == 'profile':
        paths = [*(p for p in (SRC/'subtitles').glob('*.py') if p.name != 'latin.py'),
                 ROOT/'readings/round1.csv', ROOT/'readings/round2.csv',
                 SRC/'editions/refined/adapter.py', SRC/'editions/refined/version.py',
                 SRC/'editions/refined/hashes.json', SRC/'installer/recipe.py']
        if edition == 'ckgal':
            paths.extend([SRC/'editions/ckgal/adapter.py', SRC/'editions/ckgal/hashes.json'])
    else:
        raise ValueError(kind)
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}


def checksum(meta):
    return hashlib.sha256(json.dumps(meta, sort_keys=True).encode()).hexdigest()


def record(edition, kind, artifact, **extra):
    folder = workspace(edition)
    path = folder / (kind + '.json')
    meta = dict(schema=1, edition=edition, inputs=inputs(edition, kind),
                sha256=digest(folder / artifact), **extra)
    meta['checksum'] = checksum(meta)
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf8')
    tmp.replace(path)


def checked(edition, kind, artifact):
    folder = workspace(edition)
    path = folder / (kind + '.json')
    try:
        meta = json.loads(path.read_text(encoding='utf8'))
        if not isinstance(meta, dict) or meta.get('schema') != 1 or meta.get('edition') != edition:
            raise ValueError('版本信息不匹配')
        expected = meta.pop('checksum', None)
        if expected != checksum(meta):
            raise ValueError('组件记录损坏')
        if meta.get('inputs') != inputs(edition, kind):
            raise ValueError('源文件已变化')
        if meta.get('sha256') != digest(folder / artifact):
            raise ValueError(f'{artifact} 校验失败')
        return meta
    except (OSError, ValueError) as e:
        action = '--engine' if kind == 'renderer' else '--subtitles'
        raise ValueError(f'{edition} {kind} 不可用，请运行 {action}。{e}') from e
