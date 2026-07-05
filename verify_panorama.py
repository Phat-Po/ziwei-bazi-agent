"""Panorama v2 smoke regression.

Checks that a fixed chart can produce the v2 package shape needed by report
generation. This is intentionally structural, not a frozen text baseline.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from panorama import NATAL_SIGNAL_TYPES, OPERATION_SIGNAL_TYPES, build_panorama


def assert_contains(text: str, needle: str) -> None:
    if needle not in text:
        raise AssertionError(f"missing required text: {needle}")


def main() -> None:
    result = build_panorama("1988-8-8", "9:00", "男", "2026-6-15")
    package = result["package"]
    facts = result["facts"]

    for needle in (
        "# 大盘分析 Prompt 包 v2",
        "## 2. 格局总论",
        "紫府同宫格",
        "辅弼拱主格",
        "文星拱命格",
        "### 八字摘要",
        "八字大运",
        "## 7. 月度窗口",
        "## 8. 交叉判断",
    ):
        assert_contains(package, needle)

    expected_categories = {"事业", "感情", "财务", "家庭/居住", "人际/合作", "健康/状态"}
    if set(facts["categories"]) != expected_categories:
        raise AssertionError(f"category mismatch: {sorted(facts['categories'])}")
    for category, payload in facts["categories"].items():
        if not payload["natal_rule_ids"] and not payload["operation_rule_ids"]:
            raise AssertionError(f"{category} has no evidence rule ids")

    if "pattern" not in NATAL_SIGNAL_TYPES:
        raise AssertionError("pattern must be a natal signal type")
    if not {"flying_hua", "scope_sihua", "overlay"} <= OPERATION_SIGNAL_TYPES:
        raise AssertionError("operation signal grouping is incomplete")

    print("✅ panorama v2 smoke passed")


if __name__ == "__main__":
    main()
