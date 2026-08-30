![Hero Banner](assets/hero-banner.png)

# 紫微斗数 · 八字 · 梅花易数

> 本地运行的确定性命理引擎

出生信息输入后，几秒内完成排盘与解读——全程本地计算，无需联网、无 API 成本。

排盘结果与「文墨天机」逐项交叉验证；解读由 409 条确定性规则驱动，每条结论均可追溯至具体规则与盘面依据。输出经三重审查：禁止绝对断言、结构完整性校验、把握程度标注——不确定的信息明确标注"不确定"，凶格如实呈现，不作粉饰。

定位是结构化参考工具，而非玄学预测：把出生信息转化为可追溯、可复盘、可追问的命理分析框架。

**Zi Wei Dou Shu & BaZi Agent** — a deterministic Chinese metaphysics reference system. Input a birth date, time, and question; output a structured chart (Zi Wei natal palace, BaZi four pillars, Mei Hua hexagram), matched against 409 interpretative rules, and handed to an LLM for dialogue-based reading. Pure Python CLI. Zero API cost. Golden-test verifiable.

---

## 能做什么

| 能力 | 说明 |
|------|------|
| **紫微斗数本命盘** | 十二宫、主星辅星、生年四化、自化、飞化、三方四正 |
| **格局自动检测** | 65 种格局（紫府同宫、月朗天门、禄马交驰、明珠出海等） |
| **八字排盘** | 四柱、十神、藏干、五行分布、大运起运 |
| **梅花时间卦** | 年月日时起卦：本卦、互卦、变卦、体用生克 |
| **限流盘推演** | 大限、流年、流月、流日、流时，叠宫 + 四化联动 |
| **规则引擎匹配** | 409 条确定性规则，覆盖 11 学派 × 7 时间层 × 8 主题 |
| **深度对话模式** | 互动式命理分析，非固定报告——追问、对质、纠偏 |
| **全景报告** | 一键 panorama：本命底色 → 已行大限 → 未来展望 → 月度窗口 |
| **真太阳时校正** | 支持出生地经度 / 城市名，自动校正平太阳时偏差 |
| **输出守门** | `lint_report.py` 禁语 + 结构 + 标注三重校验 |

## 不是预测软件

本系统的定位是**结构化参考工具**——把盘面变成可追踪、可复盘、可对质的决策参考，而非铁口直断。价值在于：

- 将混沌的命理信息整理成结构化事实（`extract_facts.py`）
- 用确定性规则做初筛匹配（`match_rules.py`）
- 交由 LLM 做自然语言解读，保留追问和修正空间

## 快速开始

```bash
git clone https://github.com/Phat-Po/ziwei-bazi-agent.git
cd ziwei-bazi-agent
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 排盘

```bash
# 紫微斗数本命盘
.venv/bin/python chart.py natal --date 1988-8-8 --time 9:00 --gender 男

# 八字四柱（十神 / 藏干 / 大运）
.venv/bin/python chart.py bazi --date 1988-8-8 --time 9:00 --gender 男

# 梅花时间卦
.venv/bin/python chart.py hexagram --datetime "2026-7-4 15:37"

# 限流盘（大限 + 流年 + 叠宫）
.venv/bin/python chart.py horoscope --date 1988-8-8 --time 9:00 --gender 男 --target "2026-7-4 15:37"

# 真太阳时校正（指定出生地）
.venv/bin/python chart.py natal --date 1988-8-8 --time 9:00 --gender 男 --place 北京
.venv/bin/python chart.py natal --date 1988-8-8 --time 9:00 --gender 男 --longitude 116.4
```

### 问事

```bash
# 深度对话模式（互动式解读）
.venv/bin/python ask.py --input data/records/current_question.example.json --name 命主名

