"""规则匹配回归基线。

固定 golden 问题 -> facts -> match_rules，比对命中 rule_id 集合是否与
golden/expected_matched_rules.json 一致。规则库或匹配逻辑改动后跑一次，
静默漂移会在这里暴露。

用法：
  .venv/bin/python verify_rules.py            # 校验
  .venv/bin/python verify_rules.py --update   # 有意变更后重建基线
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from extract_facts import build_context
from match_rules import load_rules, match_rules

BASELINE = ROOT / "golden/expected_matched_rules.json"

# golden 生辰 + 固定问题矩阵（target 固定，保证确定性）
CASES = [
    {"id": "wealth_2026", "question": {"birth": {"date": "1988-8-8", "time": "9:00", "gender": "男"},
     "question": "2026年财运如何", "topic": "财运", "target": "2026-7-4 15:37", "use_hexagram": True}},
    {"id": "love_2026", "question": {"birth": {"date": "1988-8-8", "time": "9:00", "gender": "男"},
     "question": "2026年感情如何", "topic": "感情", "target": "2026-7-4 15:37", "use_hexagram": False}},
    {"id": "career_2026", "question": {"birth": {"date": "1988-8-8", "time": "9:00", "gender": "男"},
     "question": "2026年事业如何", "topic": "事业", "target": "2026-7-4 15:37", "use_hexagram": False}},
]


def current_hits() -> dict:
    rules = load_rules()
    out = {}
    for case in CASES:
        ctx = build_context(dict(case["question"]))
        matched = match_rules(rules, ctx["facts"])
        out[case["id"]] = sorted(m["rule"]["rule_id"] for m in matched)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true", help="重建基线")
    args = ap.parse_args()

    hits = current_hits()
    if args.update or not BASELINE.exists():
        BASELINE.write_text(json.dumps(hits, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"baseline written -> {BASELINE}")
        for cid, ids in hits.items():
            print(f"  {cid}: {len(ids)} rules")
        return

    expected = json.loads(BASELINE.read_text(encoding="utf-8"))
    failed = False
    for cid, ids in hits.items():
        exp = set(expected.get(cid, []))
        got = set(ids)
        missing, extra = exp - got, got - exp
        if missing or extra:
            failed = True
            print(f"❌ {cid}:")
            if missing:
                print(f"   缺失命中: {sorted(missing)}")
            if extra:
                print(f"   新增命中: {sorted(extra)}")
        else:
            print(f"✅ {cid}: {len(got)} rules，与基线一致")
    if failed:
        print("\n规则命中集合与基线不一致。若为有意变更，跑 --update 重建基线。")
        sys.exit(1)


if __name__ == "__main__":
    main()
