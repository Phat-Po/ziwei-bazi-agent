---
name: local-divination-agent
description: 本地紫微斗数/八字/梅花卦排盘问事系统。当操作者说：排盘、问事、算命、算一卦、紫微、斗数、大盘、全盘分析、八字、四柱、梅花、时间卦、格局、真太阳时、看盘、占问、财运/感情/事业怎么样、或提到 profiles 里的命主名时使用。启动后先展示能查询的菜单，每种问法用本文件的固定命令跑，不要临场发挥。
---

# local-divination-agent

本项目所有排盘与解读的**唯一入口**。收到模糊或不完整的请求时，先展示下面的菜单；
每种查询只用本文件规定的固定命令，禁止自创跑法。所有命令用 `.venv/bin/python`，
工作目录为项目根。

## Step -1 — 启动菜单（收到模糊请求 / 操作者问「能查什么」时原样展示）

```text
📿 本地紫微斗数系统 — 可查询项目

1. 问事（单题占问）— 针对一个问题给报告
   主题：财运 / 感情 / 事业 / 合作 / 文书 / 出行 / 健康 / 总体
   月级问法：「几月适合换工作」「哪几个月财运有坑」→ 自动输出 12 月窗口表
2. 大盘分析（panorama）— 本命底色 + 已行大限回溯 + 未来展望 + 月度证据窗口
3. 本命盘 — 十二宫、生年四化、自化、飞化、三方四正、格局（65 种自动检测）
4. 限流盘 — 大限 / 流年 / 流月 / 流日 / 流时 + 叠宫 + 各层四化
5. 八字 — 四柱、十神、藏干、五行分布、大运
6. 梅花时间卦 — 针对具体事件时点起卦（本卦/互卦/变卦/体用）
7. 真太阳时对比 — 同一生辰按不同出生地校正，看时辰/整盘是否翻转

需要提供：出生日期、出生时间、性别；出生城市（推荐，启用真太阳时校正）。
问事(1)另需：问题原文 + 目标时间；已存命主可直接说名字（见 profiles/）。
```

展示菜单后问一句：要查哪一项？缺什么资料就补什么。并问一句输出格式：
**「结果要手机 PDF 档案，还是直接文字呈现？」**（默认纯文字；要 PDF 时按 Workflow H 出）。

## Step -0.5 — 命主档案（profiles/）

操作者提到已存命主名时，直接读档案，不要再要生辰：

```bash
ls profiles/
cat profiles/<名字拼音>.json
```

档案含 `name`/`label`/`birth{date,time,gender[,place]}`。若档案无 `place`，
问一次出生城市，经操作者确认后回写进档案。新命主先建档案再跑。

## Step 0 — 问题规范化（问事类先做，再起盘）

操作者的问题往往是口语（如“下半年恋爱顺不顺”“刚换工作会不会有好发展，适合AI出海行业吗”）。起盘前先规范化：

1. **主题映射**：把口语问题映射到 topic —— 恋爱/婚姻/暧昧→`感情`；工作/升职/跳槽/发展→`事业`；收入/投资/现金流→`财运`；合伙/团队→`合作`；合同/证照/考试→`文书`；搬家/出差/旅行→`出行`；身体/精力→`健康`；无明确领域→`总体`。
2. **原文入库**：口语原文原样写进 `question` 字段——这是唯一合法的盘外信息入口，报告转译落宫主题时可以直接使用其中的现实背景（决策、行业、时间窗口）。
3. **复合问题拆分**：一个问题含多个领域时（如“发展好不好 + 适不适合这个行业”），同一 topic 的子问在一份报告内分小节回答；跨 topic 的拆成多次占问分别跑。
4. **行业/选项适配类问题**：规则库没有行业映射，只能给“方向性特质匹配”，报告必须遵守 report_prompt 中对应禁令，禁止断言具体行业成败。
5. **缺上下文时追问一次（可跳过）**：若问题完全没有具体决策，可问一句“有没有正在纠结的具体决定？写进来解读会具体很多”。操作者说没有就直接跑。
6. **target 取值**：问区间（如“下半年”）取区间中点并在报告注明；有真实决策时点（签约月、入职月）优先用它。

## Workflow A — 问事（单题占问）— 互动对话模式

默认使用 deep 互动对话模式（`--mode deep`）。旧报告模式（`--mode report`）仍可用但非默认。

### A1. 写 `current_question.json`（birth.place 有城市就带上，启用真太阳时校正）：

```json
{
  "birth": {"date": "1988-8-8", "time": "9:00", "gender": "男", "place": "北京"},
  "name": "命主名",
  "question": "2026年财运如何",
  "topic": "财运",
  "target": "2026-7-4 15:37",
  "use_hexagram": false
}
```

