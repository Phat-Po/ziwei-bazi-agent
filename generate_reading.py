"""生成问卦 prompt 包。

入口支持 current_question.json，一次性产出 prompt package、facts 和 matched_rules。
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from extract_facts import build_context, load_question
from engine.flying_hua import san_fang_si_zheng
from match_rules import load_rules, match_rules
from reading_archive import label_from_question, prepare_run_dir


SIGNAL_TYPES = {"flying_hua", "flying_hua_chong", "self_hua", "overlay", "scope_sihua",
                 "trigram_relation", "month_trigger", "month_triple_overlay"}


def _render_flights(lines: list, title: str, flights: list) -> None:
    lines += ["", f"### {title}", ""]
    for f in flights:
        if f["found"]:
            lines.append(f"- 化{f['hua']}→{f['star']} 入{f['target_palace']}，冲{f['opposite_palace']}")
        else:
            lines.append(f"- 化{f['hua']}→{f['star']}（不在盘面主辅星，视为无落点）")


def render_package(question: dict, chart: dict, facts: dict, matched: list[dict]) -> str:
    args = SimpleNamespace(**question)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 问卦 Prompt 包",
        "",
        f"- 生成时间：{now}",
        f"- 问题：{args.question}",
        f"- 主题：{args.topic}（主题宫：{facts['topic_palace']}）",
        f"- 目标时刻：{args.target}",
    ]

    if facts.get("warnings"):
        lines += ["", "## ⚠️ 数据警告（报告中必须如实转述）", ""]
        for w in facts["warnings"]:
            lines.append(f"- {w}")

    lines += [
        "",
        "## 使用说明（给 Claude）",
        "",
        "严格按 `prompts/report_prompt.md` 的禁止/必须/输出格式生成报告。",
        "只可使用本包内事实与命中规则，禁止自行引入盘外信息或用户现实背景。",
        "",
        "## 一、命盘事实",
        "",
        f"- 命主：{chart['basic']['gender']}，{chart['basic']['solar_date']}，四柱 {' '.join(chart['basic']['four_pillars'])}，{chart['basic']['five_element_bureau']}",
        "- 生年四化：" + "；".join(f"{h}={v['star']}@{v['palace']}" for h, v in chart["natal_sihua"].items()),
        f"- 当前大限：{facts['decade']['ganzhi']}（本命{facts['decade']['natal_palace']}，{facts['decade']['age_range']}虚岁）",
        "- 大限四化：" + "；".join(f"{h}={v['star']}（本命{v['natal_palace']}）" for h, v in facts["decade"]["sihua"].items()),
        f"- 流年：{facts['yearly']['ganzhi']}，虚岁{facts['nominal_age']}（周岁{facts.get('actual_age', '?')}），流年命宫叠本命**{facts['yearly']['life_on']}**",
        "- 流年四化：" + "；".join(f"{h}={v['star']}（本命{v['natal_palace']}）" for h, v in facts["yearly"]["sihua"].items()),
    ]

    monthly = facts.get("monthly", {})
    if monthly:
        boundary = monthly.get("boundary", {})
        boundary_note = f"，公历{boundary['start']}~{boundary['end']}" if boundary else ""
        lines += [
            f"- 流月：{monthly['ganzhi']}（{boundary.get('lunar_name', '')}{boundary_note}），流月命宫叠本命**{monthly.get('life_on', '?')}**",
            "- 流月四化：" + "；".join(f"{h}={v['star']}（本命{v['natal_palace']}）" for h, v in monthly["sihua"].items()),
        ]

    ntp = facts.get("natal_topic_palace")
    if ntp:
        self_hua = "、".join(f"{h['star']}{h['type']}自化{h['hua']}" for h in ntp["self_hua"]) or "无"
        lines.append(
            f"- 本命{facts['topic_palace']}[{ntp['stem_branch']}]：主星 {'、'.join(ntp['major_stars']) or '无'}；生年四化 {'、'.join(ntp['natal_hua']) or '无'}；自化 {self_hua}"
        )

    if facts.get("decade_topic_flying"):
        _render_flights(lines, f"大限{facts['topic_palace']}立极飞化（叠本命{facts['decade_topic_palace_natal']}，宫干{facts['decade_topic_flying'][0]['stem']}）", facts["decade_topic_flying"])
    if facts.get("decade_life_flying"):
        _render_flights(lines, f"大限命宫立极飞化（叠本命{facts['decade']['natal_palace']}，宫干{facts['decade_life_flying'][0]['stem']}）", facts["decade_life_flying"])
    if facts.get("topic_flying"):
        _render_flights(lines, f"流年{facts['topic_palace']}立极飞化（叠本命{facts['yearly_topic_palace_natal']}，宫干{facts['topic_flying'][0]['stem']}）", facts["topic_flying"])
    if facts.get("life_flying"):
        _render_flights(lines, f"流年命宫立极飞化（叠本命{facts['yearly']['life_on']}，宫干{facts['life_flying'][0]['stem']}）", facts["life_flying"])
    if facts.get("monthly_topic_flying"):
        _render_flights(lines, f"流月{facts['topic_palace']}立极飞化（叠本命{facts['monthly_topic_palace_natal']}，宫干{facts['monthly_topic_flying'][0]['stem']}）", facts["monthly_topic_flying"])
    if facts.get("monthly_life_flying"):
        _render_flights(lines, f"流月命宫立极飞化（叠本命{facts['monthly']['life_on']}，宫干{facts['monthly_life_flying'][0]['stem']}）", facts["monthly_life_flying"])

    if facts.get("hexagram"):
        h = facts["hexagram"]
        lines += [
            "",
            "## 二、时间卦",
            "",
            f"- 本卦 {h['ben_gua']['name']}，互卦 {h['hu_gua']['name']}，变卦 {h['bian_gua']['name']}，动爻第{h['moving_line']}爻",
            f"- 体 {h['ti']['trigram']}({h['ti']['element']}) / 用 {h['yong']['trigram']}({h['yong']['element']}) → **{h['ti_yong_relation']}**",
        ]
    else:
        lines += ["", "## 二、时间卦", "", "- 未使用"]

    signal = [m for m in matched if m["rule"].get("condition_type") in SIGNAL_TYPES]
    guard = [m for m in matched if m["rule"].get("condition_type") == "guard"]
    baseline = [m for m in matched if m not in signal and m not in guard]

    lines += ["", f"## 三、盘面信号规则（{len(signal)} 条，因盘而异，解读主体）", ""]
    for m in signal:
        r = m["rule"]
        lines.append(f"### {r['rule_id']}（{r.get('school','')}/{r.get('layer','')}，置信度{r.get('confidence','中')}）")
        lines.append(f"- 命中原因：{m['why']}")
        lines.append(f"- 象义：{r['interpretation']}")
        if r.get("possible_events") and r["possible_events"] != "-":
            lines.append(f"- 可能事件：{r['possible_events']}")
        if r.get("risk_points") and r["risk_points"] != "-":
            lines.append(f"- 风险：{r['risk_points']}")
        if r.get("active_advice"):
            lines.append(f"- 宜：{r['active_advice']}")
        if r.get("pause_advice") and r["pause_advice"] != "-":
            lines.append(f"- 忌：{r['pause_advice']}")
        if r.get("avoid_claims"):
            lines.append(f"- 禁语：{r['avoid_claims']}")
        lines.append("")

    lines += [f"## 四、基础象义（{len(baseline)} 条，通用底盘，作背景参考）", ""]
    for m in baseline:
        r = m["rule"]
        lines.append(f"- **{r['rule_id']}**（{m['why']}）：{r['interpretation']}")

    lines += ["", f"## 五、风险守则（{len(guard)} 条，恒定生效，报告措辞必须遵守）", ""]
    for m in guard:
        r = m["rule"]
        lines.append(f"- **{r['rule_id']}**：{r['interpretation']}")
    lines.append("")
    return "\n".join(lines)


def render_deep_package(question: dict, chart: dict, facts: dict, matched: list[dict],
                        rules: list[dict], bazi: dict | None = None) -> str:
    """Deep package for interactive dialogue mode.

    Includes everything from render_package() plus three extra sections:
    - Full 12-palace reference (for cross-palace analysis)
    - Pattern/格局 detection with rule interpretations
    - BaZi cross-validation summary (用神/忌神)
    """
    base = render_package(question, chart, facts, matched)
    lines = [base]

    # ── 六、完整命盘参考（十二宫全量） ──
    lines += [
        "## 六、完整命盘参考（十二宫全量）",
        "",
        "供 AI 跨宫串联分析使用。每宫列出主星、辅星、生年四化、自化、三方四正、宫干飞化。",
        "",
    ]

    for p in chart["palaces"]:
        name = p["name"]
        sb = p["stem_branch"]
        major = "、".join(
            f"{s['name']}[{s.get('brightness', '-')}]" for s in p["major_stars"]
        ) or "无"
        assist = "、".join(s["name"] for s in p["assist_stars"]) or "无"
        misc = "、".join(p.get("misc_stars", [])) or "无"

        natal_hua = "、".join(
            f"{s['name']}生年{s['natal_hua']}"
            for s in p["major_stars"] + p["assist_stars"]
            if s.get("natal_hua")
        ) or "无"

        self_hua = "、".join(
            f"{h['star']}{h['type']}自化{h['hua']}" for h in p["self_hua"]
        ) or "无"

        sfsz = san_fang_si_zheng(chart["palaces"], name)
        sfsz_str = f"本宫{sfsz['本宫']}，对宫{sfsz['对宫']}，三合{'、'.join(sfsz['三合'])}"

        fly = "；".join(
            f"{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}" if f.get("found")
            else f"{f['hua']}→{f['star']}无落点"
            for f in p.get("flying_hua", [])
        ) or "无"

        lines += [
            f"### {name}[{sb}]",
            f"- 主星：{major}",
            f"- 辅星：{assist}",
            f"- 杂曜：{misc}",
            f"- 生年四化：{natal_hua}",
            f"- 自化：{self_hua}",
            f"- 三方四正：{sfsz_str}",
            f"- 宫干飞化：{fly}",
            "",
        ]

    # ── 七、格局检测 ──
    lines += ["## 七、格局检测", ""]

    patterns = chart.get("patterns", [])
    if not patterns:
        lines.append("- 本盘未检出成格格局。")
    else:
        pattern_rules = {
            r.get("pattern_id"): r
            for r in rules
            if r.get("condition_type") == "pattern" and r.get("enabled")
        }
        lines.append(f"- 检出 {len(patterns)} 个格局：" + "、".join(p["name"] for p in patterns))
        lines.append("")
        for p in patterns:
            r = pattern_rules.get(p["pattern_id"], {})
            lines.append(f"### {p['name']}")
            lines.append(f"- 成格依据：{p['why']}")
            if p.get("school_note"):
                lines.append(f"- 学派备注：{p['school_note']}")
            lines.append(f"- 格局类型：{p.get('kind', '未标注')}")
            lines.append(f"- 规则解读：{r.get('interpretation', '规则库未收录此格局的详细解读。')}")
            if r.get("possible_events") and r["possible_events"] != "-":
                lines.append(f"- 可能表现：{r['possible_events']}")
            if r.get("risk_points") and r["risk_points"] != "-":
                lines.append(f"- 代价/风险：{r['risk_points']}")
            if r.get("active_advice"):
                lines.append(f"- 宜：{r['active_advice']}")
            if r.get("avoid_claims"):
                lines.append(f"- 禁语：{r['avoid_claims']}")
            lines.append("")

    # ── 八、八字交叉检验 ──
    lines += ["## 八、八字交叉检验", ""]

    yongji = facts.get("bazi_yongji", {})
    if bazi:
        lines.append(f"- 八字四柱：{' '.join(bazi['pillars'])}")
        lines.append(f"- 日主：{bazi['day_master']}（{bazi['day_master_element']}）")
        lines.append("- 五行分布：" + "、".join(f"{k}×{v}" for k, v in bazi["elements"].items()))
        lines.append(f"- 起运：{bazi['qiyun']['rule']}，公历 {bazi['qiyun']['start_solar_date']} 起")

    if yongji:
        lines.append(f"- 日主强弱：{yongji.get('day_master_strength', '未判定')}")
        if yongji.get("yong_shen"):
            lines.append(f"- 用神：{'、'.join(yongji['yong_shen'])}")
        if yongji.get("ji_shen"):
            lines.append(f"- 忌神：{'、'.join(yongji['ji_shen'])}")
        if yongji.get("rationale"):
            lines.append(f"- 理据：{yongji['rationale']}")
        if yongji.get("warnings"):
            lines.append("")
            lines.append("### 忌神警告")
            for w in yongji["warnings"]:
                lines.append(f"- {w}")
        if yongji.get("ji_mapping"):
            lines.append("")
            lines.append("### 忌神现实映射")
            for el, items in yongji["ji_mapping"].items():
                for item in items:
                    lines.append(f"- {item}")
    else:
        lines.append("- 八字数据不可用，跳过交叉检验。")

    lines.append("")
    return "\n".join(lines)


def run_question(question: dict, out_dir: Path | None = None, mode: str = "deep") -> dict:
    ctx = build_context(question)
    rules = load_rules()
    matched = match_rules(rules, ctx["facts"])

    if mode == "deep":
        package = render_deep_package(
            ctx["question"], ctx["chart"], ctx["facts"], matched, rules,
            bazi=ctx.get("bazi"),
        )
    else:
        package = render_package(ctx["question"], ctx["chart"], ctx["facts"], matched)

    target_dir, stamp = prepare_run_dir(out_dir, label_from_question(ctx["question"]))
    package_path = target_dir / "package.md"
    facts_path = target_dir / "facts.json"
    matched_path = target_dir / "matched_rules.json"

    package_path.write_text(package, encoding="utf-8")
    facts_path.write_text(
        json.dumps({"question": ctx["question"], "facts": ctx["facts"], "hexagram": ctx["hexagram"]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    matched_path.write_text(json.dumps(matched, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "run_dir": str(target_dir),
        "run_id": stamp,
        "package_path": str(package_path),
        "facts_path": str(facts_path),
        "matched_rules_path": str(matched_path),
        "matched_count": len(matched),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="current_question.json")
    ap.add_argument("--out-dir", help="output directory, default data/records/readings")
    ap.add_argument("--mode", choices=["deep", "report"], default="deep",
                    help="deep=互动对话包（默认），report=旧报告模式")
    args = ap.parse_args()

    result = run_question(load_question(Path(args.input)), Path(args.out_dir) if args.out_dir else None, mode=args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
