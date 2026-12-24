"""Recreate the private, local WA2 study build. Run on Windows with Python 3.12."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from src.version import original_exe

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'.local'
WORK = OUT/'work'
HASHES = json.loads((ROOT/'hashes.json').read_text('utf8'))
ROUND2_SHA = '546ab679e3e50eee3360a2ebce82058cf5b9ec026aa67c075905e00aa2af6107'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def run(*args,cwd=WORK):
    subprocess.run(args,check=True,cwd=cwd)

def python(*args):
    run(sys.executable,'-X','utf8',*args)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game',type=Path,help='WA2.exe or its folder')
    parser.add_argument('--check',action='store_true',help='only verify local input files')
    parser.add_argument('--baseline',action='store_true',help='build the original stage 1 data without AI corrections')
    parser.add_argument('--pilot',action='store_true',help='also create private A/B assignments')
    args=parser.parse_args()
    g=args.game.resolve()
    if g.is_file(): g=g.parent
    if g==ROOT or ROOT in g.parents or g in ROOT.parents:
        sys.exit('请将游戏和源码放在两个互不嵌套的目录。')
    for file,expected in HASHES.items():
        if file=='WA2Text.dat': continue
        path = original_exe(g) if file=='WA2.exe' else g/file
        if not path.is_file(): sys.exit('游戏缺少 '+path.name)
        if sha(path)!=expected: sys.exit('版本不匹配，请检查 '+path.name)
    print('Game files match the supported version.',flush=True)
    if args.check: return
    if sys.flags.optimize or os.getenv('PYTHONOPTIMIZE'):
        sys.exit('Please disable Python optimization for the verification steps.')
    win=Path(os.environ['SystemRoot'])
    for path in ['Fonts/segoeuib.ttf','Fonts/YuGothB.ttc','Microsoft.NET/Framework64/v4.0.30319/csc.exe']:
        if not (win/path).exists(): sys.exit('系统缺少 '+path)
    import ziglang
    zig=Path(ziglang.__file__).with_name('zig.exe')
    WORK.mkdir(parents=True,exist_ok=True)
    os.environ.update(WA2_GAME=str(g), ZIG_GLOBAL_CACHE_DIR=str(OUT/'cache'),
                      ZIG_LOCAL_CACHE_DIR=str(OUT/'zig-local'), PYTHONDONTWRITEBYTECODE='1')
    for file in (ROOT/'src').iterdir():
        if file.suffix in {'.py','.cs','.c','.inc'}:
            shutil.copyfile(file,WORK/file.name)
    shutil.copyfile(ROOT/'proofreading/check.py',WORK/'proof_check.py')
    if not args.baseline:
        for table in ('round1.csv', 'round2.csv'):
            shutil.copyfile(ROOT/'readings'/table, WORK/table)
    for step in ('latin.py','extract.py','dual.py','prepare.py','verify_script.py'):
        print('Running',step,flush=True)
        if args.baseline and step == 'prepare.py':
            python(step, '--baseline')
        else:
            python(step)
    digest=sha(WORK/'build/WA2Text.dat')
    edition = '第一阶段基线' if args.baseline else '第二轮 AI 精校'
    if digest != (HASHES['WA2Text.dat'] if args.baseline else ROUND2_SHA):
        sys.exit(f'{edition} 注音数据库校验失败，实际 SHA-256 为 {digest}')
    print(edition, '注音数据库校验通过', digest, flush=True)
    cc=[str(zig),'cc','-target','x86-windows-gnu','-O2','-s','-fno-strict-aliasing']
    run(*cc,'-shared','text.c','-luser32','-lcomctl32','-lgdi32','-o','build/WA2Text.dll')
    run(*cc,'layout_test.c','-luser32','-lcomctl32','-lgdi32','-o','layout_test.exe')
    run(*cc,'hotkey_test.c','-luser32','-lcomctl32','-o','hotkey_test.exe')
    run(str(WORK/'hotkey_test.exe'))
    run(str(WORK/'layout_test.exe'),cwd=WORK/'build')
    python('release.py')
    if not args.baseline:
        python(str(ROOT / 'src/mod.py'))
    if args.pilot:
        folder=OUT/'WA2-Review'
        folder.mkdir(exist_ok=True)
        # A/B are standalone files, with no repository or second-pass fields.
        guide = (ROOT/'proofreading/README.md').read_text('utf8')
        start, end = '<!-- pilot:start -->', '<!-- pilot:end -->'
        if guide.count(start) != 1 or guide.count(end) != 1 or guide.index(start) >= guide.index(end):
            sys.exit('校对指南缺少完整的试校规则区段')
        rules = guide.split(start)[1].split(end)[0]
        (folder/'PROMPT.md').write_text(
            '# 日语读音试校\n\n逐行阅读 tasks.jsonl 中的 context 和 old，'
            '只填写同目录 review-*.jsonl。试校只提供当前片段。\n' + rules, 'utf8')
        python('review_pilot.py','export')
    print('Local study build:',OUT/'WA2-Native')

if __name__=='__main__':
    main()
