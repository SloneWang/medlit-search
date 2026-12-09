---
name: medlit-search
description: 医学文献检索与筛选工作流（逐步执行、每步停止等待用户确认，并将各步 markdown 导出为 docx，全部完成后生成医学研究报告）。当用户需要检索医学文献（PubMed 或知网/万方/维普高级检索）、做课题的 PICOS 分析、生成 MeSH 检索策略与中文平台检索式、制定纳入排除标准、按题目摘要初筛、按全文复筛并出证据地图、多来源文献合并去重、下载开放获取原文、导出研究报告 docx，或将文献列表导出为 RIS/BibTeX/EndNote XML/PubMed 格式、APA/Harvard/MLA/Chicago/IEEE/Vancouver/GB/T 7714 引用格式、CSV/XLSX 表格时使用。触发词：文献检索、PubMed、知网、万方、维普、PICOS、MeSH、系统综述、Meta 分析、纳排标准、纳入排除标准、文献筛选、初筛、复筛、证据地图、研究报告、导出参考文献。
---

# medlit-search v1.10 — 医学文献检索与筛选工作流

PubMed（esearch → efetch → 解析，3/s，有 key 10/s）+ 可选知网/万方/维普（串行、系统 Edge/Chrome 有头、EndNote 导出）+ 多源去重 + 摘要初筛 + 全文复筛与证据地图 + 各步 md→docx + 研究报告。

## 依赖与安装

| 依赖 | 必要性 | 安装 |
|---|---|---|
| Python ≥ 3.10 | 必需 | — |
| `aiohttp` | 必需 | `pip install aiohttp` |
| `openpyxl` | 可选（XLSX） | `pip install openpyxl` |
| `playwright` | 国内平台 3B | 装入 **Skill 目录 `.venv`**：`pip install playwright`（**不** `playwright install` 浏览器） |
| `jupyter_client` + `ipykernel` | 3B 常驻解释器 | 同上 venv |
| 系统 **Edge 或 Chrome 稳定版** | 3B 必需 | 操作系统已装正式版（见下预检） |
| NCBI API key | 可选 | `NCBI_API_KEY`，3→10 req/s |

清单：`requirements.txt`。网络需 NCBI / NLM MeSH / Unpaywall / ftp.ncbi.nlm.nih.gov。

```bash
git clone -b v1.10 https://github.com/SloneWang/medlit-search.git <skills目录>/medlit-search
# MiMo/MiMoCode ~/.config/mimocode/skills/ · WorkBuddy ~/.workbuddy/skills/ · 其它按宿主约定
# 也可任意目录直接 python scripts/...
```

### 网络与镜像（安装包时）

- **用户已指定**代理、VPN、镜像或其它网络要求 → **一律遵循用户指令**。  
- **未指定且判断用户在中国大陆** → pip 用**阿里云镜像**：`pip install -i https://mirrors.aliyun.com/pypi/simple/ ...`  
- npm（若用）：`https://registry.npmmirror.com`。境外或明确要官方源 → 官方源。  
- **浏览器不再经 Playwright 下载**，无需 `PLAYWRIGHT_DOWNLOAD_HOST`。

### 运行时、虚拟环境与浏览器（3B 前必读）

**环境由主 Agent 统一管理**；本版 3B **无子 Agent**，全部由主 Agent 串行执行。

**解释器选择（写死顺序）：**

1. **优先宿主自带** Python / Node（bundled runtime、`MIMO_PYTHON` 类显式路径）。  
2. 宿主未提供，或 CLI 环境 → **允许 PATH** 中的 `python`/`node`：  
   - Linux/macOS 一般可用；  
   - Windows **允许探测**（`sys.executable`）：Store 别名桩且未从 Store 安装 → 不用；已从 Store 安装 → 可用。  
3. PATH 不可用 → **Skill 目录 `.venv`**（创建仍需真解释器）。  
4. 都不行 → R0 提示；禁止把 Store 桩当真 Python。

**缺依赖：Skill 目录 `.venv`**

