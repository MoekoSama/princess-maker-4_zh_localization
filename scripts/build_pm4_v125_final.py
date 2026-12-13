# -*- coding: utf-8 -*-
"""Build PM4_SC_v125_FINAL.iso — Complete Simplified Chinese PSP 1x Real-Hardware Release:
  1. 163-character Chinese Name-Entry Grid (ENTRY2A 81 chars + ENTRY2B 82 chars) patched into EBOOT.BIN
     (0x1004A8 & 0x100568), with full 1-to-1 artist mapping table exported (.md & .tsv).
  2. Global Choice-Option & Menu True-Centering Fix:
     - EBOOT.BIN 0x0515F8: jal 0x18F14 -> jal 0x18F84 (std::string::assign(const char*) via strlen).
     - Strip all legacy v119 leading/trailing ASCII spaces from all 1,015 affected op=2 slots.
     - Pad all G2 op=1 & op=2 strings with NUL (0x00) instead of spaces so every choice/speaker centers cleanly!
  3. Shop/Restaurant/Inventory Item Tables (ITEM_NAM.TXT & ITEM_MSG.TXT) localized to 100% Simplified Chinese
     (fixing the previously missed CVM files that caused '蛋_', '_心', '（西_）', '疲_－50'!).
  4. Rebuilt 13px WenQuanHei F.PGF (3,515+ glyphs, 0 missing across the ENTIRE game!).
  5. All v124 fixes preserved: 47,789 text slots (0 TC leftovers), 10 centered PRIME4.G2M strings,
     PARAM.SFO SC title, 60 localized SPDs, PIC0.PNG, A/V-paced OP.SFD & AD.SFD, untouched ED.SFD.
"""
import hashlib, json, re, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'E:\Gemini\suigetsu_proj')
sys.path.insert(0, r'E:\Gemini\pm4-font-fix\v125-final')
from subset_pgf import parse_sections
from item_tables_sc import (
    ORIG_PAGE1, ORIG_PAGE2, NEW_PAGE1, NEW_PAGE2,
    ITEM_NAM_SC, ITEM_MSG_SC, all_extra_chars,
)

W_PREV = Path(r'E:\Gemini\pm4-font-fix\v122-build')
W_VID = Path(r'E:\Gemini\pm4-font-fix\v123-video')
W = Path(r'E:\Gemini\pm4-font-fix\v125-final')
W.mkdir(parents=True, exist_ok=True)

P = Path(r'E:\汉化工程\PM4汉化_工程包_2026-10-29')
V119_ISO = next((P / '游戏镜像').glob('*v119*.iso'))
JP_ISO = next((P / '游戏镜像').glob('*NPJH50069*.iso'))
V119_SHA = 'eafe26b54e2dfcfc3190d84126544464d40430a6d320dbef03cfc92aa444414f'

GH_DIR = Path(r'E:\Gemini\pm4-font-fix\ref\princess-maker-4_zh_localization')
IMG_ROOT_57 = Path(r'E:\Codex\QAQ\PM4_PSP_图片中文化\全局返修版\成品')
IMG_ROOT_3 = Path(r'E:\Codex\QAQ\PM4_PSP_图片中文化\追加三张\成品')
PGF_PATH = W / 'F.PGF'
OUT_ISO = W / 'PM4_SC_v125_FINAL.iso'

ROFS = json.loads((P / '工程数据/rofs_files.json').read_text(encoding='utf-8'))
DATA_OFF = 22208 * 2048
ITEM_MSG_OFF, ITEM_MSG_SZ = 0x00253800, 3215
ITEM_NAM_OFF, ITEM_NAM_SZ = 0x00254800, 979

P_OFFSET = 0x54
JIS_OFF = 0xB1D18 + P_OFFSET
EBOOT_LBA = 32
EBOOT_SIZE = 1324880
PSP_GAME_LBA = 23
USRDIR_LBA = 25
PGF_LBA = 12144
SFO_LBA = 21200
SFO_SIZE = 472
PIC0_LBA = 21216

KEEP_ZHU_IDS = {'PM4_01612', 'PM4_07131'}  # 名声卓著, 著名

