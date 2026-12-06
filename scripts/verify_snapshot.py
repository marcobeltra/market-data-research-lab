"""Verify shipped SHA-256 manifests, including path safety and duplicate checks.

Usage: python scripts/verify_snapshot.py [--source-only]
The full manifest covers all tracked files except itself. The stable manifest
omits generated notebook/figure bytes; neither is a signature of authenticity.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]


def verify(manifest):
    seen = set()
    for number, line in enumerate(manifest.read_text(encoding='utf-8').splitlines(), 1):
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match:
            raise ValueError(f'Invalid manifest line {number}')
        expected, relative = match.groups()
        portable = PurePosixPath(relative)
        if (portable.is_absolute() or '..' in portable.parts or '\\' in relative
                or ':' in relative or relative in seen):
            raise ValueError(f'Unsafe or duplicate path: {relative}')
        path = ROOT.joinpath(*portable.parts)
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
            raise ValueError(f'Path outside snapshot: {relative}')
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if expected != actual:
            raise ValueError(f'Hash mismatch: {relative}')
        seen.add(relative)
    if not seen:
        raise ValueError('Empty manifest')
    return len(seen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-only', action='store_true')
    args = parser.parse_args()
    manifests = ['SHA256_SOURCE.txt'] if args.source_only else ['SHA256_SOURCE.txt', 'SHA256SUMS.txt']
    for name in manifests:
        print(f'{name}: {verify(ROOT / name)} hashes verified')
    sources = json.loads((ROOT / 'docs/notebook_source_hashes.json').read_text(encoding='utf-8'))
    for name, expected in sources.items():
        path = ROOT / name
        if not path.resolve().is_relative_to(ROOT):
            raise ValueError(f'Unsafe notebook path: {name}')
        notebook = json.loads(path.read_text(encoding='utf-8'))
        cells = [{'cell_type': c['cell_type'], 'source': ''.join(c['source'])}
                 for c in notebook['cells']]
        payload = json.dumps(cells, ensure_ascii=False, separators=(',', ':')).encode()
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError(f'Notebook source mismatch: {name}')
    print(f'Notebook cell-source fingerprints: {len(sources)} verified')
