#!/usr/bin/env python3
from pathlib import Path


def is_acer(root=Path('/sys/class/dmi/id')):
    try:
        vendor = (root / 'sys_vendor').read_text().strip().casefold()
        return vendor in {'acer', 'acer incorporated', 'acer inc.'}
    except (OSError, UnicodeError):
        return False


if __name__ == '__main__':
    print('acer' if is_acer() else 'unsupported')
    raise SystemExit(0 if is_acer() else 1)
