"""iztro-py 输出 -> 统一中文 chart schema（与 golden/expected_chart.json 同构）。

引擎层只信 iztro 的安星结果；自化、飞宫四化由 flying_hua.py 按文墨四化表另行推导，
不使用 iztro 自带的 mutagen 之外的四化逻辑（mutagen 仅生年四化，保留并用于 diff）。
"""

import iztro_py
from iztro_py.i18n.locales.zh_CN import translations


def _flatten(d, out):
    for k, v in d.items():
        if isinstance(v, dict):
            _flatten(v, out)
        elif isinstance(v, str):
            out[k] = v
    return out


ZH = _flatten(translations, {})


def t(key: str) -> str:
    return ZH.get(key, key)


TIME_INDEX = {  # 时辰地支 -> iztro time_index（0=早子时）
    "子": 0, "丑": 1, "寅": 2, "卯": 3, "辰": 4, "巳": 5,
    "午": 6, "未": 7, "申": 8, "酉": 9, "戌": 10, "亥": 11,
}


def hour_to_time_index(hour: int) -> int:
    """钟点 -> iztro time_index。23 点为晚子时（index 12），日柱按当日算。

    早子时(00:00-01:00)=0 与晚子时(23:00-24:00)=12 的日柱不同，
    不能用地支「子」统一表达，必须区分。
    """
    if hour == 23:
        return 12
    return ((hour + 1) // 2) % 12

# iztro 宫名与文墨宫名的差异映射（拍平翻译后仍不同的）
PALACE_ALIAS = {"仆役宫": "交友宫", "官禄宫": "官禄宫", "命宫": "命宫"}


def _palace_name(key: str) -> str:
    name = t(key)
    return PALACE_ALIAS.get(name, name)


def _star(s) -> dict:
    return {
        "name": t(s.name),
        "brightness": t(s.brightness) if s.brightness else None,
        "natal_hua": s.mutagen if s.mutagen else None,
    }


def normalize(solar_date: str, time_index: int, gender: str) -> dict:
    """排盘并输出统一 schema。solar_date 如 '1988-8-8'，time_index 0-12（12=晚子时）。"""
    a = iztro_py.by_solar(solar_date, time_index, gender)

    palaces = []
    for p in a.palaces:
        palaces.append({
            "name": _palace_name(p.name),
            "stem_branch": t(p.heavenly_stem) + t(p.earthly_branch),
            "is_body_palace": p.is_body_palace,
            "major_stars": [_star(s) for s in p.major_stars],
            "assist_stars": [_star(s) for s in p.minor_stars],
            "misc_stars": [t(s.name) for s in p.adjective_stars],
            "changsheng12": p.changsheng12,
            "boshi12": p.boshi12,
            "jiangqian12": p.jiangqian12,
            "suiqian12": p.suiqian12,
            "decade": list(p.decadal.range),
            "xiaoxian_ages": list(p.ages),
        })

    natal_sihua = {}
    for p in palaces:
        for s in p["major_stars"] + p["assist_stars"]:
            if s["natal_hua"]:
                natal_sihua[s["natal_hua"]] = {"star": s["name"], "palace": p["name"]}

    return {
        "basic": {
            "gender": a.gender,
            "solar_date": a.solar_date,
            "lunar_date": a.lunar_date,
            "four_pillars": a.chinese_date.split(),
            "time": a.time,
            "time_range": a.time_range,
            "five_element_bureau": a.five_elements_class,
            "life_master": t(a.soul),
            "body_master": t(a.body),
            "life_palace_branch": t(a.earthly_branch_of_soul_palace),
            "body_palace_branch": t(a.earthly_branch_of_body_palace),
        },
        "natal_sihua": natal_sihua,
        "palaces": palaces,
    }
