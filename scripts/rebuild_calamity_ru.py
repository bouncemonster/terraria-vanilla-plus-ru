#!/usr/bin/env python3
"""Reproduce the existing C478-RU1 translation locally; never install or run it.

Only two pinned own text members are appended to the pinned author container.
The local result is unsigned; every original stored member and table row stays
byte-identical. The full third-party .tmod is not part of this source project.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = 'f235eeff50f2a9c4f7f6ef5462f7e2c7f49501cf391c4bf839e953465658b240'
SOURCE_BYTES = 77728921
RESULT_SHA = '91d61e7f8a55b7e616b7cfb40be27948ebe676575fd2127a299217bdae1aaa9d'
RESULT_BYTES = 77750141
PARSER_SHA = 'e312031c97a638afa01515b4aa7e0577ea41d5aad8dd013c6ddd261e018497f0'
MEMBERS = ('Localization/Calamity/C478/ru-RU.hjson', 'Localization/C478QoL/ru-RU.hjson')


def need(value, reason):
    if not value:
        raise ValueError(reason)


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def exact_read(path, size, digest):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'source_path_alias')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == size,
             'source_file_shape_changed:' + path.name)
        data = stream.read(size + 1)
        need(len(data) == size and hashlib.sha256(data).hexdigest() == digest,
             'source_file_pin_changed:' + path.name)
        need(identity(before) == identity(os.fstat(stream.fileno())) == identity(path.lstat()),
             'source_file_changed_during_read:' + path.name)
    return data, identity(before)


def parser_module():
    path = ROOT / 'scripts/tmod_inventory.py'
    need(path.is_file() and path.resolve() == path
         and hashlib.sha256(path.read_bytes()).hexdigest() == PARSER_SHA, 'reviewed_parser_changed')
    spec = importlib.util.spec_from_file_location('_vanilla_plus_readonly_tmod', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encoded_string(value):
    raw = value.encode('utf-8')
    length, prefix = len(raw), bytearray()
    while length >= 128:
        prefix.append((length & 127) | 128)
        length >>= 7
    return bytes(prefix) + bytes([length]) + raw


def text_count(node):
    if isinstance(node, str):
        return 1
    need(isinstance(node, dict) and node, 'localization_requires_only_text_leaves')
    return sum(text_count(value) for value in node.values())


def reproduce(data, additions, parser):
    need(len(data) == SOURCE_BYTES and hashlib.sha256(data).hexdigest() == SOURCE_SHA, 'author_pin_changed')
    header = parser.parse_header(io.BytesIO(data), len(data))
    start = header['content_hash_start']
    need(header['name'] == 'CalamityRuTranslate' and header['version'] == '3.2.1.154'
         and header['tml_build'] == '2026.8.3.0' and len(header['members']) == 634, 'author_identity_changed')
    need(hashlib.sha1(data[start:]).hexdigest() == header['content_sha1'], 'author_body_sha1_changed')
    need(tuple(additions) == MEMBERS, 'exact_two_own_members_required')
    existing = {row['path'].casefold() for row in header['members']}
    table, payload = bytearray(), bytearray()
    for name in MEMBERS:
        value = additions[name]
        need(name.casefold() not in existing and 0 < len(value) <= 1024**2, 'text_member_collision_or_size')
        need(text_count(json.loads(value.decode('utf-8'))) > 0, 'empty_localization')
        table += encoded_string(name) + struct.pack('<ii', len(value), len(value))
        payload += value
    reader = parser.Reader(io.BytesIO(data))
    reader.stream.seek(start)
    reader.string()
    reader.string()
    count_position = reader.stream.tell()
    count = reader.i32()
    need(count == len(header['members']), 'member_count_changed')
    body = (data[start:count_position] + struct.pack('<i', count + 2)
            + data[count_position + 4:header['data_start']] + table
            + data[header['data_start']:] + payload)
    prefix = parser.Reader(io.BytesIO(data))
    prefix.take(4)
    prefix.string()
    hash_position = prefix.stream.tell()
    result = data[:hash_position] + hashlib.sha1(body).digest() + bytes(256) + struct.pack('<i', len(body)) + body
    after = parser.parse_header(io.BytesIO(result), len(result))
    need(after['name'] == header['name'] and after['version'] == header['version']
         and after['tml_build'] == header['tml_build'] and not after['signature_present'], 'result_identity_changed')
    need(after['members'][:count] == header['members']
         and tuple(row['path'] for row in after['members'][count:]) == MEMBERS, 'author_table_changed')
    for old, new in zip(header['members'], after['members']):
        a = header['data_start'] + old['relative_offset']
        b = after['data_start'] + new['relative_offset']
        need(data[a:a + old['stored_bytes']] == result[b:b + new['stored_bytes']], 'author_member_bytes_changed')
    need(hashlib.sha1(result[after['content_hash_start']:]).hexdigest() == after['content_sha1'], 'result_body_sha1')
    need(len(result) == RESULT_BYTES and hashlib.sha256(result).hexdigest() == RESULT_SHA,
         'result_differs_from_existing_installed_revision')
    return result


def main():
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument('--author-tmod', type=Path, required=True)
    action = arguments.add_mutually_exclusive_group(required=True)
    action.add_argument('--verify-only', action='store_true')
    action.add_argument('--output', type=Path)
    args = arguments.parse_args()
    source = args.author_tmod.expanduser().absolute()
    output = args.output.expanduser().absolute() if args.output else None
    if output is not None:
        need(output.suffix == '.tmod' and output.parent.resolve(strict=True) == output.parent
             and not os.path.lexists(output), 'output_must_be_absent_under_canonical_parent')
        need(not output.is_relative_to(ROOT) and not output.is_relative_to(source.parent),
             'stage_outside_repository_and_author_package')
        need(shutil.disk_usage(output.parent).free >= RESULT_BYTES + 16 * 1024**2, 'insufficient_stage_space')
    manifest = json.loads((ROOT / 'manifest/calamity-c478-ru1.json').read_text(encoding='utf-8'))
    need(manifest['author_tmod'] == {'bytes': SOURCE_BYTES, 'sha256': SOURCE_SHA}
         and manifest['result_tmod'] == {'bytes': RESULT_BYTES, 'sha256': RESULT_SHA}
         and manifest['parser_sha256'] == PARSER_SHA, 'recipe_identity_changed')
    need(tuple(row['archive_path'] for row in manifest['localization_files']) == MEMBERS,
         'recipe_member_set_changed')
    additions, keys = {}, 0
    for row in manifest['localization_files']:
        need(row['path'] == 'translations/calamity-c478/' + row['archive_path'], 'recipe_text_path_changed')
        value, _ = exact_read(ROOT / row['path'], row['bytes'], row['sha256'])
        count = text_count(json.loads(value.decode('utf-8')))
        need(count == row['text_keys'], 'recipe_text_count_changed')
        keys += count
        additions[row['archive_path']] = value
    need(keys == 190 and manifest['added_text_keys'] == 190, 'expected_190_existing_translations')
    data, before = exact_read(source, SOURCE_BYTES, SOURCE_SHA)
    result = reproduce(data, additions, parser_module())
    need(identity(source.lstat()) == before, 'author_changed_before_completion')
    if output is not None:
        with output.open('xb') as stream:
            stream.write(result)
            stream.flush()
            os.fsync(stream.fileno())
        output.chmod(0o644)
        exact_read(output, RESULT_BYTES, RESULT_SHA)
    receipt = {'schema': 1, 'status': 'EXACT_C478_RU1_REPRODUCED_IN_MEMORY' if output is None else 'LOCAL_TMOD_STAGED_NOT_INSTALLED',
               'revision': 'C478-RU1', 'source_sha256': SOURCE_SHA, 'result_sha256': RESULT_SHA,
               'result_bytes': RESULT_BYTES, 'original_members_unchanged': 634, 'added_members': 2,
               'added_text_keys': keys, 'original_dlls_and_Info_unchanged': True,
               'unsigned_local_variant': True, 'game_or_mod_code_executed': False,
               'game_auth_or_saves_read_or_written': False, 'source_written': False,
               'output': str(output) if output else None}
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
