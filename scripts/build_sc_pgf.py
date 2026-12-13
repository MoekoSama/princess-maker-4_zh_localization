# -*- coding: utf-8 -*-
"""Build crisp 1:1 native 13px Simplified Chinese + Japanese PGF (F.PGF) for PM4 PSP (ULJM05169).

Uses WenQuanDianZhenZhengHei-1.ttf (13px hand-crafted 1-bit bitmap) with fallback to YuGothM.ttc for ⁉,
and strict bottom-left baseline alignment for Chinese punctuation (，。、；：！？).
"""
import json, os, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'E:\Gemini\suigetsu_proj')
from inspect_pgf import PGFHeader, get_bits
from subset_pgf import bits_required, pack_bits, parse_sections

class BitWriter:
    def __init__(self):
        self.bits = []
    def write(self, val, nbits):
        for i in range(nbits):
            self.bits.append((val >> i) & 1)
    def pad_to_byte(self):
        while len(self.bits) % 8:
            self.bits.append(0)
    def pad_to_word(self):
        while len(self.bits) % 32:
            self.bits.append(0)
    def to_bytes(self):
        self.pad_to_byte()
        out = bytearray(len(self.bits) // 8)
        for i, b in enumerate(self.bits):
            if b:
                out[i >> 3] |= (1 << (i & 7))
        return bytes(out)

def encode_rle_4bpp(pixels):
    nibbles = []
    n = len(pixels)
    i = 0
    while i < n:
        val = pixels[i]
        run = 1
        while i + run < n and pixels[i + run] == val and run < 8:
            run += 1
        if run >= 2 or i + 1 == n:
            nibbles.append(run - 1)
            nibbles.append(val)
            i += run
        else:
            raw = []
            while i < n and len(raw) < 8:
                if i + 2 < n and pixels[i] == pixels[i + 1] == pixels[i + 2]:
                    break
                raw.append(pixels[i])
                i += 1
            nibbles.append(16 - len(raw))
            nibbles.extend(raw)
    return nibbles

def decode_rle_4bpp(nibbles, n_px):
    out = []
    idx = 0
    while len(out) < n_px and idx < len(nibbles):
        code = nibbles[idx]; idx += 1
        if code < 8:
            val = nibbles[idx]; idx += 1
            out.extend([val] * min(code + 1, n_px - len(out)))
        else:
            cnt = 16 - code
            for _ in range(min(cnt, n_px - len(out))):
                out.append(nibbles[idx]); idx += 1
    return out

def build_glyph_record(w, h, left, top, adv_idx, pixels):
    bw = BitWriter()
    rle = encode_rle_4bpp(pixels)
    assert decode_rle_4bpp(rle, w * h) == pixels, "RLE round-trip failed!"
    hdr_bits = 14 + 7 + 7 + 7 + 7 + 6 + 7 + 9 + 8 + 8 + 8 + 8  # 96 bits = 12 bytes
    data_bits = len(rle) * 4
    total_bytes = (hdr_bits + data_bits + 7) // 8
    flags = 0x3D  # H-RLE | dim_idx | bx_idx | by_idx | adv_idx
    bw.write(total_bytes, 14)
    bw.write(w & 0x7F, 7)
    bw.write(h & 0x7F, 7)
    bw.write(left & 0x7F, 7)
    bw.write(top & 0x7F, 7)
    bw.write(flags, 6)
    bw.write(0, 7)
    bw.write(0, 9)
    bw.write(0, 8)
    bw.write(0, 8)
    bw.write(0, 8)
    bw.write(adv_idx & 0xFF, 8)
    for nib in rle:
        bw.write(nib & 0xF, 4)
    bw.pad_to_word()
    return bw.to_bytes()

def collect_sc_chars():
    cps = set()
    # ASCII printable
    for c in range(0x20, 0x7F):
        cps.add(c)
    # Full-width ASCII, Hiragana, Katakana, CJK punctuation
    for c in range(0x3000, 0x30FF + 1):
        cps.add(c)
    for c in range(0xFF01, 0xFF5F):
        cps.add(c)
    for c in [0x00B0, 0x00B1, 0x00B7, 0x00D7, 0x00F7, 0x2014, 0x2015, 0x2018, 0x2019,
              0x201C, 0x201D, 0x2026, 0x203B, 0x2049, 0x2122, 0x2190, 0x2191, 0x2192,
              0x2193, 0x2500, 0x25A0, 0x25A1, 0x25B2, 0x25BC, 0x25C6, 0x25CB, 0x25CE,
              0x25CF, 0x2605, 0x2606, 0x2665, 0x266A, 0x33CD]:
        cps.add(c)

    # Full Simplified Chinese corpus (GitHub output + edits.json + extra.json)
    W = Path(r'E:\Gemini\pm4-font-fix\v122-build')
    edits = json.loads((W / 'edits.json').read_text(encoding='utf-8'))
    edits.update(json.loads((W / 'extra.json').read_text(encoding='utf-8')))
    gh_out = Path(r'E:\Gemini\pm4-font-fix\ref\princess-maker-4_zh_localization\output\PM4_全量中日对照_全记录映射.jsonl')
    for line in gh_out.read_text(encoding='utf-8').splitlines():
        r = json.loads(line)
        t = edits.get(r['dedup_id'], r['current_target_raw']).translate(str.maketrans('㍍㌍', '♥⁉'))
        for ch in t:
            if ord(ch) >= 0x20:
                cps.add(ord(ch))
        # Also include original Japanese chars so nothing in fallback/name-entry ever misses
        for ch in r['source']:
            if ord(ch) >= 0x20:
                cps.add(ord(ch))

    # Extra common chars
    for ch in "我看书翅老爷游戏简体繁体中文龙魔年月日时分秒":
        cps.add(ord(ch))

    return sorted(c for c in cps if 0x20 <= c <= 0xFFEE and not (0xE000 <= c <= 0xF8FF))

def measure_hanzi_baseline(f_main):
    """Measure exact pixel bottom row (y1) and top row (y0) of reference Hanzi '国' drawn at (4, 16) anchor='ls'."""
    tmp = Image.new('L', (32, 32), 0)
    dr = ImageDraw.Draw(tmp)
    dr.fontmode = '1'
    dr.text((4, 16), '国', fill=255, font=f_main, anchor='ls')
    ys, xs = np.where(np.asarray(tmp) > 0)
    return int(ys.min()), int(ys.max())

def render_glyph_13px(cp, f_main, f_sym, hanzi_y0, hanzi_y1):
    # Space chars
    if cp == 0x0020:
        return 0, 0, 0, 0, [], 1  # half-width advance (7px)
    if cp == 0x3000:
        return 0, 0, 0, 0, [], 0  # full-width advance (13px)

    ch = chr(cp)
    # Reference baseline in PGF: hanzi bottom sits at y_bottom_ref = (16 - hanzi_y1) below baseline=0
    # Specifically, a glyph drawn at y0..y1 has nat_top = 16 - y0, and bottom row at y1 - 16.
    # To align ANY glyph's bottom pixel row strictly with hanzi_y1:
    #   aligned_top(h) = (16 - hanzi_y1) + (h - 1)
    # Wait: verify! If hanzi has y0=4, y1=15 (h=12): nat_top = 16-4 = 12, aligned_top(12) = (16-15) + 11 = 12! EXACT!
    def bottom_aligned_top(h):
        return (16 - hanzi_y1) + (h - 1)

    def mid_aligned_top(h):
        hanzi_h = hanzi_y1 - hanzi_y0 + 1
        hanzi_top = 16 - hanzi_y0
        return hanzi_top - (hanzi_h - h) // 2

    # Seamless horizontal dashes & crisp 2x2 middle dot
    if cp in (0x2014, 0x2015, 0x2500):
        return 13, 1, 0, mid_aligned_top(1), [15] * 13, 0
    if cp in (0x00B7, 0x30FB):
        return 2, 2, 4, mid_aligned_top(2), [15, 15, 15, 15], 2

    # Render from WenQuanHei 13px 1-bit bitmap first; fallback to YuGothM for ⁉ or missing symbols
    use_sym = cp in (0x2049,)
    arr = None
    used_bmp = False
    for fnt, mode in ([(f_sym, 'L'), (f_main, '1')] if use_sym else [(f_main, '1'), (f_sym, 'L')]):
        tmp = Image.new('L', (32, 32), 0)
        dr = ImageDraw.Draw(tmp)
        dr.fontmode = mode
        dr.text((4, 16), ch, fill=255, font=fnt, anchor='ls')
        a = np.asarray(tmp, dtype=np.uint8)
        if a.max() > 0:
            arr = a
            used_bmp = (mode == '1')
            break
    if arr is None:
        return 0, 0, 0, 0, [], 0

    if used_bmp:
        q = np.where(arr > 0, 15, 0).astype(np.uint8)
    else:
        # Crisp threshold for rare symbol fallback (⁉) so it matches 1-bit bitmap sharpness!
        q = np.where(arr >= 96, 15, 0).astype(np.uint8)

    ys, xs = np.where(q > 0)
    if len(xs) == 0:
        return 0, 0, 0, 0, [], 0
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())
    sub = q[y0:y1+1, x0:x1+1]
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if w > 16: sub = sub[:, :16]; w = 16
    if h > 16: sub = sub[:16, :]; h = 16

    nat_top = 16 - y0

    # Advance classes:
    #   0: 13 px (832) - full-width Hanzi / Kana / symbols
    #   1:  7 px (448) - half-width ASCII
    #   2: 10 px (640) - bottom-left tight punctuation (，。、；：)
    #   3: 11 px (704) - narrow quotes / brackets / ！？ / full-width digits
    if cp < 0x80:
        adv_idx = 1
        if ch in ',.':
            left = 1
            top = bottom_aligned_top(h)
        elif ch in ';:':
            left = 2
            top = bottom_aligned_top(h)
        else:
            left = max(0, (7 - w) // 2)
            top = min(13, max(h - 1, nat_top))
    elif cp in (0xFF0C, 0x3002, 0x3001, 0xFF0E, 0xFF1B, 0xFF1A):
        # Strictly BOTTOM-LEFT, flush with Hanzi text baseline!
        adv_idx = 2
        left = 1
        top = bottom_aligned_top(h)
    elif cp in (0xFF01, 0xFF1F):
        # Exclamation / Question mark: bottom-left flush with text baseline!
        adv_idx = 3
        left = 2
        top = bottom_aligned_top(h)
    elif cp in (0x300C, 0x300E, 0xFF08, 0x300A, 0x3010, 0x201C, 0x2018):
        # Opening brackets / quotes: hug right toward following character
        adv_idx = 3
        left = max(1, 11 - w - 1)
        top = min(13, nat_top)
    elif cp in (0x300D, 0x300F, 0xFF09, 0x300B, 0x3011, 0x201D, 0x2019):
        # Closing brackets / quotes: hug left toward preceding character
        adv_idx = 3
        left = 1
        top = bottom_aligned_top(h) if cp in (0x300D, 0x300F) else min(13, nat_top)
    elif 0xFF10 <= cp <= 0xFF19:
        # Full-width digits: clean 11px pitch
        adv_idx = 3
        left = max(0, (11 - w) // 2)
        top = bottom_aligned_top(h)
    elif cp in (0x2026, 0xFF5E, 0x301C, 0x30FB, 0x00B7, 0x30FC):
        # Mid-line symbols (… ～ ・ · ー)
        adv_idx = 0 if cp != 0x00B7 else 2
        adv_w = 13 if adv_idx == 0 else 10
        left = max(0, (adv_w - w) // 2)
        top = mid_aligned_top(h)
    else:
        adv_idx = 0
        left = max(0, (13 - w) // 2)
        top = min(13, nat_top)

    return w, h, left, top, [int(v) for v in sub.flatten()], adv_idx

def main():
    out_dir = Path(r'E:\Gemini\pm4-font-fix\v122-build')
    out_dir.mkdir(parents=True, exist_ok=True)
    cps = collect_sc_chars()
    print(f"Collected {len(cps)} target codepoints (U+{cps[0]:04X}..U+{cps[-1]:04X})")

    f_main = ImageFont.truetype(str(Path(os.environ['LOCALAPPDATA']) / 'Microsoft/Windows/Fonts/WenQuanDianZhenZhengHei-1.ttf'), 13, index=0)
    f_sym = ImageFont.truetype(r'C:\Windows\Fonts\YuGothM.ttc', 13, index=0)

    hanzi_y0, hanzi_y1 = measure_hanzi_baseline(f_main)
    print(f"Reference Hanzi '国' y={hanzi_y0}..{hanzi_y1} (h={hanzi_y1-hanzi_y0+1}, nat_top={16-hanzi_y0})")

    tmpl_raw = Path(r'E:\Gemini\suigetsu_proj\font\japan16.pgf').read_bytes()
    tmpl_sec = parse_sections(tmpl_raw)
    hdr_bytes = bytearray(tmpl_raw[:tmpl_sec['header'].header_size])

    font_data = bytearray()
    glyph_ptrs = []
    cp_to_gid = {}
    glyph_meta = {}
    max_w, max_h = 0, 0
    for gid, cp in enumerate(cps):
        w, h, left, top, px, adv_idx = render_glyph_13px(cp, f_main, f_sym, hanzi_y0, hanzi_y1)
        rec = build_glyph_record(w, h, left, top, adv_idx, px)
        ptr_words = len(font_data) // 4
        glyph_ptrs.append(ptr_words)
        font_data.extend(rec)
        cp_to_gid[cp] = gid
        glyph_meta[cp] = (w, h, left, top, px, adv_idx)
        if w > max_w: max_w = w
        if h > max_h: max_h = h

    dim_table = [(13 * 64, 13 * 64)]
    xa_table = [(0, 0)]
    ya_table = [(0, 0)]
    adv_px = [13, 7, 10, 11]
    adv_table = [(a * 64, 0) for a in adv_px]
    metric_tables = bytearray()
    for tbl in (dim_table, xa_table, ya_table, adv_table):
        for a, b in tbl:
            metric_tables.extend(struct.pack('<ii', a, b))

    first_g = cps[0]
    last_g = cps[-1]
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
    print(f"Wrote {out_path} ({len(out_bytes):,} bytes = {len(out_bytes)/1024:.1f} KB), max_glyph={max_w}x{max_h}")

    # Round-trip structural verification
    chk = parse_sections(out_bytes)
    assert chk['header'].char_pointer_length == len(cps)
    for sample in ['大', '小', '姐', '健', '康', '扰', '爷', '严', '厉', '德', '黑', 'あ', 'づ', '♪', '♥', '⁉', '你', '爸', '，', '。', '、']:
        cp = ord(sample)
        gid = chk['charmap'][cp - chk['header'].first_glyph]
        assert gid < len(chk['pointers']), f"Missing {sample}!"

    # Render exact PGF punctuation & dialogue alignment verification strip (4x zoom)
    lines = [
        "不过，今后或许才是、最难带的年纪。",
        "大小姐：今天也很健康！真的吗？「是」",
        "尼耶尔・马克兰……１４４０年４月１日♥⁉",
    ]
    W_C, H_C = 250, 54
    alpha = np.zeros((H_C, W_C), dtype=np.float32)
    for li, s in enumerate(lines):
        cx = 4
        baseline = 14 + li * 15
        for ch in s:
            w, h, left, top, px, adv_idx = glyph_meta[ord(ch)]
            if w and h:
                arr = np.array(px, dtype=np.float32).reshape(h, w) / 15.0
                y0 = baseline - top
                x0 = cx + left
                for yy in range(h):
                    if 0 <= y0 + yy < H_C:
                        for xx in range(w):
                            if 0 <= x0 + xx < W_C and arr[yy, xx] > 0:
                                alpha[y0 + yy, x0 + xx] = max(alpha[y0 + yy, x0 + xx], arr[yy, xx])
            cx += adv_px[adv_idx]
    canv = np.full((H_C, W_C, 3), [115.0, 38.0, 44.0], dtype=np.float32)
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        sh = np.zeros_like(alpha)
        sx0, sx1 = max(0, dx), min(W_C, W_C + dx)
        sy0, sy1 = max(0, dy), min(H_C, H_C + dy)
        sh[sy0:sy1, sx0:sx1] = alpha[sy0-dy:sy1-dy, sx0-dx:sx1-dx]
        canv *= (1.0 - sh[:, :, None])
    fg = np.array([255.0, 252.0, 232.0], dtype=np.float32)
    canv = canv * (1.0 - alpha[:, :, None]) + fg[None, None, :] * alpha[:, :, None]
    im = Image.fromarray(np.clip(np.rint(canv), 0, 255).astype(np.uint8))
    prev_path = out_dir / 'pgf_punct_verify_4x.png'
    im.resize((W_C * 4, H_C * 4), Image.Resampling.NEAREST).save(prev_path)
    print("Saved exact PGF render verification:", prev_path)

if __name__ == '__main__':
    main()
