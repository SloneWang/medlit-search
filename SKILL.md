---
name: medlit-search
description: 医学文献检索与筛选工作流（逐步执行、每步停止等待用户确认，并将各步 markdown 导出为 docx，全部完成后生成医学研究报告）。当用户需要检索医学文献（PubMed 或知网/万方/维普高级检索）、做课题的 PICOS 分析、生成 MeSH 检索策略与中文平台检索式、制定纳入排除标准、按题目摘要初筛、按全文复筛并出证据地图、多来源文献合并去重、下载开放获取原文、导出研究报告 docx，或将文献列表导出为 RIS/BibTeX/EndNote XML/PubMed 格式、APA/Harvard/MLA/Chicago/IEEE/Vancouver/GB/T 7714 引用格式、CSV/XLSX 表格时使用。触发词：文献检索、PubMed、知网、万方、维普、PICOS、MeSH、系统综述、Meta 分析、纳排标准、纳入排除标准、文献筛选、初筛、复筛、证据地图、研究报告、导出参考文献。
---

# medlit-search v1.9 — 医学文献检索与筛选工作流

PubMed（esearch → efetch → 解析，3/s，有 key 10/s）+ 可选知网/万方/维普 + 多源去重 + 摘要初筛 + 全文复筛与证据地图 + 各步 md→docx + 研究报告。

## 依赖与安装

| 依赖 | 必要性 | 安装 |
|---|---|---|
| Python ≥ 3.10 | 必需 | — |
| `aiohttp` | 必需 | `pip install aiohttp` |
| `openpyxl` | 可选（XLSX） | `pip install openpyxl` |
| `playwright`（含 chromium） | 国内平台 3B | 装入 **Skill 目录 `.venv`**：`pip install playwright` + `playwright install chromium` |
| `jupyter_client` + `ipykernel` | 3B 常驻解释器 | 同上 venv：`pip install jupyter_client ipykernel` |
| NCBI API key | 可选 | `NCBI_API_KEY`，3→10 req/s |

清单：`requirements.txt`。网络需 NCBI / NLM MeSH / Unpaywall / ftp.ncbi.nlm.nih.gov。

```bash
git clone -b v1.9 https://github.com/SloneWang/medlit-search.git <skills目录>/medlit-search
# MiMo/MiMoCode ~/.config/mimocode/skills/ · WorkBuddy ~/.workbuddy/skills/ · 其它按宿主约定
# 也可任意目录直接 python scripts/...
```

### 网络与镜像（安装包 / 浏览器时）

- **用户已指定**代理、VPN、镜像或其它网络要求 → **一律遵循用户指令**，覆盖下面默认。  
- **未指定且判断用户在中国大陆**（对话/系统/项目上下文）→ 安装走**阿里云镜像**（默认）：  
  - PyPI：`pip install -i https://mirrors.aliyun.com/pypi/simple/ ...`  
  - npm（若用 Node 版 Playwright）：`npm config set registry https://registry.npmmirror.com`  
  - Playwright 浏览器下载：`PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright` 再 `playwright install chromium`  
- 用户在境外或明确要求官方源 → 用官方源。  
- 禁止在用户已给代理时仍强行改镜像。

### 运行时、虚拟环境与浏览器（执行脚本 / 爬虫前必读）

**环境由主 Agent 统一管理**（选定解释器、创建/使用 venv、预检结论）；子 Agent **只消费**，不各自乱装、不改全局、**收尾只清自己的资源**。

**解释器选择（写死顺序）：**

1. **优先宿主自带** Python / Node（宿主文档声明的 bundled runtime、`MIMO_PYTHON` 类**显式路径**变量等）。  
2. **宿主未提供，或当前就在命令行/CLI 环境运行** → **允许使用 `PATH` 中的** `python` / `node`：  
   - **Linux / macOS**：一般可直接用，风险低；  
   - **Windows**：**允许探测**——`python --version` / `python -c "import sys; print(sys.executable)"` 确认真解释器：  
     - 若是 **Microsoft Store 别名/安装链接**（未从 Store 安装时常见，输出商店提示页或非真实路径）→ **不要用它**；  
     - **已从 Store 安装**的 Python 则**可正常使用**；  
     - 探测失败/仍是桩 → 转第 3 步。  
3. PATH 也不可用 → **在本 Skill 安装目录建虚拟环境**（见下）并用该 venv（创建 venv 本身仍需一个真解释器：宿主自带或探测通过的 PATH）。  
4. 都不可用 → 报错并 R0 提示用户，**禁止**静默把 Store 别名桩当真 Python 用。

**缺依赖时：Skill 目录内虚拟环境（推荐默认）**

```text
<skills目录>/medlit-search/.venv/          ← 只属于本 Skill
  Scripts/python.exe  (Windows) 或 bin/python (Unix)
```

