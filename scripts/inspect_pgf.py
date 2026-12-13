#!/usr/bin/env python3
"""Inspect a PSP PGF font and optionally check a UCS-2LE mapping table."""

from __future__ import annotations

import argparse
import ctypes
import json
import struct
from pathlib import Path


class PGFHeader(ctypes.LittleEndianStructure):
    _pack_ = 1
    _fields_ = [
        ("header_offset", ctypes.c_uint16),
        ("header_size", ctypes.c_uint16),
        ("magic", ctypes.c_char * 4),
        ("revision", ctypes.c_int32),
        ("version", ctypes.c_int32),
        ("char_map_length", ctypes.c_int32),
        ("char_pointer_length", ctypes.c_int32),
        ("char_map_bpe", ctypes.c_int32),
        ("char_pointer_bpe", ctypes.c_int32),
        ("pad1", ctypes.c_uint8 * 2),
        ("bpp", ctypes.c_uint8),
        ("pad2", ctypes.c_uint8),
        ("h_size", ctypes.c_int32),
        ("v_size", ctypes.c_int32),
        ("h_resolution", ctypes.c_int32),
        ("v_resolution", ctypes.c_int32),
        ("pad3", ctypes.c_uint8),
        ("font_name", ctypes.c_char * 64),
        ("font_type", ctypes.c_char * 64),
        ("pad4", ctypes.c_uint8),
        ("first_glyph", ctypes.c_uint16),
        ("last_glyph", ctypes.c_uint16),
        ("pad5", ctypes.c_uint8 * 26),
        ("max_ascender", ctypes.c_int32),
        ("max_descender", ctypes.c_int32),
        ("max_left_x_adjust", ctypes.c_int32),
        ("max_base_y_adjust", ctypes.c_int32),
        ("min_center_x_adjust", ctypes.c_int32),
        ("max_top_y_adjust", ctypes.c_int32),
        ("max_advance", ctypes.c_int32 * 2),
        ("max_size", ctypes.c_int32 * 2),
        ("max_glyph_width", ctypes.c_uint16),
        ("max_glyph_height", ctypes.c_uint16),
        ("pad6", ctypes.c_uint8 * 2),
        ("dim_table_length", ctypes.c_uint8),
        ("x_adjust_table_length", ctypes.c_uint8),
        ("y_adjust_table_length", ctypes.c_uint8),
        ("advance_table_length", ctypes.c_uint8),
        ("pad7", ctypes.c_uint8 * 102),
        ("shadow_map_length", ctypes.c_int32),
        ("shadow_map_bpe", ctypes.c_int32),
        ("unknown1", ctypes.c_float),
        ("shadow_scale", ctypes.c_int32 * 2),
        ("pad8", ctypes.c_uint8 * 8),
    ]


def decode_c_string(value: bytes) -> str:
    return value.split(b"\0", 1)[0].decode("ascii", errors="replace")


def aligned_bit_table_size(length: int, bits_per_entry: int) -> int:
    return ((length * bits_per_entry + 31) & ~31) // 8


def get_bits(data: bytes, bit_offset: int, width: int) -> int:
    byte_offset = bit_offset // 8
    shift = bit_offset % 8
    byte_count = (shift + width + 7) // 8
    word = int.from_bytes(data[byte_offset : byte_offset + byte_count], "little")
    return (word >> shift) & ((1 << width) - 1)


