"""统一排盘入口。

用法：
  本命盘（任意人）:
    .venv/bin/python chart.py natal --date 1988-8-8 --time 9:00 --gender 男
  梅花时间卦（任意时刻）:
    .venv/bin/python chart.py hexagram --datetime "2026-7-4 15:37"

输出：stdout 打印 Markdown 摘要；--json <path> 另存完整 JSON。
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from engine.iztro_adapter import normalize, TIME_INDEX, hour_to_time_index
from engine.flying_hua import fly_from_palace, self_hua_of_palace, san_fang_si_zheng
from engine.meihua import time_hexagram
from engine.patterns import detect_patterns, patterns_markdown

PALACE_ORDER = ["命宫", "兄弟宫", "夫妻宫", "子女宫", "财帛宫", "疾厄宫",
                "迁移宫", "交友宫", "官禄宫", "田宅宫", "福德宫", "父母宫"]

BRANCH_CYCLE = "子丑寅卯辰巳午未申酉戌亥"
STEM_CYCLE = "甲乙丙丁戊己庚辛壬癸"


def hour_to_branch(hour: int) -> str:
    return BRANCH_CYCLE[((hour + 1) // 2) % 12]


def lunar_year_branch(lunar_year: int) -> str:
    """农历年（正月初一换年）-> 年支。梅花起卦口径，不用八字的立春换年。"""
    return BRANCH_CYCLE[(lunar_year - 4) % 12]


def ganzhi_of_year(year: int) -> str:
    """公历年 -> 该年农历年干支（近似口径：以年号推干支）。"""
    return STEM_CYCLE[(year - 4) % 10] + BRANCH_CYCLE[(year - 4) % 12]


def branch_boundary_warning(hhmm: str, threshold_min: int = 10, corrected: bool = False) -> str | None:
    """出生时间距时辰边界过近的警告。边界附近时辰若偏移一位，整盘可能翻转。"""
    h, m = map(int, hhmm.split(":"))
    total = h * 60 + m
    boundaries = [x * 60 for x in range(1, 24, 2)] + [0, 24 * 60]
    dist = min(abs(total - b) for b in boundaries)
    if dist <= threshold_min:
        tail = (
            "（已做真太阳时校正，此为校正后时刻）出生时间记录若有几分钟误差，时辰即翻转"
            if corrected
            else "且本系统未做真太阳时/经度校正（可提供出生地启用）"
        )
        return (
            f"出生时间 {hhmm} 距时辰边界仅 {dist} 分钟，{tail}；"
            "时辰若偏移一位，日柱与整张命盘都会改变。建议核对出生时间精度后再采信。"
        )
    return None


def build_natal(date: str, hhmm: str, gender: str,
                place: str | None = None, longitude: float | None = None,
                timezone: str | None = None) -> dict:
    correction = None
    if place or longitude is not None:
        from engine.true_solar import correct_birth_time
        correction = correct_birth_time(date, hhmm, place, longitude, timezone)
        if correction.get("corrected_hhmm"):
            date, hhmm = correction["corrected_date"], correction["corrected_hhmm"]
    hour = int(hhmm.split(":")[0])
    branch = hour_to_branch(hour)
    time_index = hour_to_time_index(hour)
    chart = normalize(date, time_index, gender)
    for p in chart["palaces"]:
        p["self_hua"] = self_hua_of_palace(chart["palaces"], p["name"])
        p["flying_hua"] = fly_from_palace(chart["palaces"], p["name"])
        p["san_fang_si_zheng"] = san_fang_si_zheng(chart["palaces"], p["name"])
    chart["patterns"] = detect_patterns(chart)
    warnings = []
    if correction:
        warnings.extend(correction.get("notes", []))
    bw = branch_boundary_warning(hhmm, corrected=bool(correction and correction.get("corrected_hhmm")))
    if bw:
        warnings.append(bw)
    if time_index == 12:
        warnings.append("出生于晚子时（23:00-24:00），日柱按当日、时辰作子时处理（iztro 晚子时口径）。")
    chart["_meta"] = {
        "hour_branch": branch,
        "time_index": time_index,
        "sihua_school": "文墨天机默认档（见 engine/sihua_table.json）",
        "brightness_note": "亮度为 iztro 口径，与文墨庙旺利陷表存在已知差异，解读时降权使用",
        "true_solar_note": (
            "已按出生地做真太阳时校正（夏令时＋经度差＋均时差），排盘用校正后时刻"
            if correction and correction.get("corrected_hhmm")
            else "未做真太阳时校正，出生时间按当地钟表时直接取时辰（提供出生地可启用校正）"
        ),
        "true_solar_correction": correction,
        "warnings": warnings,
    }
    return chart


def natal_markdown(chart: dict) -> str:
    b = chart["basic"]
    L = [f"# 紫微斗数盘 — {b['solar_date']} {chart['_meta']['hour_branch']}时 {b['gender']}",
         "",
         f"- 农历：{b['lunar_date']}　四柱：{' '.join(b['four_pillars'])}",
         f"- 五行局：{b['five_element_bureau']}　命主：{b['life_master']}　身主：{b['body_master']}",
         f"- 命宫：{b['life_palace_branch']}　身宫：{b['body_palace_branch']}",
         "",
         "## 生年四化",
         ""]
    for hua in ["禄", "权", "科", "忌"]:
        s = chart["natal_sihua"].get(hua)
        L.append(f"- 生年{hua}：{s['star']} @ {s['palace']}" if s else f"- 生年{hua}：（四化星未在盘面）")
    L += ["", "## 格局", "", patterns_markdown(chart.get("patterns", [])), ""]
    L += ["", "## 十二宫", ""]
    by_name = {p["name"]: p for p in chart["palaces"]}
    for name in PALACE_ORDER:
        p = by_name.get(name)
        if not p:
            continue
        stars = "、".join(
            f"{s['name']}[{s['brightness'] or '-'}]" + (f"(生年{s['natal_hua']})" if s['natal_hua'] else "")
            for s in p["major_stars"]) or "无主星"
        assist = "、".join(s["name"] for s in p["assist_stars"]) or "无"
        self_hua = "、".join(f"{h['star']}{h['type']}自化{h['hua']}" for h in p["self_hua"]) or "无"
        body = "（身宫）" if p["is_body_palace"] else ""
        L.append(f"### {name}[{p['stem_branch']}]{body}")
        L.append("")
        L.append(f"- 主星：{stars}")
        L.append(f"- 辅星：{assist}")
        L.append(f"- 自化：{self_hua}")
        L.append(f"- 大限：{p['decade'][0]}~{p['decade'][1]}虚岁")
        fly = "；".join(
            f"化{f['hua']}→{f['star']}" + (f"入{f['target_palace']}冲{f['opposite_palace']}" if f["found"] else "(不在盘)")
            for f in p["flying_hua"])
        L.append(f"- 本宫飞化：{fly}")
        L.append("")
    L.append(f"> 注：{chart['_meta']['brightness_note']}")
    return "\n".join(L)


def hexagram_markdown(h: dict) -> str:
    i, n = h["input"], h["numbers"]
    return "\n".join([
        f"# 梅花时间卦 — {i['年支']}年 农历{i['农历月']}月{i['农历日']}日 {i['时辰']}时",
        "",
        f"- 起卦数：上卦{n['上卦数']} 下卦{n['下卦数']} 动爻{n['动爻']}",
        f"- 本卦：**{h['ben_gua']['name']}**（{h['ben_gua']['upper']}上{h['ben_gua']['lower']}下）",
        f"- 互卦：{h['hu_gua']['name']}",
        f"- 变卦：{h['bian_gua']['name']}",
        f"- 动爻：第{h['moving_line']}爻",
        f"- 体卦：{h['ti']['trigram']}({h['ti']['element']})　用卦：{h['yong']['trigram']}({h['yong']['element']})",
    ])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    n = sub.add_parser("natal", help="排本命盘")
    n.add_argument("--date", required=True, help="公历日期，如 1988-8-8")
    n.add_argument("--time", required=True, help="出生时间 HH:MM，如 9:00")
    n.add_argument("--gender", required=True, choices=["男", "女"])
    n.add_argument("--place", help="出生地城市名（启用真太阳时校正），如 北京 / 台北")
    n.add_argument("--longitude", type=float, help="出生地东经度数（替代 --place）")
    n.add_argument("--json", help="完整 JSON 输出路径")

    hor = sub.add_parser("horoscope", help="限流盘（大限/流年/流月/流日/流时+叠宫+四化）")
    hor.add_argument("--date", required=True, help="出生公历日期")
    hor.add_argument("--time", required=True, help="出生时间 HH:MM")
    hor.add_argument("--gender", required=True, choices=["男", "女"])
    hor.add_argument("--target", required=True, help="目标时刻，如 '2026-7-4 15:37'")
    hor.add_argument("--json", help="JSON 输出路径")

    x = sub.add_parser("hexagram", help="梅花时间卦")
    x.add_argument("--datetime", required=True, help="公历时刻，如 '2026-7-4 15:37'")
    x.add_argument("--json", help="JSON 输出路径")

    bz = sub.add_parser("bazi", help="八字四柱：十神/藏干/五行/大运")
    bz.add_argument("--date", required=True, help="公历日期，如 1988-8-8")
    bz.add_argument("--time", required=True, help="出生时间 HH:MM")
    bz.add_argument("--gender", required=True, choices=["男", "女"])
    bz.add_argument("--json", help="JSON 输出路径")

    args = ap.parse_args()

    if args.cmd == "natal":
        chart = build_natal(args.date, args.time, args.gender,
                            place=args.place, longitude=args.longitude)
        print(natal_markdown(chart))
        if args.json:
            Path(args.json).write_text(json.dumps(chart, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\nJSON -> {args.json}", file=sys.stderr)

    elif args.cmd == "horoscope":
        from engine.horoscope import build_horoscope, horoscope_markdown
        tdate, ttime = args.target.split()
        tindex = hour_to_time_index(int(ttime.split(":")[0]))
        birth_index = hour_to_time_index(int(args.time.split(":")[0]))
        hs = build_horoscope(args.date, birth_index, args.gender, tdate, tindex)
        print(horoscope_markdown(hs))
        if args.json:
            Path(args.json).write_text(json.dumps(hs, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\nJSON -> {args.json}", file=sys.stderr)

    elif args.cmd == "hexagram":
        date_part, time_part = args.datetime.split()
        hour = int(time_part.split(":")[0])
        branch = hour_to_branch(hour)
        # 借 iztro 做公历->农历转换（性别参数不影响历法）
        import iztro_py
        a = iztro_py.by_solar(date_part, hour_to_time_index(hour), "男")
        lunar = a.raw_lunar_date
        # 梅花起卦年支：按农历正月初一换年（不用八字的立春换年口径）
        year_branch = lunar_year_branch(lunar.year)
        h = time_hexagram(year_branch, lunar.month, lunar.day, branch)
        h["clock_datetime"] = args.datetime
        if getattr(lunar, "is_leap_month", False):
            h["note"] = "目标时刻在闰月，起卦月数按本月数取（闰月口径未与其他系统交叉验证）"
        print(hexagram_markdown(h))
        if args.json:
            Path(args.json).write_text(json.dumps(h, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\nJSON -> {args.json}", file=sys.stderr)

    elif args.cmd == "bazi":
        from engine.bazi import build_bazi, bazi_markdown
        chart = build_natal(args.date, args.time, args.gender)
        b = build_bazi(args.date, args.time, args.gender,
                       cross_check_pillars=chart["basic"]["four_pillars"])
        print(bazi_markdown(b))
        if args.json:
            Path(args.json).write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"\nJSON -> {args.json}", file=sys.stderr)


if __name__ == "__main__":
    main()
