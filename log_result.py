"""事后复盘记录：把实际结果追加到 validation_log.csv。"""

import argparse
import csv
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
LOG_PATH = ROOT / "data/records/validation_log.csv"
FIELDS = [
    "logged_at",
    "reading_path",
    "actual_result",
    "accuracy",
    "notes",
    "rule_adjustment_needed",
]


def append_result(args: argparse.Namespace) -> Path:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    exists = LOG_PATH.exists()
    with LOG_PATH.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "logged_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "reading_path": args.reading,
                "actual_result": args.actual_result,
                "accuracy": args.accuracy,
                "notes": args.notes or "",
                "rule_adjustment_needed": "yes" if args.rule_adjustment_needed else "no",
            }
        )
    return LOG_PATH


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reading", required=True, help="reading package path")
    ap.add_argument("--actual-result", required=True)
    ap.add_argument("--accuracy", required=True, choices=["高", "中", "低", "未知"])
    ap.add_argument("--notes")
    ap.add_argument("--rule-adjustment-needed", action="store_true")
    args = ap.parse_args()
    print(append_result(args))


if __name__ == "__main__":
    main()
