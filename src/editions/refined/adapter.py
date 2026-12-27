"""Recreate the private, local WA2 study build. Run on Windows with Python 3.12."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from .version import HASHES, original_exe
from src.engine.compiler import ROOT, SRC, compile_engine

OUT = ROOT/'.local/refined'
WORK = OUT/'work'
ROUND2_SHA = '546ab679e3e50eee3360a2ebce82058cf5b9ec026aa67c075905e00aa2af6107'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def run(*args,cwd=WORK):
    subprocess.run(args,check=True,cwd=cwd)

def python(*args):
    run(sys.executable,'-X','utf8',*args)

def check(g, *, hashes=HASHES, resolve=original_exe):
    for file,expected in hashes.items():
        if file=='WA2Text.dat': continue
        path = resolve(g) if file=='WA2.exe' else g/file
        if not path.is_file(): sys.exit('游戏缺少 '+path.name)
        if sha(path)!=expected: sys.exit('版本不匹配，请检查 '+path.name)
    print('Game files match the supported version.',flush=True)


def prepare(g, edition, expected, *, baseline=False, pilot=False, launcher=False, subtitles_only=True):
    if sys.flags.optimize or os.getenv('PYTHONOPTIMIZE'):
        sys.exit('Please disable Python optimization for the verification steps.')
    if not subtitles_only:
        win=Path(os.environ['SystemRoot'])
        for path in ['Fonts/segoeuib.ttf','Fonts/YuGothB.ttc','Microsoft.NET/Framework64/v4.0.30319/csc.exe']:
            if not (win/path).exists(): sys.exit('系统缺少 '+path)
    folder = ROOT/'.local'/edition/'work'
    folder.mkdir(parents=True,exist_ok=True)
    os.environ.update(WA2_GAME=str(g), PYTHONDONTWRITEBYTECODE='1')
    # Legacy subtitle scripts read and write relative to __file__. Only stage
    # the required Python sources in the private, per-edition workspace.
    sources = [*(SRC/'subtitles').glob('*.py'), SRC/'editions'/edition/'version.py',
               SRC/'editions'/edition/'hashes.json',
               ROOT/'tests/verify_script.py']
    if launcher:
        sources += [SRC/'launcher/Launcher.cs', SRC/'launcher/release.py']
    if pilot:
        sources.append(ROOT/'tools/review_pilot.py')
        shutil.copyfile(ROOT/'proofreading/check.py',folder/'proof_check.py')
    for file in sources:
        shutil.copyfile(file,folder/file.name)
    if not baseline:
        for table in ('round1.csv', 'round2.csv'):
            shutil.copyfile(ROOT/'readings'/table, folder/table)
    for step in ('latin.py','extract.py','dual.py','prepare.py','verify_script.py'):
        if subtitles_only and step == 'latin.py':
            continue
        print('Running',step,flush=True)
        args = ['--baseline'] if baseline and step == 'prepare.py' else []
        run(sys.executable,'-X','utf8',step,*args,cwd=folder)
    digest=sha(folder/'build/WA2Text.dat')
    if digest != expected:
        sys.exit(f'{edition} 注音数据库校验失败，实际 SHA-256 为 {digest}')
    print(edition, '注音数据库校验通过', digest, flush=True)
    if not baseline:
        run(sys.executable,'-X','utf8','-m','src.installer.recipe',edition,cwd=ROOT)


def build(g, *, baseline=False, pilot=False, launcher=False, subtitles_only=False):
    prepare(g, 'refined', HASHES['WA2Text.dat'] if baseline else ROUND2_SHA,
            baseline=baseline, pilot=pilot, launcher=launcher, subtitles_only=subtitles_only)
    if subtitles_only:
        return
    compile_engine(WORK)
    if launcher:
        python('release.py')
        print('Local launcher:',OUT/'WA2-Native')
    if not baseline:
        from src.installer.package import pack
        pack('refined')
    if pilot:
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
