"""Resolve the pristine game executable with or without our installed MOD."""
import hashlib
import json
from pathlib import Path

HASHES = json.loads(Path(__file__).with_name('hashes.json').read_text('utf8'))
STAGE1_SHA = '26f34aed4a4d3a01aa58e915cf0fcd6453d07176c1d5eadbcf8c638310c39bde'

MOD_SHA = '58fb6a2b4d4252202ef1897f8319caec1cc6530759200584ac9cdb09c8156d0c'


def original_exe(folder):
    exe = folder / 'WA2.exe'
    if exe.is_file() and hashlib.sha256(exe.read_bytes()).hexdigest() == MOD_SHA:
        return folder / 'WA2.exe.wa2-original'
    return exe
