"""Compile both Windows renderers from the same sources, with separate output trees."""
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'src'
TESTS = ROOT / 'tests'


def compile_engine(work, *, ckgal=False, smoke=False):
    import ziglang
    build = work / 'build'
    build.mkdir(parents=True, exist_ok=True)
    zig = Path(ziglang.__file__).with_name('zig.exe')
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(ROOT/'.local/cache'),
               ZIG_LOCAL_CACHE_DIR=str(work/'zig-local'))
    cc = [zig, 'cc', '-target', 'x86-windows-gnu', '-O2', '-s', '-fno-strict-aliasing',
          '-I', SRC/'engine', '-I', SRC/'lookup', '-I', work]
    if ckgal:
        cc += ['-DWA2_CKGAL', '-I', SRC/'editions/ckgal']
    libs = ['-luser32', '-lcomctl32', '-lgdi32']

    def run(*cmd, cwd=work):
        subprocess.run(cmd, cwd=cwd, env=env, check=True)

    run(*cc, '-shared', SRC/'engine/text.c', *libs, '-o', build/'WA2Text.dll')
    run(*cc, TESTS/'layout_test.c', *libs, '-o', work/'layout_test.exe')
    run(*cc, TESTS/'hotkey_test.c', *libs[:2], '-o', work/'hotkey_test.exe')
    run(work/'hotkey_test.exe')
    # Layout checks require an actual, locally reconstructed database.
    if not smoke:
        run(work/'layout_test.exe', cwd=build)
