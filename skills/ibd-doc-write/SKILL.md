---
name: ibd-doc-write
slug: ibd-doc-write
displayName: IBD 投行文档写作
summary: A 股投行文档写作总入口：审核问询反馈回复 + 招股书/分析报告/尽调报告/备忘录 + 财务对比表/核对表。方法论强制引用（五步调用链路 + 交付前引用清单自检）+ 文档结构规范 + 模板映射 + 投行语言写作规范，资源按「反馈回复 / 招股书报告 / 通用」三分类。
description: >
  全文档写作 skill。覆盖三类文档：
  ① 反馈回复（五步方法论调用链路 + 引用清单自检，references/response-chain.md）
  ② 招股书章节/分析报告/尽调报告/备忘录（文档结构规范，references/doc-structures.md）
  ③ 通用写作规范（投行语言词汇句法库 + 高频句法库/引用/语言风格，references/writing-style.md）
  ④ 逐段协作模式（人机协作载体核心流程：写作状态双文件 + 口径漂移检测 + 敏感识别即停 + 交付四件套，references/paragraph-collab.md）
  模板触发映射见 references/templates-map.md；上下文管理/降级见 references/context-rules.md。
  触发词：「写XX的反馈回复」「起草问询回复」「写XX问询回复」「XX反馈回复怎么写」「写招股书章节」「写尽调报告」「写备忘录」「逐段写」「逐段协作」「帮我改这段」「这段怎么改」
version: 0.19.8
agent_created: true
---

# ibd-doc-write（IBD 投行文档写作）

> **DSH 现势注**：本包在 DSH 当前 `modelInvocable:false` / `userInvocable:false`，不能自动调用；以下 `tencent-docx` / `tencent-docs-routing` / `tencent-local-office-edit` 均属旧 WorkBuddy 环境，当前 DSH 不可用，仅作旧环境记录。

A股 IPO 投行文档写作总入口。**定位 = 人机协作载体**（逐段协作、非 AI 独立成稿——AI 草拟、用户逐段裁定定稿），且**方法论强制引用、不引用即打回**。

> **详规在册**：每一步的详规都在 `references/` 对应册的对应节——本文件只留**步骤名 ＋ 一句话判据 ＋ 册指针**（判据与方法分离，避免同一内容两处维护）。
## 何时使用

- 写审核问询反馈回复 / 回复报告（「写XX的反馈回复」「起草问询回复」）
- 写招股书章节 / 分析报告 / 尽调报告 / 备忘录（「写招股书」「写尽调报告」「写备忘录」）
- **逐段协作写长文档**（「逐段写」「逐段协作」——招股书章节 / 问询回复定稿 / 盈利预测说明等）
- 做财务对比表 / IPO 项目核对表（Excel）
## 使用流程

> 最小复现示例（对话触发 → 执行链路 → 交付物结构）见 [examples.md](references/examples.md)。

### 0. 协作模式路由（先选模式再写作）

> **写前分层（接活先分两层）**：**文档类型＝项目级属性**（项目首次委托判定一次，项目内沿用不再问，换项目重问）＋**动作判定＝委托级属性**（按句段标保持/改写/新增/删除，改稿混合委托先给动作清单再动手）；骨架不确认直接取用（问型族匹配，纠偏后置）；数据基准按类型默认（招股书←审计报告／回复←招股书）；审改倾向记忆项目级不跨项目——详规 → [paragraph-collab.md](references/paragraph-collab.md) §-1／§0.1／§0.2。

| 模式 | 判据（一句话） | 详规 |
|---|---|---|
| **逐段协作（默认推荐）** | 长文档逐段推进（招股书章节 / 问询回复定稿 / 盈利预测说明等）、口径敏感、需用户逐段把关 | [paragraph-collab.md](references/paragraph-collab.md)——状态双文件（口径卡/进度）→ 段前输入包 → 敏感识别即停 → 草拟/多版本 → 中档自检 → 交付四件套 → 复核定稿；**路由表全文**见 §0.0 |
| **改稿协作（粘贴即改）** | 用户**直接粘贴自己写好的段落**要求修改 | 同逐段协作，但**只返文本定稿 ＋ 逐条修改点（改前→改后）**——**不出 Word、不跑样式落地与门禁**（用户说了要文件才走文档链路）；详见 [paragraph-collab.md](references/paragraph-collab.md) §5.0 |
| 整篇委托 | 短文档 / 结构成熟 / 用户一次性交办 | 走下方 1-3 主流程 |

