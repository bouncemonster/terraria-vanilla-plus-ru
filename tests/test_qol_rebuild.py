"""Behavioral checks: author bytes, format, exact pins and last-member priority."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import rebuild_qol_ru as build
import tmod_inventory as parser


def s(text):
    raw = text.encode('utf-8')
    size, prefix = len(raw), bytearray()
    while size > 127:
        prefix.append((size & 127) | 128)
        size >>= 7
    return bytes(prefix) + bytes([size]) + raw


def fixture(extra_member=None):
    # Independent format writer. The first member is genuinely compressed.
    plain = b'author-byte-code-' * 80
    compressor = zlib.compressobj(wbits=-15)
    compressed = compressor.compress(plain) + compressor.flush()
    members = [('Example.dll', plain, compressed),
               ('Localization/ru-RU.hjson', b'{"Mods":{"Example":{"Label":"EN"}}}', None)]
    if extra_member:
        members.append((extra_member, b'{}', None))
    table, payload = bytearray(), bytearray()
    for name, raw, stored in members:
        stored = raw if stored is None else stored
        table += s(name) + struct.pack('<ii', len(raw), len(stored))
        payload += stored
    body = s('Example') + s('1.2.3') + struct.pack('<i', len(members)) + table + payload
    archive = b'TMOD' + s('2026.10.3.1') + hashlib.sha1(body).digest() + b'A' * 256 + struct.pack('<i', len(body)) + body
    locale = b'{"Mods":{"Example":{"Label":"Russian"}}}\n'
    spec = {'name': 'Example', 'version': '1.2.3', 'tml_build': '2026.10.3.1',
            'source': {'bytes': len(archive), 'sha256': hashlib.sha256(archive).hexdigest(), 'members': len(members)},
            'locale': {'archive_path': 'Localization/zzVanillaPlusQoL/ru-RU.hjson',
                       'bytes': len(locale), 'sha256': hashlib.sha256(locale).hexdigest(),
                       'keys': ['Mods.Example.Label']}}
    return archive, spec, locale


class RebuildTests(unittest.TestCase):
    def test_append_retains_compressed_dll_and_every_author_row(self):
        old, spec, locale = fixture()
        new = build.append_locale(old, spec, locale, parser)
        a = parser.parse_header(io.BytesIO(old), len(old))
        b = parser.parse_header(io.BytesIO(new), len(new))
        self.assertEqual(len(b['members']), 3)
        self.assertEqual(b['members'][:2], a['members'])
        self.assertEqual(b['members'][-1]['path'], 'Localization/zzVanillaPlusQoL/ru-RU.hjson')
        self.assertEqual(new[b['data_start']:b['data_start'] + len(old) - a['data_start']], old[a['data_start']:])
        self.assertEqual(new[-len(locale):], locale)
        self.assertFalse(b['signature_present'])
        self.assertEqual(hashlib.sha1(new[b['content_hash_start']:]).hexdigest(), b['content_sha1'])

    def test_changed_author_hash_is_rejected(self):
        old, spec, locale = fixture()
        spec['source']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'source_pin'):
            build.append_locale(old, spec, locale, parser)

    def test_corrupted_body_digest_is_rejected_even_with_matching_outer_hash(self):
        old, spec, locale = fixture()
        old = old[:-1] + bytes([old[-1] ^ 1])
        spec['source']['sha256'] = hashlib.sha256(old).hexdigest()
        with self.assertRaisesRegex(ValueError, 'source_body_sha1'):
            build.append_locale(old, spec, locale, parser)

    def test_same_member_collision_is_rejected_case_insensitively(self):
        old, spec, locale = fixture('Localization/ZZVANILLAPLUSQOL/ru-RU.hjson')
        with self.assertRaisesRegex(ValueError, 'member_collision'):
            build.append_locale(old, spec, locale, parser)

    def test_wrong_version_is_rejected(self):
        old, spec, locale = fixture()
        spec['version'] = '1.2.4'
        with self.assertRaisesRegex(ValueError, 'source_identity'):
            build.append_locale(old, spec, locale, parser)

    def test_changed_translation_bytes_are_rejected(self):
        old, spec, locale = fixture()
        with self.assertRaisesRegex(ValueError, 'locale_pin'):
            build.append_locale(old, spec, locale.replace(b'Russian', b'Changed'), parser)

    def test_unexpected_and_nontext_keys_are_rejected(self):
        old, spec, locale = fixture()
        for value in (b'{"Mods":{"Example":{"Other":"text"}}}',
                      b'{"Mods":{"Example":{"Label":7}}}',
                      b'{"Mods":{"Example":{"Label":""}}}',
                      b'{"Mods":{"Example":{"Label":"a","Label":"b"}}}'):
            row = copy.deepcopy(spec)
            row['locale'].update(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())
            with self.assertRaises(ValueError):
                build.append_locale(old, row, value, parser)


if __name__ == '__main__':
    unittest.main()
