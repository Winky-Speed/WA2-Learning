"""PC Theatre v1.9 uses the same dialogue calls, with its own scripts and plugins."""
from src.editions.refined import adapter as theatre
from .version import HASHES, ROUND2_SHA, original_exe


def check(folder):
    theatre.check(folder, hashes=HASHES, resolve=original_exe)


def build(folder, *, subtitles_only):
    if not subtitles_only:
        raise ValueError('终极整合版请通过 build.py 构建。')
    theatre.prepare(folder, 'ultimate', ROUND2_SHA)