Supported topics: `财运`, `感情`, `事业`, `合作`, `文书`, `出行`, `健康`, `总体`.

### A2. 生成 deep analysis package：

```bash
.venv/bin/python ask.py --mode deep --input current_question.json
```

记下返回的 `package_path` 和 `run_dir`。
若想用旧报告模式：`--mode report`。

### A3. AI 读取 deep analysis package + 对话 prompt：

用 Read tool 读取：
- `package_path`（deep analysis package，含十二宫全量 + 格局 + 八字交叉检验）
- `prompts/deep_analysis_prompt.md`（互动对话 prompt）

如果 package 有 `⚠️ 数据警告` 段落，首次回复必须如实转述。

### A4. AI 直接对话输出分析：

遵循 `prompts/deep_analysis_prompt.md` 的风格与结构：
- Hook → 根因 → 跨宫串联 → 现实含义（2-3 种场景）→ 行动建议（三档）→ 边界
- 结尾邀请追问：「有什么想追问的吗？」
- 每条结论挂包内事实或规则 ID、信号三档标注、把握程度
- **专业名词 + 即时大白话**（问事模式默认，不要等操作者提醒）：术语可以出现（如「廉贞」「三方四正」「羊陀齐会」「自化忌」），但每个术语后面必须紧跟一句大白话解释它对现实意味着什么。禁止只堆术语不解释。

### A5. 追问处理：

- 用户追问 → AI 从同一个 deep package 找答案，**不用重跑 ask.py**（除非用户换了问题/topic/时间）
- 追问方向完全不在当前 topic 范围内 → 提醒用户可能需另起一问，但可先用十二宫参考给初步观察
- 若用户说「保存」「记下来」→ 执行 A6

### A6. 保存对话（用户要求时）：

将对话摘要保存为 `<stamp>_session.md`（与 package.md 同目录，stamp 相同），自由格式，包含：
- 核心发现
- 用户追问与回复要点
- 未解决的开放问题
- 验证信号（供复盘对照）

### A7. 事后验证（不变）：

```bash
.venv/bin/python log_result.py --reading <report_or_session_path> --actual-result "..." --accuracy 中
```

### A8. 旧报告模式（`--mode report`）

若操作者明确要求旧格式报告（11 章节 + 白话解读），加 `--mode report`：

```bash
.venv/bin/python ask.py --mode report --input current_question.json
```

然后按旧流程：读 `prompts/report_prompt.md` 生成技术报告 → lint → 读 `prompts/interpret_prompt.md` 生成白话解读 → lint → 交付。

**不改的文件**：`match_rules.py`, `extract_facts.py`, `engine/`, `lint_report.py`, `prompts/report_prompt.md`, `prompts/interpret_prompt.md` — 全部不动。旧报告模式依然可用。

## Workflow B — 大盘分析（panorama）

当操作者要”整体看一下这个人/大盘分析/从头到尾算一遍”时使用。
v2 包约 1400-1600 行，**必须用 subagent 分段生成技术报告**，禁止单 agent 通读全包。

### B1. 生成确定性 panorama 包

```bash
.venv/bin/python panorama.py --birth-date 1988-8-8 --birth-time 9:00 --gender 男 --name 命主名
```

（可选 `--as-of 2026-7-6` 指定基准时点，默认今天。）
记下返回的 `package_path` 和 `run_dir`。

### B2. 定位 section 边界

```bash
grep -n “^## “ <package_path>
```

记录每个 `## N.` 的起始行号。section 范围 = 当前起始行 到 下一个 `## N.` 起始行 - 1。
定义共享上下文 = §0 + §1 + §2 + §10（约 107-125 行）。

### B3. 主线写「一、本命底色」

用 Read tool（offset/limit）读取共享上下文四段。根据这些内容 + `prompts/panorama_report_prompt.md` 的禁止/必须条款，写出「一、本命底色」章节（四柱、格局、生年四化落点的结构性解读）。

### B4. 并行启动 4 个 subagent

在**同一条消息**中发出 4 个 Agent tool call（并行执行）。每个 agent 的 prompt 必须包含：

1. 角色说明：「你是紫微斗数大盘分析的分段报告 agent。」
2. **包文件的绝对路径** + 要读的行范围（共享上下文行范围 + 该 agent 自己的 section 行范围）
3. 指令：先用 Read tool 读 `prompts/panorama_report_prompt.md` 获取禁止与必须条款，再读包内指定行
4. 输出要求：只输出指定章节的 markdown 正文，不要加额外元信息