```text
<skills目录>/medlit-search/.venv/
  Scripts/python.exe (Windows) / bin/python (Unix)
```

`python -m venv .venv` → `.venv` 内 `pip install -r requirements.txt`（+ playwright、jupyter_client、ipykernel）。大陆按镜像规则。宿主解释器已齐则可不建 venv，结论写入预检。

**3B 浏览器预检（主 Agent · 只探测、不开网页）：**

1. `import playwright`、`import jupyter_client, ipykernel`；  
2. **探测系统稳定版浏览器（优先 Edge，其次 Chrome；Windows / Linux / macOS 同序）**：  
   - Windows：注册表或常见路径找 `msedge.exe` → `chrome.exe`（**仅稳定版**）  
   - macOS：`/Applications/Microsoft Edge.app` → `/Applications/Google Chrome.app`  
   - Linux：`microsoft-edge` / `microsoft-edge-stable` → `google-chrome` / `google-chrome-stable`  
3. **禁止使用**：Playwright 自带 chromium（含测试版）、firefox、webkit、Edge/Chrome 的 beta/canary/dev 通道；  
4. 启动：`launch(channel="msedge")`，失败再 `channel="chrome"`，**`headless=False` 固定**；  
5. 缺稳定版 → R0 提示安装正式版，停在 3B 前（PubMed 不受影响）。

预检结论（解释器/venv、playwright 版本、**实际浏览器通道 msedge|chrome 及路径**、jupyter、镜像）写入本轮执行说明。

**常驻 IPython 驱动（主 Agent 自用 · 实测要点）：**

1. `KernelManager(kernel_name="python3"); km.start_kernel()` → **`BlockingKernelClient(connection_file=km.connection_file)`**（8.x 无 `connection_info`）→ `start_channels()` / `wait_for_ready()`。  
2. `from playwright.async_api import async_playwright`；**顶层 `await`**；**禁 `asyncio.run`**、**禁 Sync API**。  
3. **第一段才 launch 一次**（channel=系统 Edge/Chrome，headed）；之后 `execute` 小片段复用同一 browser/page。  
4. 收尾：close browser → `km.shutdown_kernel(now=True)`。  
5. **不落盘爬虫脚本**；**禁止** goto 平台官网做连通性测试（bing 等仅内部冒烟，不进产品流程）。

```python
# cell1（仅一次）
from playwright.async_api import async_playwright
_pw = await async_playwright().start()
_browser = await _pw.chromium.launch(channel="msedge", headless=False)  # 失败则 channel="chrome"
_page = await _browser.new_page(viewport={"width": 640, "height": 360})
# 注意：launch 后停在空白页，不要 goto 官网 —— 先走登录协议
```

**PowerShell 写临时文件**：`[System.Text.UTF8Encoding]::new($false)`（无 BOM）。

**生命周期**：整轮 3B 一个内核 + 一个浏览器实例；收尾只关自己的 kernel/browser；禁止按名盲杀进程。

**3B 浏览器行为摘要：**

- 系统 **Edge 优先 / Chrome 其次** 稳定版；**仅是有头**；**必须登录**。  
- **禁止自动打开平台官网**；聊天输出超链接由用户手动打开并登录。  
- **整轮只 launch 一次**；串行处理各平台，复用同一实例。  
- 有头窗口 ≈ 显示器一半（取不到约 `1280×720`）。  
- 验证码/滑块等 → **弹询问框等用户完成**（同登录协议）。

---

# ⛔ 全局规则（优先于一切习惯）

### R0 交互优先（所有不明确项）

**凡是参数不明确、需要用户拍板的选择，一律走交互式组件向用户确认**，不得用「猜测默认值直接跑」，也不得用「纯文本甩一段话就结束回合」冒充交互。

| 环境 | 做法 |
|---|---|
| **有交互组件**（默认，桌面/网页 Agent） | **必须**用结构化提问/选项/表单/快捷回复等**可点选**能力确认；能单选多选就不要开放填空 |
| **命令行 / 确认无交互组件** | 允许文本：编号问题 + 示例答法 + 预设序号（A/B/C/D），等用户回复 |