# 一键全景报告
.venv/bin/python panorama.py --birth-date 1988-8-8 --birth-time 9:00 --gender 男 --name 命主名
```

生成结果自动归档：

```text
data/records/readings/<YYYYMMDD_HHMMSS>_<命主或主题>/
```

## 规则引擎

409 条规则，确定性匹配，可验证可回归：

| 学派 | 条数 | 说明 |
|------|------|------|
| 飞星四化 | 105 | 宫干飞化、叠宫联动 |
| 四化集锦 | 63 | 生年四化 + 大限四化组合 |
| 格局 | 65 | 三合派经典格局自动检测 |
| 三合 | 48 | 星曜庙旺、三方四正 |
| 通用 | 40 | 跨学派通用判断 |
| 四化 | 36 | 单星四化应事 |
| 杂曜 | 19 | 小星辅曜影响 |
| 风险限制 | 13 | 安全护栏（医疗/法律/金融边界） |
| 飞星 | 8 | 宫位飞化基础 |
| 三合四化 | 6 | 三合 + 四化交叉 |
| 梅花易数 | 6 | 体用生克、卦象解读 |

### 验证体系

```bash
.venv/bin/python verify_golden.py    # 安星回归（vs 文墨天机黄金盘）
.venv/bin/python verify_rules.py     # 规则命中回归（vs golden 基线）
.venv/bin/python lint_report.py --report <报告.md>      # 技术报告守门
.venv/bin/python lint_report.py --interpret <解读.md>   # 白话解读守门
```

## 架构

```
输入（生辰 / 时刻 / 问题）
  ↓
引擎层  iztro-py：安星、十二宫、四柱、大限流年
  ↓
推导层  flying_hua.py：飞宫四化、自化、三方四正
        true_solar.py：真太阳时校正
        bazi.py：十神、藏干、五行、大运
        meihua.py：梅花易数时间卦
        patterns.py：格局自动检测（65 种）
  ↓
结构化  chart JSON / Markdown
  ↓
分析层  extract_facts.py → match_rules.py → 规则命中列表
  ↓
解读层  LLM（深度对话 / Panorama 全景报告）
  ↓
守门层  lint_report.py（禁语 + 结构 + 标注校验）
```

## 已内建护栏

- 晚子时（23:00–24:00）走 iztro index 12，日柱口径正确
- 出生时间距时辰边界 ≤10 分钟 → 警告
- 问题年份 vs target 流年干支不一致 → 警告（春节前后错位场景）
- 梅花起卦年支按农历正月初一换年（非八字立春口径）
- 八字四柱 lunar_python vs iztro 交叉核对，不一致输出 warning
- 报告必须过 `lint_report.py` 才算合格产出
- 医疗/法律/金融类问题自动触发风险限制规则

## 已知限制

- 亮度（庙旺利陷）：iztro 与文墨天机口径不同，解读时降权
- 小星/神煞集合两家不完全重叠，杂曜规则暂缓
- 流月：已接入 facts/规则（`extract_facts.py` 产出 `monthly`/`monthly_topic_flying`，`match_rules.py` 按 `流月→monthly` 匹配，`panorama.py` 有月度窗口排序）；流日/流时已计算，暂未接入事实层
- golden 仅 2 张盘：闰月、女命逆行大限、其他五行局等边界盘未覆盖

## 文件地图

| 路径 | 说明 |
|------|------|
| `chart.py` | 统一 CLI 入口（natal / bazi / hexagram / horoscope） |
| `ask.py` | 深度对话模式入口 |
| `panorama.py` | 全景报告一键生成 |
| `extract_facts.py` | 从盘面提取结构化事实 |
| `match_rules.py` | 确定性规则匹配引擎 |
| `engine/iztro_adapter.py` | iztro-py 输出 → 统一中文 schema |
| `engine/flying_hua.py` | 飞宫四化 / 自化 / 三方四正推导 |
| `engine/bazi.py` | 八字四柱：十神 / 藏干 / 五行 / 大运 |
| `engine/meihua.py` | 梅花易数时间卦 |
| `engine/true_solar.py` | 真太阳时校正 |
| `engine/patterns.py` | 格局自动检测（65 种） |
| `engine/sihua_table.json` | 十天干四化表（文墨天机默认档，已验证） |
| `data/rules/rules.json` | 409 条确定性规则 |
| `prompts/report_prompt.md` | 技术报告生成 prompt |
| `prompts/interpret_prompt.md` | 白话解读 prompt（技术报告 → 人话） |
| `golden/` | 合成测试盘（结构化标准答案） |
| `verify_golden.py` | 引擎 vs 文墨天机逐项验证 |
| `verify_rules.py` | 规则命中回归验证 |
| `lint_report.py` | 报告守门（禁语 + 结构 + 标注） |

## 依赖

- Python 3.10+
- [iztro-py](https://github.com/steven-yang-z/iztro-py) — 紫微斗数安星引擎
- `lunar_python` / `LunarCalendar` — 农历/节气换算
- LLM — AI 解读层（规则引擎本身零 API 成本）

## License

AGPL-3.0 — see [LICENSE](./LICENSE)
