"""梅花易数时间卦（年月日时起卦法）。

起卦口径（标准法）：
- 上卦 = (农历年支数 + 农历月 + 农历日) % 8，余0作8
- 下卦 = (农历年支数 + 农历月 + 农历日 + 时辰数) % 8，余0作8
- 动爻 = (农历年支数 + 农历月 + 农历日 + 时辰数) % 6，余0作6
- 年支数/时辰数：子=1 丑=2 … 亥=12
- 先天八卦数：乾1 兑2 离3 震4 巽5 坎6 艮7 坤8
"""

BRANCH_NUM = {b: i + 1 for i, b in enumerate("子丑寅卯辰巳午未申酉戌亥")}
TRIGRAMS = ["乾", "兑", "离", "震", "巽", "坎", "艮", "坤"]  # 先天数 1-8
TRIGRAM_LINES = {  # 爻自下而上，1=阳 0=阴
    "乾": (1, 1, 1), "兑": (1, 1, 0), "离": (1, 0, 1), "震": (1, 0, 0),
    "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0),
}
LINES_TRIGRAM = {v: k for k, v in TRIGRAM_LINES.items()}
TRIGRAM_ELEMENT = {"乾": "金", "兑": "金", "离": "火", "震": "木",
                   "巽": "木", "坎": "水", "艮": "土", "坤": "土"}

HEXAGRAM_NAMES = {  # (上卦, 下卦) -> 卦名
    ("乾", "乾"): "乾为天", ("乾", "兑"): "天泽履", ("乾", "离"): "天火同人", ("乾", "震"): "天雷无妄",
    ("乾", "巽"): "天风姤", ("乾", "坎"): "天水讼", ("乾", "艮"): "天山遁", ("乾", "坤"): "天地否",
    ("兑", "乾"): "泽天夬", ("兑", "兑"): "兑为泽", ("兑", "离"): "泽火革", ("兑", "震"): "泽雷随",
    ("兑", "巽"): "泽风大过", ("兑", "坎"): "泽水困", ("兑", "艮"): "泽山咸", ("兑", "坤"): "泽地萃",
    ("离", "乾"): "火天大有", ("离", "兑"): "火泽睽", ("离", "离"): "离为火", ("离", "震"): "火雷噬嗑",
    ("离", "巽"): "火风鼎", ("离", "坎"): "火水未济", ("离", "艮"): "火山旅", ("离", "坤"): "火地晋",
    ("震", "乾"): "雷天大壮", ("震", "兑"): "雷泽归妹", ("震", "离"): "雷火丰", ("震", "震"): "震为雷",
    ("震", "巽"): "雷风恒", ("震", "坎"): "雷水解", ("震", "艮"): "雷山小过", ("震", "坤"): "雷地豫",
    ("巽", "乾"): "风天小畜", ("巽", "兑"): "风泽中孚", ("巽", "离"): "风火家人", ("巽", "震"): "风雷益",
    ("巽", "巽"): "巽为风", ("巽", "坎"): "风水涣", ("巽", "艮"): "风山渐", ("巽", "坤"): "风地观",
    ("坎", "乾"): "水天需", ("坎", "兑"): "水泽节", ("坎", "离"): "水火既济", ("坎", "震"): "水雷屯",
    ("坎", "巽"): "水风井", ("坎", "坎"): "坎为水", ("坎", "艮"): "水山蹇", ("坎", "坤"): "水地比",
    ("艮", "乾"): "山天大畜", ("艮", "兑"): "山泽损", ("艮", "离"): "山火贲", ("艮", "震"): "山雷颐",
    ("艮", "巽"): "山风蛊", ("艮", "坎"): "山水蒙", ("艮", "艮"): "艮为山", ("艮", "坤"): "山地剥",
    ("坤", "乾"): "地天泰", ("坤", "兑"): "地泽临", ("坤", "离"): "地火明夷", ("坤", "震"): "地雷复",
    ("坤", "巽"): "地风升", ("坤", "坎"): "地水师", ("坤", "艮"): "地山谦", ("坤", "坤"): "坤为地",
}


def _hexagram(upper: str, lower: str) -> dict:
    return {"name": HEXAGRAM_NAMES[(upper, lower)], "upper": upper, "lower": lower}


def time_hexagram(lunar_year_branch: str, lunar_month: int, lunar_day: int, hour_branch: str) -> dict:
    """按农历年月日时起卦，返回本卦/互卦/变卦/动爻/体用。"""
    y = BRANCH_NUM[lunar_year_branch]
    h = BRANCH_NUM[hour_branch]
    upper_n = (y + lunar_month + lunar_day) % 8 or 8
    lower_n = (y + lunar_month + lunar_day + h) % 8 or 8
    moving = (y + lunar_month + lunar_day + h) % 6 or 6

    upper, lower = TRIGRAMS[upper_n - 1], TRIGRAMS[lower_n - 1]

    # 六爻自下而上：1-3 为下卦，4-6 为上卦
    lines = list(TRIGRAM_LINES[lower] + TRIGRAM_LINES[upper])

    # 互卦：2-4 爻为下互，3-5 爻为上互
    hu_lower = LINES_TRIGRAM[tuple(lines[1:4])]
    hu_upper = LINES_TRIGRAM[tuple(lines[2:5])]

    # 变卦：动爻阴阳互变
    changed = lines.copy()
    changed[moving - 1] ^= 1
    bian_lower = LINES_TRIGRAM[tuple(changed[0:3])]
    bian_upper = LINES_TRIGRAM[tuple(changed[3:6])]

    # 体用：动爻所在卦为用，另一卦为体
    moving_in_upper = moving >= 4
    ti, yong = (lower, upper) if moving_in_upper else (upper, lower)

    return {
        "input": {"年支": lunar_year_branch, "农历月": lunar_month, "农历日": lunar_day, "时辰": hour_branch},
        "numbers": {"上卦数": upper_n, "下卦数": lower_n, "动爻": moving},
        "ben_gua": _hexagram(upper, lower),
        "hu_gua": _hexagram(hu_upper, hu_lower),
        "bian_gua": _hexagram(bian_upper, bian_lower),
        "moving_line": moving,
        "ti": {"trigram": ti, "element": TRIGRAM_ELEMENT[ti]},
        "yong": {"trigram": yong, "element": TRIGRAM_ELEMENT[yong]},
    }