判定「有无组件」：看当前工具列表/宿主能力；**禁止**调用本环境不存在的工具名；桌面 Agent 默认按「有组件」处理，除非工具面明确只有纯文本。

组件形态兼容（不绑产品）：MiMo `question` 类、WorkBuddy 确认卡/选项、插件表单、可点按钮/快捷回复、分步向导等——**用环境里真实存在的那一种**。

适用范围（不完全列举）：第 1 步结构参数、第 3 步检索参数与平台开关/风险/平台顺序/登录与验证码确认、第 5 步复筛要求若未给、研究报告是否立即生成、任何「歧义就问」的路由判断。  
**步内交互答完必须在同一步做完再 ⛔；交互等待 ≠ 终止。**

### R1 一步一停

每步产物写完 → 简短中文汇报（路径 + 关键数字 + **下一步输入什么**）→ **本回合结束**。禁止连做多步。

### R2 不读记忆

禁止读取/引用项目记忆、用户偏好、既往会话。只依据：**当前对话 + 用户文件 + 本 SKILL**。

### R3 参数策略

- **结构参数**（研究类型 S、排除文献类型）：影响检索式 → 第 1 步用 **R0 交互组件**问清（禁止默认 RCT/Meta）。  
- **日期 / 篇数 limit / 语言**：可选；第 1 步**不问**；**第 3 步 S3.A** 未明确时用 **R0 组件**并入交互确认（或选一键预设/逐条）；未答或「不限」→ **不加日期、`--limit 0`、不加语言过滤**。  
  缺这些参数**永远不是**退出/终止/报错的理由。

### R4 复筛读全文

本地已有全文 → **必须用文件工具通读**再判；确实拿不到才可「仅基于摘要」并**显式标注**。

### R5 文本编码

写出的 `.md/.txt/.json/.csv/.log/.xml`：**UTF-8、无 BOM、LF**。读入可兼容 BOM/GBK/CRLF，写出必须规范化。docx/xlsx 不适用。

### R6 每步 md 必出 docx

主 markdown 写完、停止前，用 **Agent 自带文档技能**导出同名 `.docx`。**本 Skill 不实现 docx 转换。** 汇报列 md+docx。`_revN` 同步出。

### R7 研究报告

第 5 步完成或用户说走完 → `研究报告/研究报告.md`+`.docx`；**每次复筛或整轮重跑 → 优化**（见文末骨架）。

### R8 停止话术

停止 = 等用户下一步。禁止把「参数可选 / 平台失败 / 全文没下到」写成「终止执行 / 无法继续」。

---

## 步骤总览

| 步 | 触发 | 产物 | 完成后 |
|---|---|---|---|
| 1 PICOS | 课题描述 | `01-PICOS分析/PICOS分析.md`+docx | ⛔ |
| 2 检索式+纳排 | 「确认PICOS，继续生成检索式」 | `02-检索策略/`（md+docx×2 + txt） | ⛔ |
| 3 检索 | 「确认检索式，开始检索」 | `03-检索结果/` | ⛔ |
| 4 初筛 | 「开始初筛」 | `04-初筛/` 报告+docx 等 | ⛔ |
| 5 复筛 | 追加复筛要求 | `05-复筛/` 报告+docx | ⛔ |
| 6 迭代 | 新检索式/新文献 | 原文件夹 `_revN` | ⛔ |
| 研究报告 | 第 5 步后 | `研究报告/` md+docx | ⛔ |

**路由**：自然语言课题→1；结构化 PICOS→2；检索式/「开始检索」→3；「开始初筛」或文献文件→4；复筛要求→5；流程中新增→6；「出报告」→研究报告。歧义 → **R0 交互组件问用户**，不要猜。

**工作目录** `<工作区>/medlit/<项目中文名>/`（全中文名）：

