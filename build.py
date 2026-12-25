"""Validate game inputs and build a single-edition or universal WA2 Learning MOD."""
import argparse
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys

from src.editions.ckgal import adapter as ck
from src.editions.refined import adapter as refined
from src.engine.compiler import ROOT
from src.components import EDITIONS, LOCAL

CONFIG = ROOT / '.local/games.json'


def cmake_target(name, edition=None, check=False):
    cmake = shutil.which('cmake')
    ninja = shutil.which('ninja')
    if not cmake or not ninja:
        sys.exit('独立组件构建需要 CMake 3.20+ 和 Ninja，请检查 PATH。')
    if check:
        return
    folder = LOCAL/'cmake'
    target = f'{name}_{edition}' if edition else name
    subprocess.run([cmake, '-S', ROOT, '-B', folder, '-G', 'Ninja',
                    f'-DCMAKE_MAKE_PROGRAM={Path(ninja).as_posix()}',
                    f'-DPython3_EXECUTABLE={Path(sys.executable).as_posix()}'], check=True)
    subprocess.run([cmake, '--build', folder, '--target', target], check=True)


def detect(path):
    folder = path.expanduser().resolve()
    if folder.is_file() and folder.name.lower() in ('wa2.exe', 'wa2_chs.exe'):
        folder = folder.parent
    if not folder.is_dir():
        raise ValueError(f'找不到游戏目录 {folder}')
    if folder == ROOT or ROOT in folder.parents or folder in ROOT.parents:
        raise ValueError('请将游戏和源码放在两个互不嵌套的目录。')
    # script.pak and WA2.exe are also present in the refined edition.
    matches = [name for name, markers in (
        ('refined', ('script_cn.pak', 'script_jp.pak', 'WA2.exe.wa2-original')),
        ('ckgal', ('ck-gal.pak', ck.GAME, ck.BACKUP)),
    ) if any((folder / marker).exists() for marker in markers)]
    if len(matches) != 1:
        raise ValueError(f'目录混有两版文件或没有可识别的版本标记 {folder}')
    return matches[0], folder


def configured_games(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    games = data.get('games') if isinstance(data, dict) else None
    if not isinstance(games, list) or not games or not all(isinstance(p, str) and p.strip() for p in games):
        raise ValueError(f'{path} 需要非空的 games 路径列表')
    return [path.parent / p for p in games]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('games', type=Path, nargs='*', help='one or both game folders')
    parser.add_argument('--refined', type=Path, help='2026-12-14 edition')
    parser.add_argument('--ckgal', type=Path, help='CK-GAL edition')
    parser.add_argument('--check', action='store_true', help='only verify local game inputs')
    parser.add_argument('--launcher', action='store_true', help='also build the optional refined launcher')
    parser.add_argument('--baseline', action='store_true', help='reproduce the pre-review refined build')
    parser.add_argument('--pilot', action='store_true', help='also export the private A/B assignments')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--engine', action='store_true', help='build only the renderer DLLs without game files')
    parser.add_argument('--edition', choices=EDITIONS, help='limit a component build to one edition')
    args = parser.parse_args(argv)
    if not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        parser.error('请关闭 Python 优化，以执行完整校验。')
    if args.engine:
        if args.games or args.refined or args.ckgal or args.launcher or args.baseline or args.pilot:
            parser.error('--engine 无需游戏目录。指定单版请用 --edition。')
        return cmake_target('engine', args.edition, args.check)
    if args.edition:
        parser.error('--edition 仅适用于独立组件构建。')
    selected = {}
    paths = [(None, p) for p in args.games]
    paths.extend((k, getattr(args, k)) for k in ('refined', 'ckgal') if getattr(args, k))
    try:
        if not paths:
            if not CONFIG.is_file():
                parser.error('请传入游戏目录，或在 .local/games.json 配置 games 路径列表。')
            paths = [(None, p) for p in configured_games(CONFIG)]
        for expected, path in paths:
            edition, folder = detect(path)
            if expected and expected != edition:
                parser.error(f'{path} 与 --{expected} 不符')
            if edition in selected:
                parser.error(f'重复指定 {edition} 版本')
            selected[edition] = folder
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    first, second = selected.get('refined'), selected.get('ckgal')
    if args.baseline and second or not first and (args.launcher or args.pilot):
        parser.error('--baseline 仅支持单独构建精修版，--launcher 和 --pilot 需要精修版。')
    if first:
        refined.check(first)
    if second:
        ck.check(second)
    if args.check:
        return
    if first:
        refined.build(first, baseline=args.baseline, pilot=args.pilot,
                      launcher=args.launcher or args.baseline)
    if second:
        ck.build(second, first)
    if first and second:
        subprocess.run([sys.executable, '-X', 'utf8', ROOT/'tests/test_mod.py',
                        first, second, '--universal'], check=True)


if __name__ == '__main__':
    main()