- 创建：选定的真 Python → `python -m venv .venv`  
- 安装：` .venv\Scripts\python -m pip install -r requirements.txt`（+ `playwright install chromium`、`jupyter_client` `ipykernel`）  
- 大陆网络时 pip/playwright 按「网络与镜像」；装进 **.venv**，不污染宿主/系统。  
- 已有可用宿主自带解释且依赖齐全 → 可不建 venv，但结论要写进预检。

**Playwright 预检（3B 开爬前 · 主 Agent · 只探测、不开网页）：**

按选定解释器检查并记录，**禁止** `goto` 任何站点做「连通性测试」（bing 等仅属内部开发冒烟，**不进入产品流程**）：

1. `import playwright`；  
2. `import jupyter_client, ipykernel`；  
3. chromium 浏览器是否已安装（`playwright install --dry-run chromium` 或缓存目录存在性）——**不 launch、不打开页面**；  
4. 默认浏览器 = **Playwright 自带 chromium**（不用系统 Chrome/Edge/宿主浏览器）；  
5. 缺 → 在 **Skill 目录 .venv**（或已定解释器）内安装并复检；仍失败 → R0 告知，停在 3B 前（PubMed 不受影响）。

预检结论（解释器绝对路径 / venv 路径、playwright 版本、chromium 是否已装、jupyter 可用、镜像/代理）写入子 Agent prompt。

**推荐运行方式（常驻 IPython 内核 · 实测要点）：**

子 Agent **不要**写大脚本、**不要**反复 launch 浏览器：

1. 启动一次 IPython 内核（常驻解释器，跨 cell 共享变量）。**jupyter_client 8.x**：`KernelManager` **没有** `connection_info` 属性；用  
   `km = KernelManager(kernel_name="python3"); km.start_kernel()` →  
   `BlockingKernelClient(connection_file=km.connection_file)`，再 `start_channels()` / `wait_for_ready()`。  
2. 内核内 **import 正确写法**：`from playwright.async_api import async_playwright`（模块名是 `async_api`，入口对象是 **`async_playwright`**）。  
3. IPython **已有事件循环**：单元格内用**顶层 `await`**（`await async_playwright().start()`），**禁止 `asyncio.run(...)`**（会嵌套/冲突）；也**禁止 Sync API**（报 “Sync API inside the asyncio loop”）。  
4. **第一段只 launch 一次** chromium，保存 `_browser` / `_page`；之后每段 `execute` 小片段（goto/读 DOM/填表/翻页/导出），**复用同一 `_page`**。  
5. 收尾：`await _browser.close()` / `await _pw.stop()` → 关 channels → `km.shutdown_kernel(now=True)`。

```python
# cell1（仅一次；顶层 await，勿 asyncio.run）
from playwright.async_api import async_playwright
_pw = await async_playwright().start()
_browser = await _pw.chromium.launch(headless=True)
_page = await _browser.new_page(viewport={"width": 640, "height": 360})
# cell2+
await _page.goto("https://example.org", wait_until="domcontentloaded")
```

驱动：经 `BlockingKernelClient.execute()` 逐段送码读 iopub 输出；**不落盘爬虫脚本**。

**PowerShell 写临时文件：** 一律 ` [System.Text.UTF8Encoding]::new($false)`（**无 BOM**），避免脚本/数据文件带 BOM 导致解析失败。

**内核/浏览器生命周期与隔离（防误杀其它子 Agent）：**

- 每个子 Agent：**独立 KernelManager + 独立 connection_file + 独立 chromium 用户数据目录**。  
- **禁止**按进程名盲杀 `python` / `playwright` / `chromium`（会杀掉其它子 Agent）。  
- 收尾只操作**自己记录的** PID / kernel id：先 `shutdown_kernel`（自己的 connection_file），再关**自己的** browser；可用本子 Agent 工作目录下的 **`kernel_shutdown.flag`** 标记「我已收尾」，禁止清理无此 flag 或他人 flag 的进程。  
- 主 Agent spawn 时为每个子 Agent 分配唯一 `kernel_id` / 临时目录，写进各自 prompt。

**国内平台爬虫浏览器：**

- **Playwright + chromium**，宿主进程外；不用宿主自带浏览器。  
- **每子 Agent 自己的 IPython 内核 + 自己的浏览器进程**。  
- **整轮只 launch 一次**；禁止反复开浏览器探测；崩溃才允许再启一次并汇报。  
- **有头窗口**：宽高 = 显示器一半（取不到约 `1280×720`）；无头用同比例 viewport。  
- 默认 **headless**；实时观看或登录/验证码 → 主 Agent 先提示 → 再 headed；结束只清自己。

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

