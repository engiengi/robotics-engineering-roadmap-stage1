"""Preserve outputs and resolve the most recently allocated run (standard library only)."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile


def _pointer(path):
    return path.with_name('.' + path.name + '.latest.json')


def _publish(requested, actual):
    marker = _pointer(requested)
    fd, temporary = tempfile.mkstemp(prefix=marker.name + '.', dir=marker.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump({'name': actual.name}, stream)
        os.chmod(temporary, 0o664)
        os.replace(temporary, marker)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print('이번 기록: ' + str(actual), file=sys.stderr, flush=True)


def _allocate(path, directory):
    requested = Path(path)
    requested.parent.mkdir(parents=True, exist_ok=True)
    index = 1
    while True:
        stem = requested.name if directory else requested.stem
        suffix = '' if directory else requested.suffix
        actual = requested if index == 1 else requested.with_name(f'{stem}_run{index:02d}{suffix}')
        try:
            if directory:
                actual.mkdir()
            else:
                with actual.open('x'):
                    pass
        except FileExistsError:
            index += 1
            continue
        _publish(requested, actual)
        return actual


def new_dir(path):
    """Reserve a fresh directory, including when an earlier run failed."""
    return _allocate(path, True)


def new_file(path):
    """Reserve a fresh file; writers subsequently write to the returned path."""
    return _allocate(path, False)


def latest_path(path):
    """Resolve base names, including descendants such as place01/rosbag.

    An explicitly numbered path selects that run. A missing latest output raises
    rather than silently falling back to older results.
    """
    path = Path(path)
    current = Path(path.anchor) if path.anchor else Path('.')
    parts = path.parts[1:] if path.anchor else path.parts
    for part in parts:
        current = current / part
        marker = _pointer(current)
        if marker.is_file():
            name = json.loads(marker.read_text())['name']
            if not isinstance(name, str) or Path(name).name != name or name in ('.', '..'):
                raise ValueError(f'Invalid run pointer: {marker}')
            target = current.with_name(name)
            if not target.exists():
                raise FileNotFoundError(f'Latest run is missing: {target}')
            current = target
    return current


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['latest', 'new-dir'])
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    print(latest_path(args.path) if args.action == 'latest' else new_dir(args.path))
