# -*- coding: utf-8 -*-
"""Export COMPLETE, LOSSLESS original-JP bilingual JSON (zh='') + v125 Simplified Chinese JSON
directly from original Japanese PM4 Portable ISO (NPJH50069) + verified v125 build sources.

Covers 100% of player-visible text across the ENTIRE game:
  1. 4x .G2 scripts (DEVTEST.G2, PRIME4.G2, ROOM.G2, TEST.G2) — 47,707 physical slots / 11,108 unique
  2. EBOOT.BIN system & savedata strings — 82 physical slots / 82 unique
  3. PRIME4.G2M system dialogs — 10 physical slots / 10 unique
  4. ITEM_NAM.TXT item names — 89 non-empty lines / 89 entries
  5. ITEM_MSG.TXT item descriptions — 89 non-empty lines / 89 entries
  Total: 47,977 physical slots / 11,378 unique translation units (+ 163-slot name-entry grid JSON!)
"""
import hashlib, json, re, struct, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'E:\Gemini\pm4-font-fix\v125-final')
from item_tables_sc import (
    ORIG_PAGE1, ORIG_PAGE2, NEW_PAGE1, NEW_PAGE2,
    ITEM_NAM_SC, ITEM_MSG_SC,
)
from build_pm4_v125_final import G2M_STRINGS, KEEP_ZHU_IDS

P = Path(r'E:\汉化工程\PM4汉化_工程包_2026-10-29')
JP_ISO = next((P / '游戏镜像').glob('*NPJH50069*.iso'))
ROFS = json.loads((P / '工程数据/rofs_files.json').read_text(encoding='utf-8'))
GH_DIR = Path(r'E:\Gemini\pm4-font-fix\ref\princess-maker-4_zh_localization')
W_PREV = Path(r'E:\Gemini\pm4-font-fix\v122-build')
OUT_DIR = Path(r'E:\Gemini\pm4-font-fix\v125-final\exports')
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA_OFF = 22208 * 2048
ITEM_MSG_OFF, ITEM_MSG_SZ = 0x00253800, 3215
ITEM_NAM_OFF, ITEM_NAM_SZ = 0x00254800, 979

def crypt(x: bytes, sign: int = 1) -> bytes:
    return bytes((v + sign * (len(x) + i)) & 255 for i, v in enumerate(x))