适用范围（不完全列举）：第 1 步结构参数、第 3 步检索参数与平台开关/风险/登录/无头有头、第 5 步复筛要求若未给、研究报告是否立即生成、任何「歧义就问」的路由判断。  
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
03-检索结果/      检索结果.json/.csv · 知网|万方|维普/ · 全文/<平台>/ · 国内平台汇总.json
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
2. **S3.B**：主 Agent 跑 PubMed；若开国内平台 → 风险与选项确认后 **子 Agent** 分平台跑。

禁止：无可点选项就结束；因可选参数未定拒绝检索；写「终止」。

---

### S3.A 进入即交互确认（主 Agent）

核对题目/对话/PICOS/检索策略 → 列出**尚未明确**项（已有不问）→ **R0 组件发起**。

#### 一键预设（固定四项，组件与文本都要有）

1. `都不限，关闭国内平台` → 直接 S3.B 跑 PubMed  
2. `都不限，开启国内平台` → 进 3B（两轮风险 → 平台/登录/无头有头）  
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

### S3.B 执行分工

| 任务 | 谁 |
|---|---|
| PubMed search + CSV | **主 Agent 亲自跑** |
| 国内平台（开启后） | **每平台一个子 Agent**；主 Agent 负责风险、平台/登录/无头有头收集、汇总 |
| 并发 | PubMed 可与 3B 并行；主 Agent 不占子 Agent 浏览器 |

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

#### S3.B3 开启国内平台 → 3B（顺序固定）

只用第 2 步三式。顺序：**两轮风险 → 平台/登录/无头有头 → spawn 子 Agent**。

##### 3B.0 有现成 Skill/MCP？

优先调用（传入三式）；**仍须 R0 确认**：平台多选、逐平台登录、无头/有头（能力支持时）；可免爬虫两轮话术。汇报注明「经 Skill/MCP」。无 → 3B.1。

##### 3B.1 两轮风险（浏览器路径 · R0 组件优先）

允许组件一次多题或一条回复连答；「取消」→ 关 3B → 汇报 PubMed → S3.9。

**第 1 轮（合规）**：浏览器打开知网/万方/维普粘贴第 2 步检索式收题录；仅限个人科研/学习交流，禁止商用与违协议。→ `了解并继续 / 取消`

**第 2 轮（成本+运行预告）**：不附带爬虫代码；主 Agent **只预检** playwright/chromium/jupyter 是否可用（**不打开网页**）；子 Agent 在常驻 IPython 内核里**顶层 await + 小步 execute** 驱动 **chromium**（只 launch 一次，禁大脚本；解释器按「宿主自带优先 → 探测过的 PATH → Skill `.venv`」）；缺包装 **Skill 目录 .venv**；Token 大、拟人较慢；默认无头，登录/验证或你要求观看时主 Agent 提示后切有头（约半屏）。→ `了解并继续 / 取消`

两轮通过且仍开启 → **3B.1c**。

##### 3B.1c 平台 / 登录 / 无头有头（必问 · R0）

组件一次收集（或 CLI 文本）：

```
A. 平台多选：知网 / 万方 / 维普 / 全部
B. 运行方式（Playwright）：无头后台静默（推荐） / 有头前台实时显示
C. 对 A 中每个平台：要登录 / 不登录
   （要登录 = 主 Agent 先提示你操作，再以有头模式打开独立 Playwright 进程，登录完回「好了」再继续）
```

- 只对 A 勾选平台问 C。  
- B=无头且 C=要登录 → **仅登录/验证阶段临时有头**，完事恢复无头/退出。  
- B=有头 → 全程可见，仍按拟人节奏；每子 Agent 仍是独立 Playwright 进程。  
- 收齐 → 3B.2。

##### 3B.2 主 Agent 预检 → 子 Agent 执行（每平台一个 · 独立内核+浏览器）

**spawn 之前**：主 Agent 完成预检（**只查 playwright/chromium/jupyter 是否可用，不打开任何网页**），把写进每个子 Agent prompt：

- **解释器绝对路径**（宿主自带，或探测通过的 PATH 真 Python，或 Skill 目录 `.venv\Scripts\python`；**禁止未探测的 Windows Store 别名桩**）；  
- playwright 版本、chromium **已安装**与否、jupyter 可用、镜像/代理；  
- **本子 Agent 唯一** `kernel_id`、connection_file 路径、临时 user-data 目录、`kernel_shutdown.flag` 路径。

子 Agent **禁止**改全局安装/换镜像；缺包只允许主 Agent 事先装进 Skill `.venv`。

主 Agent spawn prompt **必须**带齐：

- 项目工作目录、该平台第 2 步检索式全文、限条（如 10）；  
- 该平台：**是否登录**、**无头/有头**；  
- **预检结论 + 自己的 kernel_id/venv/flag 路径**；  
- **整轮只 launch 一次浏览器**、有头=屏幕一半、**IPython 小步 execute（禁大脚本）**、jupyter_client 8.x 连接写法、顶层 await、拟人规则、全文目录、验证码 5 分钟超时、**只清理自己**。

