"""格局检测：本命盘 -> 命中的格局列表。

格局清单以操作者手上《紫微斗数》基础书第四章目录为纲（好格局 + 坏格局），
成格条件采用《紫微斗数全书》系公开通行定义；各派有分歧的条目在 school_note
里注明本实现口径。检测只用确定性盘面事实（星曜落宫、地支、亮度、生年四化、
夹宫、三方四正），不做任何模糊推断。

亮度条件使用 iztro 口径（与文墨庙旺表有已知差异），涉亮度的格局 confidence 由
规则层压为「低/中低」。
"""

from engine.flying_hua import san_fang_si_zheng, BRANCHES

SHA4 = {"擎羊", "陀罗", "火星", "铃星"}
SHA6 = SHA4 | {"地空", "地劫"}
MIAO_WANG = {"庙", "旺"}


def _index(chart: dict) -> dict:
    palaces = chart["palaces"]
    by_name = {p["name"]: p for p in palaces}
    by_branch = {p["stem_branch"][1]: p for p in palaces}
    star_loc, star_bright = {}, {}
    for p in palaces:
        for s in p["major_stars"] + p["assist_stars"]:
            star_loc[s["name"]] = p
            star_bright[s["name"]] = s.get("brightness")
    life = by_name["命宫"]
    lb = life["stem_branch"][1]
    i = BRANCHES.index(lb)
    neighbors = (by_branch[BRANCHES[(i - 1) % 12]], by_branch[BRANCHES[(i + 1) % 12]])
    sfsz = san_fang_si_zheng(palaces, "命宫")
    sfsz_names = [sfsz["本宫"], sfsz["对宫"], *sfsz["三合"]]
    sfsz_stars = set()
    for name in sfsz_names:
        p = by_name.get(name)
        if p:
            sfsz_stars.update(s["name"] for s in p["major_stars"] + p["assist_stars"])
    hua = {h: v["star"] for h, v in chart["natal_sihua"].items()}
    hua_palace = {h: v["palace"] for h, v in chart["natal_sihua"].items()}
    return {
        "palaces": palaces, "by_name": by_name, "by_branch": by_branch,
        "star_loc": star_loc, "star_bright": star_bright,
        "life": life, "life_branch": lb, "life_majors": [s["name"] for s in life["major_stars"]],
        "life_stars": {s["name"] for s in life["major_stars"] + life["assist_stars"]},
        "neighbors": neighbors, "sfsz_stars": sfsz_stars, "sfsz_names": sfsz_names,
        "hua": hua, "hua_palace": hua_palace,
    }


def _stars_of(p) -> set:
    return {s["name"] for s in p["major_stars"] + p["assist_stars"]}