### 1. 文档类型路由（先识别类型再走对应 references）

| 文档类型 | 判据（一句话） | 适用 references |
|---|---|---|
| 审核问询反馈回复 | 问询函问题 → 走五步强制调用链路 | [response-chain.md](references/response-chain.md)（反馈回复专属：五步调用链路 + G4 引用自检 + 双段式结构） |
| 招股书分析报告 / 尽调报告 / 备忘录 | 章节框架先行 | [doc-structures.md](references/doc-structures.md)（章节框架 + 结构规范） |
| 财务对比表 / IPO 核对表（Excel） | 表格结构先行 | [doc-structures.md](references/doc-structures.md)（表格结构） |
| 以上全部 | 模板映射 / 写作规范 / 上下文管理 | [templates-map.md](references/templates-map.md) + `writing-style.md` + `context-rules.md`（通用） |

### 2. 五步强制调用链路（反馈回复专用 · 缺一步即不合格）

> **所有文档类型均须走方法论调用链路**（回复／招股书／报告／备忘录一致）——差别仅在第 ②③ 步查什么：回复查业务问题域、招股书查章节体例与披露口径；**不存在"可跳过方法论"的文档类型**。链路全文见 [response-chain.md](references/response-chain.md) §五步链路。

| 步 | 动作 | 判据（一句话） | 详规 |
|---|---|---|---|
| **⓪** 方法论版本感知 | 读 `{METHODS_ROOT}/通用方法论_最终版.md` 头部版本指引行 | 凡引用方法论必做——本次引用一律以当前 vN 为准，⑤ 对照表标注「依据方法论点 vN」 | [response-chain.md](references/response-chain.md) §五步链路 |
| **①** 拆问询问题 | 把每个问询问题拆解为方法论主题（收入确认/毛利率/对赌清理/实控人/客户集中/募投产能消化等） | 每个问题都能归到一个方法论主题 | 同上 |
| **②** 查映射索引（**双路并行 · 必跑**） | **索引路**：打开 `{METHODS_ROOT}/方法论调用索引.md` → 速查表找 Q 编号 → 全量映射表查该 Q 下条目；**全文路兜底**：库正文关键词检索（**须含同义词／别名**） | 命中 Q 域；**索引未命中 → 全文路兜底 → 两路皆空才可称无内容**（声明 `已检索（索引 n ＋ 全文 m）`）→ 标记待沉淀 → 跳③ 继续④ | 同上 ＋ §第 ② 步补充·跨域桥接 |
| **③** 定向读方法论 | **行号定位**（条目标题目录含「行号」列，用 Read offset/limit 精准读条目正文） | 读到条目正文，不全文翻找 | [response-chain.md](references/response-chain.md) §五步链路 |
| **④** 取语言范式（**与 ②③ 同源检索 · 必做**） | 沿用 ② 已定位的 Q 域取该域语言条目 → 行号定向读 → 套用句式 | 句式取自库、非臆造（W／P 系列**按文档类型分流**） | [response-chain.md](references/response-chain.md) §语言范式取用 |
| **⑤** G4 引用清单自检 | 交付前生成「问询问题类型→方法论条目编号→使用位置」对照表 | 对照表非空且编号实际用于正文；**④ 步取用的语言条目须一并列入** | [response-chain.md](references/response-chain.md) §G4 引用自检 |

### 3. 格式落地串联（写作完成后必做 · 先审内容后定格式）

> **本 skill 只产出内容草稿**；样式落地与格式核对一律走 `ibd-doc-review`（格式层单一事实源，本 skill 不重复维护格式细节）。**顺序规则：内容质量校验在前、格式落地在后**——内容未定稿不套样式，改稿成本最低。