```
01-PICOS分析/     PICOS分析.md/.docx
02-检索策略/      检索策略.md/.docx · PubMed检索式.txt · 纳入排除标准.md/.docx
03-检索结果/      检索结果.json/.csv · 知网|万方|维普/（*_export + *.json）· 国内平台汇总.json
04-初筛/          文献池.* · 去重日志.log · 初筛审查表.csv · 初筛结果.* · 初筛报告.md/.docx
05-复筛/          全文清单.csv · 复筛审查表.csv · 复筛结果.* · 复筛报告.md/.docx · 全文/
研究报告/         研究报告.md/.docx（及 _revN）
导出/             其它导出
```

迭代写回原步骤目录，`_revN` 另存，旧版保留。

---

## 第 1 步 · PICOS → `01-PICOS分析/PICOS分析.md`

1. PICOS **中英对照**：P/I/C/O/S 各 2–4 核心概念词（英文检索、中文平台）。
2. **结构参数一律 R0 交互确认**（有组件用单选/多选，不要开放长文）：

| 参数 | 交互方式 |
|---|---|
| S 研究类型 | **必须**组件单选（如 RCT / 队列 / 病例对照 / Meta / 系统综述 / 指南 / 其它…）；禁止默认 |
| 排除文献类型 | 组件多选常见项，可跳过 |
| 日期/篇数/语言 | **本步不问**；`PICOS分析.md` 标「待第 3 步交互确认（默认不限）」 |

3. 写 `## 检索参数` + `## 待确认`。

→ `PICOS分析.docx` → ⛔ 汇报 + 提示 **确认PICOS，继续生成检索式**。

---

## 第 2 步 · 检索式 + 纳排 → `02-检索策略/`

1. **MeSH**：`python scripts/pubmed.py mesh`；命中 → `"X"[MeSH Terms]`；补充概念 → `[Supplementary Concept]`；否则 `[Title/Abstract]`。拿不准的 descriptor 建议 → **R0 组件多选**让用户挑。
2. **同义词发散**：商品名/缩写/俗称/上下位词；`检索策略.md` 同义词来源表逐词写**类别+原因**。
3. 块内 OR、块间 AND：P → I(+C) → O → S。
4. **中文平台三式（禁止臆造语法）**：逐字按 `references/mesh_strategy.md` →「中文平台专业检索语法」。  
   固定分节：`### 知网检索式（专业检索）` / `### 万方检索式` / `### 维普检索式`。  
   每节：单行可粘贴完整式 + 字段说明 + 时间范围（空=不限）+ 匹配字段。  
   **第 3 步只准原样粘贴，禁止现场改写。**
5. **纳入排除标准.md**（`references/inclusion_exclusion_template.md`）：纳排对齐 PICOS；exclude / uncertain 分清。第 4/5 步唯一依据；新要求先回填再筛。
6. `检索策略.md` = 概念块 + 三平台式 + MeSH 结果 + 预估。
7. `PubMed检索式.txt`（UTF-8，`--query-file`）。

→ 两 md 各出 docx → ⛔ 提示 **确认检索式，开始检索**。

---

## 第 3 步 · 检索 → `03-检索结果/`

### 本步性质

用户说「确认检索式，开始检索」后：

1. **S3.A**：待定项全部 **R0 交互确认**（组件优先）→ 拿到答案；  
2. **S3.B**：主 Agent 跑 PubMed；若开国内平台 → 风险与顺序确认后 **主 Agent 串行**逐平台做（无子 Agent）。

禁止：无可点选项就结束；因可选参数未定拒绝检索；写「终止」。

---

### S3.A 进入即交互确认（主 Agent）

核对题目/对话/PICOS/检索策略 → 列出**尚未明确**项（已有不问）→ **R0 组件发起**。

#### 一键预设（固定四项，组件与文本都要有）

1. `都不限，关闭国内平台` → 直接 S3.B 跑 PubMed  
2. `都不限，开启国内平台` → 进 3B（两轮风险 → 平台顺序 → 登录/EndNote 导出）  
3. `自定义参数` → 只改日期/篇数/语言等，平台开关再单独确认  
4. **`不使用预设，逐条确认`** → 见下（**仍用组件逐题**，不是文本长文）

