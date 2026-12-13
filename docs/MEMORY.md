# PM4 Font Fix & Potential Error Audit Memory

Date: 2026-11-24
Workspace: `E:\Gemini\pm4-font-fix`
Baseline ISO (read-only): `C:\Users\admin\Desktop\PM4_v119_dialogue_nearest_test.iso` (SHA-256 `a49d480b655defaf532dccd78ff22959421699496ee516efd27e92ddab3bc1e5`)
Read-only references: `E:\Codex\2026-10-29\pm4-audit`, `E:\汉化工程\PM4汉化_工程包_2026-10-29`

## Root Cause of Blurry/Small Font
- PM4 PSP (`ULJM05169`) opens PSP system `jpn0.pgf` (18×17px glyphs) via `sceFontFindOptimumFont` (`fontH=10.0`) + `sceFontOpen` at `0x0A431C`, renders into a 32×32 4bpp glyph cache (`0x08954680`), then downscales by `0.75 * (font_size/26)` (~0.60×) in `0x0A4BDC` / `0x0A4FFC` to ~10×10px screen pixels.
- LINEAR downscaling produced blurry gray strokes; NEAREST (`PM4_v119_dialogue_nearest_test.iso`) dropped ~40% of pixel rows/columns and broke strokes on complex TC glyphs.

