"""飞宫四化 / 自化 / 三方四正 推导层。

引擎层（iztro-py）负责安星；本模块只做纯查表推导，
四化表以 engine/sihua_table.json（文墨天机口径）为唯一依据。

术语约定（与文墨文字盘符号一致）：
- 离心自化(↓)：本宫宫干使本宫内星曜化禄/权/科/忌
- 向心自化(↑)：对宫宫干使本宫内星曜化禄/权/科/忌
- 飞宫四化：以某宫为立极，取其宫干，四化星落在哪个宫
"""

import json
from pathlib import Path

_TABLE = json.loads(
    (Path(__file__).parent / "sihua_table.json").read_text(encoding="utf-8")
)["table"]

BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
HUA_TYPES = ["禄", "权", "科", "忌"]


def sihua_of_stem(stem: str) -> dict:
    """天干 -> {禄:星, 权:星, 科:星, 忌:星}"""
    return dict(_TABLE[stem])


def _opposite_branch(branch: str) -> str:
    return BRANCHES[(BRANCHES.index(branch) + 6) % 12]


def _star_index(palaces: list) -> dict:
    """星名 -> 所在宫（palaces 为归一化 schema 的宫位列表）"""
    idx = {}
    for p in palaces:
        for s in p["major_stars"] + p.get("assist_stars", []):
            idx[s["name"]] = p
    return idx


def fly_from_palace(palaces: list, source_palace_name: str, stem: str | None = None) -> list:
    """以某宫立极飞四化。

    返回 [{hua, star, target_palace, opposite_palace, found}]；
    四化星不在盘面主辅星中时 found=False（如左辅右弼文昌文曲未安或表外星）。
    stem 不传则用该宫宫干。
    """
    source = next(p for p in palaces if p["name"] == source_palace_name)
    stem = stem or source["stem_branch"][0]
    stars = _star_index(palaces)
    result = []
    for hua in HUA_TYPES:
        star = _TABLE[stem][hua]
        target = stars.get(star)
        entry = {
            "source_palace": source_palace_name,
            "stem": stem,
            "hua": hua,
            "star": star,
            "found": target is not None,
        }
        if target is not None:
            branch = target["stem_branch"][1]
            opp_branch = _opposite_branch(branch)
            opp = next(
                (p["name"] for p in palaces if p["stem_branch"][1] == opp_branch), None
            )
            entry.update(
                target_palace=target["name"],
                target_branch=branch,
                opposite_palace=opp,
            )
        result.append(entry)
    return result


def self_hua_of_palace(palaces: list, palace_name: str) -> list:
    """计算某宫全部自化（离心 + 向心）。

    离心：本宫宫干四化星恰在本宫。
    向心：对宫宫干四化星恰在本宫。
    返回 [{star, hua, type}]
    """
    palace = next(p for p in palaces if p["name"] == palace_name)
    branch = palace["stem_branch"][1]
    opp_branch = _opposite_branch(branch)
    opposite = next(
        (p for p in palaces if p["stem_branch"][1] == opp_branch), None
    )
    own_stars = {s["name"] for s in palace["major_stars"] + palace.get("assist_stars", [])}

    found = []
    for hua in HUA_TYPES:
        star = _TABLE[palace["stem_branch"][0]][hua]
        if star in own_stars:
            found.append({"star": star, "hua": hua, "type": "离心"})
    if opposite is not None:
        for hua in HUA_TYPES:
            star = _TABLE[opposite["stem_branch"][0]][hua]
            if star in own_stars:
                found.append({"star": star, "hua": hua, "type": "向心"})
    return found


def san_fang_si_zheng(palaces: list, palace_name: str) -> dict:
    """三方四正：本宫、对宫、以及地支三合的另外两宫。"""
    palace = next(p for p in palaces if p["name"] == palace_name)
    i = BRANCHES.index(palace["stem_branch"][1])
    wanted = {
        "对宫": BRANCHES[(i + 6) % 12],
        "三合一": BRANCHES[(i + 4) % 12],
        "三合二": BRANCHES[(i + 8) % 12],
    }
    by_branch = {p["stem_branch"][1]: p["name"] for p in palaces}
    return {
        "本宫": palace_name,
        "对宫": by_branch.get(wanted["对宫"]),
        "三合": sorted(
            n for b, n in by_branch.items()
            if b in (wanted["三合一"], wanted["三合二"])
        ),
    }