#### 选 4 → 逐条确认（仍 R0 组件）

- 每轮 **单题 + 可点选项**，标「逐条 n/N」；答完立刻发下一题。  
- ①日期（`不限` / 示例区间 / 自定义）→ ②篇数（`不限` / `80` / 自定义）→ ③语言（`不限` / 仅英文 / 中英 / 自定义）→ ④开平台（`开启`/`关闭`）。  
- 支持分步表单/向导则逐步解锁；**禁止**改成纯文本阻塞、禁止只写「等待输入」不带选项。  
- 已明确项跳过，编号顺延；答「默认」→ R3 默认记入。

#### 选 1/2/3 或文本兜底（仅 CLI/无组件）

```
【第3步 · 交互确认】快捷预设（回序号或原文）：
  A. 都不限，关闭国内平台
  B. 都不限，开启国内平台
  C. 自定义参数
  D. 不使用预设，逐条确认
或逐条：1 日期  2 篇数  3 语言  4 是否开国内平台
回复后立即按你的选择开始。
```

答完 → **禁止重复问已答项** → S3.B。

---

### S3.B 执行分工（v1.10：主 Agent 串行，无子 Agent）

| 任务 | 谁 |
|---|---|
| PubMed search + CSV | **主 Agent** |
| 国内平台（开启后） | **主 Agent 按用户所选顺序一个一个做**；同一 IPython 内核 + 同一有头浏览器 |
| 并发 | 先完成 PubMed 再进 3B；**平台之间不并行** |

#### S3.B1 主 Agent · PubMed

**模板 A（不限日期/篇数 → 默认）：**

```bash
python scripts/pubmed.py search --query-file "02-检索策略/PubMed检索式.txt" \
  --sort pub_date --limit 0 \
  --out "03-检索结果/检索结果.json"
```

**模板 B（已给日期或篇数）：**

```bash
python scripts/pubmed.py search --query-file "02-检索策略/PubMed检索式.txt" \
  --mindate 2016 --maxdate 2026/12/03 --datetype pdat \
  --limit 80 --sort pub_date \
  --out "03-检索结果/检索结果.json"
```

`--mindate`/`--maxdate` 成对；都不传=不限日期；`--limit 0`=不限篇数；语言不限=不加过滤。检索式只走 `--query-file`。

```bash
python scripts/export.py --input "03-检索结果/检索结果.json" --format csv \
  --out "03-检索结果/检索结果.csv" \
  --fields title,authors,journal,date,keywords,abstract,pmid,doi,pmc,mesh,url
```

#### S3.B2 关闭国内平台

CSV 写完 → 汇报 → **S3.9 ⛔**。

#### S3.B3 开启国内平台 → 3B（串行 · 固定顺序）

只用第 2 步三式。顺序：**两轮风险 → 选平台顺序 → 预检 → 逐平台：登录协议 → 检索 → 列表导出 EndNote → parse**。

##### 3B.0 有现成 Skill/MCP？

优先调用（传入三式）；**仍须 R0 确认平台顺序**；可免爬虫两轮话术。产物仍落平台子目录并进 merge。无 → 3B.1。

##### 3B.1 两轮风险（浏览器路径 · R0 组件优先）

「取消」→ 关 3B → 汇报 PubMed → S3.9。

**第 1 轮（合规）**：浏览器辅助在知网/万方/维普按第 2 步检索式检索并**列表导出 EndNote**；仅限个人科研/学习交流，禁止商用与违协议。→ `了解并继续 / 取消`

**第 2 轮（成本+运行预告）**：不附带爬虫代码；主 Agent 预检 playwright + **系统 Edge/Chrome 稳定版**（不开网页）；常驻 IPython **顶层 await** 小步执行；**仅是有头**、**必须登录**、**不自动打开官网**（给链接你手动登录）；整轮一个浏览器串行做所选平台；Token/耗时较大。→ `了解并继续 / 取消`