G2M_STRINGS = [
    (0x2422, 26, '　　确定要回到标题画面？　'),
    (0x2440, 14, '%d年%2d月%2d日'),
    (0x2452, 24, '　　请输入女儿的名字　　'),
    (0x246E, 26, '　　请输入父亲的姓氏　　　'),
    (0x248C,  4, '确定'),
    (0x2494, 10, '　取消　　'),
    (0x24A2, 16, '　确定要保存吗？'),
    (0x24B6, 16, '　确定要读取吗？'),
    (0x24CA, 26, '　　仅限输入全角字符。　　'),
    (0x24E8, 52, '　　　已有存档数据。\\n　　　确定要覆盖吗？　　　　　'),
]

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def swizzle_8bpp(idx_2d: np.ndarray) -> bytes:
    h, w = idx_2d.shape
    bpr = (w + 15) // 16
    pw = bpr * 16; ph = ((h + 7) // 8) * 8
    if pw != w or ph != h:
        padded = np.zeros((ph, pw), dtype=np.uint8)
        padded[:h, :w] = idx_2d
    else:
        padded = idx_2d
    return padded.reshape(ph // 8, 8, bpr, 16).transpose(0, 2, 1, 3).tobytes()[:bpr * (ph // 8) * 128]

def encode_spd_from_jp_base(jp_spd: bytes, png_path: Path) -> bytes:
    mig = jp_spd.find(b'MIG.00.1PSP')
    assert mig >= 0
    p = mig + 0x10; img_off = pal_off = img_bs = pal_blk_p = None
    for _ in range(32):
        if p + 16 > len(jp_spd): break
        bt, pad, bs, noff, doff = struct.unpack('<HHIII', jp_spd[p:p + 16])
        if bs == 0: break
        if bt == 4 and img_off is None: img_off = p + doff; img_bs = bs
        elif bt == 5 and pal_off is None: pal_off = p + doff; pal_blk_p = p
        if noff == 0 or noff > 0x100000: break
        p += noff
    w, h = struct.unpack('<HH', jp_spd[img_off + 8 : img_off + 12])
    img_doff = struct.unpack_from('<I', jp_spd, img_off + 0x1C)[0]
    px_off = img_off + img_doff
    pdata = pal_off + struct.unpack_from('<I', jp_spd, pal_off + 0x1C)[0]
    im = Image.open(png_path).convert('RGBA')
    assert im.size == (w, h)
    q = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal_raw = q.getpalette('RGBA')
    pal_bytes = bytearray(256 * 4)
    for i in range(min(256, len(pal_raw) // 4)):
        r, g, b, a_png = pal_raw[i*4 : i*4+4]
        struct.pack_into('<BBBB', pal_bytes, i * 4, r, g, b, (a_png + 1) // 2)
    swiz = swizzle_8bpp(np.asarray(q, dtype=np.uint8))
    alloc_px = img_bs - 16 - img_doff
    assert len(swiz) == alloc_px and px_off + len(swiz) <= pal_blk_p
    out = bytearray(jp_spd)
    out[px_off : px_off + len(swiz)] = swiz
    out[pdata : pdata + 1024] = pal_bytes
    return bytes(out)

def jis_offset(pair: bytes) -> int:
    a, b = pair
    assert (129 <= a <= 159 or 224 <= a <= 239) and (64 <= b <= 252 and b != 127)
    row = 2 * a - (0x101 if a < 160 else 0x181) + 32 + (b >= 159)
    col = b - (126 if b >= 159 else 32 if b >= 128 else 31)
    return JIS_OFF + 2 * (row * 256 + col)

def getch(e: bytearray, pair: bytes) -> str:
    return chr(struct.unpack_from('<H', e, jis_offset(pair))[0])

def build_charset(e: bytearray, chars: set) -> dict:
    codes = {}
    spare = iter(bytes((a, b)) for a in range(235, 240) for b in range(64, 253) if b not in (0x7F, 0x5C))
    for c in sorted(chars):
        if ord(c) < 128:
            assert c == '\n' or c.isprintable()
            codes[c] = c.encode('ascii')
            continue
        v = {'♥': b'\x87\x62', '⁉': b'\x87\x69'}.get(c, c.encode('cp932', 'ignore'))
        if len(v) != 2 or v[0] > 239 or getch(e, v) != c:
            v = next(spare)
            assert getch(e, v) == '\x00'
            struct.pack_into('<H', e, jis_offset(v), ord(c))
        codes[c] = v
    assert len(set(codes.values())) == len(chars)
    return codes

def crypt(x: bytes, sign: int = 1) -> bytes:
    return bytes((v + sign * (len(x) + i)) & 255 for i, v in enumerate(x))

def prepare_text():
    edits = json.loads((W_PREV / 'edits.json').read_text(encoding='utf-8'))
    edits.update(json.loads((W_PREV / 'extra.json').read_text(encoding='utf-8')))

    in_raw = (GH_DIR / 'inputs/PM4_全量中日对照_全记录映射.jsonl').read_bytes().replace(b'\r\n', b'\n')
    out_raw = (GH_DIR / 'output/PM4_全量中日对照_全记录映射.jsonl').read_bytes().replace(b'\r\n', b'\n')
    assert sha256(in_raw) == '13dfb0a57e9c1d30a29eedf53cd0d235b7c4ca97c5aea08298bdb2230c195a10'
    assert sha256(out_raw) == 'a59e501dfa6b22293752d6a4b543ec41ea62a6f4527bbd9e5abcd3a658dc6cc9'
    orig_eboot = (P / 'loc_work/EBOOT_enc.bin.dec').read_bytes()
    assert sha256(orig_eboot) == '27db77590283d2346c4af28a80fb287ad21777e8d36d42542ee396b7ead97604'

    batch = []
    chars = set('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz 　あアイウエオ我看书翅老爷游戏简体繁体中文龙魔')
    for _, _, s in G2M_STRINGS:
        chars.update(s)
    chars.update(all_extra_chars())

    scripts = {}
    zhu_fixed = 0
    op2_stripped = 0
    for b_line, a_line in zip(in_raw.splitlines(), out_raw.splitlines(), strict=True):
        before = json.loads(b_line); after = json.loads(a_line)
        did = after['dedup_id']; name = after['file']; pos = after['offset']; n = after['length']
        jp = after['source']; op = after['op']
        text = edits.get(did, after['current_target_raw'])
        if did not in KEEP_ZHU_IDS and '著' in text:
            text = text.replace('沈著脸', '沉着脸').replace('著', '着')
            zhu_fixed += 1
        # Strip legacy v119 leading/trailing ASCII spaces from op=2 choice/menu/speaker strings!
        if op == 2:
            stripped = text.strip(' ')
            if stripped != text:
                op2_stripped += 1
                text = stripped
        assert re.findall(r'%\d*[ds]', jp) == re.findall(r'%\d*[ds]', text) and text.strip(), did
        text = text.translate(str.maketrans('㍍㌍', '♥⁉'))
        if name == 'EBOOT.BIN':
            if did == 'PM4_11170' or int(did[4:]) >= 11173:
                pos += 84
            assert orig_eboot[pos : pos + n + 1] == jp.encode('cp932') + b'\x00', (did, pos)
        else:
            if name not in scripts:
                scripts[name] = (P / 'psv_data' / name).read_bytes()
            raw = scripts[name][pos : pos + 5 + n]
            assert raw[:5] == struct.pack('<BI', op, n) and crypt(raw[5:], -1).decode('cp932') == jp
        chars.update(text)
        batch.append((name, pos, n, did, text, before['current_target_raw'], op))
    assert len(batch) == 47789
    print(f"   Fixed {zhu_fixed} '著'->'着' slots; stripped leading/trailing spaces on {op2_stripped} op=2 choice/menu slots.", flush=True)
    return sorted(batch), chars

def put_u32(buf: bytearray, vaddr: int, val: int, expected: int = None):
    off = P_OFFSET + vaddr
    cur = struct.unpack_from('<I', buf, off)[0]
    if expected is not None:
        assert cur == expected, f"Mismatch at 0x{vaddr:X}: expected 0x{expected:08X}, got 0x{cur:08X}"
    struct.pack_into('<I', buf, off, val)

def patch_eboot_font_and_g2(e: bytearray, line_h: int = 15, y_add: int = -2):
    # 1. Font openUserFile & 1:1 NEAREST/NEAREST crisp rendering
    put_u32(e, 0xAF134 + 6 * 4, 0x57FCB733, expected=0xBC75D85B)
    for rel_file_off, exp_vaddr in [(0x13A75C, 0x0A43DC), (0x13A764, 0x0A43F8), (0x13A784, 0x0A441C)]:
        r_off, r_info = struct.unpack_from('<II', e, rel_file_off)
        assert r_off == exp_vaddr and (r_info & 0xFF) == 4
        struct.pack_into('<I', e, rel_file_off + 4, 0)
    put_u32(e, 0x0A43D8, 0x04110009, expected=0x00402021)
    put_u32(e, 0x0A43DC, 0x24060001, expected=0x0C02BAC3)
    e[P_OFFSET + 0x0A43E0 : P_OFFSET + 0x0A4400] = b'disc0:/PSP_GAME/USRDIR/F.PGF\x00\x00\x00\x00'
    put_u32(e, 0x0A4400, 0x03E02821, expected=0x02003021)
    put_u32(e, 0x0A4404, 0x00000000, expected=0x00408021)
    put_u32(e, 0x0A4414, 0x27A700EC, expected=0x02002821)
    put_u32(e, 0x0A4418, 0x14400017, expected=0xAFA200EC)
    put_u32(e, 0x0A441C, 0x00000000, expected=0x0C00464B)
    put_u32(e, 0x0A4420, 0x00000000, expected=0x02002021)
    put_u32(e, 0x0A4C68, 0x24121000, expected=0x44120800)
    put_u32(e, 0x0A4C70, 0x24171000, expected=0x44170000)
    put_u32(e, 0x0A4E00, 0x00000000, expected=0x2463006E)
    put_u32(e, 0x0A4F8C, 0x00000000, expected=0x24630001)
    put_u32(e, 0x0A4E40, 0x241E0000 | (line_h & 0xFFFF), expected=0x0003F303)
    put_u32(e, 0x0A4E48, 0x241E0000 | (line_h & 0xFFFF), expected=0x0003F303)
    put_u32(e, 0x0A4E98, 0x00031880, expected=0x000318C0)
    put_u32(e, 0x0A4F48, 0x24630000 | (y_add & 0xFFFF), expected=0x24630003)
    put_u32(e, 0x0A505C, 0x24040000, expected=0x24040001)
    put_u32(e, 0x0A5064, 0x00002821, expected=0x00802821)

    # 2. G2 string reader (0x0515F8): jal 0x18F14 (assign(ptr, fixed_len)) -> jal 0x18F84 (assign(c_str) via strlen)!
    # Keeps native R_MIPS_26 reloc at 0x11F52C intact! Makes all NUL-padded choice options & menus true-centered!
    put_u32(e, 0x0515F8, 0x0C0063E1, expected=0x0C0063C5)

def patch_eboot_name_grid(e: bytearray, codes: dict):
    """Replace 6x15 Hiragana (0x1004A8) & Katakana (0x100568) name-entry tables with our 163 Chinese chars."""
    def patch_page(base_vaddr, orig_rows, new_rows, page_label):
        replaced = 0
        for r in range(6):
            row_off = P_OFFSET + base_vaddr + r * 32
            assert e[row_off + 30 : row_off + 32] == b'\x00\x00', (page_label, r)
            new_row = bytearray()
            for c in range(15):
                orig_ch = orig_rows[r][c]
                new_ch = new_rows[r][c]
                cur_pair = bytes(e[row_off + c*2 : row_off + c*2 + 2])
                if orig_ch is None:
                    assert cur_pair == b'\x81\x40', f"{page_label} ({r},{c}) expected empty 8140, got {cur_pair.hex()}"
                    assert new_ch is None
                    new_row.extend(b'\x81\x40')
                else:
                    exp_pair = b'\x81\x7c' if orig_ch == 'ー' else orig_ch.encode('cp932')
                    assert cur_pair == exp_pair, f"{page_label} ({r},{c}) expected {orig_ch}({exp_pair.hex()}), got {cur_pair.hex()}"
                    enc = codes[new_ch]
                    assert len(enc) == 2 and enc != b'\x81\x40', (new_ch, enc.hex())
                    new_row.extend(enc)
                    replaced += 1
            new_row.extend(b'\x00\x00')
            assert len(new_row) == 32
            e[row_off : row_off + 32] = new_row
        return replaced

    n1 = patch_page(0x1004A8, ORIG_PAGE1, NEW_PAGE1, 'ENTRY2A')
    n2 = patch_page(0x100568, ORIG_PAGE2, NEW_PAGE2, 'ENTRY2B')
    assert n1 == 81 and n2 == 82
    print(f"3d. Patched EBOOT name-entry tables: ENTRY2A={n1} chars (0x1004A8) + ENTRY2B={n2} chars (0x100568) = {n1+n2} chars.", flush=True)

def encode_item_txt(jp_raw: bytes, sc_lines: list[str], codes: dict, label: str) -> bytes:
    """Encode 90-line CRLF item text file preserving EXACT byte length of every line (exact file size!)."""
    jp_lines = jp_raw.split(b'\r\n')
    assert jp_lines[-1] == b'', f"{label} expected trailing CRLF"
    jp_lines = jp_lines[:-1]
    assert len(jp_lines) == len(sc_lines) == 90, (label, len(jp_lines), len(sc_lines))
    out_parts = []
    for i, (jline, sline) in enumerate(zip(jp_lines, sc_lines)):
        enc = b''.join(codes[c] for c in sline)
        assert len(enc) <= len(jline), f"{label} line {i}: {sline!r} ({len(enc)}B) > JP {len(jline)}B!"
        out_parts.append(enc.ljust(len(jline), b' '))
    out = b'\r\n'.join(out_parts) + b'\r\n'
    assert len(out) == len(jp_raw), (label, len(out), len(jp_raw))
    return out

def export_name_grid_tables(codes: dict):
    """Export crystal-clear 1-to-1 artist reference tables (.md and .tsv) for ENTRY2A & ENTRY2B."""
    tsv_lines = ["图片\t行(1-6)\t列(1-15)\t原假名\t新汉字\t分类说明\t编码(HEX)"]
    md = [
        "# 美少女梦工厂4 PSP — 起名键盘修图对照表（ENTRY2A / ENTRY2B）",
        "",
        "两张图片均为 **15 列 × 6 行**，空位（9 个 / 8 个）完全保留不动，**只需将原假名 1 对 1 替换为对应新汉字**，位置与字号保持一致即可。",
        "",
        "> **底部标签按钮建议同步修改（仅改图面文字，逻辑不变）**：",
        "> - `ENTRY2A.png` 底部：`平假名` → **`姓氏常用`**，`片假名` → **`名字常用`**（`返回`、`确定` 保持不变）",
        "> - `ENTRY2B.png` 底部：`平假名` → **`姓氏常用`**，`片假名` → **`名字常用`**（`返回`、`确定` 保持不变）",
        "",
        "---",
        "",
    ]

    for img_name, title, orig_rows, new_rows, note in [
        ("ENTRY2A.png", "第一页 ENTRY2A（原平假名，81 字 → 姓氏与西幻音译常用字）", ORIG_PAGE1, NEW_PAGE1,
         "第 1–6 列（1–5 行）为常见中文姓氏；第 7–15 列（1–5 行）为西幻贵族姓氏与经典音译字；第 6 行为奇幻意境字 + 间隔点 `·`（原长音符 `ー` 位置）。"),
        ("ENTRY2B.png", "第二页 ENTRY2B（原片假名，82 字 → 女儿名字常用字）", ORIG_PAGE2, NEW_PAGE2,
         "第 1–7 列（1–5 行）为西幻公主/官方名音译字（支持帕特丽夏/帕翠西亚/爱丽丝/艾莉丝/露娜/芙蕾雅/塞蕾娜/凯瑟琳/夏洛特/伊莎贝拉/索菲亚等）；第 8–15 列（1–5 行）与第 6 行为中式/日系梦幻女名常用字（含第 5 行第 10 列原 `ヴ` → `婉`、第 6 行第 11 列原 `ー` → `子`）。"),
    ]:
        md.append(f"## {title}")
        md.append("")
        md.append(f"排布说明：{note}")
        md.append("")
        md.append("### 直观矩阵对照（原假名 → 新汉字）")
        md.append("")
        header = "| 行\\列 | " + " | ".join(f"{c+1:02d}" for c in range(15)) + " |"
        sep = "|---:|" + ":---:|" * 15
        md.append(header)
        md.append(sep)
        for r in range(6):
            cells = []
            for c in range(15):
                o = orig_rows[r][c]; n = new_rows[r][c]
                if o is None:
                    cells.append("（空）")
                else:
                    cells.append(f"{o}→**{n}**")
                    tsv_lines.append(f"{img_name}\t{r+1}\t{c+1}\t{o}\t{n}\t{title.split('（')[0]}\t{codes[n].hex().upper()}")
            md.append(f"| 第{r+1}行 | " + " | ".join(cells) + " |")
        md.append("")
        md.append("### 仅新汉字排版预览（便于修图直接核对每行）")
        md.append("")
        md.append("```text")
        for r in range(6):
            row_str = " ".join((new_rows[r][c] if new_rows[r][c] is not None else "　") for c in range(15))
            md.append(f"第{r+1}行: {row_str}")
        md.append("```")
        md.append("")

    md_path = W / '起名键盘字表对照_ENTRY2A_ENTRY2B.md'
    tsv_path = W / '起名键盘字表对照_ENTRY2A_ENTRY2B.tsv'
    md_path.write_text('\n'.join(md) + '\n', encoding='utf-8')
    tsv_path.write_text('\n'.join(tsv_lines) + '\n', encoding='utf-8')
    print(f"Exported artist mapping tables: {md_path.name} & {tsv_path.name}", flush=True)

def make_iso_dir_record(name: str, lba: int, size: int, template_rec: bytes) -> bytes:
    name_b = name.encode('ascii')
    t_nlen = template_rec[32]
    t_pad = 1 if (t_nlen % 2 == 0) else 0
    sys_use = template_rec[33 + t_nlen + t_pad:]
    pad = b'\x00' if (len(name_b) % 2 == 0) else b''
    rec_len = 33 + len(name_b) + len(pad) + len(sys_use)
    rec = bytearray(rec_len)
    rec[0] = rec_len
    struct.pack_into('<I', rec, 2, lba); struct.pack_into('>I', rec, 6, lba)
    struct.pack_into('<I', rec, 10, size); struct.pack_into('>I', rec, 14, size)
    rec[18:25] = template_rec[18:25]; rec[26:32] = template_rec[26:32]
    rec[32] = len(name_b)
    rec[33 : 33 + len(name_b)] = name_b
    rec[33 + len(name_b) + len(pad):] = sys_use
    return bytes(rec)

def patch_usrdir_sector(sector: bytes, pgf_lba: int, pgf_size: int) -> bytes:
    entries = []; pos = 0
    while pos < 2048 and sector[pos] != 0:
        rl = sector[pos]; nlen = sector[pos + 32]
        name = sector[pos + 33 : pos + 33 + nlen].decode('ascii', errors='replace')
        entries.append((name, sector[pos : pos + rl])); pos += rl
    data_rec = [r for n, r in entries if n == 'DATA.BIN'][0]
    f_rec = make_iso_dir_record('F.PGF', pgf_lba, pgf_size, data_rec)
    special = [e for e in entries if e[0] in ('\x00', '\x01')]
    normal = [e for e in entries if e[0] not in ('\x00', '\x01') and e[0] != 'F.PGF']
    normal.append(('F.PGF', f_rec)); normal.sort(key=lambda x: x[0])
    out = bytearray(2048); p = 0
    for _, rec in special + normal:
        out[p : p + len(rec)] = rec; p += len(rec)
    assert p < 2048
    return bytes(out)

def main():
    pgf_bytes = PGF_PATH.read_bytes()
    pgf_secs = (len(pgf_bytes) + 2047) // 2048
    assert PGF_LBA + pgf_secs < 21184

    pgf_sec = parse_sections(pgf_bytes)
    first_g = pgf_sec['header'].first_glyph; cm = pgf_sec['charmap']; ng = len(pgf_sec['pointers'])

    op_sfd = (W_VID / 'OP.SFD').read_bytes()
    ad_sfd = (W_VID / 'AD.SFD').read_bytes()
    assert len(op_sfd) == ROFS['OP.SFD'][1] and len(ad_sfd) == ROFS['AD.SFD'][1]

    print("1. Preparing full Simplified Chinese text (47,789 slots + 10 G2M + 163 name grid + 178 item lines)...", flush=True)
    batch, chars = prepare_text()
    missing_pgf = [c for c in sorted(chars) if ord(c) >= 0x20 and (not (0 <= ord(c) - first_g < len(cm)) or cm[ord(c) - first_g] >= ng)]
    assert not missing_pgf, f"Missing in F.PGF: {missing_pgf}!"
    print(f"   Verified 100% F.PGF glyph coverage across all {len(chars)} unique chars (0 missing)!", flush=True)

    print("2. Loading base v119 ISO...", flush=True)
    image = bytearray(V119_ISO.read_bytes())
    assert sha256(image) == V119_SHA
    orig_iso_len = len(image)
    ed_off, ed_sz = ROFS['ED.SFD']
    ed_orig_sha = sha256(bytes(image[DATA_OFF + ed_off : DATA_OFF + ed_off + ed_sz]))

    eboot = bytearray(image[EBOOT_LBA * 2048 : EBOOT_LBA * 2048 + EBOOT_SIZE])
    assert sha256(eboot) == '0c5e8141d55e44d425e96f61047c4d8dc0c71a297468cb9bd4ff1278754d839f'

    # 3. Text (47,789 G2+EBOOT slots) — G2 padded with NUL (0x00) for exact strlen centering!
    codes = build_charset(eboot, chars)
    spare_used = sum(1 for v in codes.values() if len(v) == 2 and 235 <= v[0] <= 239)
    prev = {}; g2_count = eboot_count = 0
    for name, pos, n, did, text, old, op in batch:
        assert pos >= prev.get(name, 0), did
        prev[name] = pos + n + (5 if op else 1)
        data = b''.join(codes[c] for c in text)
        assert len(data) <= n, (did, len(data), n)
        if op:
            off, limit = ROFS[name]
            ptr = DATA_OFF + off + pos
            assert image[ptr : ptr + 5] == struct.pack('<BI', op, n)
            assert crypt(image[ptr + 5 : ptr + 5 + n], -1).decode('cp932') == old
            # NUL-padded so 0x0515F8 (jal 0x18F84 = std::string::assign(c_str)) reads exact true length!
            image[ptr + 5 : ptr + 5 + n] = crypt(data.ljust(n, b'\x00'))
            g2_count += 1
        else:
            assert eboot[pos + n] == 0
            if not (did == 'PM4_11170' or int(did[4:]) >= 11173):
                assert eboot[pos : pos + n].split(b'\x00')[0].decode('cp932') == old
            eboot[pos : pos + n] = data.ljust(n, b'\x00')
            eboot_count += 1
    print(f"3. Patched text: {g2_count} G2 (NUL-padded) + {eboot_count} EBOOT ({len(codes)} chars, spare JIS {spare_used}/935).", flush=True)

    # 3b. Patch PRIME4.G2M (ALL 10 system strings)
    g2m_off, g2m_sz = ROFS['PRIME4.G2M']
    for rel_pos, ln, text in G2M_STRINGS:
        ptr = DATA_OFF + g2m_off + rel_pos
        assert struct.unpack_from('<I', image, ptr)[0] == ln, (hex(rel_pos), ln)
        data = b''.join(codes[c] for c in text)
        assert len(data) == ln
        image[ptr + 4 : ptr + 4 + ln] = crypt(data)

    # 3c. Patch ITEM_NAM.TXT & ITEM_MSG.TXT (ALL 89 items & descriptions -> Simplified Chinese!)
    with JP_ISO.open('rb') as fjp:
        fjp.seek(DATA_OFF + ITEM_NAM_OFF); jp_nam = fjp.read(ITEM_NAM_SZ)
        fjp.seek(DATA_OFF + ITEM_MSG_OFF); jp_msg = fjp.read(ITEM_MSG_SZ)
        imgtxt_off, imgtxt_sz = ROFS['PM4IMG.TXT']
        fjp.seek(DATA_OFF + imgtxt_off)
        image[DATA_OFF + imgtxt_off : DATA_OFF + imgtxt_off + imgtxt_sz] = fjp.read(imgtxt_sz)
    sc_nam_bytes = encode_item_txt(jp_nam, ITEM_NAM_SC, codes, 'ITEM_NAM.TXT')
    sc_msg_bytes = encode_item_txt(jp_msg, ITEM_MSG_SC, codes, 'ITEM_MSG.TXT')
    image[DATA_OFF + ITEM_NAM_OFF : DATA_OFF + ITEM_NAM_OFF + ITEM_NAM_SZ] = sc_nam_bytes
    image[DATA_OFF + ITEM_MSG_OFF : DATA_OFF + ITEM_MSG_OFF + ITEM_MSG_SZ] = sc_msg_bytes
    print(f"3b. Patched 10 PRIME4.G2M strings + ITEM_NAM.TXT ({len(sc_nam_bytes)}B) + ITEM_MSG.TXT ({len(sc_msg_bytes)}B).", flush=True)

    # 3d. Patch PARAM.SFO title -> Simplified Chinese
    sfo_pos = SFO_LBA * 2048
    sfo = bytearray(image[sfo_pos : sfo_pos + SFO_SIZE])
    old_title = '美少女夢工廠4 攜帶版'.encode('utf-8')
    new_title = '美少女梦工厂4 携带版'.encode('utf-8')
    t_idx = sfo.find(old_title)
    assert t_idx >= 0 and len(new_title) <= len(old_title)
    sfo[t_idx : t_idx + len(old_title)] = new_title.ljust(len(old_title), b'\x00')
    image[sfo_pos : sfo_pos + SFO_SIZE] = sfo
    print("3c. Patched PARAM.SFO TITLE -> '美少女梦工厂4 携带版'.", flush=True)

    # 3e. Patch EBOOT name-entry tables (163 Chinese chars!) & export artist tables
    patch_eboot_name_grid(eboot, codes)
    export_name_grid_tables(codes)

    # 4. EBOOT font rendering + G2 strlen assign patch + F.PGF
    patch_eboot_font_and_g2(eboot, line_h=15, y_add=-2)
    image[EBOOT_LBA * 2048 : EBOOT_LBA * 2048 + EBOOT_SIZE] = eboot
    assert all(b == 0 for b in image[PGF_LBA * 2048 : (PGF_LBA + pgf_secs) * 2048])
    image[PGF_LBA * 2048 : PGF_LBA * 2048 + len(pgf_bytes)] = pgf_bytes
    usrdir_sec = bytes(image[USRDIR_LBA * 2048 : (USRDIR_LBA + 1) * 2048])
    image[USRDIR_LBA * 2048 : (USRDIR_LBA + 1) * 2048] = patch_usrdir_sector(usrdir_sec, PGF_LBA, len(pgf_bytes))
    print(f"4. Patched EBOOT.BIN (LBA 32) & embedded F.PGF ({len(pgf_bytes):,} B @ LBA {PGF_LBA}).", flush=True)

    # 5. ALL 60 localized SPDs (57 + 3) onto clean JP NPJH50069 bases
    png_list = sorted((IMG_ROOT_57 / 'DATA.BIN').glob('*.png')) + sorted(IMG_ROOT_3.glob('*.png'))
    assert len(png_list) == 60
    with JP_ISO.open('rb') as fjp:
        for png_path in png_list:
            off, sz = ROFS[png_path.stem + '.SPD']
            fjp.seek(DATA_OFF + off)
            image[DATA_OFF + off : DATA_OFF + off + sz] = encode_spd_from_jp_base(fjp.read(sz), png_path)
    print("5. Packed all 60 localized SPDs into DATA.BIN.", flush=True)

    # 6. PIC0.PNG in place at LBA 21216
    pic0_bytes = (IMG_ROOT_57 / 'PSP_GAME/PIC0.PNG').read_bytes()
    pic0_secs = (len(pic0_bytes) + 2047) // 2048
    clear_len = max(5, pic0_secs) * 2048
    image[PIC0_LBA * 2048 : PIC0_LBA * 2048 + clear_len] = bytes(clear_len)
    image[PIC0_LBA * 2048 : PIC0_LBA * 2048 + len(pic0_bytes)] = pic0_bytes
    pic0_rec_off = PSP_GAME_LBA * 2048 + 208
    assert image[pic0_rec_off + 33 : pic0_rec_off + 41] == b'PIC0.PNG'
    struct.pack_into('<I', image, pic0_rec_off + 10, len(pic0_bytes))
    struct.pack_into('>I', image, pic0_rec_off + 14, len(pic0_bytes))
    print(f"6. Packed PSP_GAME/PIC0.PNG ({len(pic0_bytes):,} B @ LBA {PIC0_LBA}).", flush=True)

    # 7. ONLY 2 Videos: A/V-paced OP.SFD + AD.SFD (ED.SFD untouched!)
    op_off, op_sz = ROFS['OP.SFD']
    ad_off, ad_sz = ROFS['AD.SFD']
    image[DATA_OFF + op_off : DATA_OFF + op_off + op_sz] = op_sfd
    image[DATA_OFF + ad_off : DATA_OFF + ad_off + ad_sz] = ad_sfd
    assert sha256(bytes(image[DATA_OFF + ed_off : DATA_OFF + ed_off + ed_sz])) == ed_orig_sha
    print("7. Packed A/V-paced OP.SFD + AD.SFD in place; ED.SFD 100% untouched.", flush=True)

    assert len(image) == orig_iso_len
    OUT_ISO.write_bytes(image)
    out_sha = sha256(image)
    meta = dict(
        iso=str(OUT_ISO), sha256=out_sha, size=len(image),
        eboot_size=EBOOT_SIZE, pgf_size=len(pgf_bytes), pic0_size=len(pic0_bytes),
        text_slots=g2_count + eboot_count, g2m_strings=len(G2M_STRINGS),
        item_nam_lines=90, item_msg_lines=90,
        name_grid_chars=163, unique_chars=len(codes), spare_jis_used=spare_used,
        spds_packed=60, op_sfd_sha256=sha256(op_sfd), ad_sfd_sha256=sha256(ad_sfd), ed_sfd_sha256=ed_orig_sha,
    )
    (W / 'PM4_SC_v125_FINAL.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"DONE! Wrote {OUT_ISO} ({len(image):,} B) SHA-256={out_sha}", flush=True)

if __name__ == '__main__':
    main()
