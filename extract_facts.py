"""事实抽取：current_question.json/CLI 输入 -> chart + horoscope + facts。

本模块只做确定性排盘与事实抽取，不读取规则库、不生成报告。
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from chart import build_natal, hour_to_branch, lunar_year_branch, ganzhi_of_year
from engine.flying_hua import fly_from_palace, san_fang_si_zheng, BRANCHES
from engine.horoscope import build_horoscope
from engine.iztro_adapter import hour_to_time_index
from engine.bazi import build_bazi, get_yongji
from engine.lunar_month import monthly_boundaries, month_for_date, is_near_boundary
from engine.meihua import time_hexagram

TOPIC_PALACE = {
    "财运": "财帛宫",
    "感情": "夫妻宫",
    "事业": "官禄宫",
    "合作": "交友宫",
    "文书": "父母宫",
    "出行": "迁移宫",
    "健康": "疾厄宫",
    "总体": "命宫",
}

SHENG = {"金": "水", "水": "木", "木": "火", "火": "土", "土": "金"}
KE = {"金": "木", "木": "土", "土": "水", "水": "火", "火": "金"}

SHA_STARS = {"擎羊", "陀罗", "火星", "铃星", "地空", "地劫"}


def sfsz_facts(palaces: list, palace_name: str) -> dict:
    """某宫三方四正的可匹配事实：会照宫位、星曜集合、生年四化、煞星计数。"""
    sfsz = san_fang_si_zheng(palaces, palace_name)
    names = [sfsz["本宫"], sfsz["对宫"], *sfsz["三合"]]
    stars, natal_hua_seen = [], []
    for name in names:
        p = next((q for q in palaces if q["name"] == name), None)
        if not p:
            continue
        for s in p["major_stars"] + p["assist_stars"]:
            stars.append(s["name"])
            if s.get("natal_hua"):
                natal_hua_seen.append(s["natal_hua"])
    return {
        "palaces": names,
        "stars": sorted(set(stars)),
        "natal_hua_seen": sorted(set(natal_hua_seen)),
        "sha_count": len(SHA_STARS & set(stars)),
    }


def ti_yong_relation(ti_el: str, yong_el: str) -> str:
    if ti_el == yong_el:
        return "比和"
    if SHENG[yong_el] == ti_el:
        return "用生体"
    if SHENG[ti_el] == yong_el:
        return "体生用"
    if KE[yong_el] == ti_el:
        return "用克体"
    return "体克用"


def normalize_question(raw: dict) -> dict:
    """Accept canonical schema plus the old flat CLI-shaped schema."""
    birth = raw.get("birth", {})
    question = {
        "birth": {
            "date": birth.get("date") or raw.get("birth_date"),
            "time": birth.get("time") or raw.get("birth_time"),
            "gender": birth.get("gender") or raw.get("gender"),
            "place": birth.get("place") or raw.get("birth_place"),
            "longitude": birth.get("longitude") or raw.get("birth_longitude"),
        },
        "name": raw.get("name"),
        "question": raw.get("question"),
        "topic": raw.get("topic"),
        "target": raw.get("target"),
        "use_hexagram": bool(raw.get("use_hexagram", raw.get("hexagram", False))),
    }
    missing = []
    for field in ("date", "time", "gender"):
        if not question["birth"].get(field):
            missing.append(f"birth.{field}")
    for field in ("question", "topic", "target"):
        if not question.get(field):
            missing.append(field)
    if missing:
        raise ValueError(f"current_question missing required fields: {', '.join(missing)}")
    if question["topic"] not in TOPIC_PALACE:
        raise ValueError(f"unsupported topic: {question['topic']}")
    return question


def load_question(path: Path) -> dict:
    return normalize_question(json.loads(path.read_text(encoding="utf-8")))


def build_hexagram(target: str, tbranch: str) -> dict:
    import iztro_py

    tdate, ttime = target.split()
    a = iztro_py.by_solar(tdate, hour_to_time_index(int(ttime.split(":")[0])), "男")
    lunar = a.raw_lunar_date
    # 梅花起卦年支按农历正月初一换年（非八字的立春口径）
    h = time_hexagram(lunar_year_branch(lunar.year), lunar.month, lunar.day, tbranch)
    if getattr(lunar, "is_leap_month", False):
        h["note"] = "目标时刻在闰月，起卦月数按本月数取（闰月口径未与其他系统交叉验证）"
    return h


def _opposite_of(palaces: list, palace_name: str | None) -> str | None:
    if not palace_name:
        return None
    p = next((q for q in palaces if q["name"] == palace_name), None)
    if not p:
        return None
    ob = BRANCHES[(BRANCHES.index(p["stem_branch"][1]) + 6) % 12]
    return next((q["name"] for q in palaces if q["stem_branch"][1] == ob), None)


def _enrich_sihua(palaces: list, sihua: dict) -> dict:
    """给各层四化补上落宫的对宫（供「坐/冲主题宫」类规则匹配）。"""
    out = {}
    for hua, v in sihua.items():
        out[hua] = {**v, "opposite_palace": _opposite_of(palaces, v.get("natal_palace"))}
    return out


def extract_facts(chart: dict, hs: dict, topic: str, hexagram: dict | None = None) -> dict:
    """盘面 -> 可匹配 facts。"""
    yearly = hs["scopes"]["流年"]
    decade = hs["scopes"]["大限"]
    monthly = hs["scopes"]["流月"]
    topic_palace = TOPIC_PALACE.get(topic, "命宫")
    palaces = chart["palaces"]

    def palace_on(scope: dict, name: str) -> str | None:
        return next((k for k, v in scope["overlay"].items() if v == name), None)

    facts = {
        "topic": topic,
        "topic_palace": topic_palace,
        "decade": {
            "ganzhi": decade["ganzhi"],
            "natal_palace": decade.get("natal_palace"),
            "age_range": decade.get("age_range"),
            "sihua": _enrich_sihua(palaces, decade["sihua"]),
        },
        "yearly": {
            "ganzhi": yearly["ganzhi"],
            "life_on": yearly["life_palace_overlay_on"],
            "sihua": _enrich_sihua(palaces, yearly["sihua"]),
        },
        "monthly": {
            "ganzhi": monthly["ganzhi"],
            "life_on": monthly["life_palace_overlay_on"],
            "sihua": _enrich_sihua(palaces, monthly["sihua"]),
        },
        "nominal_age": hs["target"]["nominal_age"],
    }

    src_natal = palace_on(yearly, topic_palace)
    facts["yearly_topic_palace_natal"] = src_natal
    if src_natal:
        flights = fly_from_palace(palaces, src_natal)
        for f in flights:
            f["source_label"] = f"流年{topic_palace}（叠本命{src_natal}）"
        facts["topic_flying"] = flights

    life_natal = yearly["life_palace_overlay_on"]
    if life_natal:
        facts["life_flying"] = fly_from_palace(palaces, life_natal)

    # 流月层：流月主题宫 / 流月命宫 立极飞化
    m_src = palace_on(monthly, topic_palace)
    facts["monthly_topic_palace_natal"] = m_src
    if m_src:
        flights = fly_from_palace(palaces, m_src)
        for f in flights:
            f["source_label"] = f"流月{topic_palace}（叠本命{m_src}）"
        facts["monthly_topic_flying"] = flights

    m_life = monthly["life_palace_overlay_on"]
    if m_life:
        flights = fly_from_palace(palaces, m_life)
        for f in flights:
            f["source_label"] = f"流月命宫（叠本命{m_life}）"
        facts["monthly_life_flying"] = flights

    # 大限层：大限主题宫 / 大限命宫 立极飞化
    d_src = palace_on(decade, topic_palace)
    facts["decade_topic_palace_natal"] = d_src
    if d_src:
        flights = fly_from_palace(palaces, d_src)
        for f in flights:
            f["source_label"] = f"大限{topic_palace}（叠本命{d_src}）"
        facts["decade_topic_flying"] = flights

    d_life = decade["life_palace_overlay_on"]
    if d_life:
        flights = fly_from_palace(palaces, d_life)
        for f in flights:
            f["source_label"] = f"大限命宫（叠本命{d_life}）"
        facts["decade_life_flying"] = flights

    natal_topic = next((p for p in chart["palaces"] if p["name"] == topic_palace), None)
    if natal_topic:
        facts["natal_topic_palace"] = {
            "stem_branch": natal_topic["stem_branch"],
            "major_stars": [s["name"] for s in natal_topic["major_stars"]],
            "major_star_brightness": {
                s["name"]: s.get("brightness") for s in natal_topic["major_stars"]
            },
            "assist_stars": [s["name"] for s in natal_topic["assist_stars"]],
            "misc_stars": list(natal_topic.get("misc_stars", [])),
            "natal_hua": [
                f"{s['name']}生年{s['natal_hua']}"
                for s in natal_topic["major_stars"] + natal_topic["assist_stars"]
                if s.get("natal_hua")
            ],
            "self_hua": natal_topic["self_hua"],
        }
        facts["topic_sfsz"] = sfsz_facts(palaces, topic_palace)

    facts["patterns"] = chart.get("patterns", [])

    # 四化集锦（进阶书第四章第六节）所需事实
    facts["natal_sihua_palace"] = {
        h: v.get("palace") for h, v in chart["natal_sihua"].items()
    }
    BRANCH_CLASS = {**{b: "四马" for b in "寅申巳亥"},
                    **{b: "四库" for b in "辰戌丑未"},
                    **{b: "四败" for b in "子午卯酉"}}
    facts["palace_branch_class"] = {
        p["name"]: BRANCH_CLASS[p["stem_branch"][1]] for p in palaces
    }
    natal_flying = []
    for p in palaces:
        for f in p.get("flying_hua", []):
            if f.get("found"):
                natal_flying.append({
                    "source": p["name"], "hua": f["hua"], "star": f["star"],
                    "target": f["target_palace"], "opposite": f.get("opposite_palace"),
                    "target_branch_class": BRANCH_CLASS.get(f.get("target_branch", ""), None),
                })
    facts["natal_flying"] = natal_flying
    facts["self_hua_map"] = {p["name"]: p.get("self_hua", []) for p in palaces}

    natal_life = next((p for p in chart["palaces"] if p["name"] == "命宫"), None)
    if natal_life:
        facts["natal_life_palace"] = {
            "major_stars": [s["name"] for s in natal_life["major_stars"]],
            "self_hua": natal_life["self_hua"],
        }

    ji_palace = chart["natal_sihua"].get("忌", {}).get("palace")
    facts["yearly_life_on_natal_ji"] = life_natal == ji_palace
    facts["decade_year_same_natal"] = decade.get("natal_palace") == life_natal

    if hexagram:
        rel = ti_yong_relation(hexagram["ti"]["element"], hexagram["yong"]["element"])
        facts["hexagram"] = {**hexagram, "ti_yong_relation": rel}
    return facts


def _actual_age(birth_date: str, target_date: str) -> int:
    by, bm, bd = (int(x) for x in birth_date.split("-"))
    ty, tm, td = (int(x) for x in target_date.split("-"))
    return ty - by - (1 if (tm, td) < (bm, bd) else 0)


def question_year_warning(question_text: str, yearly_ganzhi: str, target_date: str) -> str | None:
    """问题里提到的公历年份与 target 排出的流年干支不一致时给出警告。

    流年按农历正月初一切换：每年元旦到春节之间，「今年/明年」与盘面流年容易静默错位。
    """
    m = re.search(r"(19|20)\d{2}", question_text)
    if not m:
        return None
    year = int(m.group(0))
    expected = ganzhi_of_year(year)
    if yearly_ganzhi != expected:
        return (
            f"问题提到 {year} 年（农历{expected}年），但 target={target_date} 排出的流年是 {yearly_ganzhi} 年"
            f"——两者不一致（常见于目标日期落在春节前后）。若问的是 {year} 农历年，请把 target 移入该农历年内。"
        )
    return None


def build_context(question: dict) -> dict:
    question = normalize_question(question)
    birth = question["birth"]
    birth_index = hour_to_time_index(int(birth["time"].split(":")[0]))
    tdate, ttime = question["target"].split()
    tindex = hour_to_time_index(int(ttime.split(":")[0]))
    tbranch = hour_to_branch(int(ttime.split(":")[0]))

    chart = build_natal(birth["date"], birth["time"], birth["gender"],
                        place=birth.get("place"), longitude=birth.get("longitude"),
                        timezone=birth.get("timezone"))
    corr = chart["_meta"].get("true_solar_correction")
    if corr and corr.get("corrected_hhmm"):
        # 限流盘与排盘使用同一校正后时刻，保证两者时辰一致
        birth = {**birth, "date": corr["corrected_date"], "time": corr["corrected_hhmm"]}
        birth_index = hour_to_time_index(int(birth["time"].split(":")[0]))
    hs = build_horoscope(birth["date"], birth_index, birth["gender"], tdate, tindex)
    bazi = build_bazi(birth["date"], birth["time"], birth["gender"],
                      cross_check_pillars=chart["basic"]["four_pillars"])
    yongji = get_yongji(bazi)
    hexagram = build_hexagram(question["target"], tbranch) if question["use_hexagram"] else None
    facts = extract_facts(chart, hs, question["topic"], hexagram)
    facts["actual_age"] = _actual_age(birth["date"], tdate)

    warnings = list(chart["_meta"].get("warnings", []))
    yw = question_year_warning(question["question"], facts["yearly"]["ganzhi"], tdate)
    if yw:
        warnings.append(yw)
    if hexagram and hexagram.get("note"):
        warnings.append(hexagram["note"])
    mb = is_near_boundary(tdate)
    if mb:
        warnings.append(
            f"目标日期 {tdate} 距流月切换日 {mb['boundary_date']} 仅 {mb['days_from_boundary']} 天"
            f"（即将进入{mb['entering_month']}{mb['lunar_name']}），月级判断需注意边界。"
        )
    target_year = int(tdate.split("-")[0])
    month_info = month_for_date(target_year, tdate)
    if month_info:
        facts["monthly"]["boundary"] = {
            "start": month_info["start"],
            "end": month_info["end"],
            "lunar_name": month_info["lunar_name"],
        }
    if yongji.get("warnings"):
        warnings.extend(yongji["warnings"])
    facts["warnings"] = warnings
    facts["bazi_yongji"] = yongji
    return {"question": question, "chart": chart, "horoscope": hs, "hexagram": hexagram, "bazi": bazi, "facts": facts}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="current_question.json")
    ap.add_argument("--out", help="facts JSON output path")
    args = ap.parse_args()

    ctx = build_context(load_question(Path(args.input)))
    payload = {
        "question": ctx["question"],
        "facts": ctx["facts"],
        "hexagram": ctx["hexagram"],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(args.out)
    else:
        print(text)


if __name__ == "__main__":
    main()