## Solution Implemented (`PM4_v119_font13_crisp_test.iso`)
- Built custom 1:1 native 13px hinted Chinese PGF (`F.PGF`, 306,424 B / 299.2 KB, 3,210 glyphs, MingLiU 13px hinted + NotoSansTC/YuGothM 13px fallback for special symbols). 0 missing glyphs across all 4 G2 scripts (2,562 chars) and EBOOT strings (156 chars).
- Placed `F.PGF` in verified zero gap at LBA 12144 and added `F.PGF` entry to `PSP_GAME/USRDIR` (LBA 25). All 18 original files keep exact LBAs/sizes; `DATA.BIN` has 0 bytes changed (safe for separate SPD image work); ISO total size stays 806,748,160 B.
- Patched 112 bytes in `EBOOT.BIN`:
  1. Swapped dead `sceFontGetFontList` NID (`0xBC75D85B`) at `0xAF14C` -> `sceFontOpenUserFile` (`0x57FCB733`, verified exported by PM4's own `libfont.prx`).
  2. Replaced dead font-list alloc/free at `0x0A43D8..0x0A4420` (clearing 3 dead `R_MIPS_26` relocs to `R_MIPS_NONE`) with position-independent `bal` loading `"disc0:/PSP_GAME/USRDIR/F.PGF"` into `sceFontOpenUserFile`, falling back to original `sceFontFindOptimumFont` + `sceFontOpen` on failure.
  3. Forced exact 1:1 scaling (`$s2 = $s7 = 0x1000` -> `destW = destH = 32`) at `0x0A4C68`/`0x0A4C70`, `line_height = 14px` (`0x0A4E40`/`0x0A4E48`), removed `+0x6e`/`+1` wasted tracking (`0x0A4E00`/`0x0A4F8C`), aligned baseline (`0x0A4E98`/`0x0A4F48`, `y_add=-2`), kept NEAREST filter (`0x0A505C`).
  4. Fixed 13 missing CP932 NEC/IBM-extension entries (`德 厲 黑 閒 增 寬 綠 橫 澈 悅 皂 獷 賴`, 1,191 occurrences across G2 scripts) in `0xB1D18` JIS->UCS2 table.

## Verification
- Output ISO SHA-256: `f4eeb42b41bc630c71ee27da9ed5cca4f08bc5b9fb8035952d7f6c880c9857bc`.
- Cold-boot verified in isolated PPSSPP v1.20.4 (SoftwareRenderer 480×272 VRAM): `F.PGF` loaded (`fontHandle=0x089CF05C`, `ascender64=768`), confirm screen, Day 1 room dialogue 1–6, speaker name, and 6-char 2-line top-right daughter name all verified sharp with zero overlap.
- Physical PSP hardware not tested; full story/ending traversal not tested.

## Potential Errors Audited (Remaining Outside Font Scope)
- 15 blanked-out dialogue slots (5 unique lines in ROOM/TEST/DEVTEST wiped to spaces, incl. ending narration `ROOM.G2/00225767`).
- 9 English/LLM-leak dialogue lines in `ROOM.G2` (e.g., `shopping`, `blah`, `Boutique`, `really`, `promise`, `example`, `various`, `thanks 父父`, `血是IFA不了的`).
- 9 normal dialogue records wrapped from 3 lines to 4 lines in `ROOM.G2` (bottom-edge clipping risk).
- 4 untranslated Japanese passages (12 slots across ROOM/TEST/DEVTEST) + 5,016 `～` CP932 workaround substitutions in `ROOM.G2`.
- 1 visible EBOOT savedata subtitle still Japanese: `0x105E4C` (`セーブデータ`).
- Inherited SPD image defects in desktop ISO (assigned to separate image agent): `TMENU2` still legacy v119, `ENTRY2A/2B/4/5` 16-byte SPD offset + `もどる->漢字`, `W_STAT1` overlapping labels.

## Full JP-ZH Export & Simplified Chinese Direction (2026-12-09)
- User confirmed they do NOT want Traditional Chinese and want to switch to Simplified Chinese.
- Audited all non-media ROFS files (`ALBUM.TXT`, `PM4IMG.TXT`, `PRIME4.G2M` contain no player-visible dialogue) plus all 4 `.G2` scripts and `EBOOT.BIN`.
- Exported full lossless bilingual corpus to `E:\Gemini\pm4-font-fix\export_jp_zh\`:
  - `PM4_全量中日对照_去重工作表.csv` / `.tsv` (11,190 unique entries across G2 + EBOOT, with `min_byte_budget`, `status`, `zh_current_tc`, and empty `zh_sc_new` column)
  - `PM4_全量中日对照_全记录映射.jsonl` (47,789 physical occurrences for deterministic reimport)
  - `PM4_需补译与异常文本清单.csv` (172 missing/blank/anomalous/unchanged-Kanji unique entries) and `PM4_文本完备性分析与补译清单.md`.
- For future Simplified Chinese reimport: use custom `0xB1D18` JIS->UCS2 table mapping + Simplified Chinese `F.PGF` rather than CP932 workarounds.


## 2026-12-13: 1x PSP Real-Hardware Font Fix + Full Simplified Chinese Text & 57+1 Localized Images (`PM4_SC_v122_PSP1x_crisp.iso`)
- **v121 Blur Root Causes (verified by EBOOT.BIN disassembly & live 1x PPSSPP SoftwareRenderer via `state.ppst`)**:
  1. `0x0A505C` (`min_filter`) was left as `GU_LINEAR (1)` in `v121` (only `0x0A5064` `mag_filter` was set to `0`), while `0x1B9F00` shrank `32×32` (24px FZZY) tiles down to `16×16` (`12px` screen height) -> 100% 2× bilinear minification blur on 1× 480×272 PSP.
  2. `0x0A5104..0x0A5230` stamps 4 pure-black passes at integer `(x±1, y)` & `(x, y±1)` around the bilinear-blurred gray glyph (`±1` PSP pixel = `±2` glyph texels in `v121`), choking inner strokes.
  3. `v121` inflated `EBOOT.BIN` `memsz` by +1.31 MiB (`0x309800`) and wrote glyph tiles to cached RAM without calling `sceKernelDcacheWritebackRange` (risk on physical PSP).
- **Implemented Fix (`E:\Gemini\pm4-font-fix\v122-build\PM4_SC_v122_PSP1x_crisp.iso`)**:
  - **Font & EBOOT**: Built 1:1 native 13px Simplified Chinese `F.PGF` (322,624 B / 315.1 KB, 3,475 codepoints) using hand-crafted 1-bit pixel bitmap `WenQuanDianZhenZhengHei-1.ttf` (13px, `fontmode='1'`) + `YuGothM.ttc` fallback (`⁉`), with strict bottom-left baseline alignment for `，。、：；！？` and 2×2 crisp `·`/`・`. Embedded `F.PGF` at LBA 12144 zero gap; `EBOOT.BIN` stays exact original `1,324,880 B` at LBA 32 (`sceFontOpenUserFile`, `1:1` `$s2=$s7=0x1000`, `min=GU_NEAREST` at `0x0A505C` + `mag=GU_NEAREST` at `0x0A5064`, `line_h=15`, `y_add=-2`, exact PGF advance). Sony `libfont` handles DCache writeback natively (real-PSP safe, zero RAM bloat).
  - **Text**: Full 47,789 Simplified Chinese slots (47,707 G2 + 82 EBOOT, 2,428 unique chars) from `OthinusG/princess-maker-4_zh_localization` (`bbb5aedd5e5d49a0be45f5fa19c44980c29424c4`) + 293 SC fixes (`edits.json` + `extra.json`), `㍍->♥` (`0x8762`), `㌍->⁉` (`0x8769`), `+0x54` applied only to `PM4_11170` & `11173..11190`.
  - **Images**: Packed all 57 localized `DATA.BIN/*.SPD` from `E:\Codex\QAQ\PM4_PSP_图片中文化\全局返修版\成品\DATA.BIN` onto clean uncorrupted JP `NPJH50069` SPD bases (true `0x1C=0x40` offsets, `alloc_px = img_bs - 16 - img_doff`, 256-color `FASTOCTREE` RGBA quantization, native PSP `0..128` alpha via `(a+1)//2`) + localized `PSP_GAME/PIC0.PNG` (10,025 B in place at LBA 21216).
- **Verification**:
  - Output ISO SHA-256: `56e2efe81f1e30a08a067ae376f52c28dfe61858193b25277d898a7cd3b0f7b5` (806,748,160 B, unchanged size).
  - Static & round-trip audit (`verify_v122_package.py`): ISO9660 LBAs/hashes, EBOOT disassembly/relocs, all 57 SPDs (`alpha <= 128`, max visible RGB MAE `4.50/255`), and all 47,789 text slots + 100% `F.PGF` coverage (0 missing) PASSED.
  - Isolated 1× PPSSPP v1.20.4 SoftwareRenderer (480×272 VRAM) cold boot PASSED: `F.PGF` loaded (`fontHandle=0x089CF05C`, `ascender64=768`), title (`TMENU2`), confirm (`ENTRY4`/`ENTRY5`), Day 1 room HUD (`W_STAT1`/`W_NAME`/`W_DIALG`), 2/3-line dialogue, bottom-left punctuation, choices (`是/否`), and 6-char daughter name verified crisp with zero overlap.
  - Remaining: `ENTRY2A.SPD`, `ENTRY2B.SPD`, `W_CMD.SPD` were modified/corrupted in base `v119` and absent from `全局返修版\成品` (still show v119 shifted artifacts on name-entry bottom bar and right-side command buttons); physical PSP hardware and full story/ending playthrough remain untested.


## 2026-12-13 Final Package (`PM4_SC_v123_FINAL.iso`)
- **Final ISO**: `E:\Gemini\pm4-font-fix\v123-final\PM4_SC_v123_FINAL.iso` (806,748,160 B, SHA-256 `ac4ea8dc9812251588e9559d252c274c9e31bbd00d8601f12110b6054527d893`).
- **Complete Contents**:
  - **Text**: All 47,789 Simplified Chinese slots (GitHub `bbb5aedd` + 293 SC fixes, `♥`/`⁉`, verified `+0x54` EBOOT offsets).
  - **Font & EBOOT**: 1:1 13px WenQuanHei SC `F.PGF` (322,624 B @ LBA 12144, bottom-left baseline-aligned punctuation) + original-size `EBOOT.BIN` (1,324,880 B @ LBA 32, `sceFontOpenUserFile`, 1:1 `$s2=$s7=0x1000`, `min=0` + `mag=0`, `line_h=15`, `y_add=-2`).
  - **Images (ALL 60 SPDs + PIC0.PNG)**: 57 from `E:\Codex\QAQ\PM4_PSP_图片中文化\全局返修版\成品\DATA.BIN` + 3 from `E:\Codex\QAQ\PM4_PSP_图片中文化\追加三张\成品` (`ENTRY2A.png`, `ENTRY2B.png`, `W_CMD.png`) built onto clean JP `NPJH50069` SPD bases (`0x1C=0x40`, `0..128` PSP alpha) + `PSP_GAME/PIC0.PNG` (LBA 21216). Zero `v119` corrupted SPDs remaining.
  - **Videos (OP.SFD & AD.SFD only; ED.SFD untouched)**: Repacked `OP.mp4` (7,263 frames) -> `OP.SFD` (34,777,088 B, SHA-256 `6e4f1cbcd2b15b64...`) and `AD.mp4` + `AD.ass` (3,358 frames, burned with `方正准圆_GB18030.ttf`) -> `AD.SFD` (16,078,848 B, SHA-256 `6c6be883a55ae506...`) using PSP hardware-compliant H.264 `Main@L2.1` (`bframes=0`, `ref=1`, `weightp=0`, `cabac=1`, `aud=1`, `nal-hrd=vbr`, dynamic SPS HRD `dpb_output_delay=2`) + Sony PSMF0014 `0xBF` frame tables with original ATRAC3+ audio packs untouched.
- **Verification**:
  - Static & round-trip audit (`verify_v123_final.py`): PASSED 100% (ISO9660, EBOOT, all 60 SPDs `alpha<=128` max RGB MAE `4.50/255`, `OP.SFD`/`AD.SFD` exact match + `ED.SFD` untouched, 47,789 text slots + 100% `F.PGF` coverage).
  - `ffmpeg` strict decode on both repacked `OP.SFD` and `AD.SFD`: 0 errors, subtitle frames visually verified.
  - Partial 1× PPSSPP cold boot before user-requested stop verified `01_title.png`, `01b_entry2a.png` (`平假名 片假名 返回 确定` clean!), `02_confirm.png`. Full in-game video playback (`OP.SFD`/`AD.SFD`), `W_CMD` live screen, and physical PSP testing handed to user.


## 2026-12-13 v124 Final Fix (`PM4_SC_v124_FINAL.iso`)
- **Bugs Fixed from v123 User Testing**:
  1. **Video freeze root cause & fix**: `v123` kept original fixed A/V pack slots so video ran up to `+26.43s` (`OP.SFD`) and `+8.66s` (`AD.SFD`) ahead of audio, deadlocking `sceMpeg`'s ringbuffer; plus PES PTS marker was `0x21` instead of `0x31`. Rebuilt both via `repack_op_ad_v3.py` with **true dynamic PTS-sorted A/V interleave**, exact 50-frame IDR-aligned `0xBB+0xBF` tables, Sony P-STD `0x81,0xC1,0x0D,...,0x1E,0x60,0xFB`, and `0x31` PTS markers. Result: `OP.SFD` `V-A=[-1.17s, +0.64s]` (7,263 frames, 0 ffmpeg errors), `AD.SFD` `V-A=[-1.16s, +0.64s]` (3,358 frames, 0 ffmpeg errors). Verified **BOTH `AD.SFD` (MAE=237.0) and `OP.SFD` (10s→30s MAE=99.9, 30s→50s MAE=85.3)** playing smoothly in isolated 1× PPSSPP **with Sound=True**.
  2. **Missing/Traditional/Off-center dialog (`確定要回到_題_面？`)**: Located in previously untracked `PRIME4.G2M` (`0x2422..0x2520`, 10 system strings including untranslated JP `既にセーブデータがあります。`). Converted all 10 to Simplified Chinese & centered (`'　　确定要回到标题画面？　'` etc.), 100% covered in `F.PGF`.
  3. **Global TC sweep (Windows `LCMapStringEx` zh-CN)**: Fixed all 53 remaining Traditional `著`→`着` (150 slot occurrences + `沈著脸`→`沉着脸`, preserving valid SC `名声卓著`/`著名`), restored clean `PM4IMG.TXT`, and updated `PARAM.SFO` `TITLE` to `美少女梦工厂4 携带版`.
- **Output ISO**: `E:\Gemini\pm4-font-fix\v124-final\PM4_SC_v124_FINAL.iso` (806,748,160 B, SHA-256 `d7d144887d28d081a35d8050b191587f62991791c275c87ed0162137e753a07d`). Static audit (`verify_v124_static.py`) PASSED 100%.


## 2026-12-13 v125 Final Fix (`PM4_SC_v125_FINAL.iso`)
- **Features & Bugs Fixed**:
  1. **Chinese Name-Entry Keyboard (`ENTRY2A` 81 chars + `ENTRY2B` 82 chars = 163 unique PM4-themed Simplified Chinese chars)**:
     - Located exact 6×15 character tables in `EBOOT.BIN` at `elf_vaddr 0x1004A8` (`ENTRY2A`, file `0x1004FC`, row ptrs `0x100628`) and `0x100568` (`ENTRY2B`, file `0x1005BC`), preserving exact empty cells (`0x81 0x40`) for 100% cursor/backspace compatibility.
     - Curated 163 zero-duplicate PM4-appropriate Simplified Chinese characters (Page 1: 30 common Chinese surnames + 41 Western-fantasy noble surname/transliteration chars + 9 poetic chars + `·`; Page 2: 35 Western-fantasy princess name chars supporting `帕特丽夏`/`帕翠西亚`/`爱丽丝`/`艾莉丝`/`露娜`/`芙蕾雅`/`塞蕾娜` etc. + 47 poetic Chinese/anime daughter name chars) and exported exact 1-to-1 artist mapping tables (`起名键盘字表对照_ENTRY2A_ENTRY2B.md` / `.tsv`).
     - Global impact audit verified: name-entry handler (`0x027870` & `0x027E94`) copies raw 2-byte codes with zero kana-range validation; `$Name1`/`$Name2` (`0x0293F4`/`0x02945C`, HUD, Battle `0x024B8C`, in-game Save/Load list `0x034AD0`, G2 scripts) have zero hardcoded kana checks; PSP OS `sceUtilitySavedata` (`0x0A5420`) writes only static strings via `0xAABB0` -> `0xAA6C8` (supports `0xEB..0xEF`) -> `0xB1D18` -> UTF-8 (valid UTF-8 for `PARAM.SFO`), while daughter/father names stay in `PM4DATA.BIN` rendered by PM4's own `F.PGF` font engine.
  2. **Global Choice-Option & Menu True-Centering Fix (1,015 `op=2` slots)**:
     - Root cause: legacy `v119` padded shorter `op=2` choice/menu strings on the left with ASCII spaces (`'  是'`, `'    否'`, `'      选项'`, `'    回标题'`, `'        文雅地养育'`), while G2 string reader `0x0515F8` called `jal 0x18F14` (`std::string::assign(ptr, fixed_len)`).
     - Patched `EBOOT.BIN 0x0515F8` (`0x0C0063C5` -> `0x0C0063E1`, `jal 0x18F84` = `std::string::assign(c_str)` via `strlen`, preserving native `R_MIPS_26` reloc at `0x11F52C`), stripped leading/trailing ASCII spaces from all 1,015 affected `op=2` slots (0 JP `op=2` strings ever had spaces), and NUL-padded all G2 `op=1`/`op=2` payloads (`crypt(data.ljust(n, b'\x00'))`).
  3. **Shop/Restaurant/Inventory Missing Glyphs Fixed (`ITEM_NAM.TXT` & `ITEM_MSG.TXT`)**:
     - Root cause: `rofs_files.json` (1,314 files) omitted 6 files from the full 1,320-file `DATA.BIN` CVM tree, including `ITEM_NAM.TXT` (`0x00254800`, 979 B) and `ITEM_MSG.TXT` (`0x00253800`, 3,215 B), leaving all 89 items in `v119` Traditional Chinese (`蛋餅`/`點心`/`〔西點〕`/`疲勞` -> `蛋_`/`_心`/`〔西_〕`/`疲_`).
     - Localized all 89 item names & 89 descriptions to 100% Simplified Chinese (fixing `蛋糕`/`点心`/`全餐`/`祈祷`/`常服`/`连衣裙` etc.) at exact original byte sizes (`979 B` / `3,215 B`), verified 0 TC diffs via `LCMapStringEx` zh-CN.
  4. **Rebuilt `F.PGF` (`E:\Gemini\pm4-font-fix\v125-final\F.PGF`)**: 325,960 B (318.3 KB), 3,524 glyphs (added all 40 new name-grid glyphs + item glyphs + `〔〕` kerning), 0 missing across all 2,484 unique chars (spare JIS `767/935`).
- **Output ISO**: `E:\Gemini\pm4-font-fix\v125-final\PM4_SC_v125_FINAL.iso` (806,748,160 B, SHA-256 `aea588c38a0f01d0367c3ea04aca0cd2ed292473805d84d93ee538b1878f95c6`).
- **Verification**:
  - Static audit (`verify_v125_static.py`) + Windows `LCMapStringEx` zh-CN check: PASSED 100% (0 missing glyphs, 0 TC diffs, 4,836 `ROOM.G2 op=2` slots 0 spaces, 163 name-grid cells + 180 item lines + savedata strings round-trip verified).
  - Live 1× PPSSPP SoftwareRenderer E2E verification (`verify_v125_live.py` + `verify_v125_full_e2e.py`): verified Chinese input from Page 1 (`白兰`/`沈亚`) & Page 2 (`艾莉爱芙蕾`/`莉爱雪`), `ENTRY4` confirm, `OP.SFD` subtitle playback, Day 1 Room top-right HUD (`莉爱雪`/`沈亚`), and pixel-perfect vertical centering on BOTH `是 / 否` (`04_yesno_centered.png`) and the 4-option nurture box (`不勉强女儿 / 快乐地养育 / 文雅地养育 / 让女儿减肥`, `06_system_menu_centered.png`).
  - Pending: artist-edited `ENTRY2A.png` & `ENTRY2B.png` to be repacked once returned by user; live restaurant/save-menu screenshot and real PSP hardware test left for final verification.
