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
    elif edition == 'ultimate':
        key, title = 'ultimate', '终极整合版 · PC 剧场版 v1.9'
        revision = ''
        cn, jp = 'script_cn.pak', 'script_jp.pak'
    else:
        key, title = 'refined', '2026-12-14 汉化精修版'
        revision = ''
        released = '30baab6d5df08bba4d5b771532891e88881685f9023c266365e9d57af256625b'
        cn, jp = 'script_cn.pak', 'script_jp.pak'
        previous = '552e5d6da758f1e4d24d5dabdd6f25ab8c30bd310a2a06bff071bd7068519dc8'
        magpie_preview = 'c5e4be2f34cf49da84acf755217c8fc08e10519bc87597d121515417e026ac15'
    history = [] if edition == 'ultimate' else [previous, magpie_preview, released,
        'baaa08a2427dbd96d409e1428d3c7348ae12c665e07bdde11cc9dc2e161b98d5' if edition == 'ckgal'
        else '877afd2f352a767a601cb35a766987bf49d6a60d83d052ac38910c8fb9c3c616']
    # Previous local three-edition previews, including the first bilingual build.
    history.extend({
        'ultimate': ['fd740333e38ea6c50b9bf6d90ca1b43c71b0fca66e688d7ad76d5861c699f94c',
                     '9fe6e50f9b10804a3735513e0c972e5f5e6796d8d786d1f7a8cc204f3fa46afb',
                     '026ae42abb530e995b910215333982724ef8d54c44f2f6cf642b1c23b42187ac',
                     '7da9002aa75afed2e7a9990e9cd2a5be0c98ed4fa73a88bcdd0c7cfbcb230966',
                     '1e30db1d8ff1d25739c2fa616508f522978c6c8a71e25d5fe0966bc0e8aed9b6',
                     '2082d4ac416e9908200af283e755a533c6453e38c3935ff91d758a58f539362b',
                     '4f1cd7a3a8eb46da5cfdc2c34641af2a0b461230573e58a5342202245260d177'],
        'refined': ['827dfb0e4f7fae20060c7bfb57dd175ddbc0c5326e7b529acffbeb10eaad4864',
                    '5cdfd51e83fd9f344df336a8984e57f1107570caf43f25c05f106139e61c6ce8',
                    'ba28a7f014664fdb7278c61fc2f2abf84452c4f3800cf8846be58fb3853f69d2',
                    '056b9fc46ab7f96266039f7b32221f016f247c108393471ad486a60c6c9617a4',
                    '430e7c39b34d976c8645595c8a7f1cd146e3f6c47054b0803b18375db7c6326b',
                    'f91fcaa430ce21605c8f7fc11d00c9bd842f652a9113b4781205f9936d41ab9d',
                    'fae4432ff7e135ad6aef790b816d37dfe4034692427dcbe749b852deafcc2496'],
        'ckgal': ['19c5e8a2c6fa9143bb79213c2a85d62179801a0c854b3e2a8143492951bfef49',
                  'f628a836c10c975a991b2627ed5186c98ba97b2091da6cdac16131707c45b63a',
                  '1deb92b39a3d7b319fe8d9e8eacc6ba430f82b1bef5914a1b6a1238ffd07ec40',
                  'e4f638a9477ea54fbf1aae2e9743da1133d2cb16f4565bfa8f9f62a22e93578c',
                  'c8797080e0c12fa8da2882917098445d15844d78a9eca7400b3832f978483ba5',
                  'eba80945595f6846af2632c17054835f914b494373da47dcaf1e8ab161864b3a',
                  'ac9a5eddddcd153843aafcb750a6cc2e9e3a9fcd0d7d54a8f2d004a8db760df9'],
    }[edition])
    # Last preview before F4 support and the configuration removal prompt.
    history.append({
        'refined': '02d0e3fdb4554db95d1553ef7f67e558721283d7f740f8de966b08a2a004d035',
        'ckgal': '2647a5f793791b466ba1b0883d57367f690314c58ba31605c67008b2a8012f06',
        'ultimate': 'bbfab8a178c9f80cae97deeb12360e14550b56c2cd78813afa1e83a10cb6c255',
    }[edition])
    # Local F4 / configurable uninstall preview.
    history.append({
        'refined': 'f5be39c8db148e5eb65a6b7705002425287e4ffd7918114f437d8c93e9d82d32',
        'ckgal': '69489b744104e86d5c454db9c40292dc06de9d1b9cfe54665086d461286b7ef4',
        'ultimate': 'ec240660ff6b4b2643025f7a8a70b391748b1bd3ac7ff48e899952594bb0d208',
    }[edition])
    previous_hashes = ', '.join(f'"{value}"' for value in history)
    files = '\n'.join(k+'|'+v for k, v in hashes.items() if k not in (game, 'WA2Text.dat'))
    dll = folder/'build/WA2Text.dll'
    code = f'''new ModSetup {{
        Prefix = "{key}", Edition = "{title}", Count = {count},
        Game = "{game}", Chinese = "{cn}", Japanese = "{jp}", Files = @"{files}",
        OriginalHash = "{hashes[game]}", InstalledHash = "{installed_hash}",
        DataHash = "{data_hash}", DllHash = "{renderer['sha256']}",
        {revision}
        PreviousDllHashes = new string[] {{ {previous_hashes} }},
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
    resources['config'] = Path(__file__).with_name('WA2-Learning.ini')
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
    if edition == 'ultimate':
        return workspace(edition).parent, 'WA2-Learning-Setup', 'WA2-Learning-Ultimate'
    if edition == 'refined':
        return work.parent, 'WA2-Learning-Setup', 'WA2-Learning-Mod'
    if edition == 'ckgal':
        return ck.WORK.parent, ck.SETUP, ck.PACKAGE
    if edition is None:
        return ck.UNIVERSAL, 'WA2-Learning-Setup', ck.UNIVERSAL_PACKAGE
    raise ValueError(edition)


def pack(edition=None, *, selected=None):
    folder, setup, archive = destination(edition)
    editions = (selected or EDITIONS) if edition is None else (edition,)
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