| 步 | 动作 | 判据（一句话） |
|---|---|---|
| **①** 内容质量校验 | `ibd-quality-gates` 内容质量校验（草稿阶段：数字五要素 / 反模式 / G1-G5，md 即可跑） | 内容不过门不进排版（md 阶段改零排版成本）；**判 FAIL（G1/G2）后按 [machine-check-fixmap.md](references/machine-check-fixmap.md) 换写，不靠自建扫描自证通过** |
| **①'** 数值自洽机械门 | `ibd-quality-gates check_data.py --input <草稿.md｜docx>` | 金额文本格式 / 数值前后一致 / 表格合计勾稽 / 跨表比对全过 |
| **①''** 文字规范机械门（**必跑 · 套样式之前**） | `ibd-doc-review deliver_gate.py --md <草稿.md> [--anchors "36,507.55;19.96"]` | md 侧预检五项（标点全半角/禁用词/占位符/锚点计数/文档结构）PASS 才进 ② |
| **②** 声明样式场景 | 招股书版 / 反馈回复版 | 场景声明在先，套样式在后 |
| **③** 套样式 | `ibd-doc-review` 套样式（其 assets/templates/ 为使用源）→ 其 check_styles.py 校验 | 样式校验通过 |
| **④** 交付前综合核验 | `ibd-doc-review deliver_gate.py --docx <交付件.docx> --md <草稿.md> --expect-vmerge N` | 交付件全套十项，**exit 0/1 即判据** |
| **④'**（可选）格式核对 | `ibd-doc-review check_content`（text/table 组依赖样式化 docx，套样式后跑） | 套样式后才跑 |
| **⑤** 交付 | 附样式应用声明 | 使用者/负责人最终确认 |

> 各步命令全文、「为什么必须卡在 ①''」、「review < 0.15.7 时的降级做法」→ [delivery-chain.md](references/delivery-chain.md) §1。

### G4 引用自检（使用者/负责人核对）

- 交付必须附「问询问题类型→方法论条目编号（`域-族号2位-族内4位`，如 F-010001 / WL-010001）→使用位置」对照表
- **未引用任何方法论（对照表为空）即打回补引**；引用条目须实际用于正文论证，不得空挂编号
- 交付物末尾附质量自评报告（含 G1-G4 状态 + AP-W 命中/修复清单）
- **降级与缺口登记**（无库 / 有库但**索引路与全文路皆空**两场景、「暂无对应条目」声明须附的两项、缺口须**登记至 `<工作区根>/state/待补学清单.md`**、库须持续更新）→ [response-chain.md](references/response-chain.md) §G4 引用自检·降级两场景与库更新 ／ [methods-guide.md](references/methods-guide.md) §库缺失/缺条目时的降级
## 资源索引

### 本 skill 内部 references

| 文件 | 适用 | 内容 |
|------|------|------|
| [response-chain.md](references/response-chain.md) | 反馈回复 | 五步链路详表 + **语言范式取用（④ 步详规）／跨域桥接（② 步补充）／G4 降级与库更新** + 双段式/剔除还原句式 |
| [doc-structures.md](references/doc-structures.md) | 招股书/报告 | 招股书分析报告/尽调报告/财务对比表/核对表 章节框架 |
| [templates-map.md](references/templates-map.md) | 模板映射 | 三大类模板触发映射 ＋ 知识库范例锚点 |
| [writing-style.md](references/writing-style.md) | 通用 | 写前红线 ＋ 投行语言词汇句法库 ＋ **高频句法库（五大类）** ＋ 引用规范 ＋ 语言风格 |
| [context-rules.md](references/context-rules.md) | 通用 | 上下文管理（长文档）＋ 降级协议 ＋ 输出格式 |
| [paragraph-collab.md](references/paragraph-collab.md) | 通用（长文档逐段） | **逐段协作核心流程**：状态双文件（口径卡/进度）＋ 口径漂移检测 ＋ 敏感识别即停 ＋ 段后自检分档 ＋ 交付四件套；**§0.0 协作模式路由** |
| [methods-guide.md](references/methods-guide.md) | 通用（新使用者） | **库消费指引**（消费侧精简版）：起步结构 ＋ 条目结构 ＋ 边用边长 ＋ 无库降级 ＋ 空库模板 ＋ **外部引用路径清单**；完整规范见 ibd-methods-ops |
| [delivery-chain.md](references/delivery-chain.md) | 通用（交付阶段） | **交付链路与通道详规**：格式落地全文（§1）＋ 工具层级取舍（§2）＋ 依赖声明·断链自助·版本下限（§3）＋ 与 L2 接口（§4）＋ 边界协作（§5） |
| [machine-check-fixmap.md](references/machine-check-fixmap.md) | 通用（机检 FAIL 后） | **换写表与复核 SOP**：判定口径（唯一可信＝脚本 `verdict=PASS` 且 `error=0`，自建正则不作依据）＋ 命中词→替代表述换写表 ＋ 三态复核；适用 `check_gates.py` 判 FAIL（G1 黑名单／G2 绝对化） |

