"""Export data/rules/rules.json to data/rules/rules.csv for review.

The JSON file is the source of truth. This script only creates the browsable
CSV copy used by manual audits.
"""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON = ROOT / "data" / "rules" / "rules.json"
DEFAULT_CSV = ROOT / "data" / "rules" / "rules.csv"


PREFERRED_COLUMNS = [
    "rule_id", "enabled", "school", "layer", "topic", "condition_type",
    "hua_type", "interpretation", "possible_events", "risk_points",
    "active_advice", "pause_advice", "confidence", "luck_type",
    "impact_level", "risk_level", "time_scope", "avoid_claims",
    "target_palace", "target_star", "self_hua_type", "source_palace",
    "opposite_palace", "relation", "target_stars", "min_count",
    "max_count", "brightness_in", "pattern_id", "source_note",
    "branch_class", "to_opposite", "chong_palace", "target_in",
    "target_branch_class",
]


def cell(value):
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return value


def load_rules(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        rules = payload.get("rules")
    else:
        rules = payload
    if not isinstance(rules, list):
        raise ValueError(f"{path} must contain a rule list or an object with a rules list")
    return rules


def columns_for(rules: list[dict]) -> list[str]:
    seen = set().union(*(rule.keys() for rule in rules)) if rules else set()
    ordered = [col for col in PREFERRED_COLUMNS if col in seen]
    ordered.extend(sorted(seen - set(ordered)))
    return ordered


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--output", type=Path, default=DEFAULT_CSV)
    args = parser.parse_args()

    rules = load_rules(args.input)
    fieldnames = columns_for(rules)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for rule in rules:
            writer.writerow({key: cell(rule.get(key)) for key in fieldnames})
    print(f"exported {len(rules)} rules -> {args.output}")


if __name__ == "__main__":
    main()
