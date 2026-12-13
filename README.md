# Princess Maker 4 Portable（PSP / ULJM05169）简体中文汉化工程与全量对照库

本仓库收录《美少女梦工厂4 携带版》（PSP，原版日文 `NPJH50069` / `ULJM05169`）的全量原版日文对照 JSON（中文留空）、当前 `v125` 简体中文最终译文、起名键盘修图对照表及全部 PSP 1× 原生实机工程构建脚本。

## 目录结构

| 路径 | 说明 |
| --- | --- |
| `exports/pm4_jp_full_bilingual_blank_dedup.json` | **原版日文全量中日对照（去重，中文留空）**：11,378 条独立译文单元（含 G2 剧情/选项 + EBOOT + PRIME4.G2M + ITEM_NAM + ITEM_MSG） |
| `exports/pm4_jp_full_bilingual_blank_all_slots.json` | **原版日文全量中日对照（全物理槽位，中文留空）**：47,977 处精确偏移与字节预算映射 |
| `exports/pm4_name_grid_jp_blank.json` | 起名键盘两页 163 格原版假名对照（中文留空） |
| `translations/pm4_v125_sc_bilingual_dedup.json` | `v125` 简体中文最终译文（去重 11,378 条，0 繁中残留、0 缺字、0 `op=2` 前导空格） |
| `translations/pm4_v125_sc_bilingual_all_slots.json` | `v125` 简体中文最终译文（全 47,977 物理槽位） |
| `translations/pm4_name_grid_v125_sc.json` | `v125` 简体中文 163 字起名键盘码表 |
| `translations/起名键盘字表对照_ENTRY2A_ENTRY2B.md` / `.tsv` | `ENTRY2A.png` / `ENTRY2B.png` 1 对 1 修图对照表 |
| `translations/edits.json` / `extra.json` | 简体校对增量修订表 |
| `scripts/export_jp_and_v125_json.py` | 从原版日文 ISO 导出全量留空 JSON 与 v125 译文 JSON |
| `scripts/build_sc_pgf_v125.py` (+ `build_sc_pgf.py`, `inspect_pgf.py`, `subset_pgf.py`) | 1× 原生 13px 点阵简体中文 `F.PGF` 字库构建脚本 |
| `scripts/item_tables_sc.py` | 起名键盘 163 字与 `ITEM_NAM.TXT` / `ITEM_MSG.TXT` 180 行简体定义 |
| `scripts/build_pm4_v125_final.py` | `PM4_SC_v125_FINAL.iso` 一键回封脚本（文本/字库/EBOOT 渲染、居中、起名补丁/60 SPD/PIC0/视频） |
| `scripts/repack_op_ad_v3.py` | `OP.SFD` / `AD.SFD` 硬件合规 H.264 + 动态 PTS 交织 PSMF 视频回封脚本 |
| `scripts/verify_v125_static.py` | 镜像静态一致性、字库覆盖率与居中/码表全量校验脚本 |
| `docs/MEMORY.md` / `docs/PM4_SC_v125_FINAL.json` | 工程排障记录与 `v125` 产物校验清单 |

## 全量文本覆盖统计（对照原版日文 `NPJH50069`）

| 来源文件 | 独立条目（去重） | 物理槽位 | 说明 |
| --- | ---: | ---: | --- |
| `DEVTEST.G2` / `PRIME4.G2` / `ROOM.G2` / `TEST.G2` | 11,108 | 47,707 | `op=1` 剧情正文 + `op=2` 选项/人名/UI |
| `EBOOT.BIN` | 82 | 82 | 系统报错与存档提示字符串 |
| `PRIME4.G2M` | 10 | 10 | 系统确认框（回标题/保存/读取/覆盖等） |
| `ITEM_NAM.TXT` | 89 | 89 | 商店/餐厅/背包道具名 |
| `ITEM_MSG.TXT` | 89 | 89 | 商店/餐厅/背包道具说明 |
| **合计（不含起名键盘）** | **11,378** | **47,977** | 另附起名键盘 `ENTRY2A`/`ENTRY2B` 163 格独立对照 |
