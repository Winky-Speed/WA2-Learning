from prepare import g,base,out,shutil,hashlib
from pathlib import Path
import subprocess,os
home=base.parent/'WA2-Native'
engine=home/'engine'
engine.mkdir(exist_ok=True,parents=True)
manifest=[]
for file in ['WA2.exe','script_cn.pak','script_jp.pak','fnt.pak','fon.pak']:
    manifest.append('game|'+file+'|'+hashlib.sha256((g/file).read_bytes()).hexdigest())
for file in ['WA2-Learn.exe','WA2Text.dll','WA2Text.dat','d3d9.dll','d3dx9_43.dll']:
    shutil.copy2(out/file,engine/file)
    manifest.append('local|engine\\'+file+'|'+hashlib.sha256((engine/file).read_bytes()).hexdigest())
cs=base/'compiled.cs'
cs.write_text((base/'Launcher.cs').read_text('utf8').replace('@FILES@','\n'.join(manifest)),'utf8')
subprocess.run([str(Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"),'/nologo','/codepage:65001','/target:winexe','/optimize+','/out:'+str(home/'WA2-Native.exe'),str(cs)],check=True)
print(home,'verified',len(manifest))
