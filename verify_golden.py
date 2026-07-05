"""黄金测试：完整 chart 基准 + 文墨天机关键锚点校验 + 流月干支快照。

用法：
  .venv/bin/python verify_golden.py
  .venv/bin/python verify_golden.py --update

输出：docs/verification_report.md
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from chart import build_natal
from engine.horoscope import build_horoscope
from engine.iztro_adapter import hour_to_time_index
from engine.lunar_month import monthly_boundaries

EXPECTED_PATH = ROOT / "golden" / "expected_chart.json"
EXPECTED_MONTHLY_PATH = ROOT / "golden" / "expected_monthly.json"
REPORT_PATH = ROOT / "docs" / "verification_report.md"

PALACE_ORDER = [
    "命宫", "兄弟宫", "夫妻宫", "子女宫", "财帛宫", "疾厄宫",
    "迁移宫", "交友宫", "官禄宫", "田宅宫", "福德宫", "父母宫",
]

WENMO_BASIC = {
    "gender": "男",
    "four_pillars": ["戊辰", "庚申", "乙未", "庚辰"],
    "five_element_bureau": "水二局",
    "life_master": "文曲",
    "body_master": "文昌",
    "body_palace_branch": "亥",
}

WENMO_NATAL_SIHUA = {
    "禄": {"star": "贪狼", "palace": "父母宫"},
    "权": {"star": "太阴", "palace": "命宫"},
    "科": {"star": "右弼", "palace": "福德宫"},
    "忌": {"star": "天机", "palace": "夫妻宫"},
}

WENMO_PALACES = {
    "命宫": {"stem_branch": "乙卯", "major_stars": ["太阴"], "is_body_palace": False},
    "兄弟宫": {"stem_branch": "甲寅", "major_stars": ["紫微", "天府"], "is_body_palace": False},
    "夫妻宫": {"stem_branch": "乙丑", "major_stars": ["天机"], "is_body_palace": False},
    "子女宫": {"stem_branch": "甲子", "major_stars": ["破军"], "is_body_palace": False},
    "财帛宫": {"stem_branch": "癸亥", "major_stars": ["太阳"], "is_body_palace": True},
    "疾厄宫": {"stem_branch": "壬戌", "major_stars": ["武曲"], "is_body_palace": False},
    "迁移宫": {"stem_branch": "辛酉", "major_stars": ["天同"], "is_body_palace": False},
    "交友宫": {"stem_branch": "庚申", "major_stars": ["七杀"], "is_body_palace": False},
    "官禄宫": {"stem_branch": "己未", "major_stars": ["天梁"], "is_body_palace": False},
    "田宅宫": {"stem_branch": "戊午", "major_stars": ["廉贞", "天相"], "is_body_palace": False},
    "福德宫": {"stem_branch": "丁巳", "major_stars": ["巨门"], "is_body_palace": False},
    "父母宫": {"stem_branch": "丙辰", "major_stars": ["贪狼"], "is_body_palace": False},
}


GOLDEN_BIRTH = ("1988-8-8", "9:00", "男")
GOLDEN_YEAR = 2026


def golden_chart() -> dict:
    """Build the canonical synthetic chart.

    The Wenmo fixture uses clock time 09:00 at longitude 120E, whose true solar
    correction is 08:54. Passing longitude keeps this fixture on 辰时.
    """
    return build_natal("1988-8-8", "9:00", "男", longitude=120.0)


def golden_monthly() -> list[dict]:
    """Build monthly scope snapshot for the golden fixture across GOLDEN_YEAR."""
    birth_index = hour_to_time_index(int(GOLDEN_BIRTH[1].split(":")[0]))
    months = monthly_boundaries(GOLDEN_YEAR)
    result = []
    for m in months:
        mid_date = m["start"]
        hs = build_horoscope(GOLDEN_BIRTH[0], birth_index, GOLDEN_BIRTH[2], mid_date, 6)
        scope = hs["scopes"]["流月"]
        result.append({
            "index": m["index"],
            "lunar_name": m["lunar_name"],
            "boundary_start": m["start"],
            "boundary_end": m["end"],
            "ganzhi": scope["ganzhi"],
            "life_on": scope["life_palace_overlay_on"],
            "sihua": scope["sihua"],
        })
    return result


def fmt(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def check(lines: list[str], label: str, expected, actual, counters: dict[str, int]) -> None:
    if expected == actual:
        counters["ok"] += 1
        mark = "✅"
    else:
        counters["diff"] += 1
        mark = "❌"
    lines.append(f"| {label} | `{fmt(expected)}` | `{fmt(actual)}` | {mark} |")


def collect_diffs(expected, actual, path: str = "$") -> list[str]:
    if type(expected) is not type(actual):
        return [f"{path}: type {type(expected).__name__} != {type(actual).__name__}"]
    if isinstance(expected, dict):
        diffs = []
        for key in sorted(set(expected) | set(actual)):
            if key not in expected:
                diffs.append(f"{path}.{key}: only actual")
            elif key not in actual:
                diffs.append(f"{path}.{key}: only expected")
            else:
                diffs.extend(collect_diffs(expected[key], actual[key], f"{path}.{key}"))
        return diffs
    if isinstance(expected, list):
        diffs = []
        if len(expected) != len(actual):
            diffs.append(f"{path}: len {len(expected)} != {len(actual)}")
        for i, (ev, av) in enumerate(zip(expected, actual)):
            diffs.extend(collect_diffs(ev, av, f"{path}[{i}]"))
        return diffs
    return [] if expected == actual else [f"{path}: {expected!r} != {actual!r}"]


def write_report(actual: dict, expected: dict, baseline_diffs: list[str], updated: bool,
                  monthly_diffs: list[str] | None = None) -> tuple[int, int]:
    lines = ["# 黄金测试验证报告 — 完整 chart 基准 + 文墨关键锚点 + 流月快照", ""]
    if updated:
        lines += [
            "> 本次执行使用 `--update` 重录 `golden/expected_chart.json`。",
            "> 重录前已校验文墨关键锚点：宫干支、十二宫主星、生年四化、五行局、命主身主、身宫位置。",
            "",
        ]

    counters = {"ok": 0, "diff": 0}
    lines += ["## 一、文墨关键锚点", "", "| 项目 | 文墨锚点 | 当前 chart | 结果 |", "|---|---|---|---|"]
    basic = actual["basic"]
    for key, expected_value in WENMO_BASIC.items():
        check(lines, key, expected_value, basic.get(key), counters)
    for hua in ["禄", "权", "科", "忌"]:
        check(lines, f"生年{hua}", WENMO_NATAL_SIHUA[hua], actual["natal_sihua"].get(hua), counters)

    by_name = {p["name"]: p for p in actual["palaces"]}
    for palace_name in PALACE_ORDER:
        anchor = WENMO_PALACES[palace_name]
        palace = by_name.get(palace_name, {})
        check(lines, f"{palace_name}宫干支", anchor["stem_branch"], palace.get("stem_branch"), counters)
        check(lines, f"{palace_name}主星", anchor["major_stars"], [s["name"] for s in palace.get("major_stars", [])], counters)
        check(lines, f"{palace_name}身宫", anchor["is_body_palace"], palace.get("is_body_palace"), counters)

    lines += ["", "## 二、完整 chart 基准", ""]
    if baseline_diffs:
        lines.append(f"- ❌ 不一致 {len(baseline_diffs)} 项")
        lines.append("")
        lines.append("前 80 项差异：")
        lines.append("")
        for diff in baseline_diffs[:80]:
            lines.append(f"- `{diff}`")
        if len(baseline_diffs) > 80:
            lines.append(f"- ... 另有 {len(baseline_diffs) - 80} 项")
    else:
        lines.append("- ✅ `golden/expected_chart.json` 与当前完整 chart 完全一致。")

    lines += ["", "## 三、流月干支快照", ""]
    if monthly_diffs is None:
        lines.append("- ⏭ 流月快照基线尚未建立。")
    elif monthly_diffs:
        lines.append(f"- ❌ 流月快照不一致 {len(monthly_diffs)} 项")
        lines.append("")
        for d in monthly_diffs[:30]:
            lines.append(f"- `{d}`")
    else:
        lines.append(f"- ✅ `golden/expected_monthly.json` 与当前 12 个流月完全一致。")

    lines += [
        "",
        "## 四、重录说明",
        "",
        "- 重录日期：2026-07-06。",
        "- 原因：旧 golden 是早期 schema，缺少 `_meta.true_solar_correction`、`patterns`、宫位级 `self_hua` / `flying_hua` / `san_fang_si_zheng`，且长生/小限等字段与当前引擎输出不一致。",
        "- 安全检查：文墨关键锚点独立校验；如任一关键锚点失败，`--update` 不会写入新基准。",
        "",
        "## 汇总",
        "",
        f"- ✅ 文墨锚点通过 {counters['ok']} 项",
        f"- ❌ 文墨锚点不一致 {counters['diff']} 项",
        f"- {'✅' if not baseline_diffs else '❌'} 完整 chart 基准差异 {len(baseline_diffs)} 项",
        f"- {'✅' if monthly_diffs is not None and not monthly_diffs else '❌' if monthly_diffs else '⏭'} 流月快照差异 {len(monthly_diffs) if monthly_diffs is not None else 'N/A'} 项",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return counters["ok"], counters["diff"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true", help="文墨锚点通过后重录 golden chart 基准")
    args = parser.parse_args()

    actual = golden_chart()
    previous = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))

    anchor_lines: list[str] = []
    anchor_counters = {"ok": 0, "diff": 0}
    for key, expected_value in WENMO_BASIC.items():
        check(anchor_lines, key, expected_value, actual["basic"].get(key), anchor_counters)
    for hua in ["禄", "权", "科", "忌"]:
        check(anchor_lines, f"生年{hua}", WENMO_NATAL_SIHUA[hua], actual["natal_sihua"].get(hua), anchor_counters)
    by_name = {p["name"]: p for p in actual["palaces"]}
    for palace_name, anchor in WENMO_PALACES.items():
        palace = by_name.get(palace_name, {})
        check(anchor_lines, f"{palace_name}宫干支", anchor["stem_branch"], palace.get("stem_branch"), anchor_counters)
        check(anchor_lines, f"{palace_name}主星", anchor["major_stars"], [s["name"] for s in palace.get("major_stars", [])], anchor_counters)
        check(anchor_lines, f"{palace_name}身宫", anchor["is_body_palace"], palace.get("is_body_palace"), anchor_counters)

    if args.update and anchor_counters["diff"]:
        write_report(actual, previous, collect_diffs(previous, actual), updated=False)
        print(f"文墨关键锚点不一致 {anchor_counters['diff']} 项，拒绝更新 golden。")
        print(f"报告: {REPORT_PATH}")
        sys.exit(1)

    expected = actual if args.update else previous
    if args.update:
        EXPECTED_PATH.write_text(json.dumps(actual, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    actual_monthly = golden_monthly()
    if args.update:
        EXPECTED_MONTHLY_PATH.write_text(json.dumps(actual_monthly, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    monthly_diffs = None
    if EXPECTED_MONTHLY_PATH.exists():
        expected_monthly = json.loads(EXPECTED_MONTHLY_PATH.read_text(encoding="utf-8"))
        if args.update:
            expected_monthly = actual_monthly
        monthly_diffs = collect_diffs(expected_monthly, actual_monthly)

    baseline_diffs = collect_diffs(expected, actual)
    ok_count, diff_count = write_report(actual, expected, baseline_diffs, updated=args.update,
                                        monthly_diffs=monthly_diffs)

    print(f"文墨锚点通过 {ok_count} 项 / 不一致 {diff_count} 项")
    print(f"完整 chart 基准差异 {len(baseline_diffs)} 项")
    monthly_diff_count = len(monthly_diffs) if monthly_diffs is not None else 0
    print(f"流月快照差异 {monthly_diff_count} 项")
    print(f"报告: {REPORT_PATH}")
    if diff_count or baseline_diffs or monthly_diff_count:
        sys.exit(1)


if __name__ == "__main__":
    main()
