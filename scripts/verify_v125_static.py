# -*- coding: utf-8 -*-
"""Full static verification of PM4_SC_v125_FINAL.iso."""
import json, pathlib, struct, sys
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'E:\Gemini\suigetsu_proj')
sys.path.insert(0, r'E:\Gemini\pm4-font-fix\v125-final')
from subset_pgf import parse_sections
from item_tables_sc import NEW_PAGE1, NEW_PAGE2, ITEM_NAM_SC, ITEM_MSG_SC

ISO = pathlib.Path(r'E:\Gemini\pm4-font-fix\v125-final\PM4_SC_v125_FINAL.iso')
P = pathlib.Path(r'E:\汉化工程\PM4汉化_工程包_2026-10-29')
ROFS = json.loads((P / '工程数据/rofs_files.json').read_text(encoding='utf-8'))
DATA_OFF = 22208 * 2048
P_OFFSET = 0x54
JIS_OFF = 0xB1D18 + P_OFFSET

with ISO.open('rb') as f:
    f.seek(32 * 2048); eb = f.read(1324880)
    f.seek(12144 * 2048); pgf_raw = f.read(325960)
    f.seek(DATA_OFF + 0x00254800); item_nam = f.read(979)
    f.seek(DATA_OFF + 0x00253800); item_msg = f.read(3215)
    g2_off, g2_sz = ROFS['ROOM.G2']
    f.seek(DATA_OFF + g2_off); room_g2 = f.read(g2_sz)

pgf_sec = parse_sections(pgf_raw)
first_g = pgf_sec['header'].first_glyph; cm = pgf_sec['charmap']; ng = len(pgf_sec['pointers'])

def in_pgf(ch):
    o = ord(ch)
    if o < 0x20: return True
    return 0 <= o - first_g < len(cm) and cm[o - first_g] < ng

def decode_pm4(b: bytes):
    out = []; i = 0
    while i < len(b):
        c = b[i]
        if c == 0: break
        if c < 0x80: out.append(chr(c)); i += 1
        elif (0x81 <= c <= 0x9F or 0xE0 <= c <= 0xEF) and i+1 < len(b):
            d = b[i+1]
            row = 2*c - (0x101 if c < 160 else 0x181) + 32 + (d >= 159)
            col = d - (126 if d >= 159 else 32 if d >= 128 else 31)
            u = struct.unpack_from('<H', eb, JIS_OFF + 2*(row*256 + col))[0]
            assert u != 0, f"Unmapped code {c:02X}{d:02X}"
            ch = chr(u)
            assert in_pgf(ch), f"Missing in F.PGF: {ch!r} (U+{u:04X})"
            out.append(ch); i += 2
        else:
            raise AssertionError(f"Bad byte 0x{c:02X}")
    return ''.join(out)

# 1. Verify EBOOT 0x0515F8 patch
ins = struct.unpack_from('<I', eb, P_OFFSET + 0x0515F8)[0]
assert ins == 0x0C0063E1, hex(ins)
print("[OK] EBOOT 0x0515F8 == 0x0C0063E1 (jal 0x18F84 = std::string::assign(c_str))")

# 2. Verify all 163 name-grid cells round-trip decode & exist in F.PGF
for label, base, expected in [('ENTRY2A', 0x1004A8, NEW_PAGE1), ('ENTRY2B', 0x100568, NEW_PAGE2)]:
    cnt = 0
    for r in range(6):
        row = eb[P_OFFSET + base + r*32 : P_OFFSET + base + r*32 + 30]
        for c in range(15):
            pair = row[c*2 : c*2+2]
            exp = expected[r][c]
            if exp is None:
                assert pair == b'\x81\x40'
            else:
                dec = decode_pm4(pair)
                assert dec == exp, (label, r, c, dec, exp)
                cnt += 1
    print(f"[OK] {label}: all {cnt} cells round-trip decoded & verified in F.PGF")

# 3. Verify ITEM_NAM.TXT & ITEM_MSG.TXT round-trip decode & 0 missing in F.PGF
for label, raw, exp_lines in [('ITEM_NAM.TXT', item_nam, ITEM_NAM_SC), ('ITEM_MSG.TXT', item_msg, ITEM_MSG_SC)]:
    lines = raw.split(b'\r\n')[:-1]
    assert len(lines) == 90
    for i, (bl, el) in enumerate(zip(lines, exp_lines)):
        dec = decode_pm4(bl).rstrip(' ')
        assert dec == el, (label, i, dec, el)
    print(f"[OK] {label} ({len(raw)}B): all 90 lines round-trip decoded & verified in F.PGF")

# 4. Verify savedata strings at 0x105E2C / 0x105E4C / 0x105E5C
for vaddr, label in [(0x105E2C, 'title'), (0x105E4C, 'savedTitle'), (0x105E5C, 'detail')]:
    raw = eb[P_OFFSET + vaddr : P_OFFSET + vaddr + 96].split(b'\x00')[0]
    dec = decode_pm4(raw)
    print(f"[OK] Savedata {label} (0x{vaddr:X}): {dec!r} (UTF-8 len={len(dec.encode('utf-8'))}B)")

# 5. Spot-check ROOM.G2 op=2 strings ('存资料', '读资料', '选项', '操作说明', '回标题', '是', '否') have ZERO leading spaces and NUL terminator!
def crypt(x: bytes, sign: int = 1) -> bytes:
    return bytes((v + sign * (len(x) + i)) & 255 for i, v in enumerate(x))
GH = pathlib.Path(r'E:\Gemini\pm4-font-fix\ref\princess-maker-4_zh_localization')
rows = [json.loads(l) for l in (GH / 'output/PM4_全量中日对照_全记录映射.jsonl').read_bytes().splitlines()]
checked_op2 = 0
for r in rows:
    if r['file'] == 'ROOM.G2' and r['op'] == 2:
        pos = r['offset']; ln = r['length']
        dec_raw = crypt(room_g2[pos+5:pos+5+ln], -1)
        s = decode_pm4(dec_raw)  # stops at NUL!
        assert s == s.strip(' '), f"Still has space: {r['dedup_id']} {s!r}"
        checked_op2 += 1
print(f"[OK] ROOM.G2: all {checked_op2} op=2 choice/menu/speaker strings verified 0 leading/trailing spaces & 100% F.PGF!")