#### Agent A — 分类明细 + 风险

- 读取 section：共享上下文 + **§3 主题底盘**（约 351-408 行）
- 输出章节：
  - `## 五、分类明细`：财运/事业/感情/健康/家庭/人际六类，每类含底盘 + 当前信号 + 2-3 种可能形态。居住方位小节必须写「暂不支持」。
  - 在末尾用 `<!-- RISK_ITEMS -->` 标记后，逐条列出 §3 中所有注意事项/risk_points，供主线写八、风险清单。

#### Agent B — 已行大限 + 近一年

- 读取 section：共享上下文 + **§4 已行大限回溯**（约 265-352 行）
- 输出章节：
  - `## 二、已行大限回溯`：逐个已行大限，该十年主轴倾向（2-3 条）+ 校准问卷（符合 / 不符 / 说不清）。**禁止断言过去必然发生过什么。** 每段标注时间范围。
  - `## 三、近一年回顾`：从 §4 中最末段（最近一个完整流年所在大限的尾段）提取近一年倾向，同样用校准问卷格式。

#### Agent C — 未来展望

- 读取 section：共享上下文 + **§5 当前大限详解**（约 248-285 行）+ **§6 年度展望**（固定 178 行）
- 输出章节：
  - `## 四、未来展望`：当前大限余段 → 基准年流年 → 次年流年，从大到小逐层收窄。每段标注：时间范围、吉凶、置信度。

#### Agent D — 月度窗口 + 交叉信号

- 读取 section：共享上下文 + **§7 月度窗口**（约 238-268 行）+ **§8 交叉判断** + **§9 证据卡片**
- 输出：
  - 月度窗口附表（markdown 格式，逐月标注触发信号），用 `<!-- MONTHLY_TABLE -->` 标记开头。
  - 交叉信号原始摘要（§8 内容的报告化展开），用 `<!-- CROSS_SIGNALS -->` 标记开头。

### B5. 拼装完整技术报告

收齐 4 个 agent 结果后，按以下顺序拼装。主线补写六～十及不确定项。

```
# <命主标识> — 大盘分析报告

## 一、本命底色              ← B3 主线已写
## 二、已行大限回溯          ← Agent B
## 三、近一年回顾            ← Agent B
## 四、未来展望              ← Agent C，末尾附 Agent D 月度窗口表
## 五、分类明细              ← Agent A（去掉 RISK_ITEMS 标记后的内容）
## 六、交叉判断              ← 主线写（基于 Agent D 交叉信号 + A/B/C 全部结果的跨分类一致/冲突）
## 七、结论                  ← 主线写（底色一句话 + 阶段 + 未来主轴 + 吉凶置信度 + 验证信号）
## 八、风险清单              ← Agent A 的 RISK_ITEMS + 主线补「本盘最不支持做什么」反向清单
## 九、行动建议              ← 主线写（可推进 / 需观察 / 暂缓，遵守各主题守则）
## 十、复盘与校准记录建议    ← 主线写
## 不确定项                  ← 主线写
```

删除所有 `<!-- ... -->` 标记注释后保存。

### B6. Lint 技术报告

```bash
.venv/bin/python lint_report.py --panorama data/records/readings/<stamp>_panorama_report.md
```

lint 必须全部通过才能进入下一步。不通过则修正后重新 lint。

### B7. 白话解读（不拆 subagent）

输入是 B6 通过的技术报告（约 400-600 行，不是 1400 行原包），单 agent 完全能处理。
遵循 `prompts/panorama_interpret_prompt.md` 生成白话版，保存为 `<stamp>_panorama_interpret.md`：

```bash
.venv/bin/python lint_report.py --interpret data/records/readings/<stamp>_panorama_interpret.md
```

lint 通过后交付给操作者。

### B8. 校准与复盘

操作者交回校准勾选后，用 `log_result.py` 登记校准结果。

Limitations（必须如实告知操作者）：居住方位**暂不支持**（引擎无可验证的方位规则）；流月以下未与文墨逐项验证。

## Workflow C — 本命盘（含格局）

```bash
.venv/bin/python chart.py natal --date 1988-8-8 --time 9:00 --gender 男 --place 北京
```

无出生地则去掉 `--place`（输出会注明未校正）。输出含「## 格局」段落（65 种自动
检测，凶格照实展示，解读时按规则的 avoid_claims 措辞）。需要完整 JSON 加
`--json <path>`（写到 scratchpad 或 readings 目录，不要写进仓库根目录）。

## Workflow D — 限流盘（大限/流年/流月/流日/流时）

