"""八字四柱层：十神、藏干、五行分布、大运（含起运岁数）。

计算引擎 = lunar_python（节气/换月按立春/节气口径，业界标准做法）。
四柱结果与 iztro-py 交叉核对：不一致时在 warnings 中报告，不静默采用。

口径说明：
- 八字换年 = 立春；换月 = 节（与紫微的农历口径不同，两层各自独立）
- 晚子时（23:00-24:00）：lunar_python 默认日柱换日按 23:00（晚子时算次日）。
  iztro 晚子时日柱按当日。两家口径不同属已知派别差异，diff 时会暴露。
"""

from collections import Counter

from lunar_python import Solar

STEM_ELEMENT = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
                "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
BRANCH_ELEMENT = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
                  "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}


def build_bazi(solar_date: str, hhmm: str, gender: str,
               cross_check_pillars: list[str] | None = None) -> dict:
    """公历生辰 -> 八字结构化输出。

    cross_check_pillars: iztro 的四柱（如 ['戊辰','庚申','乙未','庚辰']），传入则做一致性核对。
    """
    y, m, d = (int(x) for x in solar_date.split("-"))
    hh, mm = (int(x) for x in hhmm.split(":"))
    ec = Solar.fromYmdHms(y, m, d, hh, mm, 0).getLunar().getEightChar()

    pillars = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
    labels = ["年柱", "月柱", "日柱", "时柱"]
    day_master = ec.getDay()[0]

    columns = []
    hide = [ec.getYearHideGan(), ec.getMonthHideGan(), ec.getDayHideGan(), ec.getTimeHideGan()]
    ss_gan = [ec.getYearShiShenGan(), ec.getMonthShiShenGan(), ec.getDayShiShenGan(), ec.getTimeShiShenGan()]
    ss_zhi = [ec.getYearShiShenZhi(), ec.getMonthShiShenZhi(), ec.getDayShiShenZhi(), ec.getTimeShiShenZhi()]
    nayin = [ec.getYearNaYin(), ec.getMonthNaYin(), ec.getDayNaYin(), ec.getTimeNaYin()]
    for i in range(4):
        columns.append({
            "label": labels[i],
            "ganzhi": pillars[i],
            "shishen_gan": ss_gan[i],
            "hidden_stems": list(hide[i]),
            "shishen_zhi": list(ss_zhi[i]),
            "nayin": nayin[i],
        })

    # 五行分布：天干 + 地支本气（藏干只列不计权，避免伪精确）
    counts = Counter()
    for gz in pillars:
        counts[STEM_ELEMENT[gz[0]]] += 1
        counts[BRANCH_ELEMENT[gz[1]]] += 1
    elements = {el: counts.get(el, 0) for el in ("金", "木", "水", "火", "土")}

    # 大运：lunar_python getYun(1=男, 0=女)，方向由阴阳年干+性别自动判定
    yun = ec.getYun(1 if gender == "男" else 0)
    start_solar = yun.getStartSolar().toYmd()
    dayun = []
    for dy in yun.getDaYun():
        if not dy.getGanZhi():
            continue  # 起运前的空段
        dayun.append({
            "ganzhi": dy.getGanZhi(),
            "start_age": dy.getStartAge(),
            "end_age": dy.getEndAge(),
            "shishen_gan": None,  # 下面统一补
        })
    # 大运天干十神（相对日主）
    for dy in dayun:
        dy["shishen_gan"] = _shishen(day_master, dy["ganzhi"][0])

    warnings = []
    if cross_check_pillars and pillars != list(cross_check_pillars):
        warnings.append(
            f"lunar_python 四柱 {' '.join(pillars)} 与 iztro 四柱 {' '.join(cross_check_pillars)} 不一致"
            "（常见于晚子时换日口径差异），请人工核对后采信其一。"
        )

    return {
        "day_master": day_master,
        "day_master_element": STEM_ELEMENT[day_master],
        "pillars": pillars,
        "columns": columns,
        "elements": elements,
        "qiyun": {
            "rule": f"{yun.getStartYear()}年{yun.getStartMonth()}月{yun.getStartDay()}日后起运",
            "start_solar_date": start_solar,
        },
        "dayun": dayun,
        "warnings": warnings,
        "_meta": {
            "engine": "lunar_python（节气口径）",
            "note": "八字换年=立春、换月=节，与紫微盘的农历口径各自独立；五行计数=天干+地支本气",
        },
    }


