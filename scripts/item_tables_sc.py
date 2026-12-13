# -*- coding: utf-8 -*-
"""Shared data tables for PM4_SC_v125_FINAL:
  1. 163-character Simplified Chinese Name-Entry Grid (ENTRY2A 81 chars + ENTRY2B 82 chars)
  2. All 90 lines of Simplified Chinese ITEM_NAM.TXT & ITEM_MSG.TXT (exact JP line lengths!)
"""

# Original ENTRY2A (Hiragana, 6x15, 81 active + 9 empty)
ORIG_PAGE1 = [
    list("あかさたなはまやらわがざだばぱ"),
    list("いきしちにひみゆりをぎじぢびぴ"),
    list("うくすつぬふむよるんぐずづぶぷ"),
    ["え","け","せ","て","ね","へ","め",None,"れ",None,"げ","ぜ","で","べ","ぺ"],
    ["お","こ","そ","と","の","ほ","も",None,"ろ",None,"ご","ぞ","ど","ぼ","ぽ"],
    ["ぁ","ぃ","ぅ","ぇ","ぉ","っ","ゃ","ゅ","ょ",None,"ー",None,None,None,None],
]

# Original ENTRY2B (Katakana, 6x15, 82 active + 8 empty)
ORIG_PAGE2 = [
    list("アカサタナハマヤラワガザダバパ"),
    list("イキシチニヒミユリヲギジヂビピ"),
    list("ウクスツヌフムヨルングズヅブプ"),
    ["エ","ケ","セ","テ","ネ","ヘ","メ",None,"レ",None,"ゲ","ゼ","デ","ベ","ペ"],
    ["オ","コ","ソ","ト","ノ","ホ","モ",None,"ロ","ヴ","ゴ","ゾ","ド","ボ","ポ"],
    ["ァ","ィ","ゥ","ェ","ォ","ッ","ャ","ュ","ョ",None,"ー",None,None,None,None],
]

# New Simplified Chinese Page 1 (ENTRY2A, 81 active + 9 empty)
# Left cols 0-5 (rows 0-4): 30 common Chinese surnames (incl. compound surnames)
# Right cols 6-14 (rows 0-4): 41 European-fantasy noble surname / transliteration chars
# Bottom row 5: 9 fantasy surname chars + middle dot '·'
NEW_PAGE1 = [
    list("王李张刘陈杨容欧亚安洛卡诺斯特"),
    list("赵黄周吴徐孙尔德兰莱维恩塞迪利"),
    list("林何郭罗宋唐克雷曼森拉巴瓦格威"),
    ["沈","顾","陆","苏","叶","萧","奥",None,"蒙",None,"伯","伦","弗","沃","休"],
    ["白","秦","江","程","谢","慕","布",None,"梅",None,"冯","范","霍","赫","莫"],
    ["风","云","霜","金","银","苍","岚","渊","煌",None,"·",None,None,None,None],
]

# New Simplified Chinese Page 2 (ENTRY2B, 82 active + 8 empty)
# Left cols 0-6 (rows 0-4): 35 Western-fantasy princess/daughter name chars (supports 帕特丽夏/帕翠西亚/爱丽丝/艾莉丝/露娜/芙蕾雅/塞蕾娜/维多利亚/凯瑟琳/夏洛特/伊莎贝拉/玛格丽特/索菲亚/菲奥娜 etc.)
# Right cols 7-14 (rows 0-4): 37 poetic Chinese/anime daughter name chars
# Bottom row 5: 10 popular girl-name / cute prefix & suffix chars
NEW_PAGE2 = [
    list("帕丽夏艾莉爱丝雪樱月星梦瑶晴欣"),
    list("露娜菲芙蕾雅琳柔璃羽音彩铃美优"),
    list("莎薇伊贝玛凯妮灵晓晨曦诗韵影心"),
    ["蒂","米","琪","娅","莲","希","洁",None,"语",None,"蝶","华","晶","霞","宁"],
    ["黛","茜","翠","索","尤","瑟","琉",None,"妍","婉","莹","恬","汐","涵","静"],
    ["花","雨","冰","紫","小","可","舞","惠","儿",None,"子",None,None,None,None],
]

