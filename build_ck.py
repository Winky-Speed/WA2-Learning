"""Compatibility entry point for a CK-GAL build using existing refined artifacts."""
import argparse
import os
from pathlib import Path

from build import detect
from src.editions.ckgal import adapter as ck
from src.editions.refined import adapter as refined


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--refined', type=Path, help='include previously built refined edition')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--package-only', action='store_true')
    args = parser.parse_args()
    if not __debug__ or os.getenv('PYTHONOPTIMIZE'):
        parser.error('请关闭 Python 优化，以执行完整校验。')
    try:
        name, folder = detect(args.folder)
        if name != 'ckgal':
            parser.error('需要 CK-GAL 旧版目录')
        first = None
        if args.refined:
            name, first = detect(args.refined)
            if name != 'refined':
                parser.error('--refined 需要精修版目录')
    except ValueError as exc:
        parser.error(str(exc))
    ck.check(folder)
    if first:
        refined.check(first)
    if not args.check:
        ck.build(folder, first, package_only=args.package_only)


if __name__ == '__main__':
    main()