# ---- 十神推导（日主 vs 目标天干），用于大运干 ----
_STEM_YINYANG = {s: i % 2 == 0 for i, s in enumerate("甲乙丙丁戊己庚辛壬癸")}  # True=阳
_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def _shishen(day_master: str, other: str) -> str:
    de, oe = STEM_ELEMENT[day_master], STEM_ELEMENT[other]
    same_yy = _STEM_YINYANG[day_master] == _STEM_YINYANG[other]
    if de == oe:
        return "比肩" if same_yy else "劫财"
    if _SHENG[de] == oe:
        return "食神" if same_yy else "伤官"
    if _SHENG[oe] == de:
        return "偏印" if same_yy else "正印"
    if _KE[de] == oe:
        return "偏财" if same_yy else "正财"
    return "七杀" if same_yy else "正官"


def bazi_markdown(b: dict) -> str:
    L = [f"# 八字四柱 — 日主 {b['day_master']}（{b['day_master_element']}）", ""]
    header = "| | " + " | ".join(c["label"] for c in b["columns"]) + " |"
    L += [header, "|---|---|---|---|---|"]
    L.append("| 干支 | " + " | ".join(c["ganzhi"] for c in b["columns"]) + " |")
    L.append("| 十神(干) | " + " | ".join(c["shishen_gan"] for c in b["columns"]) + " |")
    L.append("| 藏干 | " + " | ".join("、".join(c["hidden_stems"]) for c in b["columns"]) + " |")
    L.append("| 十神(支) | " + " | ".join("、".join(c["shishen_zhi"]) for c in b["columns"]) + " |")
    L.append("| 纳音 | " + " | ".join(c["nayin"] for c in b["columns"]) + " |")
    L += ["", "## 五行分布（天干+地支本气）", ""]
    L.append("　".join(f"{el}×{n}" for el, n in b["elements"].items()))
    L += ["", f"## 大运（{b['qiyun']['rule']}，公历 {b['qiyun']['start_solar_date']} 起）", ""]
    L.append("| 虚岁 | 大运 | 干十神 |")
    L.append("|---|---|---|")
    for dy in b["dayun"]:
        L.append(f"| {dy['start_age']}~{dy['end_age']} | {dy['ganzhi']} | {dy['shishen_gan']} |")
    for w in b["warnings"]:
        L += ["", f"> ⚠️ {w}"]
    L += ["", f"> 注：{b['_meta']['note']}"]
    return "\n".join(L)


# ---- 用神 / 忌神（简化日主强弱判断） ----
# 只抓明显偏强或偏弱的盘，不追求学术完备；目的 = 行动建议层的安全守门。
_ALL_ELEMENTS = ("金", "木", "水", "火", "土")

_TABOO_MAPPING = {
    "水": ["忌多游泳或水上运动", "忌长期居住近水边", "忌长时间水中作业"],
    "火": ["忌高温环境长时间暴露", "忌火属性活动过度（如桑拿、汗蒸、烈日暴晒）"],
    "金": ["忌金属/刀具相关危险职业或活动"],
    "土": ["忌潮湿地下环境长期停留"],
    "木": [],  # 木为忌神时现实活动映射较少，留空
}

# 反向 _SHENG/_KE 查找：谁生我 / 谁克我
_REVERSE_SHENG = {v: k for k, v in _SHENG.items()}  # 火→木, 土→火, ...
_REVERSE_KE = {v: k for k, v in _KE.items()}        # 火→水, 金→火, ...


def _element_role(dm_element: str, el: str) -> str:
    """返回元素 el 对日主 dm_element 的角色：印星/比劫/食伤/财星/官杀。"""
    if el == dm_element:
        return "比劫"
    if _SHENG.get(el) == dm_element:
        return "印星"
    if _SHENG.get(dm_element) == el:
        return "食伤"
    if _KE.get(dm_element) == el:
        return "财星"
    if _KE.get(el) == dm_element:
        return "官杀"
    return "未知"  # 不应发生