# All 90 lines of Simplified Chinese ITEM_NAM.TXT (index 0..89; line 0 is empty)
ITEM_NAM_SC = [
    "",
    "模拟刀",
    "铁之长剑",
    "秘银之剑",
    "东方单刃剑",
    "见习之杖",
    "水晶之杖",
    "秘银之杖",
    "皮之铠",
    "铁之铠",
    "秘银之铠",
    "丝绸之铠",
    "抗魔之法衣",
    "油画套装",
    "舞鞋",
    "人偶",
    "诗集",
    "书籍",
    "茶杯",
    "化妆道具",
    "高跟鞋",
    "裁缝道具",
    "法律书",
    "磨亮之镜",
    "力量护腕",
    "手巾",
    "袜子",
    "茶杯",
    "钢笔",
    "剑柄饰品",
    "斗篷",
    "短剑",
    "花束",
    "音乐盒",
    "捶背券",
    "助手券",
    "微笑",
    "妖精之蜜",
    "智慧之果",
    "荣耀之果",
    "秩序之种",
    "高贵泉水",
    "温柔玉露",
    "艺术糖浆",
    "魅惑香水",
    "清纯嫩叶",
    "武神之香",
    "天帝之香",
    "妖精之泪",
    "超神水",
    "魔界清水",
    "禁断之果",
    "猫眼石",
    "古老香炉",
    "神圣雕像",
    "精灵戒指",
    "恶魔项链",
    "倾国长袍",
    "常服",
    "夏装",
    "冬装",
    "洋装",
    "丝绸洋装",
    "豪华洋装",
    "武术服",
    "魔术师礼服",
    "女仆装",
    "皮衣套装",
    "修道服",
    "不良装扮",
    "睡衣",
    "婚纱",
    "无袖上衣",
    "连衣裙",
    "工作服",
    "女武神之剑",
    "魔神之斧",
    "传说工具",
    "玻璃鞋",
    "圣女项链",
    "传说之鞭",
    "妖精之环",
    "龙之洋装",
    "魔姬洋装",
    "圣水",
    "蛋糕",
    "点心",
    "全餐",
    "祈祷",
    "捐款",
]