两轮通过 → **3B.1c**。

##### 3B.1c 平台顺序（必问 · R0）

```
选择平台并给出执行顺序（多选后按序）：
  知网 / 万方 / 维普  →  例如：知网 → 万方 → 维普
```

- 本版 **无「无头」选项**（固定有头）、**无「不登录」选项**（必须登录）。  
- 收齐顺序 → 3B.2。

##### 3B.2 预检 → 启动浏览器（主 Agent）

1. 按「3B 浏览器预检」完成探测，记录 **msedge 或 chrome**。  
2. IPython 第一段：`launch(channel="msedge"|"chrome", headless=False)`，**停在空白页**。  
3. **禁止 goto 任何平台官网**。

##### 3B.3 逐平台循环（主 Agent · for 平台 in 顺序）

对每个平台：

**（1）登录协议 —— 不自动开官网**

- 聊天输出该平台**官网超链接**（不代开），例如：  
  `请在已打开的浏览器中手动打开并登录（校园网/机构/任意方式均可）：https://kns.cnki.net/`  
- **R0 弹询问框**：「是否已在该浏览器中完成登录？」`[已登录 / 跳过本平台]`  
- 「已登录」→ 才允许在同一浏览器导航到已登录的检索页。  
- 「跳过」→ 记跳过，下一平台。  
- **验证码 / 滑块**：**R0 弹框**「请在浏览器窗口完成验证后点『已完成』」→ 等用户；默认 5 分钟，超时记失败进下一平台；**禁止绕过**。

**（2）检索**

- 实时找「专业/高级/检索式」入口（位置不固定）→ **原样粘贴**第 2 步该平台单行式 → 执行。  
- 有日期且未写入式内 → 设日期控件；未定不设。  
- 拟人：随机 2–6s（偶发 8–12s）；翻页 ≥2s；≤10 点击/分。

**（3）结果列表 → 导出 EndNote（禁止逐篇点开）**

- **不要**逐条进详情页，**不要**抓取/下载全文。  
- **结果列表全选**（全选框 / 当前页+全部结果，受用户限条约束）。  
- 平台自带 **导出 → EndNote**（以下拉实际格式为准，`.enw` / EndNote XML 等）。  
- 保存到：`03-检索结果/<平台>/<平台>_export.<实际扩展名>`。

**（4）解析入库**

```bash
python scripts/endnote.py parse \
  --input "03-检索结果/知网/知网_export.enw" \
  --out "03-检索结果/知网/知网.json"
```

（扩展名按实际；parse 嗅探 XML/标签式。）

**（5）本平台收尾**：不关浏览器 → 下一平台；汇报一行（平台、文件、parse 篇数、跳过/失败）。

全部结束 → **关浏览器与内核** → 3B.4。

##### 3B.4 主 Agent 汇总

```bash
python scripts/merge.py --input "03-检索结果/知网" "03-检索结果/万方" "03-检索结果/维普" \
  --out "03-检索结果/国内平台汇总.json" \
  --csv "03-检索结果/国内平台汇总.csv" \
  --dedupe-log "03-检索结果/国内平台去重日志.log"
```

只 merge 选中且存在的目录。`papers[].sources` 含平台名（可多值）；EndNote 含摘要则初筛可用。

**本版明确不做**：3B 顺带下载全文、`03-检索结果/全文/`、逐篇详情页抓取。**PubMed 全文只在第 5 步复筛**用 `fulltext.py`（用户 provide + Unpaywall）。

#### S3.9 停止

汇报：PubMed 命中/拉取 + 参数来源、各平台（顺序/导出文件/parse 篇数/登录与验证码）、汇总去重数、路径、**下一步** → ⛔。

## 第 4 步 · 初筛 → `04-初筛/`

**依据唯一**：`02-检索策略/纳入排除标准.md`。理由引用条目号。

### 4.1 收拢