def main():
    edits = json.loads((W_PREV / 'edits.json').read_text(encoding='utf-8'))
    edits.update(json.loads((W_PREV / 'extra.json').read_text(encoding='utf-8')))

    out_raw = (GH_DIR / 'output/PM4_全量中日对照_全记录映射.jsonl').read_bytes().replace(b'\r\n', b'\n')
    orig_eboot = (P / 'loc_work/EBOOT_enc.bin.dec').read_bytes()
    assert hashlib.sha256(orig_eboot).hexdigest() == '27db77590283d2346c4af28a80fb287ad21777e8d36d42542ee396b7ead97604'

    # Read original JP G2 files, PRIME4.G2M, ITEM_NAM.TXT, ITEM_MSG.TXT directly from JP NPJH50069 ISO!
    jp_g2 = {}
    with JP_ISO.open('rb') as fj:
        for fn in ('DEVTEST.G2', 'PRIME4.G2', 'ROOM.G2', 'TEST.G2'):
            off, sz = ROFS[fn]
            fj.seek(DATA_OFF + off)
            jp_g2[fn] = fj.read(sz)
        g2m_off, g2m_sz = ROFS['PRIME4.G2M']
        fj.seek(DATA_OFF + g2m_off)
        jp_g2m = fj.read(g2m_sz)
        fj.seek(DATA_OFF + ITEM_NAM_OFF)
        jp_nam_raw = fj.read(ITEM_NAM_SZ)
        fj.seek(DATA_OFF + ITEM_MSG_OFF)
        jp_msg_raw = fj.read(ITEM_MSG_SZ)

    all_slots_blank = []
    all_slots_v125 = []
    dedup_map = {}  # id -> dict
    dedup_order = []

    # 1 & 2. All 47,789 G2 + EBOOT slots verified directly against original JP binaries!
    for line in out_raw.splitlines():
        r = json.loads(line)
        did = r['dedup_id']
        fn = r['file']
        pos = r['offset']
        ln = r['length']
        op = r['op']

        if fn == 'EBOOT.BIN':
            actual_pos = pos + 84 if (did == 'PM4_11170' or int(did[4:]) >= 11173) else pos
            raw_jp = orig_eboot[actual_pos : actual_pos + ln]
            assert orig_eboot[actual_pos + ln] == 0
            jp_text = raw_jp.decode('cp932')
            assert jp_text == r['source'], (did, jp_text, r['source'])
            cat = 'EBOOT'
            slot_off = actual_pos
        else:
            raw = jp_g2[fn][pos : pos + 5 + ln]
            assert raw[:5] == struct.pack('<BI', op, ln), (fn, pos)
            jp_text = crypt(raw[5:], -1).decode('cp932')
            assert jp_text == r['source'], (did, jp_text, r['source'])
            cat = f'G2_op{op}'
            slot_off = pos

        zh_v125 = edits.get(did, r['current_target_raw'])
        if did not in KEEP_ZHU_IDS and '著' in zh_v125:
            zh_v125 = zh_v125.replace('沈著脸', '沉着脸').replace('著', '着')
        if op == 2:
            zh_v125 = zh_v125.strip(' ')
        zh_v125 = zh_v125.translate(str.maketrans('㍍㌍', '♥⁉'))

        ph = re.findall(r'%\d*[ds]', jp_text)
        slot_common = {
            'id': did,
            'category': cat,
            'file': fn,
            'op': op,
            'offset': f'0x{slot_off:X}',
            'byte_budget': ln,
            'placeholders': ph,
            'jp': jp_text,
        }
        all_slots_blank.append({**slot_common, 'zh': ''})
        all_slots_v125.append({**slot_common, 'zh': zh_v125})

        if did not in dedup_map:
            dedup_order.append(did)
            dedup_map[did] = {
                'id': did,
                'category': cat,
                'files': [fn],
                'occurrence_count': 1,
                'min_byte_budget': ln,
                'placeholders': ph,
                'jp': jp_text,
                'zh_v125': zh_v125,
            }
        else:
            d = dedup_map[did]
            d['occurrence_count'] += 1
            if fn not in d['files']:
                d['files'].append(fn)
            if ln < d['min_byte_budget']:
                d['min_byte_budget'] = ln

    # 3. PRIME4.G2M (10 system dialog strings directly from JP NPJH50069!)
    for idx, (rel_pos, ln, zh_sc) in enumerate(G2M_STRINGS, 1):
        did = f'PM4_G2M_{idx:03d}'
        assert struct.unpack_from('<I', jp_g2m, rel_pos)[0] == ln
        jp_text = crypt(jp_g2m[rel_pos + 4 : rel_pos + 4 + ln], -1).decode('cp932')
        ph = re.findall(r'%\d*[ds]', jp_text)
        slot_common = {
            'id': did,
            'category': 'PRIME4_G2M',
            'file': 'PRIME4.G2M',
            'op': None,
            'offset': f'0x{rel_pos:X}',
            'byte_budget': ln,
            'placeholders': ph,
            'jp': jp_text,
        }
        all_slots_blank.append({**slot_common, 'zh': ''})
        all_slots_v125.append({**slot_common, 'zh': zh_sc})
        dedup_order.append(did)
        dedup_map[did] = {
            'id': did,
            'category': 'PRIME4_G2M',
            'files': ['PRIME4.G2M'],
            'occurrence_count': 1,
            'min_byte_budget': ln,
            'placeholders': ph,
            'jp': jp_text,
            'zh_v125': zh_sc,
        }

    # 4. ITEM_NAM.TXT (89 non-empty item names directly from JP NPJH50069!)
    jp_nam_lines = jp_nam_raw.split(b'\r\n')[:-1]
    assert len(jp_nam_lines) == 90
    for i in range(1, 90):
        did = f'PM4_ITEM_NAM_{i:03d}'
        raw_line = jp_nam_lines[i]
        jp_text = raw_line.decode('cp932').rstrip(' ')
        ln = len(raw_line)
        zh_sc = ITEM_NAM_SC[i]
        slot_common = {
            'id': did,
            'category': 'ITEM_NAM',
            'file': 'ITEM_NAM.TXT',
            'line_index': i,
            'byte_budget': ln,
            'placeholders': [],
            'jp': jp_text,
        }
        all_slots_blank.append({**slot_common, 'zh': ''})
        all_slots_v125.append({**slot_common, 'zh': zh_sc})
        dedup_order.append(did)
        dedup_map[did] = {
            'id': did,
            'category': 'ITEM_NAM',
            'files': ['ITEM_NAM.TXT'],
            'line_index': i,
            'occurrence_count': 1,
            'min_byte_budget': ln,
            'placeholders': [],
            'jp': jp_text,
            'zh_v125': zh_sc,
        }

    # 5. ITEM_MSG.TXT (89 non-empty item descriptions directly from JP NPJH50069!)
    jp_msg_lines = jp_msg_raw.split(b'\r\n')[:-1]
    assert len(jp_msg_lines) == 90
    for i in range(1, 90):
        did = f'PM4_ITEM_MSG_{i:03d}'
        raw_line = jp_msg_lines[i]
        jp_text = raw_line.decode('cp932').rstrip(' ')
        ln = len(raw_line)
        zh_sc = ITEM_MSG_SC[i]
        slot_common = {
            'id': did,
            'category': 'ITEM_MSG',
            'file': 'ITEM_MSG.TXT',
            'line_index': i,
            'byte_budget': ln,
            'placeholders': [],
            'jp': jp_text,
        }
        all_slots_blank.append({**slot_common, 'zh': ''})
        all_slots_v125.append({**slot_common, 'zh': zh_sc})
        dedup_order.append(did)
        dedup_map[did] = {
            'id': did,
            'category': 'ITEM_MSG',
            'files': ['ITEM_MSG.TXT'],
            'line_index': i,
            'occurrence_count': 1,
            'min_byte_budget': ln,
            'placeholders': [],
            'jp': jp_text,
            'zh_v125': zh_sc,
        }

    dedup_blank = []
    dedup_v125 = []
    for did in dedup_order:
        d = dedup_map[did]
        base = {k: v for k, v in d.items() if k != 'zh_v125'}
        dedup_blank.append({**base, 'zh': ''})
        dedup_v125.append({**base, 'zh': d['zh_v125']})

    # 6. Name-entry 163-slot grid JSON (blank + v125)
    grid_blank = []
    grid_v125 = []
    for page_idx, (img, vaddr, orig_rows, new_rows) in enumerate([
        ('ENTRY2A.png', 0x1004A8, ORIG_PAGE1, NEW_PAGE1),
        ('ENTRY2B.png', 0x100568, ORIG_PAGE2, NEW_PAGE2),
    ], 1):
        for r in range(6):
            for c in range(15):
                o = orig_rows[r][c]; n = new_rows[r][c]
                if o is None: continue
                item = {
                    'page': page_idx,
                    'image': img,
                    'row': r + 1,
                    'col': c + 1,
                    'eboot_vaddr': f'0x{vaddr + r*32 + c*2:X}',
                    'jp': o,
                }
                grid_blank.append({**item, 'zh': ''})
                grid_v125.append({**item, 'zh': n})

    # Write clean UTF-8 JSON files
    files_to_write = [
        ('pm4_jp_full_bilingual_blank_dedup.json', dedup_blank),
        ('pm4_jp_full_bilingual_blank_all_slots.json', all_slots_blank),
        ('pm4_v125_sc_bilingual_dedup.json', dedup_v125),
        ('pm4_v125_sc_bilingual_all_slots.json', all_slots_v125),
        ('pm4_name_grid_jp_blank.json', grid_blank),
        ('pm4_name_grid_v125_sc.json', grid_v125),
    ]
    for fname, obj in files_to_write:
        p = OUT_DIR / fname
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f"Wrote {p.name:46s}: {len(obj):6d} entries ({p.stat().st_size:,} B)")

    # Assertions on blank files
    assert len(dedup_blank) == 11190 + 10 + 89 + 89 == 11378
    assert len(all_slots_blank) == 47789 + 10 + 89 + 89 == 47977
    assert all(x['zh'] == '' and x['jp'] != '' for x in dedup_blank)
    assert all(x['zh'] == '' and x['jp'] != '' for x in all_slots_blank)
    assert all(x['zh'] != '' for x in dedup_v125)
    assert len(grid_blank) == 163 and all(x['zh'] == '' for x in grid_blank)
    assert len(grid_v125) == 163 and len({x['zh'] for x in grid_v125}) == 163
    print("ALL EXPORT ASSERTIONS PASSED 100%!")

if __name__ == '__main__':
    main()