def detect_patterns(chart: dict) -> list[dict]:
    """返回 [{pattern_id, name, kind, why, school_note?}]。"""
    ix = _index(chart)
    life, lb = ix["life"], ix["life_branch"]
    majors = set(ix["life_majors"])
    lstars = ix["life_stars"]
    sfsz = ix["sfsz_stars"]
    loc = ix["star_loc"]
    bright = ix["star_bright"]
    hua = ix["hua"]
    n1, n2 = ix["neighbors"]
    n1s, n2s = _stars_of(n1), _stars_of(n2)
    found: list[dict] = []

    def add(pid, name, kind, why, note=None):
        d = {"pattern_id": pid, "name": name, "kind": kind, "why": why}
        if note:
            d["school_note"] = note
        found.append(d)

    def star_branch(star):
        p = loc.get(star)
        return p["stem_branch"][1] if p else None

    def palace_name_of(star):
        p = loc.get(star)
        return p["name"] if p else None

    lu_seen = ("禄存" in sfsz) or (hua.get("禄") in sfsz)

    # ── 吉格 ──
    if "紫微" in majors and lb == "午":
        add("JG_JIXIANG_LIMING", "极向离明格", "吉", "紫微在午宫守命")
    if {"紫微", "天府"} <= majors:
        add("JG_ZIFU_TONGGONG", "紫府同宫格", "吉", f"紫微天府同守命宫（{lb}）")
    if "紫微" in majors and {"左辅", "右弼"} & sfsz:
        both = {"左辅", "右弼"} <= (sfsz | n1s | n2s)
        if both or {"左辅", "右弼"} <= sfsz:
            add("JG_FUBI_GONGZHU", "辅弼拱主格", "吉", "紫微守命，左辅右弼于三方四正拱照")
    fw = {palace_name_of("天府"), palace_name_of("天相")}
    if fw <= {"财帛宫", "官禄宫"} and None not in fw and len(fw) == 2:
        add("JG_FUXIANG_CHAOYUAN", "府相朝垣格", "吉", "天府天相分居财帛官禄朝命")
    if {"巨门", "天机"} <= majors and lb == "卯":
        add("JG_JUJI_TONGLIN", "巨机同临格", "吉", "巨门天机同守命于卯")
    if {"天机", "天梁"} <= majors and lb in "辰戌":
        add("JG_SHANYIN_CHAOGANG", "善荫朝纲格", "吉", f"机梁同守命于{lb}")
    if {"天机", "太阴", "天同", "天梁"} <= sfsz:
        add("JG_JIYUE_TONGLIANG", "机月同梁格", "吉", "命宫三方四正会齐机月同梁")
    if "太阳" in majors and lb == "午":
        add("JG_JINCAN_GUANGHUI", "金灿光辉格（日丽中天）", "吉", "太阳在午宫守命")
    if "太阳" in majors and lb == "卯":
        add("JG_RICHU_FUSANG", "日出扶桑格（日照雷门）", "吉", "太阳在卯宫守命")
    if {"太阳", "太阴"} <= majors and lb in "丑未":
        add("JG_RIYUE_TONGGONG", "日月同宫格", "吉", f"日月同守命于{lb}")
    if ({"太阳", "太阴"} <= sfsz and not ({"太阳", "太阴"} <= majors)
            and bright.get("太阳") in MIAO_WANG and bright.get("太阴") in MIAO_WANG):
        add("JG_RIYUE_BINGMING", "日月并明格", "吉", "庙旺之日月于命宫三方并照",
            note="并明格各派定义有出入，本实现取『日月俱庙旺会照命宫三方』口径，亮度为 iztro 口径")
    if not majors and lb == "未" and star_branch("太阳") == "卯" and star_branch("太阴") == "亥":
        add("JG_MINGZHU_CHUHAI", "明珠出海格", "吉", "未宫安命无正曜，日卯月亥拱照")
    tian = ix["by_name"].get("田宅宫")
    if tian and {"太阳", "太阴"} <= {s["name"] for s in tian["major_stars"]}:
        add("JG_RIYUE_ZHAOBI", "日月照壁格", "吉", "日月同守田宅宫，利不动产")
    if {"巨门", "太阳"} <= majors and lb in "寅申":
        add("JG_JURI_TONGGONG", "巨日同宫格", "吉", f"巨日同守命于{lb}（寅为正格）")
    if {"太阳", "天梁", "文昌"} <= sfsz and lu_seen:
        add("JG_YANGLIANG_CHANGLU", "阳梁昌禄格", "吉", "阳梁昌禄会于命宫三方四正")
    if {"武曲", "贪狼"} <= majors and lb in "丑未":
        add("JG_TANWU_TONGXING", "贪武同行格", "吉", f"武贪同守命于{lb}")
    if "武曲" in majors and bright.get("武曲") in MIAO_WANG:
        add("JG_JIANGXING_DEDI", "将星得地格", "吉", "武曲庙旺守命", note="亮度为 iztro 口径")
    if "天相" in majors:
        lu_stars = {"禄存", hua.get("禄")}
        if ("天梁" in n1s and lu_stars & n2s) or ("天梁" in n2s and lu_stars & n1s):
            add("JG_CAIYIN_JIAYIN", "财荫夹印格", "吉", "天相守命，一邻天梁（荫）一邻禄星相夹",
                note="夹宫成格条件各派细节不同，本实现取『两邻宫一见天梁、另一见禄存或化禄』")
    if "廉贞" in majors and lb in "寅申":
        add("JG_XIONGSU_CHAOYUAN", "雄宿朝元格", "吉", f"廉贞守命于{lb}")
    if majors == {"天府"} and bright.get("天府") in MIAO_WANG:
        add("JG_TIANFU_SHOUYUAN", "天府守垣格", "吉", "天府庙旺独守命宫", note="亮度为 iztro 口径")
    if "太阴" in majors and lb == "亥":
        add("JG_YUELANG_TIANMEN", "月朗天门格", "吉", "太阴在亥宫守命")
    if star_branch("太阴") == "子" and (lb == "子" or palace_name_of("太阴") == "田宅宫"):
        add("JG_YUESHENG_CANGHAI", "月生沧海格（水澄桂萼）", "吉", "太阴在子（守命或守田宅）")
    if {"火星", "贪狼"} <= lstars:
        add("JG_HUOTAN", "火贪格", "吉", "火星贪狼同守命宫，横发之兆")
    if {"铃星", "贪狼"} <= lstars:
        add("JG_LINGTAN", "铃贪格", "吉", "铃星贪狼同守命宫，横发之兆")
    if "巨门" in majors and lb in "子午":
        add("JG_SHIZHONG_YINYU", "石中隐玉格", "吉", f"巨门守命于{lb}")
    if "天马" in sfsz and lu_seen:
        add("JG_LUMA_JIAOCHI", "禄马交驰格", "吉", "禄星与天马会于命宫三方四正")
    if "天梁" in majors and lb == "午":
        add("JG_SHOUXING_RUMIAO", "寿星入庙格", "吉", "天梁在午宫守命")
    if "破军" in majors and lb in "子午":
        add("JG_YINGXING_RUMIAO", "英星入庙格", "吉", f"破军守命于{lb}")
    if "七杀" in majors and lb in "寅申子午":
        nm = "七杀朝斗格" if lb in "寅申" else "七杀仰斗格"
        add("JG_QISHA_CHAODOU", nm, "吉", f"七杀守命于{lb}")
    if {"文昌", "文曲"} <= lstars and lb in "丑未":
        add("JG_WENGUI_WENHUA", "文桂文华格", "吉", f"昌曲同守命于{lb}")
    elif {"文昌", "文曲"} <= sfsz:
        add("JG_WENXING_GONGMING", "文星拱命格", "吉", "文昌文曲拱照命宫三方四正")
    if {"左辅", "右弼"} <= lstars:
        add("JG_ZUOYOU_TONGGONG", "左右同宫格", "吉", "左辅右弼同守命宫")
    if ("文昌" in n1s and "文曲" in n2s) or ("文曲" in n1s and "文昌" in n2s):
        add("JG_CHANGQU_JIAMING", "昌曲夹命格", "吉", "文昌文曲夹命宫")
    if ("左辅" in n1s and "右弼" in n2s) or ("右弼" in n1s and "左辅" in n2s):
        add("JG_ZUOYOU_JIAMING", "左右夹命格", "吉", "左辅右弼夹命宫")
    _jia = lambda a, b: (a in n1s and b in n2s) or (b in n1s and a in n2s)
    if _jia("紫微", "天府"):
        add("JG_ZIFU_JIAMING", "紫府夹命格", "吉", "紫微天府夹命宫（六夹吉）")
    if _jia("天魁", "天钺"):
        add("JG_KUIYUE_JIAMING", "魁钺夹命格", "吉", "天魁天钺夹命宫（六夹吉）")
    if hua.get("权") and hua.get("禄") and _jia(hua["权"], hua["禄"]):
        add("JG_QUANLU_JIAMING", "权禄夹命格", "吉", "化权化禄夹命宫（六夹吉）")
    if _jia("太阳", "太阴"):
        add("JG_RIYUE_JIAMING", "日月夹命格", "吉", "太阳太阴夹命宫（六夹吉）")
    if _jia("火星", "铃星"):
        add("XG_HUOLING_JIAMING", "火铃夹命格", "凶", "火星铃星夹命宫（三夹凶）")
    if _jia("擎羊", "陀罗") and "禄存" not in lstars:
        add("XG_YANGTUO_JIAMING", "羊陀夹命格", "凶", "擎羊陀罗夹命宫（三夹凶；若命坐禄存带生年忌则为羊陀夹忌，另判）")
    if "禄存" in sfsz and hua.get("禄") in sfsz:
        add("JG_SHUANGLU_JIAOLIU", "双禄交流格（禄合鸳鸯）", "吉", "禄存与化禄俱会命宫三方四正")
    if hua.get("科") in lstars and hua.get("权") in sfsz:
        add("JG_JIADI_DENGYONG", "甲第登庸格", "吉", "化科守命、化权朝命，利考试功名")
    if hua.get("科") in lstars and hua.get("禄") in sfsz:
        add("JG_KEMING_HUILU", "科名会禄格", "吉", "化科守命、化禄来会")
    if "擎羊" in lstars and lb in "辰戌丑未":
        add("JG_QINGYANG_RUMIAO", "擎羊入庙格", "吉", f"擎羊守命于四墓地{lb}，化煞为权")
    kui_p, yue_p = palace_name_of("天魁"), palace_name_of("天钺")
    if {kui_p, yue_p} == {"命宫", "迁移宫"}:
        add("JG_ZUOGUI_XIANGGUI", "坐贵向贵格", "吉", "魁钺一坐命一守迁移，坐贵向贵")
    elif {"天魁", "天钺"} <= sfsz:
        add("JG_TIANYI_GONGMING", "天乙拱命格", "吉", "天魁天钺拱照命宫三方四正")
    if hua.get("权") in sfsz and (hua.get("禄") in sfsz or "禄存" in sfsz):
        add("JG_QUANLU_XUNFENG", "权禄巡逢格", "吉", "化权与禄星会于命宫三方四正")
    if all(hua.get(h) in sfsz for h in ("禄", "权", "科")):
        add("JG_SANQI_JIAHUI", "三奇嘉会格", "吉", "禄权科三奇俱会命宫三方四正")

    # ── 凶格 ──
    if {"紫微", "贪狼"} <= majors and lb in "卯酉":
        add("XG_JIJU_MAOYOU", "极居卯酉格", "凶", f"紫贪同守命于{lb}")
    if "天机" in majors and lb in "巳亥":
        add("XG_TIANJI_SIHAI", "天机巳亥格", "凶", f"天机守命于陷地{lb}")
    if {"巨门", "天机"} <= majors and lb == "酉":
        why = "巨机同守命于酉"
        if any(hua.get("忌") == s for s in majors):
            why += "，且逢生年忌"
        add("XG_JUJI_HUAYOU", "巨机化酉格", "凶", why)
    if star_branch("太阳") == "戌" and star_branch("太阴") == "辰" and lb in "辰戌":
        add("XG_RIYUE_FANBEI", "日月反背格", "凶", "太阳在戌、太阴在辰俱陷，命坐其一")
    if {"天同", "太阴"} <= majors and lb == "午" and (SHA4 & (lstars | sfsz)):
        add("XG_YUETONG_YUSHA", "月同遇煞格", "凶", "同阴守命于午（陷地）又逢煞")
    if "天梁" in majors and lb in "巳亥" and ("天马" in lstars or "天马" in sfsz):
        add("XG_LIANGMA_PIAODANG", "梁马飘荡格", "凶", f"天梁守命于{lb}逢天马，飘荡不定")
    if {"廉贞", "七杀"} <= majors:
        add("XG_ZHENSHA_TONGGONG", "贞杀同宫格", "凶", f"廉贞七杀同守命于{lb}")
    elif "廉贞" in majors and "七杀" in sfsz and len(SHA4 & sfsz) >= 2:
        add("XG_SHAGONG_LIANZHEN", "杀拱廉贞格", "凶", "廉贞守命，七杀与诸煞于三方拱冲",
            note="成格细节各派不同，本实现取『七杀会照且三方见二煞以上』")
    if {"廉贞", "天相"} <= majors and "擎羊" in lstars:
        add("XG_XINGQIU_JIAYIN", "刑囚夹印格", "凶", "廉贞天相守命逢擎羊（刑囚夹印）")
    if "巨门" in majors and len(SHA4 & (lstars | sfsz)) >= 2:
        add("XG_JUFENG_SISHA", "巨逢四煞格", "凶", "巨门守命，三方四正会二煞以上",
            note="古诀为四煞冲会，本实现取『会照羊陀火铃中两颗及以上』")
    if not majors:
        add("XG_MINGWU_ZHENGYAO", "命无正曜格", "凶", "命宫无主星，借对宫论，底盘不稳需后天补")
    if {"地空", "地劫"} & lstars:
        which = "、".join(sorted({"地空", "地劫"} & lstars))
        add("XG_MINGLI_FENGKONG", "命里逢空格", "凶", f"{which}坐命宫")
    if ("地空" in n1s and "地劫" in n2s) or ("地劫" in n1s and "地空" in n2s):
        add("XG_KONGJIE_JIAMING", "空劫夹命格", "凶", "地空地劫夹命宫")
    for wx in ("文昌", "文曲"):
        if wx in lstars and bright.get(wx) == "陷":
            add("XG_WENXING_SHIWEI", "文星失位格", "凶", f"{wx}落陷守命", note="亮度为 iztro 口径")
            break
    if "擎羊" in lstars and lb == "午":
        add("XG_MATOU_DAIJIAN", "马头带剑格", "凶", "擎羊守命于午（马头带剑，威镇边疆亦主刑伤）",
            note="此格吉凶两说：利武职开拓、防刑伤，本实现按书目归入坏格局并保留两面性")
    taohua = {"红鸾", "天喜", "天姚", "咸池"}
    if ({"贪狼", "廉贞"} & majors) and len(taohua & set(life.get("misc_stars", []))) >= 2:
        add("XG_TAOHUA_GUNLANG", "桃花滚浪格", "凶", "桃花主星守命又聚多颗桃花杂曜",
            note="成格条件各派不同，本实现取『贪狼或廉贞守命且命宫桃花杂曜两颗以上』")
    if "禄存" in lstars and hua.get("忌") in lstars:
        add("XG_YANGTUO_JIAJI", "羊陀夹忌格", "凶", "禄存与生年忌同守命宫，羊陀必夹")

    return found


def patterns_markdown(patterns: list[dict]) -> str:
    if not patterns:
        return "- 未检出书目清单内的格局"
    lines = []
    for p in patterns:
        note = f"（{p['school_note']}）" if p.get("school_note") else ""
        lines.append(f"- 【{p['kind']}】**{p['name']}**：{p['why']}{note}")
    return "\n".join(lines)
