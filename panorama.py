"""Panorama v2: deterministic evidence package for deep whole-chart reports.

This module only builds chart/facts/rule evidence. It does not interpret beyond
rule-provided fields and plain deterministic summaries.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from chart import build_natal
from engine.bazi import build_bazi, get_yongji
from engine.flying_hua import fly_from_palace, san_fang_si_zheng
from engine.horoscope import build_horoscope
from engine.iztro_adapter import hour_to_time_index
from extract_facts import extract_facts, sfsz_facts
from match_rules import load_rules, match_rules
from reading_archive import prepare_run_dir, safe_label

CATEGORY_PALACE = {
    "事业": "官禄宫",
    "感情": "夫妻宫",
    "财务": "财帛宫",
    "家庭/居住": "田宅宫",
    "人际/合作": "交友宫",
    "健康/状态": "疾厄宫",
}

TOPIC_KEY = {
    "事业": "事业",
    "感情": "感情",
    "财务": "财运",
    "家庭/居住": "家庭",
    "人际/合作": "合作",
    "健康/状态": "健康",
}

MING_CAI_GUAN = {"命宫", "财帛宫", "官禄宫"}

NATAL_SIGNAL_TYPES = {
    "natal_palace_fly",
    "natal_sihua_palace",
    "palace_branch_class",
    "palace_self_hua",
    "sfsz_star",
    "sfsz_star_group",
    "sfsz_natal_hua",
    "sfsz_sha_count",
    "sfsz_luma",
    "topic_star_pair",
    "topic_misc_star",
    "topic_star_brightness",
    "life_self_hua",
    "pattern",
}

OPERATION_SIGNAL_TYPES = {"flying_hua", "flying_hua_chong", "scope_sihua", "overlay", "self_hua"}


def _mid_year(year: int) -> str:
    return f"{year}-6-15"


def _month_mid(year: int, month: int) -> str:
    return f"{year}-{month}-15"


def _birth_index(hhmm: str) -> int:
    return hour_to_time_index(int(hhmm.split(":")[0]))


def _sihua_line(sihua: dict) -> str:
    return "；".join(
        f"{h}={v['star']}" + (f"（本命{v['natal_palace']}）" if v.get("natal_palace") else "（不在盘面）")
        for h, v in sihua.items()
    )


def _star_names(stars: list[dict], with_brightness: bool = False) -> str:
    if not stars:
        return "无"
    if with_brightness:
        return "、".join(f"{s['name']}[{s.get('brightness') or '-'}]" for s in stars)
    return "、".join(s["name"] for s in stars)


def _palace(chart: dict, name: str) -> dict | None:
    return next((p for p in chart["palaces"] if p["name"] == name), None)


def _palace_overlay_source(scope: dict, scope_palace_name: str) -> str | None:
    return next((k for k, v in scope["overlay"].items() if v == scope_palace_name), None)


def _flights_lines(flights: list[dict], indent: str = "- ") -> list[str]:
    out = []
    for f in flights:
        if f["found"]:
            out.append(f"{indent}化{f['hua']} -> {f['star']} 入{f['target_palace']}，冲{f['opposite_palace']}")
        else:
            out.append(f"{indent}化{f['hua']} -> {f['star']}（不在盘面主辅星，视为无落点）")
    return out


def _rule_line(rule: dict, why: str) -> str:
    parts = [
        f"{rule['rule_id']}（{rule.get('condition_type')}，置信度{rule.get('confidence', '中')}）",
        why,
        rule.get("interpretation", ""),
    ]
    if rule.get("possible_events"):
        parts.append(f"可能表现：{rule['possible_events']}")
    if rule.get("risk_points"):
        parts.append(f"注意：{rule['risk_points']}")
    return "｜".join(p for p in parts if p)


def _dedup_matches(matches: list[dict], condition_types: set[str] | None = None) -> list[dict]:
    out: dict[str, dict] = {}
    for m in matches:
        r = m["rule"]
        if condition_types is not None and r.get("condition_type") not in condition_types:
            continue
        rid = r["rule_id"]
        if rid not in out:
            out[rid] = m
    return list(out.values())


def _topic_facts(chart: dict, hs: dict, category: str) -> dict:
    """extract_facts plus local support for family/land palace."""
    topic = TOPIC_KEY[category]
    if category != "家庭/居住":
        return extract_facts(chart, hs, topic)

    facts = extract_facts(chart, hs, "总体")
    palaces = chart["palaces"]
    topic_palace = CATEGORY_PALACE[category]
    facts["topic"] = category
    facts["topic_palace"] = topic_palace

    for scope_name, fact_key, flight_key, label in (
        ("流年", "yearly_topic_palace_natal", "topic_flying", "流年田宅宫"),
        ("大限", "decade_topic_palace_natal", "decade_topic_flying", "大限田宅宫"),
    ):
        src = _palace_overlay_source(hs["scopes"][scope_name], topic_palace)
        facts[fact_key] = src
        if src:
            flights = fly_from_palace(palaces, src)
            for f in flights:
                f["source_label"] = f"{label}（叠本命{src}）"
            facts[flight_key] = flights

    p = _palace(chart, topic_palace)
    if p:
        facts["natal_topic_palace"] = {
            "stem_branch": p["stem_branch"],
            "major_stars": [s["name"] for s in p["major_stars"]],
            "major_star_brightness": {s["name"]: s.get("brightness") for s in p["major_stars"]},
            "assist_stars": [s["name"] for s in p["assist_stars"]],
            "misc_stars": list(p.get("misc_stars", [])),
            "natal_hua": [
                f"{s['name']}生年{s['natal_hua']}"
                for s in p["major_stars"] + p["assist_stars"]
                if s.get("natal_hua")
            ],
            "self_hua": p["self_hua"],
        }
        facts["topic_sfsz"] = sfsz_facts(palaces, topic_palace)
    return facts


def _rule_evidence(matches: list[dict], condition_types: set[str]) -> list[str]:
    selected = _dedup_matches(matches, condition_types)
    if not selected:
        return ["- 暂无命中规则证据（信号不足）。"]
    return [f"- {_rule_line(m['rule'], m['why'])}" for m in selected]


def _palace_profile_lines(chart: dict, palace_name: str, prefix: str = "- ") -> list[str]:
    p = _palace(chart, palace_name)
    if not p:
        return [f"{prefix}本命{palace_name}：未找到。"]
    hua = [
        f"{s['name']}生年{s['natal_hua']}"
        for s in p["major_stars"] + p["assist_stars"]
        if s.get("natal_hua")
    ]
    self_hua = "、".join(f"{h['star']}{h['type']}自化{h['hua']}" for h in p["self_hua"]) or "无"
    sfsz = san_fang_si_zheng(chart["palaces"], palace_name)
    fly = "；".join(
        f"{f['hua']}->{f['star']}入{f['target_palace']}冲{f['opposite_palace']}" if f["found"]
        else f"{f['hua']}->{f['star']}无落点"
        for f in p["flying_hua"]
    )
    return [
        f"{prefix}本命{palace_name}[{p['stem_branch']}]：主星 {_star_names(p['major_stars'], True)}；辅星 {_star_names(p['assist_stars'])}；杂曜 {'、'.join(p.get('misc_stars', [])) or '无'}。",
        f"{prefix}生年四化照会：{'、'.join(hua) or '无'}；自化：{self_hua}。",
        f"{prefix}三方四正：本宫{sfsz['本宫']}，对宫{sfsz['对宫']}，三合{'、'.join(sfsz['三合'])}。",
        f"{prefix}本命宫干飞化：{fly}。",
    ]


def _bazi_lines(bazi: dict) -> list[str]:
    dayun = "；".join(
        f"{d['start_age']}-{d['end_age']}虚岁 {d['ganzhi']}（{d['shishen_gan']}）"
        for d in bazi["dayun"][:8]
    )
    return [
        f"- 八字四柱：{' '.join(bazi['pillars'])}；日主：{bazi['day_master']}（{bazi['day_master_element']}）。",
        "- 五行分布：" + "、".join(f"{k}x{v}" for k, v in bazi["elements"].items()),
        f"- 八字大运：{bazi['qiyun']['rule']}，公历 {bazi['qiyun']['start_solar_date']} 起。",
        f"- 大运列表：{dayun}",
    ]


def _pattern_section(chart: dict, rules: list[dict], any_matches: list[dict]) -> list[str]:
    pattern_rules = {
        r.get("pattern_id"): r
        for r in rules
        if r.get("condition_type") == "pattern" and r.get("enabled")
    }
    matched_rules = {
        m["rule"].get("pattern_id"): m
        for m in _dedup_matches(any_matches, {"pattern"})
    }
    lines = ["", "## 2. 格局总论", ""]
    patterns = chart.get("patterns", [])
    if not patterns:
        return lines + ["- 未检出成格格局。"]
    lines.append("- 命中的格局列表：" + "、".join(p["name"] for p in patterns))
    for p in patterns:
        r = pattern_rules.get(p["pattern_id"], {})
        m = matched_rules.get(p["pattern_id"])
        lines += [
            "",
            f"### {p['name']}",
            f"- 成格依据：{p['why']}" + (f"；{p.get('school_note')}" if p.get("school_note") else ""),
            f"- 格局层级：本命长期底色；类型：{p.get('kind', '未标注')}；置信度：{r.get('confidence', '中')}",
            f"- 规则解读：{r.get('interpretation', '规则库未写明解读。')}",
            f"- 可能表现：{r.get('possible_events', '信号不足，需结合主题宫展开。')}",
            f"- 格局代价/风险：{r.get('risk_points', '未标注。')}",
            f"- 行动建议：{r.get('active_advice', '顺格局长期底色取用。')}",
            f"- 忌语边界：{r.get('avoid_claims', '禁止把格局写成绝对命运。')}",
        ]
        if m:
            lines.append(f"- 命中说明：{m['why']}")
    return lines


def _ji_in_out_lines(chart: dict, scope: dict) -> list[str]:
    lines = []
    for scope_palace in ("命宫", "财帛宫", "官禄宫"):
        src = _palace_overlay_source(scope, scope_palace)
        if not src:
            lines.append(f"- {scope_palace}：叠宫未找到，无法判定忌入/忌出。")
            continue
        ji = next((f for f in fly_from_palace(chart["palaces"], src) if f["hua"] == "忌"), None)
        if not ji or not ji["found"]:
            lines.append(f"- {scope_palace}（叠本命{src}）：化忌星无落点，信号不足。")
            continue
        verdict = "忌入（落本命命财官，收藏不损口径）" if ji["target_palace"] in MING_CAI_GUAN else "忌出（落命财官外，主损口径）"
        lines.append(
            f"- {scope_palace}（叠本命{src}）：化忌->{ji['star']}入{ji['target_palace']}冲{ji['opposite_palace']}，判定：{verdict}。"
        )
    return lines


def _decade_section(chart: dict, birth_date: str, birth_time: str, gender: str, nominal_now: int, rules: list[dict]) -> tuple[list[str], list[dict]]:
    birth_year = int(birth_date.split("-")[0])
    palaces = chart["palaces"]
    decades = sorted((tuple(p["decade"]), p["name"]) for p in palaces)
    started = [(rng, name) for rng, name in decades if rng[0] <= nominal_now]
    out = ["", "## 4. 已行大限回溯", "", "- 过去部分只输出可能表现，不输出必然断言。"]
    payload = []
    for rng, _ in started:
        lo, hi = rng
        rep_age = min(lo + 2, hi)
        rep_year = birth_year + rep_age - 1
        hs = build_horoscope(birth_date, _birth_index(birth_time), gender, _mid_year(rep_year), 6)
        d = hs["scopes"]["大限"]
        y0, y1 = birth_year + lo - 1, birth_year + hi - 1
        tag = "当前大限" if lo <= nominal_now <= hi else "已行"
        out += [
            "",
            f"### {lo}-{hi}虚岁（约{y0}-{y1}年）｜{d['ganzhi']}｜{tag}",
            f"- 大限命宫叠本命：{d['life_palace_overlay_on']}",
            f"- 大限四化：{_sihua_line(d['sihua'])}",
            "- 大限命/财/官忌入忌出判定：",
        ]
        out += [f"  {line}" for line in _ji_in_out_lines(chart, d)]
        if d["life_palace_overlay_on"]:
            out += ["- 大限命宫立极飞化："]
            out += _flights_lines(fly_from_palace(palaces, d["life_palace_overlay_on"]), indent="  - ")
        out += ["", "六主题回溯证据："]
        topic_payload = {}
        for category in CATEGORY_PALACE:
            facts = _topic_facts(chart, hs, category)
            matches = _dedup_matches(match_rules(rules, facts), OPERATION_SIGNAL_TYPES | NATAL_SIGNAL_TYPES)
            topic_payload[category] = [m["rule"]["rule_id"] for m in matches]
            out += ["", f"- 【{category}】"]
            src = facts.get("decade_topic_palace_natal")
            out.append(f"  - 大限主题宫叠本命：{src or '未找到'}")
            if src:
                out += _flights_lines(fly_from_palace(palaces, src), indent="  - ")
            ev = [m for m in matches if m["rule"].get("condition_type") in OPERATION_SIGNAL_TYPES]
            if ev:
                for m in ev[:4]:
                    out.append(f"  - 可能表现：{_rule_line(m['rule'], m['why'])}")
            else:
                out.append("  - 可能表现：规则信号不足，只能保留为阶段背景。")
            out.append("  - 校准口径：符合 / 不符 / 说不清。")
        payload.append({"range": [lo, hi], "ganzhi": d["ganzhi"], "life_on": d["life_palace_overlay_on"], "current": tag == "当前大限", "topics": topic_payload})
    return out, payload


def _year_section(chart: dict, birth_date: str, birth_time: str, gender: str, year: int, rules: list[dict]) -> tuple[list[str], dict]:
    hs = build_horoscope(birth_date, _birth_index(birth_time), gender, _mid_year(year), 6)
    y = hs["scopes"]["流年"]
    lines = [
        "",
        f"### {year} 年｜流年 {y['ganzhi']}",
        f"- 流年命宫叠本命：{y['life_palace_overlay_on']}",
        f"- 流年四化：{_sihua_line(y['sihua'])}",
    ]
    if y["life_palace_overlay_on"]:
        lines += ["- 流年命宫立极飞化："]
        lines += _flights_lines(fly_from_palace(chart["palaces"], y["life_palace_overlay_on"]), indent="  - ")
    payload = {"year": year, "ganzhi": y["ganzhi"], "life_on": y["life_palace_overlay_on"], "topics": {}}
    for category in CATEGORY_PALACE:
        facts = _topic_facts(chart, hs, category)
        matches = _dedup_matches(match_rules(rules, facts), OPERATION_SIGNAL_TYPES)
        payload["topics"][category] = [m["rule"]["rule_id"] for m in matches]
        lines += ["", f"- 【{category}】年度主题链"]
        src = facts.get("yearly_topic_palace_natal")
        lines.append(f"  - 流年主题宫叠本命：{src or '未找到'}")
        if src:
            lines += _flights_lines(fly_from_palace(chart["palaces"], src), indent="  - ")
        if matches:
            for m in matches[:5]:
                lines.append(f"  - 证据卡：{_rule_line(m['rule'], m['why'])}")
        else:
            lines.append("  - 证据卡：无运限信号规则命中，按底盘背景处理。")
        lines.append("  - 写作边界：只能写可能场景与注意事项，不写确定事件。")
    return lines, payload


def _month_score(scope: dict, category_palace: str, decade_life_on: str | None, year_life_on: str | None) -> tuple[int, list[str]]:
    score = 0
    why = []
    for hua, v in scope["sihua"].items():
        natal = v.get("natal_palace")
        if hua == "忌" and natal == category_palace:
            score += 2
            why.append(f"流月忌坐{category_palace}")
        elif hua == "忌" and natal:
            why.append(f"流月忌落{natal}")
        elif hua in ("禄", "科") and natal == category_palace:
            score += 1
            why.append(f"流月{hua}入{category_palace}")
        elif hua == "权" and natal == category_palace:
            score += 1
            why.append(f"流月权入{category_palace}")
    if scope.get("life_palace_overlay_on") in {decade_life_on, year_life_on}:
        score += 1
        why.append("流月命宫与大限/流年命宫叠加")
    return score, why


def _months_section(birth_date: str, birth_time: str, gender: str, as_of_year: int, current_hs: dict, chart: dict, rules: list[dict]) -> tuple[list[str], list[dict]]:
    from engine.lunar_month import monthly_boundaries
    boundaries = monthly_boundaries(as_of_year)
    lines = ["", f"## 7. 月度窗口（{as_of_year} 年，规则证据驱动）", "",
             "- 月度输出以规则命中为主要依据，启发式评分为排序辅助。",
             "- 只写窗口与触发参考，不写确定预测。"]
    payload = []
    decade_life_on = current_hs["scopes"]["大限"].get("life_palace_overlay_on")
    year_life_on = current_hs["scopes"]["流年"].get("life_palace_overlay_on")
    month_signal_types = {"scope_sihua", "overlay", "month_trigger", "month_triple_overlay"}
    for bd in boundaries:
        mid_date = bd["start"]
        hs = build_horoscope(birth_date, _birth_index(birth_time), gender, mid_date, 6)
        mscope = hs["scopes"]["流月"]
        score, score_why = _month_score(mscope, "命宫", decade_life_on, year_life_on)
        lines += [
            "",
            f"### {bd['ganzhi']}｜{bd['lunar_name']}（{bd['start']} ~ {bd['end']}）",
            f"- 流月命宫叠本命：{mscope['life_palace_overlay_on']}",
            f"- 流月四化：{_sihua_line(mscope['sihua'])}",
        ]
        category_evidence = {}
        for category in CATEGORY_PALACE:
            facts = _topic_facts(chart, hs, category)
            matches = _dedup_matches(match_rules(rules, facts), month_signal_types)
            rule_ids = [m["rule"]["rule_id"] for m in matches]
            category_evidence[category] = rule_ids
            if matches:
                ev_lines = [f"  - {_rule_line(m['rule'], m['why'])}" for m in matches[:3]]
                lines.append(f"- 【{category}】月度证据（{len(matches)} 条命中）：")
                lines += ev_lines
        if not any(category_evidence.values()):
            lines.append("- 六主题未命中月级规则，按全年主轴观察。")
        payload.append({"month_ganzhi": bd["ganzhi"], "lunar_name": bd["lunar_name"],
                        "start": bd["start"], "end": bd["end"],
                        "life_on": mscope["life_palace_overlay_on"],
                        "evidence": category_evidence})
    return lines, payload


def build_panorama(
    birth_date: str,
    birth_time: str,
    gender: str,
    as_of: str,
    place: str | None = None,
    longitude: float | None = None,
) -> dict:
    original_birth = {"date": birth_date, "time": birth_time, "gender": gender, "place": place, "longitude": longitude}
    chart = build_natal(birth_date, birth_time, gender, place=place, longitude=longitude)
    correction = chart["_meta"].get("true_solar_correction")
    if correction and correction.get("corrected_hhmm"):
        birth_date = correction["corrected_date"]
        birth_time = correction["corrected_hhmm"]

    as_of_year = int(as_of.split("-")[0])
    hs_now = build_horoscope(birth_date, _birth_index(birth_time), gender, as_of, 6)
    nominal_now = hs_now["target"]["nominal_age"]
    bazi = build_bazi(birth_date, birth_time, gender, cross_check_pillars=chart["basic"]["four_pillars"])
    yongji = get_yongji(bazi)
    rules = load_rules()
    any_facts = _topic_facts(chart, hs_now, "事业")
    any_matches = match_rules(rules, any_facts)
    warnings = list(chart["_meta"].get("warnings", [])) + list(bazi.get("warnings", []))
    if yongji.get("warnings"):
        warnings.extend(yongji["warnings"])

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [
        "# 大盘分析 Prompt 包 v2",
        "",
        "## 0. 元信息与边界",
        "",
        f"- 生成时间：{now}",
        f"- 原始生辰：{original_birth['date']} {original_birth['time']}，{gender}",
        f"- 出生地/经度：{place or '未提供'} / {longitude if longitude is not None else '未提供'}",
        f"- 排盘使用生辰：{birth_date} {birth_time}",
        f"- 基准时点：{as_of}（虚岁{nominal_now}）",
        f"- 真太阳时：{chart['_meta'].get('true_solar_note')}",
        f"- 真太阳时校正明细：{json.dumps(correction, ensure_ascii=False) if correction else '无'}",
        "- 使用模块：紫微本命盘、格局检测、宫干飞化、自化、三方四正、大限/流年/流月、规则库、八字。",
        "- 不使用模块：梅花时间卦、流日、流时、居住方位。",
        "- 数据边界：报告只能根据本包证据卡展开；过去只能写可能表现与校准口径；月度只作触发窗口。",
    ]
    if warnings:
        L += ["", "### 数据警告", ""]
        L += [f"- {w}" for w in warnings]

    L += [
        "",
        "## 1. 本命核心摘要",
        "",
        f"- 紫微四柱：{' '.join(chart['basic']['four_pillars'])}；{chart['basic']['five_element_bureau']}。",
        "- 生年四化：" + "；".join(f"{h}={v['star']}@{v['palace']}" for h, v in chart["natal_sihua"].items()),
        f"- 命宫：{chart['basic']['life_palace_branch']}；身宫：{chart['basic']['body_palace_branch']}。",
    ]
    for name in ("命宫", "福德宫", "迁移宫"):
        L += _palace_profile_lines(chart, name)
    L += ["", "### 八字摘要", ""]
    L += _bazi_lines(bazi)
    L += ["", "### 生年忌与三才定调证据", ""]
    L += _rule_evidence(any_matches, {"natal_sihua_palace", "palace_branch_class", "life_self_hua"})

    L += _pattern_section(chart, rules, any_matches)

    L += ["", "## 3. 主题底盘", ""]
    category_payload = {}
    cross_matches = []
    baseline_rules: dict[str, dict] = {}
    guard_rules: dict[str, dict] = {}
    for category, palace_name in CATEGORY_PALACE.items():
        facts = _topic_facts(chart, hs_now, category)
        matched = match_rules(rules, facts)
        cross_matches.extend(matched)
        natal_matches = _dedup_matches(matched, NATAL_SIGNAL_TYPES)
        operation_matches = _dedup_matches(matched, OPERATION_SIGNAL_TYPES)
        for m in matched:
            ct = m["rule"].get("condition_type")
            if ct == "guard":
                guard_rules[m["rule"]["rule_id"]] = m["rule"]
            elif ct not in NATAL_SIGNAL_TYPES and ct not in OPERATION_SIGNAL_TYPES:
                baseline_rules[m["rule"]["rule_id"]] = m["rule"]
        category_payload[category] = {
            "palace": palace_name,
            "natal_rule_ids": [m["rule"]["rule_id"] for m in natal_matches],
            "operation_rule_ids": [m["rule"]["rule_id"] for m in operation_matches],
        }
        L += ["", f"### {category}底盘（本命{palace_name}）", ""]
        L += _palace_profile_lines(chart, palace_name)
        L += ["- 白话底色证据："]
        L += [f"  {line}" for line in _rule_evidence(natal_matches, NATAL_SIGNAL_TYPES)]
        L += ["- 当前运限证据："]
        L += [f"  {line}" for line in _rule_evidence(operation_matches, OPERATION_SIGNAL_TYPES)]
        possible = [m["rule"].get("possible_events") for m in natal_matches + operation_matches if m["rule"].get("possible_events")]
        risks = [m["rule"].get("risk_points") for m in natal_matches + operation_matches if m["rule"].get("risk_points")]
        L.append(f"- 可能表现：{'；'.join(possible[:4]) if possible else '规则信号不足，需结合报告层保守展开。'}")
        L.append(f"- 注意事项：{'；'.join(risks[:4]) if risks else '无明确风险规则，保持边界措辞。'}")

    decade_lines, decade_payload = _decade_section(chart, birth_date, birth_time, gender, nominal_now, rules)
    L += decade_lines

    current_decade = next((d for d in decade_payload if d["current"]), None)
    L += ["", "## 5. 当前大限详解", ""]
    if current_decade:
        d = hs_now["scopes"]["大限"]
        L += [
            f"- 当前大限：{current_decade['range'][0]}-{current_decade['range'][1]}虚岁，{d['ganzhi']}。",
            f"- 十年主轴：大限命宫叠本命{d['life_palace_overlay_on']}；大限四化：{_sihua_line(d['sihua'])}",
            "- 大限命/财/官忌入忌出判定：",
        ]
        L += _ji_in_out_lines(chart, d)
        for category, palace_name in CATEGORY_PALACE.items():
            facts = _topic_facts(chart, hs_now, category)
            src = facts.get("decade_topic_palace_natal")
            L += ["", f"### 当前大限 - {category}", f"- 大限{palace_name}叠本命：{src or '未找到'}"]
            if src:
                L += _flights_lines(fly_from_palace(chart["palaces"], src))
            L += _rule_evidence(match_rules(rules, facts), OPERATION_SIGNAL_TYPES)
    else:
        L.append("- 未定位当前大限。")

    L += ["", "## 6. 年度展望", "", "- 组织顺序：大限定方向（定数），流年定时点（应数）。"]
    future_years = []
    for year in (as_of_year, as_of_year + 1):
        lines, payload = _year_section(chart, birth_date, birth_time, gender, year, rules)
        L += lines
        future_years.append(payload)

    month_lines, month_payload = _months_section(birth_date, birth_time, gender, as_of_year, hs_now, chart, rules)
    L += month_lines

    cross_selected = []
    for m in _dedup_matches(cross_matches, None):
        rid = m["rule"]["rule_id"]
        if rid.startswith(("JJ08_", "JJ12_", "JJ17_", "JJ18_")):
            cross_selected.append(m)
    L += ["", "## 8. 交叉判断", ""]
    if cross_selected:
        L += [f"- {_rule_line(m['rule'], m['why'])}" for m in cross_selected]
    else:
        L.append("- 未命中 JJ08/JJ12/JJ17/JJ18 交叉规则；报告层不得自由联想交叉因果。")
    L += [
        "",
        "## 9. 输出给报告 prompt 的证据卡片",
        "",
        "- 格局证据：见第 2 章，必须按规则字段展开。",
        "- 主题证据：见第 3 章，每类含底盘、运限、可能表现、注意事项。",
        "- 已行阶段：见第 4 章，只可写可能表现和校准问卷。",
        "- 当前阶段：见第 5 章，以大限命/财/官忌入忌出判定为确定性字段。",
        "- 年度应期：见第 6 章，只写年度主轴与可能场景。",
        "- 月度窗口：见第 7 章，只写触发参考。",
        "- 交叉判断：见第 8 章，只有命中规则才能写交叉牵动。",
        "",
        "## 10. 基础象义与风险守则",
        "",
        f"### 基础象义（{len(baseline_rules)} 条）",
    ]
    L += [f"- **{rid}**：{r.get('interpretation', '')}" for rid, r in baseline_rules.items()]
    L += ["", f"### 风险守则（{len(guard_rules)} 条）"]
    L += [f"- **{rid}**：{r.get('interpretation', '')}" for rid, r in guard_rules.items()]

    facts_payload = {
        "version": "panorama_v2",
        "birth": original_birth,
        "effective_birth": {"date": birth_date, "time": birth_time, "gender": gender},
        "as_of": as_of,
        "nominal_age": nominal_now,
        "warnings": warnings,
        "patterns": chart.get("patterns", []),
        "bazi": bazi,
        "bazi_yongji": yongji,
        "categories": category_payload,
        "decades": decade_payload,
        "future_years": future_years,
        "months": month_payload,
    }
    return {"package": "\n".join(L) + "\n", "facts": facts_payload}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--birth-date", required=True)
    ap.add_argument("--birth-time", required=True)
    ap.add_argument("--gender", required=True, choices=["男", "女"])
    ap.add_argument("--as-of", help="基准时点 YYYY-M-D，默认今天")
    ap.add_argument("--place", help="出生地城市名（启用真太阳时校正），如 北京 / 台北")
    ap.add_argument("--longitude", type=float, help="出生地东经度数（替代 --place）")
    ap.add_argument("--out-dir", help="输出目录，默认 data/records/readings")
    ap.add_argument("--name", help="命主/客户名，用于 readings 子文件夹标注")
    args = ap.parse_args()

    as_of = args.as_of or datetime.now().strftime("%Y-%-m-%-d")
    result = build_panorama(
        args.birth_date,
        args.birth_time,
        args.gender,
        as_of,
        place=args.place,
        longitude=args.longitude,
    )

    label = args.name or f"panorama-{args.gender}-{args.birth_date}"
    target_dir, stamp = prepare_run_dir(Path(args.out_dir) if args.out_dir else None, f"{safe_label(label)}-panorama")
    package_path = target_dir / "panorama_package.md"
    facts_path = target_dir / "panorama_facts.json"
    package_path.write_text(result["package"], encoding="utf-8")
    facts_path.write_text(json.dumps(result["facts"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"run_dir": str(target_dir), "run_id": stamp, "package_path": str(package_path), "facts_path": str(facts_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
