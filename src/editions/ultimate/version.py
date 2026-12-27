"""PC Theatre v1.9. This module also runs in the isolated subtitle workspace."""
import hashlib
import json
from pathlib import Path

HASHES = json.loads(Path(__file__).with_name('hashes.json').read_text('utf8'))
MOD_SHA = '7e2be3ce9b41fdf0f85f16f49af2d3accb740401ff7376870b902499cf6b5642'
ROUND2_SHA = 'd2d3c38cf6d99fd7a19f7f406176ecdd7b0dd00e0847eaaf30f980ad39c94cae'
# The stage1 rows include the local translation as well as the Japanese tokens.
STAGE1_SHA = '8abf39f5aa53390fc06fb28aaddb21965f2700031c6a8fa0933f85d5c95a5801'


def original_exe(folder):
    exe = folder / 'WA2.exe'
    if exe.is_file() and hashlib.sha256(exe.read_bytes()).hexdigest() == MOD_SHA:
        return folder / 'WA2.exe.wa2-original'
    return exe