```bash
.venv/bin/python chart.py horoscope --date 1988-8-8 --time 9:00 --gender 男 --target "2026-7-6 15:00"
```

提醒操作者：流月以下未与文墨逐项验证，只作参考。

## Workflow E — 八字

```bash
.venv/bin/python chart.py bazi --date 1988-8-8 --time 9:00 --gender 男
```

## Workflow F — 梅花时间卦

针对具体事件时点（用事件发生/决策的时刻，不是出生时间）：

```bash
.venv/bin/python chart.py hexagram --datetime "2026-7-6 15:37"
```

问事时想同时起卦：Workflow A 的 json 里 `"use_hexagram": true` 即可，不要单独跑。

## Workflow G — 真太阳时对比

同一生辰跑 2-3 次 Workflow C（不带 place / 带不同 place），对比命宫、时辰、格局
差异，向操作者说明校正量（警告里有明细）。出生时间距时辰边界 ≤10 分钟时必须
主动建议做此对比。

## Workflow H — 报告转 PDF（可选，仅当操作者要 PDF 时）

把已生成的白话解读 / 问事内容合订成一份手机阅读 PDF。版式唯一模板：`assets/report_template.html`。

### H1. 复制模板并填内容

1. 用 Read 读 `assets/report_template.html`，CSS、封面、板块、页脚全部照抄，只替换内容、不改样式。
2. 替换封面占位符：`{{NAME}}`（命主名）、`{{BIRTH_INFO}}`（生辰＋性别＋出生地）、`{{TIME_INFO}}`（出生时间；做过真太阳时校正则写「出生时间校正后 HH:MM」）、`{{DATE}}`（生成日期）。
3. 板块按需保留/删减：有几个主题留几个板块。板块色类固定——大盘 `.panorama`（紫）、财运 `.wealth`（棕）、姻缘 `.love`（粉）；其他主题复用 `.panorama`。
4. 正文用模板注释里列出的版式组件填：`callout.hook`（开场金句）、`h2`（小节）、`ul/li`＋`badge`（列表＋把握标签 high/mid/low）、`qa`（校准问卷）、`advice-block`（advice-go/wait/hold 三档建议）、`window-table`（窗口/年份表）、`verify-box`（验证信号）、`correction-box`（排盘依据，可选）。
5. 正文内容来自对应白话版/问事解读，不另写新结论。写到临时文件 `<run_dir>/mobile_report.html`。

### H2. 转 PDF（Chrome headless，模板内已含 CJK 字体 @font-face）

```bash
cd <项目根>
HTML="<run_dir>/mobile_report.html"
OUT="<run_dir>/<命主名>_命理解读合集.pdf"
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf="$OUT" "file://$(pwd)/$HTML"
```

### H3. 验证中文 + 清理

```bash
pdfinfo "$OUT" | grep Pages        # 确认页数
pdftotext "$OUT" - | head -20      # 确认中文没丢（丢字时文件会明显偏小）
rm -f "$HTML"                      # 清理临时 HTML，只留 PDF
```

验证通过后把 PDF 路径交给操作者。PDF 落在 `data/records/readings/`（gitignored），不提交。

## 起盘前检查（所有 Workflow 通用）

1. 出生日期/时间/性别缺一不可；时间只精确到小时也可跑，但要提醒边界风险。
2. 出生城市：主动问一次；操作者不知道就不带 place 并在结论注明未校正。
3. 23:00-24:00 出生为晚子时，引擎会自动处理并给警告，照实转述。
4. package/输出里所有 `⚠️ 警告` 必须原样出现在最终结论里。
5. 输出格式：开始分析前先问操作者「结果要手机 PDF 档案，还是直接文字呈现？」。要 PDF 走 Workflow H；没问或说不要，就默认纯文字、不额外产 PDF。

## Hard Rules

- Do not invent rules or select rules manually; rule selection is deterministic.
- Do not use absolute claims.
- Do not introduce external personal background unless present in the current question.
- Health, finance, legal, and relationship topics must stay advisory and non-diagnostic.
- Panorama retrospectives are calibration questionnaires, never assertions about the past.
- Generated reading packages under `data/records/readings/` are private local records and are gitignored.
- 每种查询只用本文件的固定命令；报告只从 package 的 facts 与 matched rules 展开。
- 身体/运动/饮食/居住方位建议：若 package 含八字忌神警告（⚠️ 八字忌神），必须逐条交叉检验——建议触及忌神时注明冲突并给替代方案，未触及的注明已检验无冲突。八字忌神不参与紫微规则匹配，仅作行动建议层的安全守门。