### 外部引用路径（skill 只引用路径，不复制内容）

> **版本感知（G5 · 方法论库是活资产）**：方法论库随每轮蒸馏持续升版（`--refresh-index` 自动同步）——**写作引用前先读 `{METHODS_ROOT}/通用方法论_最终版.md` 头部版本指引行确认当前 vN**，引用清单/交付说明标注「依据方法论点 vN」。

> **方法论库（METHODS_ROOT）可配置**：本 skill 的五步链路②③依赖一个「方法论库」——按问题域索引的知识库（你的私人积累，不属于 skill）。**新使用者没有现成库时，按 [methods-guide.md](references/methods-guide.md) 从零建立自己的库**（边用边长：写一篇沉淀一条；无库阶段走降级，见「G4 引用自检」）。

**完整路径清单**（方法论调用索引 / 最终方法论 / 条目标题目录 / 行业方法论 / 单案方法论 / W·P 语言专项 / 词汇句法库 / 同类模板案例）＋ 库接入说明 → [methods-guide.md](references/methods-guide.md) §外部引用路径清单。
## 依赖与工具

> **本 skill 离开多角色团队也能独立运作**——团队协作只是可选增强，不是前置条件。

| 维度 | 说明 |
|---|---|
| **运行模式** | ① **单用户模式（默认）**：任何人直接使用，自己担任写作负责人，按本文档全流程跑；② **团队模式（可选）**：TeamCreate → 财务/法律/行业专家并行 → 写作角色综合成文 → 负责人按 G4 自检 |
| 🔴 **必须（旧 WorkBuddy 环境）** | `ibd-quality-gates`〔🔗断链自助 ≥0.7.0〕（内容＋数值自洽，md 即可跑）＋ `ibd-doc-review`〔🔗断链自助 **≥0.15.7**〕（格式层：套样式 ＋ text/table 核对 ＋ **门禁 `deliver_gate.py`**；下限登记 → 其 `interface.md` §6）＋ 任一 docx 生成工具（`tencent-docx`〔旧 WorkBuddy；当前 DSH 不可用〕 ／ `minimax-docx`〔🟨市场〕） |
| 🔴 **必须（有条件）** | **方法论库 `{METHODS_ROOT}`**——语言范式与业务方法论均取自该库；**无库仍可写，但只能走降级路径**（凭 `writing-style.md` 精选句法库，覆盖率大幅下降，属「能写但不地道」）。**库从哪来**：起步按 [methods-guide.md](references/methods-guide.md)（消费侧自足，含起步结构与空库模板）；完整规范 ＋ 沉淀／体检／修复工具链 → `ibd-methods-ops`；按问题查库（② 步标准链路）→ `ibd-methods-query` |
| 🟡 **推荐** | `ibd-methods-query`（**检索通道**：② 步查库走「索引路 ＋ 全文路」；**无则按其 ② 步自足执行**，功能等价、仅效率差）；`ibd-methods-ops`（可选，≥1.5.0：库完整规范 ＋ 沉淀 ＋ 维护工具链）；Wind 等数据终端（可选：无则用招股书/公开披露数据）；`sheetagent`（Excel 产出通道：无则改 Markdown 或手工） |
| 🟢 **可选** | 知识库后端（KB_BACKEND）——公司内部 Wiki / 云文档 / 本地目录任选；本 skill 只要求「可检索同类案例 + 可存取文件」，不绑定具体后端 |

