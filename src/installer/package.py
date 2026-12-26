"""Package validated local components without opening the game directory."""
import os
from pathlib import Path
import subprocess
import zipfile

from src.components import EDITIONS, checked, workspace
from src.editions.ckgal import adapter as ck
from src.editions.refined.adapter import WORK as work
from src.installer.recipe import edition_info, read_edits


def profile(edition):
    folder = workspace(edition)
    edits = read_edits(edition)
    renderer = checked(edition, 'renderer', 'build/WA2Text.dll')
    hashes, game, installed_hash, data_hash, count = edition_info(edition)
    if edition == 'ckgal':
        key, title = 'ck', 'CK-GAL 旧版汉化'
        revision = f'RevisionHash = "{ck.REVISION_SHA}", RevisionDataHash = "{ck.REVISION_DATA_SHA}",'
        released = '81ca9ebc75e0c7ca354971097e6734d701a910b35ca9c143668c0f8d58bec9fc'
        cn, jp = 'ck-gal.pak', 'script.pak'
        previous = '0ce09b521492621fcb33ef87edd28cd0e8a62b77e90f46e46e97307736ed040e'
        magpie_preview = 'dc9c9e83c7d16363d0effe0afb98aa22d09f31835cc06b0ca63dba6b20d96e8a'
    else:
        key, title = 'refined', '2026-12-14 汉化精修版'
        revision = ''
        released = '30baab6d5df08bba4d5b771532891e88881685f9023c266365e9d57af256625b'
        cn, jp = 'script_cn.pak', 'script_jp.pak'
        previous = '552e5d6da758f1e4d24d5dabdd6f25ab8c30bd310a2a06bff071bd7068519dc8'
        magpie_preview = 'c5e4be2f34cf49da84acf755217c8fc08e10519bc87597d121515417e026ac15'
    files = '\n'.join(k+'|'+v for k, v in hashes.items() if k not in (game, 'WA2Text.dat'))
    dll = folder/'build/WA2Text.dll'
    code = f'''new ModSetup {{
        Prefix = "{key}", Edition = "{title}", Count = {count},
        Game = "{game}", Chinese = "{cn}", Japanese = "{jp}", Files = @"{files}",
        OriginalHash = "{hashes[game]}", InstalledHash = "{installed_hash}",
        DataHash = "{data_hash}", DllHash = "{renderer['sha256']}",
        {revision}
        PreviousDllHashes = new string[] {{ "{previous}", "{magpie_preview}", "{released}" }},
        Patch = delegate(byte[] exe) {{
        {edits}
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
    # The framework compiler stages files in TEMP. Use the writable, per-edition
    # build directory even when the caller's Windows temp folder is restricted.
    temp = str(generated.resolve())
    subprocess.run([str(compiler), '/nologo', '/utf8output', '/target:winexe', '/optimize+', '/codepage:65001',
                    '/win32icon:' + str(Path(__file__).with_name('Learning.ico').resolve()),
                    *['/resource:' + os.path.relpath(path, generated) + ',' + name
                      for name, path in resources.items()],
                    '/out:' + str(installer), 'ModCompiled.cs'], cwd=generated, check=True,
                   env=dict(os.environ, TEMP=temp, TMP=temp))
    package = out / (zip_name + '.zip')
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(installer, installer.name)
    print(package, package.stat().st_size, 'bytes')


def destination(edition):
    if edition == 'refined':
        return work.parent, 'WA2-Learning-Setup', 'WA2-Learning-Mod'
    if edition == 'ckgal':
        return ck.WORK.parent, ck.SETUP, ck.PACKAGE
    if edition is None:
        return ck.UNIVERSAL, 'WA2-Learning-Setup', ck.UNIVERSAL_PACKAGE
    raise ValueError(edition)


def pack(edition=None):
    folder, setup, archive = destination(edition)
    editions = EDITIONS if edition is None else (edition,)
    package_installer(folder, [profile(e) for e in editions], setup, archive)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--edition', choices=EDITIONS)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit('Build verification requires Python assertions')
    try:
        pack(args.edition)
    except ValueError as e:
        raise SystemExit(str(e)) from e
