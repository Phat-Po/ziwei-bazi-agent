"""问卦统一入口。

推荐用法：
  .venv/bin/python ask.py --input data/records/current_question.example.json

兼容旧用法：
  .venv/bin/python ask.py \
    --birth-date 1988-8-8 --birth-time 9:00 --gender 男 \
    --question "2026年财运如何" --topic 财运 \
    --target "2026-7-4 15:37" [--hexagram]
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from extract_facts import TOPIC_PALACE, load_question, normalize_question
from generate_reading import run_question


def question_from_args(args: argparse.Namespace) -> dict:
    if args.input:
        question = load_question(Path(args.input))
        if args.name:
            question["name"] = args.name
        return question
    question = normalize_question(
        {
            "birth": {
                "date": args.birth_date,
                "time": args.birth_time,
                "gender": args.gender,
            },
            "name": args.name,
            "question": args.question,
            "topic": args.topic,
            "target": args.target,
            "use_hexagram": args.hexagram,
        }
    )
    return question


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", help="current_question.json")
    ap.add_argument("--out-dir", help="output directory, default data/records/readings")
    ap.add_argument("--name", help="命主/客户名，用于 readings 子文件夹标注")
    ap.add_argument("--mode", choices=["deep", "report"], default="deep",
                    help="deep=互动对话包（默认），report=旧报告模式")

    ap.add_argument("--birth-date")
    ap.add_argument("--birth-time")
    ap.add_argument("--gender", choices=["男", "女"])
    ap.add_argument("--question")
    ap.add_argument("--topic", choices=list(TOPIC_PALACE))
    ap.add_argument("--target", help="目标时刻 'YYYY-M-D HH:MM'")
    ap.add_argument("--hexagram", action="store_true", help="用目标时刻起梅花时间卦")
    args = ap.parse_args()

    try:
        question = question_from_args(args)
    except ValueError as exc:
        ap.error(str(exc))

    result = run_question(question, Path(args.out_dir) if args.out_dir else None, mode=args.mode)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