def get_yongji(bazi: dict) -> dict:
    """从 build_bazi() 输出推导简化用神/忌神。

    返回 {"day_master_strength", "yong_shen", "ji_shen", "ji_mapping",
          "rationale", "warnings"}。若日主中和则 ji_shen/warnings 为空列表。
    """
    dm = bazi["day_master"]
    dm_el = bazi["day_master_element"]
    elements = bazi["elements"]
    pillars = bazi["pillars"]
    month_branch = pillars[1][1]  # 月支
    month_el = BRANCH_ELEMENT[month_branch]

    # 计算每个元素的角色
    role = {el: _element_role(dm_el, el) for el in _ALL_ELEMENTS}

    # 权重
    WEIGHTS = {"印星": 2.0, "比劫": 1.5, "食伤": 1.0, "财星": 1.5, "官杀": 2.0}

    support_score = 0.0
    oppose_score = 0.0
    for el in _ALL_ELEMENTS:
        r = role[el]
        count = elements.get(el, 0)
        w = WEIGHTS.get(r, 1.0)
        if r in ("印星", "比劫"):
            support_score += count * w
        else:
            oppose_score += count * w

    # 月令加权（月柱对日主强弱有决定性影响）
    month_role = role[month_el]
    MONTH_BONUS = 3.0
    if month_role in ("印星", "比劫"):
        support_score += MONTH_BONUS
    else:
        oppose_score += MONTH_BONUS

    # 判定强弱
    if support_score == 0 and oppose_score == 0:
        strength = "中"
    elif oppose_score > support_score * 1.5:
        strength = "弱"
    elif support_score > oppose_score * 1.5:
        strength = "强"
    else:
        strength = "中"

    # 确定用神/忌神元素
    yong_shen = []
    ji_shen = []
    if strength == "弱":
        ji_shen = [el for el in _ALL_ELEMENTS if role[el] in ("官杀", "财星") and elements.get(el, 0) > 0]
        yong_shen = [el for el in _ALL_ELEMENTS if role[el] in ("印星", "比劫")]
    elif strength == "强":
        ji_shen = [el for el in _ALL_ELEMENTS if role[el] in ("印星", "比劫") and elements.get(el, 0) > 0]
        yong_shen = [el for el in _ALL_ELEMENTS if role[el] in ("官杀", "财星", "食伤")]
    else:
        yong_shen = []
        ji_shen = []

    # 忌神现实映射
    ji_mapping = {}
    for el in ji_shen:
        mapping = _TABOO_MAPPING.get(el, [])
        if mapping:
            ji_mapping[el] = mapping

    # 理据文本
    element_summary = "、".join(f"{el}×{elements.get(el, 0)}" for el in _ALL_ELEMENTS if elements.get(el, 0) > 0)
    month_desc = f"生于{month_el}月"
    if month_role in ("印星", "比劫"):
        month_desc += "（得月令生扶）"
    else:
        month_desc += "（月令克泄）"
    role_summary = "；".join(
        f"{el}={role[el]}" for el in _ALL_ELEMENTS
    )
    if strength == "弱":
        rationale = (
            f"日主{dm}（{dm_el}），{month_desc}。"
            f"全局五行：{element_summary}。"
            f"各元素角色：{role_summary}。"
            f"生扶力量（印+比劫）={support_score:.1f}，克泄力量（官杀+财+食伤）={oppose_score:.1f}，身弱无疑。"
            f"用神：{'、'.join(yong_shen)}；忌神：{'、'.join(ji_shen)}。"
        )
    elif strength == "强":
        rationale = (
            f"日主{dm}（{dm_el}），{month_desc}。"
            f"全局五行：{element_summary}。"
            f"各元素角色：{role_summary}。"
            f"生扶力量（印+比劫）={support_score:.1f}，克泄力量（官杀+财+食伤）={oppose_score:.1f}，身强。"
            f"用神：{'、'.join(yong_shen)}；忌神：{'、'.join(ji_shen)}。"
        )
    else:
        rationale = (
            f"日主{dm}（{dm_el}），{month_desc}。"
            f"全局五行：{element_summary}。"
            f"生扶力量（印+比劫）={support_score:.1f}，克泄力量（官杀+财+食伤）={oppose_score:.1f}，日主中和，无明显偏颇。"
        )

    # 生成警告
    warnings = []
    if ji_shen:
        ji_names = "、".join(ji_shen)
        ji_roles = "、".join(f"{el}（{role[el]}）" for el in ji_shen)
        warnings.append(
            f"⚠️ 八字忌神为{ji_names}（{ji_roles}）。"
            f"涉及对应元素的运动、居住、饮食或职业建议时，请注意可能与八字忌神冲突。"
        )
        for el, items in ji_mapping.items():
            for item in items:
                warnings.append(f"  - {item}")

    return {
        "day_master_strength": strength,
        "yong_shen": yong_shen,
        "ji_shen": ji_shen,
        "ji_mapping": ji_mapping,
        "rationale": rationale,
        "warnings": warnings,
        "_meta": {
            "note": "简化日主强弱判断（月令加权+五行计数），只抓明显偏颇的盘，不替代专业八字分析。行动建议层安全守门用。",
        },
    }