| 提供 | 处理 |
|---|---|
| ris/bib/nbib/medline/txt、csv/xlsx/json、目录 | `merge.py`（中文表头映射）；纳入平台子目录与 `国内平台汇总.json` |
| caj/kdh | 无法解析，请另存 PDF 或导题录 |
| 全文 PDF/DOCX | 留给第 5 步 |

```bash
python scripts/merge.py --input "03-检索结果/检索结果.json" "03-检索结果/国内平台汇总.json" \
  用户补充.xlsx 用户补充目录/ \
  --out "04-初筛/文献池.json" --csv "04-初筛/文献池.csv" --dedupe-log "04-初筛/去重日志.log"
```

无国内平台产物则去掉对应参数，可改传平台子目录。去重 DOI→PMID→标题+年；**旧池在前**。汇报读入/去重后/移除。

### 4.2 判定

```bash
python scripts/screen.py prepare --input "04-初筛/文献池.json" --out "04-初筛/初筛审查表.csv" --round 1
# 逐篇 title+abstract：include / exclude(必写理由) / uncertain
python scripts/screen.py apply --input "04-初筛/文献池.json" --review "04-初筛/初筛审查表.csv" \
  --out "04-初筛/初筛结果.json" --round 1
```

每批 10–20 篇简表。

### 4.3 报告

`初筛报告.md`（PRISMA+三清单+依据版本）+ `初筛结果.csv` + **docx** → ⛔。

---

## 第 5 步 · 复筛 → `05-复筛/`

本轮复筛要求若用户未给 → **R0 交互组件**问清（如只留 RCT？样本量？结局？）→ **回填** `纳入排除标准.md` 再执行。

### 5.1 全文

```bash
python scripts/fulltext.py --input "04-初筛/初筛结果.json" --dir "05-复筛" \
  --provide <用户全文目录或文件> ... \
  --email <真实邮箱> \
  --out "05-复筛/全文清单.csv"
```

`--provide` 写**用户自备全文**路径（3B 不再产出 `03-检索结果/全文`，该目录可选）。Unpaywall 真实邮箱。`%PDF`+≥20KB。长任务后台跑。**PubMed 全文获取仅在本步执行。**

### 5.2 判定

- 有全文 → **Read 通读**，理由引章节/页码。  
- 无全文 → 「**仅基于摘要**」显式标注。

```bash
python scripts/screen.py prepare --input "04-初筛/初筛结果.json" --out "05-复筛/复筛审查表.csv" --round 2
python scripts/screen.py apply   --input "04-初筛/初筛结果.json" --review "05-复筛/复筛审查表.csv" \
  --out "05-复筛/复筛结果.json" --round 2
```

### 5.3 报告

`复筛报告.md`：标准版本、全文统计、逐篇结论、**证据地图**（干预×结局，空=缺口）、纳入清单 + `复筛结果.csv` + **docx**。  
已有研究报告 → **必须优化**；没有且流程齐 → 新建。⛔。

---

## 第 6 步 · 迭代 `_revN`

新检索式/新文献/改纳排 → 写回原文件夹，`_revN` 另存，旧版不覆盖。

```bash
python scripts/pubmed.py search --query-file "02-检索策略/PubMed检索式_rev1.txt" \
  --sort pub_date --limit 0 \
  --out "03-检索结果/检索结果_rev1.json"
python scripts/merge.py --input "04-初筛/初筛结果.json" "03-检索结果/检索结果_rev1.json" \
  --out "04-初筛/文献池_rev1.json" --csv "04-初筛/文献池_rev1.csv" \
  --dedupe-log "04-初筛/去重日志_rev1.log"
```

用**最新 rev**；已确认决策保留；旧池在前。⛔ 每次更新完停。

---

## 研究报告

**触发**：第 5 步完成且 1–5 齐；用户说「出报告/走完了」；**每次复筛或整轮重跑后优化**。  
是否「本轮立刻出报告」若用户未说清 → **R0 组件**问（立即生成 / 稍后）。

