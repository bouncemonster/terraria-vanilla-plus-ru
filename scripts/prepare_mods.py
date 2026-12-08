#!/usr/bin/env python3
"""Verify pinned, legally acquired Workshop files; stage addons in a NEW folder.

No downloads, game modifications, save access, Steam authentication or deletion.
Only the selected dated revision is accepted. A newer Workshop revision requires
an updated, reviewed manifest; this tool never downgrades an installed game.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import sys


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def relative(value):
    need(isinstance(value, str) and value and '\\' not in value and ':' not in value,
         'Invalid relative path')
    p = PurePosixPath(value)
    need(not p.is_absolute() and all(x not in ('', '.', '..') for x in value.split('/')),
         'Unsafe relative path: ' + value)
    return Path(*p.parts)


def regular(path):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and not path.is_symlink(), 'Not a regular file: ' + str(path))
    return s


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def exact(path, row):
    need(regular(path).st_size == row['bytes'], 'Size changed: ' + str(path))
    need(digest(path) == row['sha256'], 'SHA-256 changed: ' + str(path))


def no_alias(root, path):
    path.relative_to(root)
    current = root
    need(root.is_dir() and not root.is_symlink(), 'Source root is not a normal directory')
    for part in path.relative_to(root).parts:
        current = current / part
        need(not current.is_symlink(), 'Source alias: ' + str(current))


def tree_paths(root):
    out = set()
    for current, dirs, files in os.walk(root, followlinks=False):
        current = Path(current)
        for name in dirs:
            need(not (current / name).is_symlink(), 'Source directory alias')
        for name in files:
            p = current / name
            regular(p)
            out.add(p.relative_to(root).as_posix())
    return out


def collect(manifest, workshop):
    rows = []
    targets = set()
    for package in manifest['payloads']:
        source = workshop / relative(package['workshop_relative'])
        target = relative(package['stage_target'])
        need(target.parts[0] in ('game', 'profile'), 'Unexpected staging target')
        no_alias(workshop, source)
        if package['kind'] == 'directory':
            need(source.is_dir(), 'Missing Workshop package: ' + str(source))
            need(tree_paths(source) == {x['path'] for x in package['files']},
                 'Workshop file set changed: ' + str(source))
        else:
            need(package['kind'] == 'file' and len(package['files']) == 1,
                 'Unsupported payload kind')
        for row in package['files']:
            rel = relative(row['path'])
            src = source / rel if package['kind'] == 'directory' else source
            dst = target / rel if package['kind'] == 'directory' else target
            need(dst.as_posix() not in targets, 'Duplicate destination')
            targets.add(dst.as_posix())
            no_alias(workshop, src)
            exact(src, row)
            rows.append((src, dst, row))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workshop-root', required=True,
                        help='Steam steamapps/workshop/content directory')
    parser.add_argument('--output', help='New, nonexistent directory for staged addons')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    need(args.verify_only != bool(args.output), 'Choose --verify-only OR --output')
    repo = Path(__file__).resolve().parents[1]
    manifest_path = repo / 'manifest/payloads.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    need(manifest['schema'] == 1 and manifest['scope'] == 'new_additions_only',
         'Unexpected manifest format')
    workshop = Path(args.workshop_root).expanduser().resolve(strict=True)
    rows = collect(manifest, workshop)
    receipt = {'schema': 1, 'project': manifest['project'], 'revision': manifest['revision'],
               'manifest_sha256': digest(manifest_path), 'files': len(rows),
               'bytes': sum(r['bytes'] for _, _, r in rows),
               'status': 'VERIFIED_AUTHOR_PAYLOADS_ONLY',
               'game_or_saves_modified': False}
    if args.verify_only:
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return
    output = Path(args.output).expanduser().absolute()
    need(output.parent.resolve(strict=True) == output.parent, 'Output parent must be canonical')
    need(not os.path.lexists(output), 'Output already exists; choose a NEW directory')
    need(not output.is_relative_to(workshop) and not output.is_relative_to(repo),
         'Output must be outside Workshop and the source repository')
    need(shutil.disk_usage(output.parent).free > receipt['bytes'] + 256 * 1024**2,
         'Insufficient space for the staged addons plus 256 MiB reserve')
    output.mkdir(mode=0o755)
    marker = output / 'INCOMPLETE.json'
    marker.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    copied = []
    for src, dst, row in rows:
        no_alias(workshop, src)
        exact(src, row)
        dest = output / dst
        dest.parent.mkdir(parents=True, exist_ok=True)
        with src.open('rb') as reader, dest.open('xb') as writer:
            shutil.copyfileobj(reader, writer, 1024 * 1024)
        exact(dest, row)
        copied.append({'path': dst.as_posix(), 'bytes': row['bytes'], 'sha256': row['sha256']})
    receipt.update(status='STAGED_ADDONS_ONLY_NOT_INSTALLED', inventory=copied)
    (output / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n',
                                       encoding='utf-8')
    marker.unlink()
    print(json.dumps({k: v for k, v in receipt.items() if k != 'inventory'}, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print('STOP: ' + str(error), file=sys.stderr)
        sys.exit(1)
