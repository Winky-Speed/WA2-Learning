"""Resolve the pristine game executable with or without our installed MOD."""
import hashlib

MOD_SHA = '58fb6a2b4d4252202ef1897f8319caec1cc6530759200584ac9cdb09c8156d0c'


def original_exe(folder):
    exe = folder / 'WA2.exe'
    if exe.is_file() and hashlib.sha256(exe.read_bytes()).hexdigest() == MOD_SHA:
        return folder / 'WA2.exe.wa2-original'
    return exe
