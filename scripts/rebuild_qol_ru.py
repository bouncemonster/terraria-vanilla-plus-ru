#!/usr/bin/env python3
"""Reproduce two pinned, local, text-only Terraria QoL translations.

Every original table row and stored member is preserved. One own Russian
locale member is appended LAST to each package. No game/mod code is run.
The recipe never installs files or overwrites an existing destination.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys

sys.dont_write_bytecode = True
PARSER_SHA = 'e312031c97a638afa01515b4aa7e0577ea41d5aad8dd013c6ddd261e018497f0'
MEMBER = 'Localization/zzVanillaPlusQoL/ru-RU.hjson'
NAMES = ('OreExcavator', 'Fargowiltas')


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate_json_key:' + key)
        result[key] = value
    return result


def flatten(node, prefix=''):
    need(isinstance(node, dict) and node, 'locale_requires_nonempty_objects')
    result = {}
    for name, value in node.items():
        need(isinstance(name, str) and name and '.' not in name, 'locale_key_segment')
        key = prefix + '.' + name if prefix else name
        if isinstance(value, dict):
            result.update(flatten(value, key))
        else:
            need(isinstance(value, str) and value.strip(), 'locale_requires_nonempty_text')
            result[key] = value
    return result


def encoded_string(value):
    raw = value.encode('utf-8')
    length, prefix = len(raw), bytearray()
    while length >= 128:
        prefix.append((length & 127) | 128)
        length >>= 7
    return bytes(prefix) + bytes([length]) + raw


def append_locale(data, spec, locale, parser):
    source, text = spec['source'], spec['locale']
    need(len(data) == source['bytes'] and sha(data) == source['sha256'], 'source_pin')
    header = parser.parse_header(io.BytesIO(data), len(data))
    need((header['name'], header['version'], header['tml_build'], len(header['members'])) ==
         (spec['name'], spec['version'], spec['tml_build'], source['members']), 'source_identity')
    start = header['content_hash_start']
    need(hashlib.sha1(data[start:]).hexdigest() == header['content_sha1'], 'source_body_sha1')
    need(text['archive_path'] == MEMBER, 'locale_member_name')
    need(len(locale) == text['bytes'] and sha(locale) == text['sha256'] and
         0 < len(locale) < 65536, 'locale_pin')
    keys = flatten(json.loads(locale.decode('utf-8'), object_pairs_hook=unique_object))
    need(sorted(keys) == sorted(text['keys']), 'locale_exact_keys')
    need(all(key.startswith('Mods.' + spec['name'] + '.') for key in keys), 'foreign_mod_key')
    need(MEMBER.casefold() not in {r['path'].casefold() for r in header['members']}, 'member_collision')
    reader = parser.Reader(io.BytesIO(data))
    reader.stream.seek(start)
    reader.string()
    reader.string()
    count_at = reader.stream.tell()
    count = reader.i32()
    table_addition = encoded_string(MEMBER) + struct.pack('<ii', len(locale), len(locale))
    body = (data[start:count_at] + struct.pack('<i', count + 1)
            + data[count_at + 4:header['data_start']] + table_addition
            + data[header['data_start']:] + locale)
    prefix = parser.Reader(io.BytesIO(data))
    prefix.take(4)
    prefix.string()
    result = (data[:prefix.stream.tell()] + hashlib.sha1(body).digest()
              + bytes(256) + struct.pack('<i', len(body)) + body)
    after = parser.parse_header(io.BytesIO(result), len(result))
    need(after['members'][:-1] == header['members'] and after['members'][-1]['path'] == MEMBER,
         'author_table_changed')
    need(result[after['data_start']:-len(locale)] == data[header['data_start']:], 'author_payload_changed')
    need(not after['signature_present'] and
         hashlib.sha1(result[after['content_hash_start']:]).hexdigest() == after['content_sha1'], 'result_integrity')
    return result


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def exact_read(path, pin):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'file_alias:' + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin['bytes'], 'file_shape:' + str(path))
        data = stream.read(pin['bytes'] + 1)
        need(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'file_pin:' + str(path))
        need(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.lstat()), 'file_changed')
    return data, identity(before)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-dir', type=Path, required=True)
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument('--verify-only', action='store_true')
    action.add_argument('--output-dir', type=Path)
    args = cli.parse_args()
    root = Path(__file__).resolve().parents[1]
    source = args.source_dir.expanduser().absolute()
    need(source.is_dir() and source.resolve() == source, 'source_directory_alias')
    output = args.output_dir.expanduser().absolute() if args.output_dir else None
    if output is not None:
        need(output.parent.is_dir() and output.parent.resolve() == output.parent and
             not os.path.lexists(output), 'output_directory_must_be_new')
        need(not output.is_relative_to(source) and not output.is_relative_to(root), 'output_overlaps_inputs')
    recipe = json.loads((root / 'manifest/qol-ru1.json').read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    need(recipe['revision'] == 'QOL-RU1-headerfix' and tuple(r['name'] for r in recipe['packages']) == NAMES,
         'recipe_scope_changed')
    parser_path = root / 'scripts/tmod_inventory.py'
    need(parser_path.resolve() == parser_path and sha(parser_path.read_bytes()) == PARSER_SHA, 'reviewed_parser_changed')
    module_spec = importlib.util.spec_from_file_location('_qol_tmod_inventory', parser_path)
    parser = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(parser)
    prepared, receipts, identities = [], [], []
    for row in recipe['packages']:
        expected = 'translations/qol-ru1/' + row['name'] + '/ru-RU.hjson'
        need(row['locale']['path'] == expected, 'recipe_text_path_changed')
        text, text_id = exact_read(root / expected, row['locale'])
        data, source_id = exact_read(source / (row['name'] + '.tmod'), row['source'])
        result = append_locale(data, row, text, parser)
        need(len(result) == row['result']['bytes'] and sha(result) == row['result']['sha256'], 'result_pin')
        identities.extend([(root / expected, text_id), (source / (row['name'] + '.tmod'), source_id)])
        prepared.append((row['name'] + '.tmod', result))
        receipts.append({'name': row['name'], 'source_sha256': sha(data), 'result_sha256': sha(result),
                         'result_bytes': len(result), 'original_members_unchanged': row['source']['members'],
                         'added_last_member': MEMBER, 'added_text_keys': len(row['locale']['keys'])})
    need(all(identity(p.lstat()) == value for p, value in identities), 'inputs_changed_before_completion')
    if output is not None:
        output.mkdir(mode=0o700)
        for name, data in prepared:
            with (output / name).open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            need((output / name).read_bytes() == data, 'output_readback')
    print(json.dumps({'revision': 'QOL-RU1-headerfix', 'status': 'VERIFIED_IN_MEMORY' if output is None else 'STAGED_NOT_INSTALLED',
                      'packages': receipts, 'output': str(output) if output else None,
                      'original_dlls_Info_and_localizations_unchanged': True,
                      'game_or_mod_code_executed': False, 'installed': False,
                      'unsigned_local_variants': True}, ensure_ascii=False))


if __name__ == '__main__':
    main()
