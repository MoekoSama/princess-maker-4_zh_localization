#!/usr/bin/env python3
"""Subset a revision-2 PSP PGF while preserving its original glyph records."""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import struct
import unicodedata
from pathlib import Path

from inspect_pgf import PGFHeader, aligned_bit_table_size, get_bits, load_ucs2le_table


def bits_required(max_value: int) -> int:
    return max(1, max_value.bit_length())


def pack_bits(values: list[int], width: int) -> bytes:
    output = bytearray(((len(values) * width + 31) & ~31) // 8)
    bit_offset = 0
    for value in values:
        if value < 0 or value >= (1 << width):
            raise ValueError(f"value {value} does not fit in {width} bits")
        byte_offset = bit_offset // 8
        shift = bit_offset % 8
        byte_count = (shift + width + 7) // 8
        word = int.from_bytes(output[byte_offset : byte_offset + byte_count], "little")
        word |= value << shift
        output[byte_offset : byte_offset + byte_count] = word.to_bytes(byte_count, "little")
        bit_offset += width
    return bytes(output)


def unpack_table(data: bytes, count: int, width: int) -> list[int]:
    return [get_bits(data, index * width, width) for index in range(count)]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def set_header_string(header: bytearray, offset: int, size: int, value: str) -> None:
    encoded = value.encode("ascii")
    if len(encoded) >= size:
        raise ValueError(f"PGF header string is too long: {value}")
    header[offset : offset + size] = encoded.ljust(size, b"\0")


def parse_sections(data: bytes) -> dict[str, object]:
    if len(data) < ctypes.sizeof(PGFHeader):
        raise ValueError("file is shorter than a PGF header")
    header = PGFHeader.from_buffer_copy(data)
    if bytes(header.magic) != b"PGF0":
        raise ValueError("invalid PGF magic")
    if header.revision != 2:
        raise ValueError(f"only revision-2 PGFs are supported, got {header.revision}")

    header_size = ctypes.sizeof(PGFHeader)
    tables_size = (
        header.dim_table_length
        + header.x_adjust_table_length
        + header.y_adjust_table_length
        + header.advance_table_length
    ) * 8
    tables_end = header_size + tables_size
    shadow_size = aligned_bit_table_size(header.shadow_map_length, header.shadow_map_bpe)
    shadow_end = tables_end + shadow_size
    charmap_size = aligned_bit_table_size(header.char_map_length, header.char_map_bpe)
    charmap_end = shadow_end + charmap_size
    pointers_size = aligned_bit_table_size(header.char_pointer_length, header.char_pointer_bpe)
    pointers_end = charmap_end + pointers_size
    if pointers_end >= len(data):
        raise ValueError("PGF tables extend beyond the file")

    return {
        "header": header,
        "header_bytes": data[:header_size],
        "metric_tables": data[header_size:tables_end],
        "shadow_map": unpack_table(
            data[tables_end:shadow_end], header.shadow_map_length, header.shadow_map_bpe
        ),
        "charmap": unpack_table(
            data[shadow_end:charmap_end], header.char_map_length, header.char_map_bpe
        ),
        "pointers": unpack_table(
            data[charmap_end:pointers_end], header.char_pointer_length, header.char_pointer_bpe
        ),
        "font_data": data[pointers_end:],
    }


def glyph_shadow_id(font_data: bytes, pointer_words: int) -> int:
    # Main glyph header: size(14), geometry(4*7), flags(6), shadow flags(7), ID(9).
    return get_bits(font_data, pointer_words * 32 + 55, 9)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("jis2ucs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--text-file", type=Path)
    parser.add_argument("--font-name")
    parser.add_argument("--font-type")
    parser.add_argument("--preserve-table-widths", action="store_true")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    source_data = args.source.read_bytes()
    sections = parse_sections(source_data)
    header = sections["header"]
    assert isinstance(header, PGFHeader)
    charmap = sections["charmap"]
    pointers = sections["pointers"]
    shadow_map = sections["shadow_map"]
    font_data = sections["font_data"]
    assert isinstance(charmap, list)
    assert isinstance(pointers, list)
    assert isinstance(shadow_map, list)
    assert isinstance(font_data, bytes)

    if args.text_file:
        required_codepoints = {
            ord(character)
            for character in args.text_file.read_text(encoding="utf-8")
            if unicodedata.category(character) != "Cc"
        }
    else:
        required_codepoints = {
            codepoint
            for codepoint in load_ucs2le_table(args.jis2ucs)
            if codepoint and unicodedata.category(chr(codepoint)) != "Cc"
        }
    source_index_by_codepoint: dict[int, int] = {}
    for codepoint in required_codepoints:
        map_index = codepoint - header.first_glyph
        if 0 <= map_index < len(charmap):
            glyph_index = charmap[map_index]
            if glyph_index < header.char_pointer_length:
                source_index_by_codepoint[codepoint] = glyph_index

    missing_codepoints = sorted(required_codepoints - source_index_by_codepoint.keys())
    selected_indices = set(source_index_by_codepoint.values())

    # A selected main glyph can resolve its shadow through another glyph record.
    # Retain every referenced record and remap the shadow table to the new indices.
    referenced_shadow_ids: set[int] = set()
    for glyph_index in selected_indices:
        shadow_id = glyph_shadow_id(font_data, pointers[glyph_index])
        if shadow_id < len(shadow_map):
            referenced_shadow_ids.add(shadow_id)
            shadow_glyph_index = shadow_map[shadow_id]
            if shadow_glyph_index < header.char_pointer_length:
                selected_indices.add(shadow_glyph_index)

    selected = sorted(selected_indices)
    old_to_new = {old: new for new, old in enumerate(selected)}

    source_offsets = [pointer * 4 for pointer in pointers]
    if source_offsets != sorted(source_offsets) or len(set(source_offsets)) != len(source_offsets):
        raise ValueError("source glyph pointers are not strictly increasing")
    if source_offsets and source_offsets[-1] >= len(font_data):
        raise ValueError("source glyph pointer extends beyond font data")

    rebuilt_font_data = bytearray()
    rebuilt_pointers: list[int] = []
    for old_index in selected:
        start = source_offsets[old_index]
        end = source_offsets[old_index + 1] if old_index + 1 < len(source_offsets) else len(font_data)
        if start % 4 or end < start:
            raise ValueError(f"invalid source glyph extent for index {old_index}")
        rebuilt_pointers.append(len(rebuilt_font_data) // 4)
        rebuilt_font_data.extend(font_data[start:end])
    if len(rebuilt_font_data) % 4:
        rebuilt_font_data.extend(b"\0" * (4 - len(rebuilt_font_data) % 4))

    charmap_bpe = bits_required(len(selected))
    if args.preserve_table_widths:
        charmap_bpe = max(charmap_bpe, header.char_map_bpe)
    charmap_sentinel = (1 << charmap_bpe) - 1
    if len(selected) >= charmap_sentinel:
        charmap_bpe += 1
        charmap_sentinel = (1 << charmap_bpe) - 1
    rebuilt_charmap = [charmap_sentinel] * header.char_map_length
    for codepoint, old_index in source_index_by_codepoint.items():
        rebuilt_charmap[codepoint - header.first_glyph] = old_to_new[old_index]

    shadow_bpe = bits_required(len(selected))
    if args.preserve_table_widths:
        shadow_bpe = max(shadow_bpe, header.shadow_map_bpe)
    shadow_sentinel = (1 << shadow_bpe) - 1
    if len(selected) >= shadow_sentinel:
        shadow_bpe += 1
        shadow_sentinel = (1 << shadow_bpe) - 1
    rebuilt_shadow_map = [shadow_sentinel] * header.shadow_map_length
    for shadow_id in referenced_shadow_ids:
        old_index = shadow_map[shadow_id]
        if old_index in old_to_new:
            rebuilt_shadow_map[shadow_id] = old_to_new[old_index]

    pointer_bpe = bits_required(max(rebuilt_pointers, default=0))
    if args.preserve_table_widths:
        pointer_bpe = max(pointer_bpe, header.char_pointer_bpe)
    header_bytes = bytearray(sections["header_bytes"])
    if args.font_name:
        set_header_string(header_bytes, PGFHeader.font_name.offset, 64, args.font_name)
    if args.font_type:
        set_header_string(header_bytes, PGFHeader.font_type.offset, 64, args.font_type)
    struct.pack_into("<i", header_bytes, PGFHeader.char_pointer_length.offset, len(selected))
    struct.pack_into("<i", header_bytes, PGFHeader.char_map_bpe.offset, charmap_bpe)
    struct.pack_into("<i", header_bytes, PGFHeader.char_pointer_bpe.offset, pointer_bpe)
    struct.pack_into("<i", header_bytes, PGFHeader.shadow_map_bpe.offset, shadow_bpe)

    output_data = b"".join(
        [
            bytes(header_bytes),
            sections["metric_tables"],
            pack_bits(rebuilt_shadow_map, shadow_bpe),
            pack_bits(rebuilt_charmap, charmap_bpe),
            pack_bits(rebuilt_pointers, pointer_bpe),
            bytes(rebuilt_font_data),
        ]
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(output_data)

    extension = {
        cp
        for jis, cp in enumerate(load_ucs2le_table(args.jis2ucs))
        if 0x7500 <= jis <= 0x7EFF and cp
    }
    report = {
        "source": str(args.source),
        "output": str(args.output),
        "source_sha256": sha256(source_data),
        "output_sha256": sha256(output_data),
        "source_size": len(source_data),
        "output_size": len(output_data),
        "selection_source": str(args.text_file) if args.text_file else str(args.jis2ucs),
        "font_name": args.font_name,
        "font_type": args.font_type,
        "preserved_source_table_widths": args.preserve_table_widths,
        "size_reduction_percent": round((1 - len(output_data) / len(source_data)) * 100, 2),
        "required_printable_codepoints": len(required_codepoints),
        "mapped_required_codepoints": len(source_index_by_codepoint),
        "missing_required_codepoints": [f"U+{cp:04X}" for cp in missing_codepoints],
        "missing_cjk_codepoints": [
            f"U+{cp:04X}" for cp in missing_codepoints if unicodedata.category(chr(cp)).startswith("L") and cp >= 0x3000
        ],
        "extension_codepoints": len(extension),
        "extension_missing": [f"U+{cp:04X}" for cp in sorted(extension - source_index_by_codepoint.keys())],
        "source_glyphs": header.char_pointer_length,
        "output_glyphs": len(selected),
        "retained_shadow_dependency_glyphs": len(
            set(selected) - set(source_index_by_codepoint.values())
        ),
        "source_char_map_bpe": header.char_map_bpe,
        "output_char_map_bpe": charmap_bpe,
        "source_char_pointer_bpe": header.char_pointer_bpe,
        "output_char_pointer_bpe": pointer_bpe,
        "source_shadow_map_bpe": header.shadow_map_bpe,
        "output_shadow_map_bpe": shadow_bpe,
        "font_data_size": len(rebuilt_font_data),
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
