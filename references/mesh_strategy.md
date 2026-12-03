# MeSH 检索策略构造规则

## 校验流程

对每个候选概念词执行：

```
python scripts/pubmed.py mesh --terms-file terms.txt --out mesh_check.json
```

- `status=exact`：是 MeSH 主题词（descriptor），检索式中用 `"<官方label>"[MeSH Terms]`。
- `status=suggest`：不是主题词但有相近词——把 suggestions 列给用户选。
- `status=not_found`：不是 descriptor。两种情况：
  - 新药/新器械（如 Empagliflozin）多为 **MeSH 补充概念词**（Supplementary Concept），
    用 `"Empagliflozin"[Supplementary Concept]`，并同时 OR 自由词；
  - 普通自由词：用 `"xxx"[Title/Abstract]`。
  - 拿不准时可再查 https://meshb.nlm.nih.gov/search 人工确认。

## 检索式语法要点

- 字段标签：`[MeSH Terms]`（自动下位词扩展）、`[MeSH:NoExp]`（不扩展）、
  `[Title/Abstract]`、`[All Fields]`、`[Supplementary Concept]`、`[Author]`。
- 布尔：`AND` `OR` `NOT` 必须大写；用括号分组。
- 截断：`therap*`（最多 600 个扩展词；截断词不能用字段标签混写 MeSH）。
- 短语：加双引号，如 `"heart failure"`。
- 每个概念组内：`MeSH 词 OR 自由词(含常见拼写变体/缩写)`，组间 `AND`。
- S（研究类型）可用过滤器：如 `randomized controlled trial[Publication Type]`、
  `meta-analysis[Publication Type]`、`systematic[sb]`。
- 日期过滤不要写进检索式，用脚本参数 `--mindate/--maxdate`（datetype=pdat）。

## 双语策略说明模板

对每个概念块给用户这样的对照（示例）：

| 概念块 | 中文意图 | MeSH 词 | 自由词 |
|---|---|---|---|
| P | 心力衰竭患者 | "Heart Failure"[MeSH Terms] | "heart failure"[Title/Abstract], HFpEF[Title/Abstract] ... |
| I | SGLT2 抑制剂 | "Sodium-Glucose Transporter 2 Inhibitors"[MeSH Terms] | "SGLT2 inhibitor*"[Title/Abstract], empagliflozin[Title/Abstract] ... |
| O | 心血管结局/住院率 | "Hospitalization"[MeSH Terms] ... | "cardiovascular death"[Title/Abstract] ... |

提醒用户：
- MeSH 词表每年更新（新版一般在年初生效）；校验结果以 NLM 当前词表为准。
- 有 MeSH 词的概念尽量用 MeSH（查全），自由词补充最新未标引文献（查新）。
- 全自由词策略查准率高但会漏；只追最新文献时可考虑。

---

## 中文平台专业检索语法（知网 / 万方 / 维普）

**适用**：第 2 步必须按本节生成三条可粘贴的完整检索式；第 3 步 3B 原样粘贴执行。  
**禁止**：发明未列出的字段名、混用他平台运算符、省略必需括号、把多行伪代码当检索式交付。

### 通用要求

1. 每个平台输出**一条单行**检索式（可含换行整理，但粘贴时应能整段进「专业检索」框）。
2. 逻辑与英文策略一致：**概念块内 OR，块间 AND**；P → I（+C）→ O → S。
3. 词来自 PICOS 中文要素 + 同义词发散；同义词在块内用平台规定的 OR 连接。
4. 检索式旁必须记录：**时间范围**（若未写入式内）、**匹配字段**、**试检建议**。
5. 平台改版可能导致字段微调——以本表为**默认权威**；用户试检报错时只允许按本表纠正括号/运算符，不得换成自创语法。

### 1. 中国知网 CNKI（专业检索）

| 项 | 规定 |
|---|---|
| 入口 | 检索页 →「专业检索」（高级检索内） |
| 字段 | `SU=` 主题 · `TI=` 题名 · `KY=` 关键词 · `AB=` 摘要 · `FT=` 全文 · `AU=` 作者 · `LY=` 来源 |
| 布尔 | `AND` `OR` `NOT`（建议大写）；等价 `*`=AND `+`=OR `-`=NOT（二选一，全篇统一） |
| 分组 | 必须用圆括号 `()`；字符串用单引号 `'...'` 或双引号 `"..."` |
| 主题块模板 | `SU=('词A'+'词B')` 或 `SU=('词A' OR '词B')` |
| 组合模板 | `SU=('P1'+'P2') AND SU=('I1'+'I2') AND (AB='O1' OR AB='O2') AND (FT='随机' OR FT='RCT')` |

完整示例（结构示意，词表按本课题替换）：

```text
SU=('子宫腺肌病'+'腺肌症') AND SU=('子宫动脉栓塞'+'介入治疗'+'UAE'+'HIFU') AND SU=('左炔诺孕酮'+'LNG-IUS'+'曼月乐') AND (FT='随机' OR FT='对照' OR FT='RCT')
```

### 2. 万方

| 项 | 规定 |
|---|---|
| 入口 | 高级检索 / 专业检索（以页面实际入口为准，实时定位） |
| 字段 | `主题:` `题名:` `关键词:` `摘要:` `作者:` `文献来源:` |
| 布尔 | 小写 `and` `or` `not`（或 `AND/OR/NOT`，全篇统一） |
| 分组 | 圆括号；词组用双引号 `"..."` |
| 主题块模板 | `主题:("词A" or "词B")` |
| 组合模板 | `主题:("P1" or "P2") and 主题:("I1" or "I2") and 摘要:("O1" or "O2")` |

完整示例（结构示意）：

```text
主题:("子宫腺肌病" or "腺肌症") and 主题:("子宫动脉栓塞" or "介入治疗" or "HIFU") and 主题:("左炔诺孕酮" or "LNG-IUS" or "曼月乐") and (摘要:("随机") or 摘要:("对照试验"))
```

### 3. 维普（重庆维普）

| 项 | 规定 |
|---|---|
| 入口 | 高级检索 → 检索式（或专业检索） |
| 字段 | `M=` 主题 · `T=` 题名 · `K=` 关键词 · `R=` 文摘 · `A=` 作者 · `J=` 刊名 |
| 布尔 | `*` = AND · `+` = OR · `-` = NOT（**必须用这套符号**，不要写 AND/OR） |
| 分组 | 圆括号；词可不加引号，含空格或特殊符号时用双引号 |
| 主题块模板 | `M=(词A + 词B)` |
| 组合模板 | `M=(P1 + P2) * M=(I1 + I2) * R=(O1 + O2)` |

完整示例（结构示意）：

```text
M=(子宫腺肌病 + 腺肌症) * M=(子宫动脉栓塞 + 介入治疗 + HIFU) * M=(左炔诺孕酮 + LNG-IUS + 曼月乐) * (R=随机 + R=对照)
```

### 生成时检查清单（第 2 步自检）

- [ ] 三条检索式分节标题与 SKILL 规定完全一致  
- [ ] 知网只用 SU/TI/KY/AB/FT + AND/OR/NOT（或统一 *+−）  
- [ ] 万方只用 `字段:(...)` + and/or/not  
- [ ] 维普只用 M/T/K/R + `* + -`  
- [ ] 每块有括号、同义词齐全、与英文策略块对应  
- [ ] 时间范围、试检说明已写在对应节内  
- [ ] 3B 执行时**只粘贴、不改写**