> **工具说明（安装时读 · 每个工具为什么是这个层级）** → [delivery-chain.md](references/delivery-chain.md) §2；**依赖声明（断链自助 + 版本下限与降级做法）** → §3。
## 边界与协作

- **上游开放**：`ibd-doc-review` 是格式层公共服务，**不限于本 skill 接入**——人工撰写、其他 AI 流程、外部导入的 Word 文档均可直接调用它套样式 / 格式核对
- **本 skill 产出可交其他复核**：内容草稿也可交 `ibd-quality-gates`（内容质量校验：数字五要素 / 反模式 / G1-G5）或用户指定复核方审查；本 skill 不做格式与质量的最终定夺，最终判定归使用者/负责人
- **格式门禁前移**：内容定稿后**必须先跑 `deliver_gate.py --md` 再套样式**——标点全半角虽是格式项，返工成本却落在文字层（实测一份交付件 384 处半角引号漏到套样式之后才被发现，白跑一轮样式）
- 详规（上游开放 / 交复核 / 门禁前移）→ [delivery-chain.md](references/delivery-chain.md) §5
## 与内置文件操作层（L2）的接口

> 本包是产物型入口（L1）；旧 WorkBuddy L2 路由与分工表 → [delivery-chain.md](references/delivery-chain.md) §4（当前 DSH 不可用）。
## 踩坑与要点

- **数据密度**：①每个结论配表格数据 ②引合同条款原文（证明力）③模拟调整后对比（毛利率质疑杀手锏）④回应问询函明示追问点（跨期/废料影响量化），不自行扩散预答 ⑤风险揭示收尾。**篇幅反向约束**＝密度红线（一段一事/超 5 句拆段或转表/≥3 并列因素表格化/穷举逐项一句）→ [writing-style.md](references/writing-style.md) 写前红线
- **行业定位先行**：先确认该案证监会行业分类（招股书"业务与技术"披露口径），再选行业方法论对应类
- **方法论索引为最新**：若刚蒸馏新案，先运行你的蒸馏脚本刷新方法论索引（如 `--refresh-index`，脚本位于你的工作空间内）再查；无蒸馏脚本则跳过（索引仅影响反馈回复 ②③ 步）
- **格式单一事实源**：样式/序号/表格归 `ibd-doc-review` skill，本 skill 不重复维护格式细节
- **内容质量单一事实源**：数字五要素/反模式/自评归 `ibd-quality-gates` skill
## 维护

> **蒸馏沉淀后必做自检**：每轮蒸馏完成后对照本表检查一次——方法论内容更新（vN 升版/索引刷新）→ **无需改本 skill**（`--refresh-index` 已自动维护稳定入口）；五步调用链路/G4 引用自检规则变化 → **必须同步更新本 skill**；检查结果记录到蒸馏笔记。

| 变化类型 | 需要改 skill？ | 动作 |
|---------|---------------|------|
| 方法论内容更新（蒸馏新案、vN 升版、索引刷新） | ❌ 不改 | 运行 `--refresh-index`（skill 引用稳定入口永不失效） |
| 五步调用链路变化（步骤/自检变更） | ✅ 改 | 同步更新 [response-chain.md](references/response-chain.md) |
| 文档结构规范变化（新增文档类型） | ✅ 改 | 更新 [doc-structures.md](references/doc-structures.md) |
| 投行语言词汇句法库新增族/句式 | ⚠️ 视情况 | 更新 [writing-style.md](references/writing-style.md)（仅当写作范式分类变化时） |
| G4 引用自检规则变化 | ✅ 改 | 更新「G4 引用自检」章节 |