```
研究报告/研究报告.md
研究报告/研究报告.docx    ← 自带文档技能
```

文首：

```markdown
# 研究报告：<题目>
> 版本：vN（YYYY-MM-DD） · 轮次：初筛后 / 复筛第k轮 / 完整重跑
> 更新说明：<相对上一版改了什么>
```

**八节**：1 背景 → 2 PICO（对齐 PICOS）→ 3 方法（库/检索式/日期/PRISMA/纳排版本/筛选与全文；未做 Meta 写明原因）→ 4 结果（纳入表、分组叙述、证据地图、偏倚要点）→ 5 讨论（更好/更差/证据不足+把握度；不编外部文献；非诊疗建议）→ 6 结论 3–5 条 → 7 局限 → 8 参考文献（PMID/DOI，GB/T 7714 或 Vancouver 统一）。

**硬约束**：只用本项目产物；数字与各步一致；措辞克制；md→docx→汇报→⛔。

**优化清单**：读旧报告+最新产物 → 改 PRISMA/纳入表/仅摘要比例 → 修订结果讨论结论 → 版本+1 → 重导 docx → ⛔「报告已更新至 vN」。

---

## 脚本速查

| 脚本 | 用途 | 关键命令 |
|---|---|---|
| `pubmed.py` | 检索/fetch/mesh | `search --query-file q.txt [--mindate --maxdate] [--limit] --out` |
| `import.py` | 单文件→统一 JSON | `--input x.xlsx --format auto --out x.json` |
| `merge.py` | 多源+去重（平台目录→sources=平台名） | `--input a.json 知网/ --out pool.json --csv pool.csv` |
| `screen.py` | 审查表 | `prepare --round 1` / `apply --round 2` |
| `endnote.py` | EndNote 解析/序列化 | `parse --input x.enw --out x.json` / `write --input pool.json --out x.xml` |
| `fulltext.py` | 全文索引+Unpaywall（**仅第 5 步**） | `--provide 用户全文/ --email you@x.com` |
| `export.py` | 13 格式导出 | `--format csv\|ris\|gbt7714\|xlsx ...` |
| `download.py` | PMC OA 下载 | `--input x.json --outdir papers/` |
| `workflow.py` | 一键 CSV | `--dir <任务目录>` |

对齐 NCBI：`--limit` 0=全部；`--batch`≤200；`--retmode medline|xml`；usehistory 默认开；ESearch 页大小固定 20（不问用户）。

**导出**：ris bibtex enxml medline | apa harvard mla chicago ieee vancouver gbt7714 | csv xlsx。  
`--fields`: title, authors, journal, date, abstract, keywords, mesh, pub_types, volume, issue, pages, pmid, doi, pmc, arxiv, url。  
**EndNote**：`endnote.py parse/write`；`export.py --format enxml` 委托 `endnote.write`。

## 已知坑

- Windows：stdout 可能不回显 → 重定向再读；检索式/多词术语走 `--query-file`/`--terms-file`。  
- 长任务后台跑（前台约 2 分钟可能被杀）。  
- 传了 `--mindate` 必须传 `--maxdate`，否则 NCBI 静默忽略过滤。  
- ESearch 单次 ≤10000 条。  
- PMC oa.fcgi 可能 404 → 回退 Unpaywall；「未取到」≠「均已核对」。  
- Unpaywall 占位邮箱 422；`url_for_pdf` 常 null → fallback 落地页。  
- 默认排序 `pub_date`，勿擅自改 `relevance`。  
- 参考：`references/medline_fields.md`、`mesh_strategy.md`（含**中文平台专业检索语法**）、`screening.md`、`inclusion_exclusion_template.md`。

## 合规

- NCBI：≤3 req/s（key ≤10），内置限流重试。  
- 只下合法 OA；非 OA 只留落地页，不绕付费墙。  
- 无全文结论必须标「仅基于摘要」。  
- 国内平台浏览器操作仅供个人科研/学习，遵守平台协议；不写爬虫代码、不绕验证。
