#!/usr/bin/env python3
"""Build a local Magic Storage translation from the pinned Workshop package."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import tempfile
import zlib

from rebuild_calamity_ru import identity, need, parser_module


ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "translations/magicstorage/ru.patch.json"


def matches(data, pin):
    return len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"]


def read_author(path, pin):
    need(path.resolve(strict=True) == path, "author_file_alias")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "author_file_shape")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        need(stat.S_ISREG(opened.st_mode) and opened.st_size == before.st_size, "author_file_changed")
        data = stream.read(pin["bytes"] + 1)
        need(matches(data, pin), "author_file_pin")
        need(identity(os.fstat(stream.fileno())) == identity(opened)
             and identity(path.lstat()) == identity(before),
             "author_file_changed")
    return data


def apply_splices(raw, splices):
    output = []
    cursor = 0
    for change in splices:
        offset = change["offset"]
        remove = change["remove_bytes"]
        need(type(offset) is int and type(remove) is int and
             cursor <= offset <= offset + remove <= len(raw), "invalid_translation_splice")
        output.append(raw[cursor:offset])
        output.append(change["insert_text"].encode("utf-8"))
        cursor = offset + remove
    output.append(raw[cursor:])
    return b"".join(output)


def reproduce(data, recipe, parser):
    need(matches(data, recipe["source"]), "author_file_pin")
    header = parser.parse_header(io.BytesIO(data), len(data))
    need((header["name"], header["version"], header["tml_build"], len(header["members"])) ==
         (recipe["name"], recipe["mod_version"], recipe["compiled_tmodloader"], recipe["member_count"]),
         "author_identity")
    start = header["content_hash_start"]
    need(not header["signature_present"] and hashlib.sha1(data[start:]).hexdigest() == header["content_sha1"],
         "author_container_integrity")

    index = next((i for i, entry in enumerate(header["members"]) if entry["path"] == recipe["member"]), None)
    need(index is not None, "missing_russian_locale")
    member = header["members"][index]
    locale_at = header["data_start"] + member["relative_offset"]
    locale_end = locale_at + member["stored_bytes"]
    inflater = zlib.decompressobj(-15)
    raw = inflater.decompress(data[locale_at:locale_end], recipe["source_locale"]["bytes"] + 1)
    need(inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail
         and matches(raw, recipe["source_locale"]), "author_locale_pin")
    localized = apply_splices(raw, recipe["splices"])
    need(matches(localized, recipe["result_locale"]), "result_locale_pin")
    localized.decode("utf-8")

    deflater = zlib.compressobj(9, zlib.DEFLATED, -15)
    payload = deflater.compress(localized) + deflater.flush()
    reader = parser.Reader(io.BytesIO(data))
    reader.stream.seek(start)
    reader.string()
    reader.string()
    reader.i32()
    for _ in range(index):
        reader.string()
        reader.i32()
        reader.i32()
    need(reader.string() == recipe["member"], "locale_table_entry")
    sizes_at = reader.stream.tell()

    body = (data[start:sizes_at] + struct.pack("<ii", len(localized), len(payload))
            + data[sizes_at + 8:locale_at] + payload + data[locale_end:])
    hash_at = start - 20 - 256 - 4
    result = (data[:hash_at] + hashlib.sha1(body).digest()
              + data[hash_at + 20:start - 4] + struct.pack("<i", len(body)) + body)
    need(matches(result, recipe["result"]), "result_pin")
    checked = parser.parse_header(io.BytesIO(result), len(result))
    need(checked["data_start"] == header["data_start"] and
         result[checked["data_start"]:locale_at] == data[header["data_start"]:locale_at] and
         result[locale_at + len(payload):] == data[locale_end:], "unexpected_author_member_change")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--author-tmod", required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify-only", action="store_true")
    action.add_argument("--output", type=Path)
    args = parser.parse_args()
    recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
    need(recipe["schema"] == 1 and recipe["name"] == "MagicStorage"
         and recipe["member"] == "Localization/ru-RU.hjson", "unexpected_recipe")
    author = args.author_tmod.expanduser().absolute()
    result = reproduce(read_author(author, recipe["source"]), recipe, parser_module())
    if args.output is not None:
        output = args.output.expanduser().absolute()
        need(output.suffix.lower() == ".tmod" and output.parent.resolve(strict=True) == output.parent,
             "unsafe_output_path")
        need(not output.is_relative_to(ROOT) and not output.is_relative_to(author.parent),
             "output_requires_separate_staging")
        with tempfile.TemporaryDirectory(prefix=".magicstorage-", dir=output.parent) as work:
            staged = Path(work) / "MagicStorage.tmod"
            with staged.open("xb") as stream:
                stream.write(result)
                stream.flush()
                os.fsync(stream.fileno())
            need(staged.read_bytes() == result, "staged_readback")
            # Publish the completed file without replacing an existing entry.
            if os.name == "nt":
                os.rename(staged, output)
            else:
                os.link(staged, output)
        need(output.read_bytes() == result, "output_readback")
    print(json.dumps({
        "result": recipe["result"],
        "unchanged_members": recipe["member_count"] - 1,
        "new_keys": recipe["change_scope"]["new_keys"],
        "output_written": args.output is not None,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