子 Agent 约定：

1. **浏览器栈**：Playwright + **chromium**，宿主外；禁系统 Chrome/Edge/宿主浏览器；**独占**自己的内核与 user-data。  
2. **只开一次浏览器**：仅 launch 一次；后续同实例；**禁止反复开浏览器探测**；崩溃才再启一次并汇报。  
3. **窗口（有头）**：显示器一半（取不到约 `1280×720`）；无头同比例 viewport。  
4. **有头/无头**：默认 headless；要实时看或登录/验证码 → 主 Agent 先提示 → headed；结束只清自己。  
5. **常驻解释器实时驱动**：  
   - `KernelManager.start_kernel()` + **`BlockingKernelClient(connection_file=km.connection_file)`**（8.x 无 `connection_info`）；  
   - `from playwright.async_api import async_playwright`；**顶层 `await`**，**禁 `asyncio.run`**、**禁 Sync API**；  
   - 第一段 launch 一次；之后 `execute` 3～10 行小片段复用 `_page`（按当前 DOM）；  
   - **禁止开篇大脚本**；**禁止**在产品流程里用 bing 等做开页测试。  
6. **必须检索式检索**：实时找专业/高级/检索式入口 → **原样粘贴**单行式；禁手工拼字段、禁改式。  
7. **拟人**：随机 2–6s（偶发 8–12s）；翻页 ≥2s；≤10 点击/分；单平台 ≤10–20 页或 ≤200 条（或用户限条）。  
8. **登录/验证码**：不绕过；主 Agent 已提示后有头完成，默认 5 分钟；超时结束该平台；连续 2 次失败收尾。  
9. **顺带全文** → `03-检索结果/全文/<平台>/`，DOI/PMID 文件名 + `download_log.txt`；不绕付费墙；第 5 步 `--provide` 含此目录。  
10. **资源隔离收尾（必做）**：只 `shutdown_kernel` **自己的** connection_file、只 close **自己的** browser；**禁止** `taskkill` 按名杀 python/playwright/chromium、禁止清他人进程；写 `kernel_shutdown.flag` 到**自己的**临时目录；**不得**删除其它子 Agent 目录。  
11. **禁止**：未探测的 Windows Store 别名桩、宿主浏览器、Sync API、`asyncio.run`、反复 launch、开篇大脚本、私自改全局环境、注入 JS 批量抓、同平台多开、伪造 UA、硬闯验证、共用内核/浏览器、误杀其它子 Agent 进程。  
12. 产物：`03-检索结果/<平台>/<平台>_题录.csv`。只回报：条数、失败原因、全文篇数、登录与否、有头/无头、chromium、是否仅 launch 一次、是否顶层 await 小步执行、**是否只清理了自己**、进程已退出。

##### 3B.3 主 Agent 汇总

```bash
python scripts/merge.py --input "03-检索结果/知网" "03-检索结果/万方" "03-检索结果/维普" \
  --out "03-检索结果/国内平台汇总.json" \
  --csv "03-检索结果/国内平台汇总.csv" \
  --dedupe-log "03-检索结果/国内平台去重日志.log"
```

只 merge 选中且存在的目录。`papers[].sources` 含平台名（可多值）。

#### S3.9 停止

汇报：PubMed 命中/拉取 + 参数来源（指定|不限）、各平台条数与子 Agent 状态、登录、**有头/无头**、顺带全文数、路径、**下一步** → ⛔。

---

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
  --provide "03-检索结果/全文" <用户全文路径...> \
  --email <真实邮箱> \
  --out "05-复筛/全文清单.csv"
```

`--provide` **必须含** `03-检索结果/全文`。Unpaywall 真实邮箱。`%PDF`+≥20KB。长任务后台跑。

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
| `fulltext.py` | 全文索引+Unpaywall | `--provide 03-检索结果/全文 ... --email you@x.com` |
| `export.py` | 13 格式导出 | `--format csv\|ris\|gbt7714\|xlsx ...` |
| `download.py` | PMC OA 下载 | `--input x.json --outdir papers/` |
| `workflow.py` | 一键 CSV | `--dir <任务目录>` |

对齐 NCBI：`--limit` 0=全部；`--batch`≤200；`--retmode medline|xml`；usehistory 默认开；ESearch 页大小固定 20（不问用户）。

**导出**：ris bibtex enxml medline | apa harvard mla chicago ieee vancouver gbt7714 | csv xlsx。  
`--fields`: title, authors, journal, date, abstract, keywords, mesh, pub_types, volume, issue, pages, pmid, doi, pmc, arxiv, url。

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