# All 90 lines of Simplified Chinese ITEM_MSG.TXT (index 0..89; line 0 is empty; literal '\n' is two chars \ and n!)
ITEM_MSG_SC = [
    "",
    r"〔模拟刀〕\n攻击等级１",
    r"〔铁之长剑〕\n攻击等级２",
    r"〔秘银之剑〕\n攻击等级３",
    r"〔东方单刃剑〕\n攻击等级４",
    r"〔见习之杖〕\n魔法攻击等级１",
    r"〔水晶之杖〕\n魔法攻击等级２",
    r"〔秘银之杖〕\n魔法攻击等级４",
    r"〔皮之铠〕\n防御等级１・魔法防御等级１",
    r"〔铁之铠〕\n防御等级２・魔法防御等级２",
    r"〔秘银之铠〕\n防御等级３・魔法防御等级３",
    r"〔丝绸之铠〕\n防御等级４・魔法防御等级４",
    r"〔抗魔之法衣〕\n防御等级５・魔法防御等级５",
    r"〔油画套装〕\n有助于绘画进步的油画套装",
    r"〔舞鞋〕\n练习舞蹈用的舞鞋",
    r"〔人偶〕\n感受性＋５・疲劳－５",
    r"〔诗集〕\n感受性＋５",
    r"〔书籍〕\n智力＋８",
    r"〔茶杯〕\n气质＋１０",
    r"〔化妆道具〕\n魅力＋５",
    r"〔高跟鞋〕\n气质＋５",
    r"〔裁缝道具〕\n性情＋５",
    r"〔法律书〕\n道德＋５",
    r"〔磨亮之镜〕\n自尊＋５",
    r"〔力量护腕〕\n体力＋５",
    r"〔手巾〕\n性情＋１～５",
    r"〔袜子〕\n感受性＋１～５",
    r"〔茶杯〕\n气质＋１～５",
    r"〔钢笔〕\n智力＋３・气质＋３",
    r"〔剑柄饰品〕\n体力＋３・气质＋２",
    r"〔斗篷〕\n气质＋１～８",
    r"〔短剑〕\n武术能力＋５～１０",
    r"〔花束〕\n魅力＋１０",
    r"〔音乐盒〕\n感受性＋１５",
    r"〔捶背券〕\n信赖度＋１０",
    r"〔助手券〕\n信赖度＋５・性情＋５",
    r"〔微笑〕\n道德＋５・信赖度＋１",
    r"〔妖精之蜜〕\n体力＋５",
    r"〔智慧之果〕\n智力＋５",
    r"〔荣耀之果〕\n自尊＋５",
    r"〔秩序之种〕\n道德＋５",
    r"〔高贵泉水〕\n气质＋５",
    r"〔温柔玉露〕\n性情＋５",
    r"〔艺术糖浆〕\n感受性＋５",
    r"〔魅惑香水〕\n魅力＋５",
    r"〔清纯嫩叶〕\n因业－５",
    r"〔武神之香〕\n武术能力＋５",
    r"〔天帝之香〕\n魔术能力＋５",
    r"〔妖精之泪〕\n据说能驱退魔族之力\n疲劳度－２５",
    r"〔超神水〕\n全属性－５",
    r"〔魔界清水〕\n疲劳度－１５",
    r"〔禁断之果〕\n全属性＋５",
    r"〔猫眼石〕\n如猫眼般美丽的石头",
    r"〔古老香炉〕\n每月疲劳度－５",
    r"〔神圣雕像〕\n每月疲劳度－５・因业＋１",
    r"〔精灵戒指〕\n气质＋１０",
    r"〔恶魔项链〕\n气质－１０・魅力＋３０\n魔术能力＋１０",
    r"〔倾国长袍〕\n魅力＋１６０",
    r"〔常服〕\n中意的常服",
    r"〔夏装〕\n炎热时穿来舒适的夏装\n酷暑时的必需品",
    r"〔冬装〕\n不畏寒冷的冬装\n寒流来袭也能抵御",
    r"〔洋装〕\n气质＋１５",
    r"〔丝绸洋装〕\n气质＋４０",
    r"〔豪华洋装〕\n气质＋３０・魅力＋３０",
    r"〔武术服〕\n魅力－５・武术能力＋１０",
    r"〔魔术师礼服〕\n魅力－５・魔术能力＋１０",
    r"〔女仆装〕\n气质＋３０・魅力＋２０",
    r"〔皮衣套装〕\n气质－２０・魅力＋５０",
    r"〔修道服〕\n道德＋２０",
    r"〔不良装扮〕\n「不良装扮」",
    r"〔睡衣〕\n「睡衣」",
    r"〔婚纱〕\n「婚纱」",
    r"〔无袖上衣〕\n魅力＋１０・气质＋１０",
    r"〔连衣裙〕\n气质＋２５・感受性＋１０",
    r"〔工作服〕\n气质－２０・魅力＋５０",
    r"〔女武神之剑〕\n攻击等级６・防御等级＋２",
    r"〔魔神之斧〕\n攻击等级５・防御等级＋１",
    r"〔传说工具〕\n非常昂贵的工艺品道具\n能提升艺术成果",
    r"〔玻璃鞋〕\n成为全场焦点的舞鞋\n能提升舞蹈成绩",
    r"〔圣女项链〕\n神圣的项链・气质＋２０",
    r"〔传说之鞭〕\n攻击等级４・魔法攻击等级３\n防御等级＋１・魔法防御等级＋１",
    r"〔妖精之环〕\n据说能驱退魔族之力\n感受性＋１０",
    r"〔龙之洋装〕\n魅力＋２８",
    r"〔魔姬洋装〕\n魅力＋４５・道德－１００",
    r"〔圣水〕\n据说能驱退魔族之力\n道德＋５",
    r"〔蛋糕〕\n疲劳－５０",
    r"〔点心〕\n疲劳－１０",
    r"〔全餐〕\n疲劳－１００",
    r"〔祈祷〕\n向神明献上祈祷",
    r"〔捐款〕\n因业－１０",
]

def all_extra_chars():
    s = set()
    for row in NEW_PAGE1 + NEW_PAGE2:
        for ch in row:
            if ch is not None:
                s.add(ch)
    for line in ITEM_NAM_SC + ITEM_MSG_SC:
        s.update(line)
    return s

if __name__ == '__main__':
    assert len(ITEM_NAM_SC) == 90 and len(ITEM_MSG_SC) == 90
    p1 = [c for r in NEW_PAGE1 for c in r if c is not None]
    p2 = [c for r in NEW_PAGE2 for c in r if c is not None]
    assert len(p1) == 81 and len(p2) == 82 and len(set(p1 + p2)) == 163
    print(f"OK: 163 unique name-grid chars, 90+90 item lines, {len(all_extra_chars())} total unique extra chars.")
