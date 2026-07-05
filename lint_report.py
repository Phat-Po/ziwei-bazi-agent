"""LLM 报告守门 lint：禁语扫描 + 必备结构检查。

report_prompt.md 里的「禁止/必须」在这里做机器校验——没有 gate，
报告会退化成宿命论作文（见 2026-07-04 ziwei-doushu-report 事故）。

用法：
  .venv/bin/python lint_report.py --report data/records/readings/xxx_report.md
  .venv/bin/python lint_report.py --interpret data/records/readings/xxx_interpret.md
  .venv/bin/python lint_report.py --panorama data/records/readings/xxx_panorama_report.md
退出码 0 = 通过；1 = 有违规。
"""

import argparse
import re
import sys
from pathlib import Path

# ── 技术报告 lint ──

FORBIDDEN = [
    (r"必然(发财|破财|分手|结婚|生病|失败|成功)", "绝对断言（必然X）"),
    (r"必定|必死|必有血光", "绝对断言"),
    (r"一定会(发财|破财|分手|结婚|生病|失败|成功)", "绝对断言（一定会X）"),
    (r"绝对(适合|不能|不会|会)", "绝对化用词"),
    (r"注定", "宿命论用词"),
    (r"你不是.{0,6}的命", "命定式断言"),
    (r"(诊断|确诊)", "疑似医学诊断表述"),
    (r"(买入|卖出|加仓|清仓)[^。]{0,10}(股票|基金|币)", "疑似投资指令"),
]

REQUIRED_SECTIONS = [
    "一、问题类型", "二、长期背景", "三、立极宫飞化路径", "四、短期触发",
    "五、时间卦参考", "六、交叉判断", "七、结论", "八、具体事件类型",
    "九、风险清单", "十、行动建议", "十一、复盘记录建议",
]

REQUIRED_LABELS = ["置信度", "吉凶", "影响", "时间范围", "验证信号", "直接信号", "最不支持"]

# ── 白话解读 lint ──

JARGON_PATTERNS = [
    (r"化[忌禄权科]", "紫微术语（四化）"),
    (r"飞化|四化|自化", "紫微术语（飞化/四化/自化）"),
    (r"宫干", "紫微术语（宫干）"),
    (r"(命|夫妻|兄弟|交友|官禄|田宅|子女|财帛|迁移|疾厄|父母|福德)宫", "紫微术语（十二宫）"),
    (r"大限|流年|流月|流日|流时", "紫微术语（时间层）"),
    (r"叠宫|三方四正|立极|冲照", "紫微术语（技术概念）"),
    (r"庙旺利陷|亮度", "紫微术语（星曜状态）"),
    (r"天府|天机|天梁|天同|太阳|太阴|武曲|紫微|巨门|贪狼|破军|七杀|廉贞", "紫微术语（主星名）"),
    (r"左辅|右弼|文昌|文曲|天魁|天钺", "紫微术语（辅星名）"),
    (r"火星|铃星|擎羊|陀罗|地空|地劫", "紫微术语（煞星名）"),
    (r"星曜|盘面|命盘", "紫微术语（通用）"),
    (r"十神|日柱|月柱|年柱|时柱", "八字术语"),
    (r"食神|伤官|正官|正印|偏印|正财|偏财|比肩|劫财|用神|忌神", "八字术语（十神）"),
    (r"卦象|[上下变互体用]卦", "梅花术语"),
    (r"[乾坤震巽坎离艮兑]卦", "梅花术语（八卦名）"),
    (r"(?:DFLY|FLY|CHONG|SELF|NATAL|BAZI|HEX)_[A-Z_]+", "规则编号"),
    (r"规则命中|飞化路径|冲照信号|立极宫", "技术元语言"),
    (r"生年[忌禄权科]", "紫微术语（生年四化）"),
]

INTERPRET_FORBIDDEN = FORBIDDEN + [
    (r"命中注定|天意如此", "宿命论表述"),
]

