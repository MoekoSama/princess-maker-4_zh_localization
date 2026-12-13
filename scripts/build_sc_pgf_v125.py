# -*- coding: utf-8 -*-
"""Rebuild crisp 13px F.PGF for PM4_SC_v125_FINAL:
Includes all 3,475 v122 codepoints + all 163 Chinese name-entry chars + all ITEM_NAM/ITEM_MSG chars + 〔〕 kerning.
"""
import json, os, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'E:\Gemini\suigetsu_proj')
sys.path.insert(0, r'E:\Gemini\pm4-font-fix\v122-build')
sys.path.insert(0, r'E:\Gemini\pm4-font-fix\v125-final')

from inspect_pgf import PGFHeader
from subset_pgf import bits_required, pack_bits, parse_sections
from build_sc_pgf import (
    build_glyph_record, collect_sc_chars, measure_hanzi_baseline, render_glyph_13px
)
from item_tables_sc import all_extra_chars

def render_glyph_v125(cp, f_main, f_sym, hanzi_y0, hanzi_y1):
    w, h, left, top, px, adv_idx = render_glyph_13px(cp, f_main, f_sym, hanzi_y0, hanzi_y1)
    # Tighten 〔 (U+3014) and 〕 (U+3015) brackets just like 「」【】（）
    if cp == 0x3014 and w:
        adv_idx = 3
        left = max(1, 11 - w - 1)
    elif cp == 0x3015 and w:
        adv_idx = 3
        left = 1
    return w, h, left, top, px, adv_idx

def main():
    out_dir = Path(r'E:\Gemini\pm4-font-fix\v125-final')
    out_dir.mkdir(parents=True, exist_ok=True)

    cps = set(collect_sc_chars())
    for ch in all_extra_chars():
        if ord(ch) >= 0x20:
            cps.add(ord(ch))
    # Also ensure all 10 PRIME4.G2M strings chars are present
    for ch in '确定要回到标题画面？年月日请输入女儿的名字父亲姓氏取消保存读取仅限全角字符。已有存档数据覆盖吗':
        cps.add(ord(ch))
    cps = sorted(c for c in cps if 0x20 <= c <= 0xFFEE and not (0xE000 <= c <= 0xF8FF))
    print(f"Collected {len(cps)} target codepoints (U+{cps[0]:04X}..U+{cps[-1]:04X})")

    f_main = ImageFont.truetype(str(Path(os.environ['LOCALAPPDATA']) / 'Microsoft/Windows/Fonts/WenQuanDianZhenZhengHei-1.ttf'), 13, index=0)
    f_sym = ImageFont.truetype(r'C:\Windows\Fonts\YuGothM.ttc', 13, index=0)

    hanzi_y0, hanzi_y1 = measure_hanzi_baseline(f_main)

    tmpl_raw = Path(r'E:\Gemini\suigetsu_proj\font\japan16.pgf').read_bytes()
    tmpl_sec = parse_sections(tmpl_raw)
    hdr_bytes = bytearray(tmpl_raw[:tmpl_sec['header'].header_size])

    font_data = bytearray()
    glyph_ptrs = []
    cp_to_gid = {}
    max_w, max_h = 0, 0
    empty_extra = []
    extra_set = {ord(c) for c in all_extra_chars() if ord(c) > 0x20}
    for gid, cp in enumerate(cps):
        w, h, left, top, px, adv_idx = render_glyph_v125(cp, f_main, f_sym, hanzi_y0, hanzi_y1)
        if cp in extra_set and (w == 0 or h == 0):
            empty_extra.append(chr(cp))
        rec = build_glyph_record(w, h, left, top, adv_idx, px)
        ptr_words = len(font_data) // 4
        glyph_ptrs.append(ptr_words)
        font_data.extend(rec)
        cp_to_gid[cp] = gid
        if w > max_w: max_w = w
        if h > max_h: max_h = h
    assert not empty_extra, f"Empty bitmap for chars: {empty_extra}"

    dim_table = [(13 * 64, 13 * 64)]
    xa_table = [(0, 0)]
    ya_table = [(0, 0)]
    adv_px = [13, 7, 10, 11]
    adv_table = [(a * 64, 0) for a in adv_px]
    metric_tables = bytearray()
    for tbl in (dim_table, xa_table, ya_table, adv_table):
        for a, b in tbl:
            metric_tables.extend(struct.pack('<ii', a, b))

    first_g, last_g = cps[0], cps[-1]
    cm_len = last_g - first_g + 1
    cm_bpe = max(1, bits_required(len(cps)))
    invalid_gid = (1 << cm_bpe) - 1
    if invalid_gid == len(cps):
        cm_bpe += 1
        invalid_gid = (1 << cm_bpe) - 1
    cm_vals = [cp_to_gid.get(first_g + i, invalid_gid) for i in range(cm_len)]
    cm_bytes = pack_bits(cm_vals, cm_bpe)
    cp_bpe = max(1, bits_required(max(glyph_ptrs)))
    cp_bytes = pack_bits(glyph_ptrs, cp_bpe)

    h_obj = PGFHeader.from_buffer_copy(hdr_bytes)
    h_obj.char_map_length = cm_len
    h_obj.char_pointer_length = len(glyph_ptrs)
    h_obj.char_map_bpe = cm_bpe
    h_obj.char_pointer_bpe = cp_bpe
    h_obj.h_size = 648
    h_obj.v_size = 648
    h_obj.first_glyph = first_g
    h_obj.last_glyph = last_g
    h_obj.max_ascender = 12 * 64
    h_obj.max_descender = -2 * 64
    h_obj.max_left_x_adjust = 0
    h_obj.max_base_y_adjust = 12 * 64
    h_obj.min_center_x_adjust = 0
    h_obj.max_top_y_adjust = 0
    h_obj.max_advance[0] = 13 * 64
    h_obj.max_advance[1] = 13 * 64
    h_obj.max_size[0] = 13 * 64
    h_obj.max_size[1] = 14 * 64
    h_obj.max_glyph_width = max_w
    h_obj.max_glyph_height = max_h
    h_obj.dim_table_length = len(dim_table)
    h_obj.x_adjust_table_length = len(xa_table)
    h_obj.y_adjust_table_length = len(ya_table)
    h_obj.advance_table_length = len(adv_table)
    h_obj.shadow_map_length = 0
    h_obj.shadow_map_bpe = 16
    h_obj.shadow_scale[0] = 64
    h_obj.shadow_scale[1] = 64

    out_bytes = bytes(h_obj) + bytes(metric_tables) + cm_bytes + cp_bytes + bytes(font_data)
    out_path = out_dir / 'F.PGF'
    out_path.write_bytes(out_bytes)
    print(f"Wrote {out_path} ({len(out_bytes):,} bytes = {len(out_bytes)/1024:.1f} KB), {len(cps)} glyphs, max={max_w}x{max_h}")

    chk = parse_sections(out_bytes)
    assert chk['header'].char_pointer_length == len(cps)
    for c in all_extra_chars():
        if ord(c) >= 0x20:
            gid = chk['charmap'][ord(c) - chk['header'].first_glyph]
            assert gid < len(chk['pointers']), f"Missing {c}!"
    print("Verified 100% coverage of all 163 name-grid chars + ITEM_NAM/ITEM_MSG chars!")

if __name__ == '__main__':
    main()
