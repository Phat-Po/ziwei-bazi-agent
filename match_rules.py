"""规则匹配：facts + rules.json -> matched_rules。

本模块只做确定性规则匹配，不排盘、不调用 LLM。
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).parent


def load_rules(path: Path | None = None) -> list[dict]:
    rules_path = path or ROOT / "data/rules/rules.json"
    return json.loads(rules_path.read_text(encoding="utf-8"))["rules"]


def match_rules(rules: list[dict], facts: dict) -> list[dict]:
    matched = []

    def hit(r: dict, why: str) -> None:
        matched.append({"rule": r, "why": why})

    involved_stars = set()
    for _, v in facts["yearly"]["sihua"].items():
        involved_stars.add(v["star"])
    for _, v in facts.get("decade", {}).get("sihua", {}).items():
        involved_stars.add(v["star"])
    for _, v in facts.get("monthly", {}).get("sihua", {}).items():
        involved_stars.add(v["star"])
    for f in facts.get("topic_flying", []) + facts.get("decade_topic_flying", []) + facts.get("monthly_topic_flying", []):
        involved_stars.add(f["star"])
    ntp = facts.get("natal_topic_palace") or {}
    involved_stars.update(ntp.get("major_stars", []))

    for r in rules:
        if not r.get("enabled"):
            continue
        ct = r.get("condition_type")
        if ct == "guard":
            hit(r, "风险限制规则恒定生效")
        elif ct == "sihua":
            hit(r, "四化基础象义")
        elif ct == "palace" and r.get("target_palace") == facts["topic_palace"]:
            hit(r, f"本次主题宫 = {facts['topic_palace']}")
        elif ct == "palace" and r.get("target_palace") == facts["yearly"]["life_on"]:
            hit(r, f"流年命宫叠本命{facts['yearly']['life_on']}")
        elif ct == "star" and r.get("target_star") in involved_stars:
            hit(r, f"星曜 {r['target_star']} 出现在流年四化/主题宫/飞化落点")
        elif ct == "self_hua":
            for h in ntp.get("self_hua", []):
                if h["hua"] == r.get("hua_type") and h["type"] == r.get("self_hua_type"):
                    hit(r, f"主题宫{facts['topic_palace']} {h['star']}{h['type']}自化{h['hua']}")
        elif ct == "pattern":
            for p in facts.get("patterns", []):
                if p["pattern_id"] == r.get("pattern_id"):
                    note = f"；{p['school_note']}" if p.get("school_note") else ""
                    hit(r, f"格局成立：{p['name']}（{p['why']}{note}）")
        elif ct == "life_self_hua":
            for h in facts.get("natal_life_palace", {}).get("self_hua", []):
                if h["hua"] == r.get("hua_type") and h["type"] == r.get("self_hua_type"):
                    hit(r, f"本命命宫 {h['star']}{h['type']}自化{h['hua']}")
        elif ct == "sfsz_star":
            sfsz = facts.get("topic_sfsz", {})
            if r.get("target_star") in sfsz.get("stars", []):
                hit(r, f"主题宫{facts['topic_palace']}三方四正会{r['target_star']}")
        elif ct == "sfsz_star_group":
            sfsz_stars = set(facts.get("topic_sfsz", {}).get("stars", []))
            group = set(r.get("target_stars", []))
            if group and group <= sfsz_stars:
                hit(r, f"主题宫{facts['topic_palace']}三方四正齐会{('、'.join(sorted(group)))}")
        elif ct == "sfsz_natal_hua":
            sfsz = facts.get("topic_sfsz", {})
            if r.get("hua_type") in sfsz.get("natal_hua_seen", []):
                hit(r, f"主题宫{facts['topic_palace']}三方四正会照生年{r['hua_type']}")
        elif ct == "sfsz_sha_count":
            sfsz = facts.get("topic_sfsz")
            if sfsz is not None:
                n = sfsz.get("sha_count", 0)
                lo = r.get("min_count")
                hi = r.get("max_count")
                if (lo is None or n >= lo) and (hi is None or n <= hi):
                    hit(r, f"主题宫{facts['topic_palace']}三方四正会煞 {n} 颗")
        elif ct == "sfsz_luma":
            sfsz = facts.get("topic_sfsz", {})
            stars = set(sfsz.get("stars", []))
            if "天马" in stars and ("禄存" in stars or "禄" in sfsz.get("natal_hua_seen", [])):
                hit(r, f"主题宫{facts['topic_palace']}三方四正禄马交会（天马＋{'禄存' if '禄存' in stars else '生年禄'}）")
        elif ct == "topic_misc_star":
            if r.get("target_star") in ntp.get("misc_stars", []):
                hit(r, f"主题宫{facts['topic_palace']}坐{r['target_star']}")
        elif ct == "topic_star_pair":
            majors = set(ntp.get("major_stars", []))
            pair = set(r.get("target_stars", []))
            if pair and pair <= majors:
                hit(r, f"主题宫{facts['topic_palace']} {('、'.join(sorted(pair)))}同宫")
        elif ct == "topic_star_brightness":
            b = ntp.get("major_star_brightness", {}).get(r.get("target_star"))
            if b and b in set(r.get("brightness_in", [])):
                hit(r, f"主题宫{facts['topic_palace']} {r['target_star']}亮度为{b}（iztro口径，降权参考）")
        elif ct == "natal_palace_fly":
            for f in facts.get("natal_flying", []):
                if f["source"] != r.get("source_palace") or f["hua"] != r.get("hua_type"):
                    continue
                if r.get("to_opposite") and f["opposite"] != f["source"]:
                    continue
                if r.get("target_palace") and f["target"] != r["target_palace"]:
                    continue
                if r.get("chong_palace") and f["opposite"] != r["chong_palace"]:
                    continue
                if r.get("target_in") and f["target"] not in r["target_in"]:
                    continue
                if r.get("target_branch_class") and f.get("target_branch_class") != r["target_branch_class"]:
                    continue
                hit(r, f"本命{f['source']}宫干化{f['hua']}→{f['star']}入{f['target']}冲{f['opposite']}")
        elif ct == "natal_sihua_palace":
            if facts.get("natal_sihua_palace", {}).get(r.get("hua_type")) == r.get("target_palace"):
                hit(r, f"生年{r['hua_type']}落{r['target_palace']}")
        elif ct == "palace_branch_class":
            if facts.get("palace_branch_class", {}).get(r.get("target_palace")) == r.get("branch_class"):
                hit(r, f"本命{r['target_palace']}坐{r['branch_class']}地")
        elif ct == "palace_self_hua":
            for h in facts.get("self_hua_map", {}).get(r.get("target_palace"), []):
                if h["hua"] == r.get("hua_type") and (not r.get("self_hua_type") or h["type"] == r["self_hua_type"]):
                    hit(r, f"本命{r['target_palace']} {h['star']}{h['type']}自化{h['hua']}")
        elif ct == "flying_hua":
            src = r.get("source_palace", "")
            if src == f"流年{facts['topic_palace']}":
                for f in facts.get("topic_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        hit(r, f"{f['source_label']}化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
            elif src == "流年命宫":
                for f in facts.get("life_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        hit(r, f"流年命宫（叠本命{facts['yearly']['life_on']}）化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
            elif src == "大限主题宫":
                for f in facts.get("decade_topic_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        if r.get("target_in") and f["target_palace"] not in r["target_in"]:
                            continue
                        hit(r, f"{f['source_label']}化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
            elif src == "大限命宫":
                for f in facts.get("decade_life_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        hit(r, f"{f['source_label']}化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
            elif src == f"流月{facts['topic_palace']}":
                for f in facts.get("monthly_topic_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        hit(r, f"{f['source_label']}化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
            elif src == "流月命宫":
                for f in facts.get("monthly_life_flying", []):
                    if f["hua"] == r.get("hua_type") and f["found"]:
                        m_life = facts.get("monthly", {}).get("life_on", "?")
                        hit(r, f"流月命宫（叠本命{m_life}）化{f['hua']}→{f['star']}入{f['target_palace']}冲{f['opposite_palace']}")
        elif ct == "flying_hua_chong":
            all_flights = (facts.get("topic_flying", []) + facts.get("life_flying", [])
                           + facts.get("decade_topic_flying", []) + facts.get("decade_life_flying", [])
                           + facts.get("monthly_topic_flying", []) + facts.get("monthly_life_flying", []))
            for f in all_flights:
                if f["hua"] == r.get("hua_type") and f.get("opposite_palace") == r.get("opposite_palace"):
                    hit(r, f"{f.get('source_label', '')}化{f['hua']}落{f['target_palace']}冲{r['opposite_palace']}")
        elif ct == "scope_sihua":
            layer = r.get("layer", "流年")
            scope_map = {"大限": "decade", "流年": "yearly", "流月": "monthly"}
            scope = facts.get(scope_map.get(layer, "yearly"), {})
            v = scope.get("sihua", {}).get(r.get("hua_type"))
            if v:
                if r.get("relation") == "坐主题宫" and v.get("natal_palace") == facts["topic_palace"]:
                    hit(r, f"{layer}化{r['hua_type']}星{v['star']}正坐本命主题宫{facts['topic_palace']}")
                elif r.get("relation") == "冲主题宫" and v.get("opposite_palace") == facts["topic_palace"]:
                    hit(r, f"{layer}化{r['hua_type']}星{v['star']}落{v['natal_palace']}，冲本命主题宫{facts['topic_palace']}")
        elif ct == "overlay":
            if r["rule_id"] == "OVERLAY_YEAR_ON_NATAL_JI" and facts.get("yearly_life_on_natal_ji"):
                hit(r, "流年命宫叠入带生年忌之本命宫")
            elif r["rule_id"] == "OVERLAY_DECADE_YEAR_SAME" and facts.get("decade_year_same_natal"):
                hit(r, "大限宫与流年命宫叠同一本命宫")
            elif r["rule_id"] == "OVERLAY_MONTH_DECADE_SAME":
                m_life = facts.get("monthly", {}).get("life_on")
                d_life = facts.get("decade", {}).get("sihua", {})
                d_natal = facts.get("decade", {}).get("natal_palace")
                if m_life and m_life == facts.get("decade", {}).get("natal_palace"):
                    hit(r, f"流月命宫叠大限命宫（同叠本命{m_life}）")
            elif r["rule_id"] == "OVERLAY_MONTH_YEAR_SAME":
                m_life = facts.get("monthly", {}).get("life_on")
                y_life = facts.get("yearly", {}).get("life_on")
                if m_life and m_life == y_life:
                    hit(r, f"流月命宫叠流年命宫（同叠本命{m_life}）")
            elif r["rule_id"] == "OVERLAY_MONTH_ON_NATAL_JI":
                m_life = facts.get("monthly", {}).get("life_on")
                ji_palace = facts.get("natal_sihua_palace", {}).get("忌")
                if m_life and m_life == ji_palace:
                    hit(r, f"流月命宫叠入带生年忌之本命{m_life}")
        elif ct == "month_trigger":
            m_sihua = facts.get("monthly", {}).get("sihua", {})
            y_sihua = facts.get("yearly", {}).get("sihua", {})
            tt = r.get("trigger_type")
            if tt == "same_star_double_hua":
                hy, hm = r.get("hua_year"), r.get("hua_month")
                y_v = y_sihua.get(hy, {})
                m_v = m_sihua.get(hm, {})
                if y_v.get("star") and y_v["star"] == m_v.get("star"):
                    hit(r, f"流年{hy}与流月{hm}同化{y_v['star']}（双{hm}同星）")
            elif tt == "lu_ji_same_palace":
                for hy, hm in [("忌", "禄"), ("禄", "忌")]:
                    yp = y_sihua.get(hy, {}).get("natal_palace")
                    mp = m_sihua.get(hm, {}).get("natal_palace")
                    if yp and yp == mp:
                        hit(r, f"流年{hy}落{yp}，流月{hm}同落{mp}（禄忌同宫）")
        elif ct == "month_triple_overlay":
            m_life = facts.get("monthly", {}).get("life_on")
            y_life = facts.get("yearly", {}).get("life_on")
            d_natal = facts.get("decade", {}).get("natal_palace")
            if m_life and m_life == y_life and m_life == d_natal:
                hit(r, f"流月/流年/大限命宫三重叠加于本命{m_life}（极罕见共振）")
        elif ct in ("trigram", "trigram_relation") and facts.get("hexagram"):
            rel = facts["hexagram"]["ti_yong_relation"]
            if ct == "trigram":
                hit(r, "本次使用时间卦")
            elif r.get("relation") == rel:
                hit(r, f"体用关系 = {rel}")

    dedup = {}
    for m in matched:
        rid = m["rule"]["rule_id"]
        if rid in dedup:
            dedup[rid]["why"] += "；" + m["why"]
        else:
            dedup[rid] = m
    order = {"高": 0, "中高": 1, "中": 2, "低": 3}
    return sorted(
        dedup.values(),
        key=lambda m: (
            m["rule"].get("condition_type") == "guard",
            order.get(m["rule"].get("impact_level", "中"), 2),
        ),
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--facts", required=True, help="facts JSON generated by extract_facts.py")
    ap.add_argument("--rules", help="rules.json path")
    ap.add_argument("--out", help="matched_rules JSON output path")
    args = ap.parse_args()

    facts_payload = json.loads(Path(args.facts).read_text(encoding="utf-8"))
    facts = facts_payload.get("facts", facts_payload)
    matched = match_rules(load_rules(Path(args.rules) if args.rules else None), facts)
    text = json.dumps(matched, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(args.out)
    else:
        print(text)


if __name__ == "__main__":
    main()
