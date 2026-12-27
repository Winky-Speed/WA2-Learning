"""Compile both Windows renderers from the same sources, with separate output trees."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from src.components import EDITIONS, LOCAL, ROOT, SRC, record, workspace

TESTS = ROOT / 'tests'


def compile_engine(work, *, ckgal=False, ultimate=False, smoke=False, target='all'):
    if ckgal and ultimate:
        raise ValueError('不能混用 CK-GAL 和终极整合版的字库')
    import ziglang
    build = work / 'build'
    build.mkdir(parents=True, exist_ok=True)
    zig = Path(ziglang.__file__).with_name('zig.exe')
    # Zig needs writable scratch space even when its persistent cache is empty.
    temp = str(work.resolve())
    env = dict(os.environ, TEMP=temp, TMP=temp, ZIG_GLOBAL_CACHE_DIR=str(ROOT/'.local/cache'),
               ZIG_LOCAL_CACHE_DIR=str(work/'zig-local'))
    cc = [zig, 'cc', '-target', 'x86-windows-gnu', '-O2', '-s', '-fno-strict-aliasing',
          '-I', SRC/'engine', '-I', SRC/'lookup', '-I', work]
    if ckgal:
        cc += ['-DWA2_CKGAL', '-I', SRC/'editions/ckgal']
    if ultimate:
        cc += ['-DWA2_ULTIMATE']
    libs = ['-luser32', '-lcomctl32', '-lgdi32']

    def run(*cmd, cwd=work):
        subprocess.run(cmd, cwd=cwd, env=env, check=True)

    if target in ('all', 'engine'):
        run(*cc, '-shared', SRC/'engine/text.c', *libs, '-o', build/'WA2Text.dll')
        edition = 'ckgal' if ckgal else 'ultimate' if ultimate else 'refined'
        if not smoke and work == workspace(edition):
            record(edition, 'renderer', 'build/WA2Text.dll')
    if target in ('all', 'hotkeys'):
        run(*cc, TESTS/'hotkey_test.c', *libs[:2], '-o', work/'hotkey_test.exe')
        run(work/'hotkey_test.exe')
    if target in ('all', 'layout'):
        run(*cc, TESTS/'layout_test.c', *libs, '-o', work/'layout_test.exe')
        if not smoke:
            run(work/'layout_test.exe', cwd=build)


def make_fonts(folder):
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC/'subtitles/latin.py', folder/'latin.py')
    subprocess.run([sys.executable, '-X', 'utf8', folder/'latin.py'], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('target', choices=('fonts', 'engine', 'hotkeys', 'layout'))
    parser.add_argument('edition', nargs='?', choices=EDITIONS)
    args = parser.parse_args()
    fonts = LOCAL/'fonts'
    if args.target == 'fonts':
        make_fonts(fonts)
        return
    work = workspace(args.edition)
    work.mkdir(parents=True, exist_ok=True)
    if args.target != 'hotkeys':
        shutil.copyfile(fonts/'latin.h', work/'latin.h')
    if args.target == 'layout' and not (work/'build/WA2Text.dat').is_file():
        parser.error('排版测试需要先生成对应版本的字幕数据库。')
    compile_engine(work, ckgal=args.edition == 'ckgal', ultimate=args.edition == 'ultimate', target=args.target)


if __name__ == '__main__':
    main()
