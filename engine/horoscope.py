"""限流盘：大限 / 流年 / 流月 / 流日 / 流时 + 叠宫 + 各层四化。

安星与限流定位用 iztro-py；各层四化一律用本地 sihua_table.json 按天干重新推导
（不用 iztro 的 mutagen 字段），保证文墨天机口径。
已抽查验证：1988-8-8 男 @2026 → 合成盘验证，
叠宫（戊寅=大田/年财 等12宫）与文墨盘面标记一致。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import iztro_py
from engine.iztro_adapter import normalize, TIME_INDEX, t, _palace_name
from engine.flying_hua import sihua_of_stem, HUA_TYPES

SCOPES = [("decadal", "大限"), ("yearly", "流年"), ("monthly", "流月"),
          ("daily", "流日"), ("hourly", "流时")]


def _scope_info(scope_obj, natal_palaces, chart):
    """单层限流信息：干支、叠宫映射、该层四化（本地表推导）。"""
    stem = t(scope_obj.heavenly_stem)
    branch = t(scope_obj.earthly_branch)

    # 叠宫：palace_names[i] = 本命第 i 宫被该层叠为什么宫
    overlay = {}
    for i, p in enumerate(natal_palaces):
        overlay[p["name"]] = _palace_name(scope_obj.palace_names[i])

    # 该层四化：天干 -> 星 -> 星所在本命宫
    star_loc = {}
    for p in chart["palaces"]:
        for s in p["major_stars"] + p["assist_stars"]:
            star_loc[s["name"]] = p["name"]
    sihua = {}
    for hua in HUA_TYPES:
        star = sihua_of_stem(stem)[hua]
        sihua[hua] = {"star": star, "natal_palace": star_loc.get(star)}

    # 该层命宫 = 叠宫映射里值为「命宫」的本命宫
    scope_life = next((k for k, v in overlay.items() if v == "命宫"), None)

    return {
        "ganzhi": stem + branch,
        "life_palace_overlay_on": scope_life,
        "overlay": overlay,
        "sihua": sihua,
    }


def build_horoscope(birth_date: str, birth_time_index, gender: str,
                    target_date: str, target_time_index=6) -> dict:
    """输入生辰 + 目标时刻，输出全层限流盘。

    time_index 兼容两种形态：int（0-12，12=晚子时）或时辰地支 str（旧接口）。
    """
    if isinstance(birth_time_index, str):
        birth_time_index = TIME_INDEX[birth_time_index]
    if isinstance(target_time_index, str):
        target_time_index = TIME_INDEX[target_time_index]
    a = iztro_py.by_solar(birth_date, birth_time_index, gender)
    chart = normalize(birth_date, birth_time_index, gender)
    h = a.horoscope(target_date, target_time_index)

    natal_palaces = chart["palaces"]
    branches = "子丑寅卯辰巳午未申酉戌亥"
    result = {
        "birth": {"date": birth_date, "hour": branches[birth_time_index % 12], "gender": gender},
        "target": {"date": target_date, "hour": branches[target_time_index % 12],
                   "lunar": h.lunar_date, "nominal_age": h.nominal_age},
        "scopes": {},
    }
    for attr, zh_name in SCOPES:
        result["scopes"][zh_name] = _scope_info(getattr(h, attr), natal_palaces, chart)

    # 当前大限年龄段（从本命宫大限区间反查）
    age = h.nominal_age
    for p in natal_palaces:
        lo, hi = p["decade"]
        if lo <= age <= hi:
            result["scopes"]["大限"]["age_range"] = [lo, hi]
            result["scopes"]["大限"]["natal_palace"] = p["name"]
            break
    return result


def horoscope_markdown(hs: dict) -> str:
    tgt = hs["target"]
    L = [f"# 限流盘 — 目标 {tgt['date']} {hs['target']['hour']}时（{tgt['lunar']}，虚岁{tgt['nominal_age']}）", ""]
    for name in ["大限", "流年", "流月", "流日", "流时"]:
        s = hs["scopes"][name]
        extra = f"，{s['age_range'][0]}~{s['age_range'][1]}虚岁" if name == "大限" and "age_range" in s else ""
        L.append(f"## {name}（{s['ganzhi']}{extra}）")
        L.append("")
        L.append(f"- {name}命宫叠本命：**{s['life_palace_overlay_on']}**")
        sihua = "；".join(
            f"化{hua}→{v['star']}" + (f"（本命{v['natal_palace']}）" if v["natal_palace"] else "（不在盘面）")
            for hua, v in s["sihua"].items())
        L.append(f"- {name}四化：{sihua}")
        if name in ("大限", "流年"):
            ov = "、".join(f"{k}={v}" for k, v in s["overlay"].items())
            L.append(f"- 叠宫：{ov}")
        L.append("")
    return "\n".join(L)