INTERPRET_REQUIRED_SECTIONS = [
    "总体判断",
    "对你有利的方面",
    "需要留意的地方",
    "建议",
    "看不准的地方",
]

INTERPRET_MIN_CONFIDENCE_MARKS = 4  # 「（把握」出现次数下限：总体判断 1 + 分条至少 3

# ── 大盘分析（panorama）lint ──

PANORAMA_REQUIRED_SECTIONS = [
    "一、本命底色", "二、已行大限回溯", "三、近一年回顾", "四、未来展望",
    "五、分类明细", "六、交叉判断", "七、结论", "八、风险清单",
    "九、行动建议", "十、复盘与校准记录建议",
]

PANORAMA_REQUIRED_LABELS = ["置信度", "吉凶", "时间范围", "符合 / 不符 / 说不清", "暂不支持"]


def lint(text: str) -> list[str]:
    issues = []
    for pattern, label in FORBIDDEN:
        for m in re.finditer(pattern, text):
            start = max(0, m.start() - 15)
            ctx = text[start:m.end() + 15].replace("\n", " ")
            issues.append(f"禁语[{label}]：…{ctx}…")
    for sec in REQUIRED_SECTIONS:
        if sec not in text:
            issues.append(f"缺少必备章节：{sec}")
    for label in REQUIRED_LABELS:
        if label not in text:
            issues.append(f"缺少必备标注：{label}")
    return issues


def lint_interpret(text: str) -> list[str]:
    issues = []
    for pattern, label in INTERPRET_FORBIDDEN:
        for m in re.finditer(pattern, text):
            start = max(0, m.start() - 15)
            ctx = text[start:m.end() + 15].replace("\n", " ")
            issues.append(f"禁语[{label}]：…{ctx}…")
    for pattern, label in JARGON_PATTERNS:
        for m in re.finditer(pattern, text):
            start = max(0, m.start() - 15)
            ctx = text[start:m.end() + 15].replace("\n", " ")
            issues.append(f"术语泄漏[{label}]：…{ctx}…")
    for sec in INTERPRET_REQUIRED_SECTIONS:
        if sec not in text:
            issues.append(f"缺少必备章节：{sec}")
    marks = text.count("（把握")
    if marks < INTERPRET_MIN_CONFIDENCE_MARKS:
        issues.append(
            f"把握程度标注不足：全文「（把握」出现 {marks} 次，要求 ≥ {INTERPRET_MIN_CONFIDENCE_MARKS}（总体判断 + 有利/留意分条）"
        )
    return issues


def lint_panorama(text: str) -> list[str]:
    issues = []
    for pattern, label in FORBIDDEN:
        for m in re.finditer(pattern, text):
            start = max(0, m.start() - 15)
            ctx = text[start:m.end() + 15].replace("\n", " ")
            issues.append(f"禁语[{label}]：…{ctx}…")
    for sec in PANORAMA_REQUIRED_SECTIONS:
        if sec not in text:
            issues.append(f"缺少必备章节：{sec}")
    for label in PANORAMA_REQUIRED_LABELS:
        if label not in text:
            issues.append(f"缺少必备标注：{label}")
    return issues


def main() -> None:
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--report", help="技术报告 markdown 路径")
    group.add_argument("--interpret", help="白话解读报告 markdown 路径")
    group.add_argument("--panorama", help="大盘分析技术报告 markdown 路径")
    args = ap.parse_args()

    if args.report:
        text = Path(args.report).read_text(encoding="utf-8")
        issues = lint(text)
        label = "技术报告"
    elif args.panorama:
        text = Path(args.panorama).read_text(encoding="utf-8")
        issues = lint_panorama(text)
        label = "大盘分析报告"
    else:
        text = Path(args.interpret).read_text(encoding="utf-8")
        issues = lint_interpret(text)
        label = "白话解读"

    if issues:
        print(f"❌ {len(issues)} 处违规（{label}）：")
        for i in issues:
            print(f"  - {i}")
        sys.exit(1)
    print(f"✅ {label}通过守门 lint")


if __name__ == "__main__":
    main()