def parse_pgf(path: Path) -> tuple[PGFHeader, list[int], int]:
    data = path.read_bytes()
    if len(data) < ctypes.sizeof(PGFHeader):
        raise ValueError("file is shorter than a PGF header")
    header = PGFHeader.from_buffer_copy(data)
    if bytes(header.magic) != b"PGF0":
        raise ValueError(f"invalid PGF magic: {bytes(header.magic)!r}")

    offset = ctypes.sizeof(PGFHeader)
    if header.revision == 3:
        if len(data) < offset + 20:
            raise ValueError("truncated revision 3 header")
        comp_bpe1, comp_len1, comp_bpe2, comp_len2, _ = struct.unpack_from("<iiiii", data, offset)
        offset += 20
        comp_size = ((comp_len1 & 0xFFFF) + (comp_len2 & 0xFFFF)) * 4
        if comp_bpe1 < 0 or comp_bpe2 < 0:
            raise ValueError("invalid compression table bit width")
    else:
        comp_size = 0

    table_size = (
        header.dim_table_length
        + header.x_adjust_table_length
        + header.y_adjust_table_length
        + header.advance_table_length
    ) * 8
    offset += table_size
    offset += aligned_bit_table_size(header.shadow_map_length, header.shadow_map_bpe)
    offset += comp_size

    cmap_size = aligned_bit_table_size(header.char_map_length, header.char_map_bpe)
    cmap_data = data[offset : offset + cmap_size]
    if len(cmap_data) != cmap_size:
        raise ValueError("truncated PGF charmap")
    charmap = [
        get_bits(cmap_data, index * header.char_map_bpe, header.char_map_bpe)
        for index in range(header.char_map_length)
    ]
    return header, charmap, offset


def mapped_codepoints(header: PGFHeader, charmap: list[int]) -> set[int]:
    return {
        header.first_glyph + index
        for index, glyph_index in enumerate(charmap)
        if glyph_index < header.char_pointer_length
    }


def load_ucs2le_table(path: Path) -> list[int]:
    data = path.read_bytes()
    if len(data) % 2:
        raise ValueError("UCS-2LE table has an odd byte length")
    return list(struct.unpack(f"<{len(data) // 2}H", data))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pgf", type=Path)
    parser.add_argument("--jis2ucs", type=Path)
    parser.add_argument("--extension-start", type=lambda s: int(s, 0), default=0x7500)
    parser.add_argument("--extension-end", type=lambda s: int(s, 0), default=0x7EFF)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    header, charmap, cmap_offset = parse_pgf(args.pgf)
    coverage = mapped_codepoints(header, charmap)
    report: dict[str, object] = {
        "pgf": str(args.pgf),
        "header_size": ctypes.sizeof(PGFHeader),
        "declared_header_size": header.header_size,
        "revision": header.revision,
        "version": header.version,
        "font_name": decode_c_string(bytes(header.font_name)),
        "font_type": decode_c_string(bytes(header.font_type)),
        "bits_per_pixel": header.bpp,
        "first_glyph": f"U+{header.first_glyph:04X}",
        "last_glyph": f"U+{header.last_glyph:04X}",
        "char_map_length": header.char_map_length,
        "char_pointer_length": header.char_pointer_length,
        "char_map_bpe": header.char_map_bpe,
        "char_pointer_bpe": header.char_pointer_bpe,
        "char_map_offset": cmap_offset,
        "mapped_codepoint_count": len(coverage),
    }

    if args.jis2ucs:
        jis_table = load_ucs2le_table(args.jis2ucs)
        mapped_entries = [
            (jis, codepoint)
            for jis, codepoint in enumerate(jis_table)
            if codepoint != 0
        ]
        extension_entries = [
            (jis, codepoint)
            for jis, codepoint in mapped_entries
            if args.extension_start <= jis <= args.extension_end
        ]
        missing_all = [(jis, cp) for jis, cp in mapped_entries if cp not in coverage]
        missing_extension = [(jis, cp) for jis, cp in extension_entries if cp not in coverage]
        report["jis2ucs"] = {
            "path": str(args.jis2ucs),
            "mapped_entries": len(mapped_entries),
            "unique_codepoints": len({cp for _, cp in mapped_entries}),
            "missing_unique_codepoints": len({cp for _, cp in missing_all}),
            "extension_range": f"0x{args.extension_start:04X}-0x{args.extension_end:04X}",
            "extension_entries": len(extension_entries),
            "extension_unique_codepoints": len({cp for _, cp in extension_entries}),
            "extension_missing_unique_codepoints": len({cp for _, cp in missing_extension}),
            "extension_missing": [
                {"jis": f"0x{jis:04X}", "unicode": f"U+{cp:04X}", "char": chr(cp)}
                for jis, cp in missing_extension
            ],
        }

    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
