"""Content-based local builds. Game inputs have already passed edition checks."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from src import components as c
from src.editions.ckgal import adapter as ck
from src.editions.refined import adapter as refined
from src.editions.ultimate import adapter as ultimate
from src.engine.compiler import compile_engine, make_fonts
from src.installer import package, recipe


def step(name, inputs, outputs, action, force=False):
    """Only successful actions get a receipt. Never follow paths from a receipt."""
    path = c.LOCAL/'state'/(name+'.json')
    inputs = dict(inputs, python=sys.version, schema=1)

    def snapshot():
        return dict(inputs=inputs, outputs={p.name: c.digest(p) for p in outputs})

    if not force:
        try:
            if json.loads(path.read_text('utf8')) == snapshot():
                print('[复用]', name, flush=True)
                return False
        except (OSError, ValueError):
            pass
    print('[执行]', name, flush=True)
    path.parent.mkdir(exist_ok=True, parents=True)
    path.unlink(missing_ok=True)
    action()
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(snapshot(), indent=2)+'\n', encoding='utf8')
    tmp.replace(path)
    return True


def reusable(edition, kind):
    folder = c.workspace(edition)
    try:
        if kind == 'renderer':
            meta = c.checked(edition, kind, 'build/WA2Text.dll')
        else:
            meta = c.checked(edition, kind, 'recipe.gz')
            recipe.read_edits(edition)
            if (c.digest(folder/'build/WA2Text.dat') != meta['database'] or
                    c.digest(folder/'build/WA2-Learn.exe') != meta['installed']):
                return False
        return meta.get('tools') == c.toolchain(kind)
    except (OSError, ValueError):
        return False


def component(edition, kind, action, force):
    if not force and reusable(edition, kind):
        print('[复用]', edition, kind, flush=True)
        return
    print('[执行]', edition, kind, flush=True)
    folder = c.workspace(edition)
    (folder/(kind+'.json')).unlink(missing_ok=True)
    before = c.inputs(edition, kind)
    action()
    if before != c.inputs(edition, kind) or not reusable(edition, kind):
        (folder/(kind+'.json')).unlink(missing_ok=True)
        raise RuntimeError(f'{edition} {kind} 输入有变或产物校验失败，请重新构建。')


def engine(edition, fonts, force):
    folder = c.workspace(edition)
    legacy = edition == 'ckgal'

    def compile_target(target):
        folder.mkdir(parents=True, exist_ok=True)
        if target != 'hotkeys':
            shutil.copyfile(fonts/'latin.h', folder/'latin.h')
        compile_engine(folder, ckgal=legacy, ultimate=edition == 'ultimate', target=target)

    component(edition, 'renderer', lambda: compile_target('engine'), force)
    # An independent --engine may have run without tests. No DLL is ever
    # considered tested solely because it has a valid component record.
    deps = {'renderer': c.digest(folder/'renderer.json'), 'fonts': c.digest(fonts/'latin.h')}
    for target, test in [('hotkeys', 'hotkey_test.c'), ('layout', 'layout_test.c')]:
        inputs = dict(deps, test=c.digest(c.ROOT/'tests'/test))
        if target == 'layout':
            inputs['database'] = c.digest(folder/'build/WA2Text.dat')
        step(f'{edition}-{target}', inputs, [], lambda: compile_target(target), force)


def installer(edition, force, selected=None):
    folder, setup, archive = package.destination(edition)
    outputs = [folder/(setup+'.exe'), folder/(archive+'.zip')]
    files = ['package.py', 'ModSetup.cs', 'Guide.txt', 'Learning.ico', 'WA2-Learning.ini']
    deps = {name: c.digest(c.SRC/'installer'/name) for name in files}
    deps['compiler'] = c.digest(Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe')
    for key in (edition,) if edition else selected or c.EDITIONS:
        # Fingerprint the exact C# substitutions and embedded resources.
        code, resources = package.profile(key)
        deps[key] = c.checksum(code)
        deps.update({k: c.digest(v) for k, v in resources.items()})
    step((edition or 'universal')+'-package', deps, outputs, lambda: package.pack(edition, selected=selected), force)
    return outputs[1]


def verify(games, archive, force):
    script = c.ROOT/'tests/test_mod.py'
    inputs = {'script': c.digest(script), 'zip': c.digest(archive)}
    args = [sys.executable, '-X', 'utf8', script]
    multiple = len(games) > 1
    for edition in c.EDITIONS:
        if edition not in games:
            continue
        folder = games[edition]
        if edition == 'ultimate':
            args.append('--ultimate')
        args.append(folder)
        hashes, game, *_ = recipe.edition_info(edition)
        inputs[edition] = ck.variant(folder)[0] if edition == 'ckgal' else hashes
        if multiple:
            # Isolation tests also exercise pre-existing installations.
            backup = game+'.wa2-original'
            for name in (game, backup, 'WA2Text.dll', 'WA2Text.dat'):
                p = folder/name
                inputs[edition+'/'+name] = c.digest(p) if p.is_file() else None
    if 'ckgal' in games and 'refined' not in games:
        args.append('--ck-only')
    if multiple:
        args.append('--universal')
    step(archive.parent.name+'-verify', inputs, [], lambda: subprocess.run(args, check=True), force)


def build(games, force=False):
    fonts = c.LOCAL/'fonts'
    inputs = dict(c.toolchain('renderer'), script=c.digest(c.SRC/'subtitles/latin.py'),
                  generator=c.digest(c.SRC/'engine/compiler.py'))
    step('fonts', inputs, [fonts/'latin.h'], lambda: make_fonts(fonts), force)
    for edition, adapter in [('refined', refined), ('ckgal', ck), ('ultimate', ultimate)]:
        if edition not in games:
            continue
        refresh = force
        if edition == 'ckgal':
            ck.require_baseline()
            # One installer serves both translations, but the local layout and
            # reconstruction tests must follow the selected Chinese script.
            database = c.workspace(edition)/'build/WA2Text.dat'
            if database.is_file() and c.digest(database) != ck.variant(games[edition])[1]:
                refresh = True
        component(edition, 'profile', lambda: adapter.build(games[edition], subtitles_only=True), refresh)
        engine(edition, fonts, force)
    if len(games) > 1:
        # Keep the existing additional refined installer from a two-game build.
        if 'refined' in games:
            installer('refined', force)
        archive = installer(None, force, tuple(k for k in c.EDITIONS if k in games))
    else:
        archive = installer(next(iter(games)), force)
    verify(games, archive, force)
    print('已验证', archive)
