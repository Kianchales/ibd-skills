# 使用流程细则（执行流程 · 格式核对 · 复核交付）

> **DSH 现势注**：本册内容来自旧 WorkBuddy 环境；文中的 `tencent-docx` / `tencent-docs-routing` / `tencent-local-office-edit` 当前 DSH 不可用，仅作旧环境记录。

> 本文承接 SKILL.md「使用流程」的**执行细则**——动手做的时候翻这里。
> **分工**：SKILL.md 留「进门看什么」（场景决策树 + 样式应用铁律）；本文装「做到哪一步查什么」（S1-S7 执行流程 / 格式核对模式 / 批注与修订复核交付模式）。
>
> 本文含 3 节 + 1 张统一命令表（另含 §零 进门与铁律）：
> 0. **§零·一 进门：第 0 步 = 检查项声明**（复核类委托先出声明单，明细 → [check-scope.md](check-scope.md)）／§零·一·补 片段模式／§零·二 样式应用铁律
> 1. 执行流程 S1-S7（样式落地主线）
> 2. 格式核对模式（`check_content.py`，只读不改文件）
> 3. 批注与修订复核交付模式（规范 + 只读校验）
> 4. 附录 · 脚本 × 场景命令表（**交付前先查这张表**）

---

## 零·一 进门：场景识别与工具路由（决策树 / 工具调用顺序 / 失败降级协议）

> 承接 SKILL.md「使用流程」第 1 节的详规——SKILL.md 只留「场景 → 工具」导航表，**判定细节与降级协议在本节**。

```
用户请求（写 word / 改 word + 样式要求 / 复核）
│
├─ ★ **第 0 步：进门第一档 ＝ 三要素反问确认 ＋ 检查项声明（仅复核类委托）**
│     判据：请求属「复核类」（帮我看看 / 核对 / 过一遍 / 研究下XX节）
│     ⇒ **该文档首次委托：先出「动手前三问」小表**（检查范围／交付形态／深度档位，各附推荐：
│        声明单 L2 预填／批注版／L2 标准），**用户确认或改选后再动手**；
│        **同一文档内后续委托沿用已确认组合不重问；换文档 ⇒ 重新三问**
│     确认后出《本轮检查项声明》，四要素：
│        ① 查哪些项（A 文字格式／B 内容质量／C 财务〔C-P 专业判断／C-Q 数值正确性／C-D 执行要求〕，按编号列）
│        ② 不查哪些 ＋ 为什么（逐项点名，禁静默缩范围）
│        ③ S1–S4 专项命中（读取前置／片段模式／敏感议题／数据基准）
│        ④ 交付前将跑 F 域交付件核验
│     明细清单与模板 → [check-scope.md](check-scope.md)；动作规范 → [delivery.md](delivery.md) §零
│     非复核类（纯套样式 / 新建）⇒ 跳过本步，直接进下方场景
│
├─ **前置探测：输入完整性（先做这一步，再选场景）**
│     ├─ 完整性判定：输入含文档结构（章首/标题层级/多段上下文）⇒ **整篇模式**（按下列场景走）
│     ├─ 片段判定：输入为**段落碎片**（无文档结构/无章首/明确说「这一段」）⇒ **片段模式**
│     │     → 核对项收窄到「本段自洽」子集，全文性核对项跳过并**在报告头声明**（见下「零·一·补」）
│     └─ 判定存疑：按整篇模式走，但报告头声明「未探测到章首，全文性核对项若失败可能系片段所致」
│
├─ 场景A：已有 docx，整套套用样式 ──→ minimax-docx apply-template
│     （source=用户文件, template=对应模板, output=新文件）
│
├─ 场景B：新建 docx（从模板基底填充）──→ tencent-docx（旧 WorkBuddy；当前 DSH 不可用）专业创作
│     （创作时声明按 000-009 样式生成；或 minimax-docx create --template）
│
├─ 场景C：局部调整（某段/某表改样式）──→ tencent-local-office-edit（旧 WorkBuddy；当前 DSH 不可用）实时编辑
│     （唯一编辑中枢，按 style-map.md 手动应用 pStyle / 直接改格式）
│
├─ 场景D：生成后校验样式 ──→ scripts/check_styles.py
│     （统计 pStyle 分布 + 检查必备样式是否应用）
│
└─ 场景E：格式核对（只读，不改文件）──→ scripts/check_content.py
      （docx 样式化后核对：文字规范 text 组（序号/日期/标点/简称/地理）
        + 表格样式结构 table 组；输出核对报告 md。
        数值自洽 data 组已迁 ibd-quality-gates 的 check_data.py）

场景F：批注复核产物校验（只读）──→ scripts/check_annotations.py
      （docx：comments 四件套 / 4 段无空行 / 加粗分布 / 编号唯一；
        pdf：高亮条数与编号；规范见 references/annotations.md）
      注：批注的「注入生成」由 ibd-doc-annotate skill 执行，本 skill 只管规范与校验
      注：交付前跑一条命令即可涵盖本场景 → deliver_gate.py --annotated

场景G：修订稿产物校验（只读）──→ scripts/check_revisions.py
      （revise 版：ins==del 对、author/id 成对、delText/ins 非空、trackRevisions、
        clean 化落定证明；clean 版：无修订标记残留；规范见 references/revisions.md）
      注：修订稿的「生成」由 ibd-doc-annotate skill revise_docx.py 执行（--mode 按提示词区分）
      注：交付前跑一条命令即可涵盖本场景 → deliver_gate.py --revised

场景H：**交付前综合核验（一次跑完 · 极简输出）** ──→ scripts/deliver_gate.py
      （基础十项 标点/样式/vMerge/锚点/禁用词/占位符/结构/同源/指纹/标点用法 合并为**一次调用**；
        按产物形态挂载复核项——`--annotated` 加 批注部件/批注结构（含编号），
        `--revised` 加 修订成对/修订落定（含计数），均为十二项；
        另挂「物理扫描」一项（officecli 驱动，`--officecli` 启用；未装则 SKIP 不阻断），
        输出「一行一指标」：PASS 不展开、FAIL 才给明细。**设计目的就是压缩核验输出**——
        实测教训：分散核验时同一指标被反复统计（引号 8 次、结构核验 6 次、锚点 5 次），
        每次脚本输出都进上下文，成为 token 消耗大头。退出码 0/1 可直接作交付判据）
      **三态**：[PASS] 通过 / [FAIL] 计入退出码 / [SKIP] 未执行——SKIP **不阻断交付**
        （不计入 PASS 率），存在的意义是让「未跑物理扫描」在输出里**显式可见**，不靠人记
      用法：十项 `--docx X --md Y`；批注版 `--docx X --annotated [--expect-annotated N]`；
        修订版 `--docx X --revised [--expect-revised N]`（两开关互斥）；
        物理扫描 `--officecli [--officecli-path P] [--expect-issues N]`
```

**工具调用顺序**（与文档生成工具链一致）：
1. 新建创作 → `tencent-docx`（旧 WorkBuddy；当前 DSH 不可用；旧环境首选）；失败降级 `minimax-docx create`
2. 已有文件整套套样式 → `minimax-docx apply-template`（实测通过，XSD 校验门禁防损坏）
3. 局部微调/改段落样式 → `tencent-local-office-edit`（旧 WorkBuddy；当前 DSH 不可用；旧环境唯一编辑中枢）
4. 样式校验 → 本 skill 自带脚本 [check_styles.py](../scripts/check_styles.py)
5. **交付前综合核验 → [deliver_gate.py](../scripts/deliver_gate.py)（基础十项一次跑完、只输出结论行；批注版加 `--annotated`、修订版加 `--revised`）**

**失败降级协议（脚本兜底 + 标注局限）**：

| 失败场景 | 默认降级 | 交付说明 |
|---------|---------|---------|
| tencent-docx（旧 WorkBuddy；当前 DSH 不可用）不可用 | `minimax-docx create` | 注明降级方案 |
| minimax-docx 不可用 | **脚本兜底**：以 `assets/templates/` 对应模板为基底（复制 styles.xml 等部件），仅替换 document.xml（段落 pStyle + 三线表） | 注明「脚本兜底生成」；覆盖不了的元素（封面/TOC/页眉页脚/页码/图片/修订）列出清单标注「待人工处理」 |
| 局部编辑工具不可用 | 脚本直接修改 document.xml 的样式字段 | 注明降级；编辑器同步风险提示 |
| 文档含脚本兜底覆盖不了的元素（封面/TOC/图片等） | 不硬撑——输出 Markdown + 样式应用说明 | 注明非最终形态，建议走专业工具 |
| 校验门禁未过 | 返回 S4/S5 修正后重跑 | 门禁结果摘要（必备样式/裸段落/空段落/跳级） |

**零·一·补 片段模式（P4 · 输入完整性探测的落地）**

> **动因**：逐段粘贴—逐段复核是常规节奏（用户常只给一段文字，无全文上下文）。若按整篇口径跑全文性核对项，会产生**成批假阳性**——「序号不连续」是因为只贴了一段，「简称未定义」是因为定义在没贴的部分。每次都要人工解释「这是片段」，是纯摩擦。

| 项 | 整篇模式 | **片段模式** |
|---|---|---|
| 触发 | 输入含章首/标题层级/多段上下文 | 输入为段落碎片、或用户明说「这一段」「只看这段」 |
| **可核（本段自洽子集）** | 全部 | 标点规范／禁用词红线（**按文档类型**）／数字格式与前后空格／错别字异体词／术语用词一致性／本段内简称是否冲突／句内歧义与指代 |
| **跳过（全文性）** | —— | 标题序号连续性／释义首次定义位置／简称前置使用／跨章口径衔接／日期全文统一／表格样式组／骨架样式与空段落 |
| 交付形态 | 三形态路由（见 delivery.md §五） | 通常**文本定稿形态**（逐段改点＋改后文本），不进批注 |
| **声明义务** | 报告头声明范围与深度 | 报告头**必须**写明：「**片段模式**：全文性核对项已跳过 N 项（标题序号/释义定义/跨章衔接…）；序号不连续等提示不适用」 |

- **不许静默降级**：跳过全文性项目必须**显式声明**（与 SKIP 同纪律——静默缩范围＝静默失败）。
- **片段模式不是低标准**：本段自洽子集内**仍按文档类型全套红线与品类规则核**（招股书片段照禁「经核查」）。
- **升级路径**：用户补齐全文后，把片段结论并入整篇复核，**不重跑**已核的片段子项。

---

## 零·二 样式应用铁律（红线全文）

> 承接 SKILL.md「使用流程」第 3 节。SKILL.md 只留铁律 0 全文 + 其余六条一句话；**本处是全文**。

0. **只改格式、严禁修改原文内容（最高优先级）**：本 skill 只做样式应用（pStyle/字体/字号/对齐/缩进/间距/边框），**不得增、删、改、移任何文字内容**（含表格内文字、标点、空格、数字、单位）。套用样式后必须用 `check_styles.py --verify-content <原文件>` 校验内容完整性——文本与原文逐字不一致即 FAIL，打回重做，不交付。内容修改（如补数据、改措辞）属内容层任务，本 skill 一律不做。
1. **模板先行**：任何文档动笔前先确认模板 docx 存在（`assets/templates/`），优先以模板为基底（保留 styles.xml 样式表）；**模板即样式源，使用者替换模板即定制输出样式**
2. **pStyle 优先于手写格式**：能应用命名样式（000-009/0011/001）就不用直接格式（字体/字号硬编码），保证全文一致性与后续批量修改能力
3. **序号段落判定：标题 vs 正文（双维度算法）**："1、""（1）""1）""①"开头的段落可能是标题也可能是正文——按 `rules.md` 双维度判定：**段落长短**（≤40 字短语式→标题倾向；>40 字完整句→正文倾向）+ **上下文分段**（主判据：后段独立正文展开→情况1 标题；后段连续序号/无后段→情况2 列举正文）。可 `check_styles.py --check-numbering` 输出序号段落清单辅助核对
4. **反馈回复合规展示**：监管问题原文必须 001（黑体），回复正文必须 000（宋体）——黑体宋体对照本身就是审核合规展示，不得混用
5. **不覆盖用户手动格式**：用户已有 docx 中人工调整的格式（非样式体系内容），apply-template 前先与用户确认是否保留
6. **段落间禁止空行/空段落**：段落间距一律靠样式 spacing（段前/段后）控制，不得插入无文字空段落分隔段落——样式自带 spacing 已提供间距，空段落破坏样式统一性（命中裸段落检查）、造成间距叠加

---

## 零·三 素材定位与本地全文检索（可选加速 · 零硬依赖）

> 承接 SKILL.md「场景识别」J 行。取例、找同题范例、找前例时的**定位手段**。
> **主链路不依赖本节**——样式应用、格式核对、批注／修订校验在没有本节任何能力时照常完成。

### 3.1 定位手段优先级

| 序 | 手段 | 适用情形 | 何时退下一档 |
|---|---|---|---|
| 1 | **直接给定**：使用者给出文件路径 | 已知目标文件 | — |
| 2 | **结构化定读**：按族→卷路径定向读（四步法 → [convention-compare.md](convention-compare.md)） | 已知议题归属 | 无该族卷 |
| 3 | **本地全文检索**〔若已接入〕：跨格式内文 ＋ 跨盘聚合 ＋ PDF 页码定位 | 议题跨域、不知文件在哪、需跨 PDF／Word／Excel 内文找 | 该能力未接入 |
| 4 | **枚举 ＋ 逐份提取**：Glob 定候选 → 提取文本 → Grep | 第 3 档不可用时的自足路径 | — |

### 3.2 第 3 档的边界（三条）

1. **可检索率 < 100%**：索引未覆盖的大文件、不支持格式**搜不到 ≠ 不存在**。
2. **不判版本权威**：命中只说明「哪里有」，不说明「哪个是最终版」——版本判定仍按项目台账与文件名规则。
3. **不替代精确扫描**：禁词红线、序号连续性等**全量穷尽**类检查仍走 `check_content.py`／Grep，不得以检索结果替代——语义检索会漏，穷尽性检查漏一项即失信。

### 3.3 降级必须声明（红线）

退到第 4 档时，**必须在交付物或回复中声明实际检索范围**，不得静默：

```
本次素材检索范围＝<目录／文件数／格式>
未做跨盘全文检索（该能力未接入）
```

- 判据：**「未检索」≠「不存在」，「检索未见」同样≠「不存在」**——前者因范围未覆盖，后者因只能取 top-N 与可检索率不足；两种情形都不得把结论写成「无同类范例」「无前例」；缺能力即**如实退档，不得假称已完成**。命中亦仅作「存在」线索，**引用前须回原文核验**。
- 声明位置：复核报告的「检查范围」节，或回复正文的取材说明处。

### 3.4 引用纪律

检索结果只提供**线索**；引用进报告前须回原文核验（页码／章节标题／可复制原句），**不得以检索片段直接作结论依据**。

---

## 一、执行流程（S1-S7）

**S1 识别样式场景**
- 用户明确指定（招股书版 / 反馈回复版）→ 直接采用
- 未明确 → 按文档类型推断：含"问题X."编号或【发行人说明】【中介机构核查】→ 反馈回复版；其余正式文档（含"第一节/第二节"、业务与技术、报告、备忘录等）→ 招股书版（000-009）

**S2 加载样式资产**
- 读 [style-map.md](style-map.md) 对应样式体系表
- 确认模板 docx 存在（`ls` 检查，中文文件名注意编码）
- 新建场景：确定是「以模板为基底填充」还是「从零生成后按表设置」

**S3 工具路由**
- 按 SKILL.md 决策树选择工具；调用前 ToolSearch 加载 skill / 工具 schema
- `minimax-docx` 环境备忘：依赖 .NET SDK 8 + 华为云 NuGet 镜像；`apply-template` 前先 `dotnet restore MiniMaxAIDocx.Cli/MiniMaxAIDocx.Cli.csproj --source https://repo.huaweicloud.com/repository/nuget/v3/index.json`

**S4 样式映射（核心）**
按 [style-map.md](style-map.md) 将内容段落映射到 pStyle：

| 内容类型 | 招股书版 pStyle（含报告类文档） | 反馈回复版 pStyle |
|---------|----------------|------------------|
| 章 / 问题编号标题 | 001（第一节 XXX，居中分页前） | 0011（问题1.XXX，两端对齐） |
| 监管问题原文 | — | 001（黑体缩进，问题正文） |
| 正文段落 | 000 | 000（首行缩进2字符1.5倍行距） |
| 二级标题 | 002（一、） | 002（一、，加粗） |
| 三级标题 | 003（（一）） | 003（（一），加粗） |
| 四级标题 | 004（1、） | 004（1、，加粗） |
| 五级标题 | 005（（1）） | 005（（1），加粗） |
| 六级标题 | 006（1）） | 006（1），默认） |
| 七级标题 | 007（①） | 007（①，默认） |
| 表格前单位行 | 008（右对齐五号） | 008（右对齐五号） |
| 表格后备注行 | 009（五号首行缩进） | 009（五号首行缩进） |
| 表格 | 报告表格 a6 | 报告表格 a6 |

**S5 标题序号 + 表格规则**
- 标题序号九级链 + 「序号段落判定（标题 vs 正文，双维度算法）」→ [rules.md](rules.md) 第一节
- 表格三线表规范（框线/字号/对齐/tblHeader/合计加粗）→ [rules.md](rules.md) 第二节

**S6 校验门禁**
- **交付前综合核验（推荐先跑这一条）**：`python deliver_gate.py --docx <交付件.docx> --md <内容源.md> --anchors "36,507.55;19.96" --scenario 反馈回复 --expect-vmerge N` —— 基础十项一次跑完、只输出「一行一指标」，**PASS 不展开、FAIL 才给明细**；退出码 0/1 直接作交付判据。**全量明细（不截断）默认落盘**（`--out` 指定路径，默认 `<%TEMP%>/<交付件名>.deliver_gate.log`）并在末行回路径；`--json` 输出结构化结果（含 `items`／`detail_log`）。`--ban` 可省略（默认按 `--scenario` 从 `banned-terms.json` 装载投行禁用词红线——**行为禁语「经核查」等仅招股书装载**，回复件不报），`--anchors` 用**分号**分隔（数字含千分位逗号，勿用逗号）；`--ban` 传值则作为**临时追加**词（阻断档）。要看某一项的逐条明细，直接读落盘报告（不必再单独跑 check_styles / check_content）
- **复核产物交付（批注版/修订版）在十项之上加开关**：批注版 `--annotated [--expect-annotated N]`（追加 批注部件／批注结构·含编号）、修订版 `--revised [--expect-revised N]`（追加 修订成对／修订落定·含计数），均为十二项；两开关**互斥**、且必须配 `--docx`。带 `--annotated` 时 `check_annotations.py` 的 docx 侧断言已全覆盖（PDF 侧高亮注释仍需单独跑）；带 `--revised` 时 `check_revisions.py --mode revise` 的断言已全覆盖（**含落定证明**），`--mode clean` 的「无残留」判据用 `--revised` 时 ins/del 计数为 0 即等价成立
- 成品文档校验：`python check_styles.py --input <docx或目录> --scenario <招股书|反馈回复>`（脚本位于本包 scripts/）（`报告` 为 `招股书` 别名，兼容旧调用；默认 `--mode document`）
- 模板/样式库校验：`--mode template`（检查 styles.xml 中 000-009 / 0011+001 / a4-a6 是否齐全；模板正文为空属正常，勿用 document 模式误判）
- 内容完整性校验：`--verify-content <原文.docx>`（套样式后文本与原文逐字对比，严禁修改原文内容）
- 序号段落核对：`--check-numbering`（列出序号开头段落及上下文，辅助标题/正文判定）
- 格式修改清单：`--diff <原文.docx>`（对比样式化结果与原文，生成格式问题清单 + 修改统计，详见 S7）
- 修订稿生成：`--revise <原文件.docx>`（基于原文件生成 Word 修订稿：格式改动转为 w:pPrChange 修订 + trackChanges，详见 S7）
- 检查项：必备样式已应用（000 + 场景一级：招股书 001 / 反馈回复 0011+001）、无裸正文段落、无空段落（段落间禁止空行）、标题层级无跳级
- `minimax-docx apply-template` 自带 XSD 校验门禁（防损坏）
- **补充门禁（officecli 驱动 · 软门禁不卡流程；承接 ibd-quality-gates 原 G6 语义——内容层 0.6.0 起不再持有 officecli，docx 物理扫描统一在本节）**：
  - **一条命令挂进 deliver_gate**：`python scripts/deliver_gate.py --docx <件> --officecli [--officecli-path P] [--expect-issues N]` —— 追加「物理扫描」一项（共十一项）
  - 底层两个动作：架构校验 `officecli validate <docx>`（OpenXML schema 合法性，防文件损坏/Word 打不开）+ 渲染层缺陷扫描 `officecli view <docx> issues`（文本溢出、正文首行缩进缺失、公式错误等物理缺陷）
  - **三态语义**：未加 `--officecli` → `[SKIP] 未启用`；加了但没装 officecli → `[SKIP] 未找到`——**两种 SKIP 都不阻断交付**（不计入退出码、不计入 PASS 率），但**都会在输出里显式可见**——这样「未跑物理扫描」不再靠人记
  - **哪些算 FAIL**：架构校验不通过，或渲染缺陷数 > `--expect-issues`（默认 0）→ 返回 S4/S5 修正后重跑
  - 探测顺序：`--officecli-path` → PATH → `~/.officecli/` 等平台常见位置（自定义安装目录可用环境变量 `OFFICECLI_HOME` 指定）
- **任一不符 → 返回 S4/S5 修正后重跑，不交付**

**S7 交付与声明（三件套交付物）**
格式修改任务（已有 docx 套样式/改格式）交付**三件套**：
1. **修订稿**（docx，Word 修订格式）：基于**原文件**生成，所有格式改动以 `w:pPrChange`（格式更改修订）标记，并开启 `trackChanges`——Word 打开后在审阅面板逐条查看，可接受/拒绝。生成：`check_styles.py --input <样式化结果.docx> --revise <原文件.docx>`（输出 `<原文件>_修订稿.docx`，`--output` 可指定路径）
2. **格式问题清单**（md）：`check_styles.py --diff <样式化结果.docx> <原文.docx>` 自动生成 `<样式化结果>_格式修改清单.md`——逐条列出**位置、原文、改成什么**（段落位置 + 原样式 → 新样式；空段落删除单列）
3. **修改统计**：清单内「修改统计」表——总段落数、修改段落合计、标题样式/正文样式/空段落删除/表格、文本内容一致性
- 交付说明：交付物路径 + 样式应用情况声明（"已按招股书版 000-009 样式生成/套用" 或 "已按反馈回复版样式套用"）
- 若从零生成，必须声明"已按报告模板 000-009 样式生成"
- 样式未全覆盖处列出清单（哪些段落待人工复核）

---

## 二、格式核对模式（check_content.py，只读不改文件 · 分组框架）

> 敏感词/地理表述清单见 [sensitive-terms.json](sensitive-terms.json)（--geo-file 驱动，可扩展维护）。

触发：「核对格式」「格式自查」「投行格式核对」「检查序号/日期/标点/表格样式」「文件质量核查」等**只读审查类请求**。适用于任意投行 Word 文档（中性通用规则）。数值自洽核对（金额文本格式/数值前后一致/勾稽）请用 `ibd-quality-gates` 的 check_data.py（md/docx 双载体）。

```bash
python scripts/check_content.py --input <docx>                          # 全部核对项（样式化 docx：text+table）
python scripts/check_content.py --input <docx> --checks text            # 只查文字规范组
python scripts/check_content.py --input <docx> --checks table           # 只查表格样式/结构组
python scripts/check_content.py --input <docx> --checks geo,table_na    # 指定子项
```

> **模块结构**：`check_content.py` 是唯一 CLI 入口，按业务域分为三配套模块——`content_common.py`（共享基础层：Issue / docx 解析 / 中文序号基元 / 标点基元）、`content_text.py`（文字类 **8** 项）、`content_table.py`（表格类 4 项）。组名 `text`/`table` 与模块边界一一对应；**扩展新核对项时只动对应域文件**。三模块须与入口同目录（入口内为绝对 import）；对外参数/报告名/退出码不变。

**两大组别 × 严重程度矩阵**（HIGH=错误须改 / MEDIUM=警告大概率改 / LOW=提示人工酌情；docx 载体）：

| 组别 | 核对项 | 默认严重度 | 判定逻辑 |
|------|--------|-----------|---------|
| **文字类 text** | 标题层级序号连续性（跳号/重号/倒退；支持第X节/第X章、问题X 自定义编号，级别高于「一、」；中文数字一~九十九） | HIGH | 层次感知算法：同层递增+1，降层重起，升层按自身序列续 |
| | 用词规范性（错别字/异形词，内置规则可经 term_rules.json 扩展） | MEDIUM | 内置+外部清单正则扫描 |
| | 日期写法统一（十种形式：中英、年月/年月日、连写、分隔符等） | MEDIUM | 形式占比统计→主导写法判定→少数派明细；分隔符一致性 |
| | 多余空格/数字与英文前后空格/重复标点 | HIGH | 中文间双空格、**中文与数字之间空格**、**中文与英文之间空格（数字/英文前后均不加空格，见 rules.md 三·3）**、全角标点叠用、半角标点连打、中英混排 |
| | 中英文标点（前后字符判定） | HIGH | 中文语境里夹半角引号 `"`／半角括号 `()` 等 |
| | 标点用法（数值范围/省略号/表下注句号） | MED | 数值范围短横线 vs 浪纹线（**仅提示、不阻断**）、省略号写法、表下注末尾句号 |
| | 释义简称统一（冲突/前置使用/疑似未定义复用/引号风格） | MED-LOW | 定义对提取+前后位置比对+括号短语频次分析 |
| | 敏感词与表述合规（--geo-file 外部清单驱动·地理/政治涉军/经贸/涉疫四类） | HIGH | 清单命中即报，出现次数与首现上下文 |
| **表格类 table** | 字号体系：全表五号（10.5pt），放不下可用小五（9pt），其余违规 | HIGH | 单元格 w:sz 扫描（21/18 合法） |
| | 表格数字右对齐 | MEDIUM | 数值单元格段落 jc 校验 |
| | 空单元格 | LOW(提示) | 空单元格统计（不计入问题数；已排除 vMerge 续格） |
| | 「不适用」标记符号同表内统一性 | MEDIUM | —/-//不适用/N.A. 分类计数 |

交付：`<input>_格式核对报告.md`——核对总览矩阵（组别×严重度）+ 按 HIGH/MEDIUM/LOW 三级分块的逐条明细（核对项/位置/原文/问题/建议）。控制台输出错误/警告/提示三级汇总。**只读核对，不改文件**。

**边界**：本模式查的是**文字/表格自洽与样式规范**（序号连续性/简称日期写法统一/表格字号对齐/空与 NA 标记），属格式层核对；**数值自洽**（金额文本格式/数值前后一致/合计勾稽/跨表比对）已于 2026-09-06 迁 `ibd-quality-gates` 的 check_data.py（md/docx 双载体，写作链 md 阶段前置跑）；**内容质量与来源可溯**（每个数字有没有出处、判断有没有依据、是否说过头话）同样归 `ibd-quality-gates`。三类可**串联执行**：先过 gates（内容/溯源 + 数值自洽，md 即可跑）→ 本模式查格式/自洽（docx）→ 交付；外部文档也可只调用其中一类。

---

## 三、批注与修订复核交付模式（规范 + 只读校验）

> 复核结论落到原文（默认交付：**批注版原文 + 复核报告（Excel，按问题性质分表）**，批注总览 md 为中间件不交付；替代原「默认只出独立审核报告」；用户明确「生成修订稿」时才走修订，按提示词区分 revise/clean/both）。**交付口径单一事实源 = [delivery.md](delivery.md)；批注规范 = [annotations.md](annotations.md)；修订稿规范 = [revisions.md](revisions.md)**。

- **职责分工**：本 skill 定义规范 + 校验门禁（只读）；**批注注入 / 修订稿生成 = `ibd-doc-annotate` skill**（同一份复核问题清单 → `annotate_docx.py`/`annotate_pdf.py` 批注版，或 `revise_docx.py --mode` 修订稿）——两 skill 交接以本文件为合规依据
- **职权边界**：复核交付的批注与修订稿同属 `ibd-doc-annotate` 职权（批注/修订同为其复核落地形态）；本 skill `check_styles.py --revise` 的格式修订属样式应用链路、与复核交付无关
- **批注正文结构**：每条 4 行紧凑、无空行——标签行(加粗)/标题行(加粗,单独一行)/问题描述(引导词加粗)/建议(引导词加粗)
- **编号**：`J`财务 `L`法律 `I`行业 `Z`主理人 + 作者内序号（J-01…），批注/修订稿/总览同一体系互相回溯
- **校验门禁**（产物交付前必跑）：

```bash
python scripts/check_annotations.py --input <带批注.docx 或目录>                # 批注 docx 侧
python scripts/check_annotations.py --pdf <带注释.pdf> --expect <条数>          # 批注 pdf 侧（需 pymupdf）
python scripts/check_revisions.py --input <修订稿.docx> --mode revise --expect N # 修订稿（Word 修订模式稿）
python scripts/check_revisions.py --input <修订稿_clean.docx> --mode clean       # 修订稿（干净版）
# 交付前想一条命令跑完（含基础十项）→ 直接加开关，不必再单跑上面两条：
python scripts/deliver_gate.py --docx <批注版.docx> --annotated --expect-annotated N
python scripts/deliver_gate.py --docx <修订稿.docx> --revised --expect-revised N
```

- 批注检查项：comments 条数 == cs/ce/ref 对数、每条 4 段无空行、标签/标题整行加粗、引导词加粗正文常规、编号前缀（1-2 大写字母）且唯一、CommentText/CommentReference 样式、Content_Types/rels 注册
- 修订稿检查项（revise 版）：ins==del 对、author 归责、id 成对唯一、delText/ins 非空、settings 开 trackRevisions、clean 化后 ins 文本落定；clean 版：无修订标记残留
- **加粗判定须按语义**：`<w:b w:val="0">` 是**显式取消加粗**，不能只判 `<w:b>` 元素存在——否则合规批注会被误判 FAIL（实测，已修 `check_annotations.py` 与 `deliver_gate.py`）
- **任一 FAIL → 退回 `ibd-doc-annotate` 重新注入/生成，不交付**
- **自测**：`python scripts/tests/test_deliver_gate.py`（37 项）／`test_check_annotations.py`（10）／`test_check_content.py`（22）／`test_check_revisions.py`（11）／`test_check_styles.py`（22）／`test_validate_schema.py`（26）／`test_extract_final_text.py`（12）——**共 140 项**；改动脚本后务必全跑

---

## 附录 · 脚本 × 场景命令表（交付前先查这张表）

> 本表把原先分散在三处的命令块合成一处（SKILL.md 的 S6、格式核对模式、批注修订模式各有一份命令清单，内容互相重复）。**动手前先定位场景，再复制命令**。

| 你要做什么 | 命令 | 说明 |
|---|---|---|
| **读源件取终稿文本（读前先跑）** | `python scripts/extract_final_text.py <docx> [--check] [-o out.txt] [--json]` | 先探测 `w:ins`／`w:del`／批注 → 取「接受全部修订 ＋ 剔除全部批注」的终稿并标注；**只读，源文件零写操作**；细则 → [read-docx.md](read-docx.md) |
| **交付前综合核验（首选）** | `python scripts/deliver_gate.py --docx <件> --md <源.md> --anchors "A;B" --scenario <招股书\|反馈回复> [--expect-vmerge N] [--officecli] [--json] [--out 报告]` | 基础十项一次跑完、只输出结论行，退出码 0/1 作交付判据；**全量明细落盘并回路径**；加 `--officecli` 追加物理扫描（共十一项，未装则 SKIP 不阻断） |
| 交付**批注版** | `python scripts/deliver_gate.py --docx <批注版> --annotated --expect-annotated N` | 十项 + 批注两项 = 十二项 |
| 交付**修订版** | `python scripts/deliver_gate.py --docx <修订稿> --revised --expect-revised N` | 十项 + 修订两项 = 十二项（含落定证明） |
| 套样式后校验样式 | `python scripts/check_styles.py --input <docx或目录> --scenario <招股书\|反馈回复> [--detail N\|--verbose] [--out 报告]` | 必备样式/裸段落/空段落/跳级；**stdout 只出指标行，明细默认落盘给路径** |
| 校验模板/样式库 | `python scripts/check_styles.py --input <模板> --mode template` | 查 000-009 / 0011+001 / a4-a6 是否齐全 |
| 证明没改原文 | `python scripts/check_styles.py --input <结果.docx> --verify-content <原文.docx>` | 逐字对比，改一个字即 FAIL |
| 出格式问题清单 | `python scripts/check_styles.py --input <结果.docx> --diff <原文.docx>` | 生成 `_格式修改清单.md` |
| 出格式修订稿 | `python scripts/check_styles.py --input <结果.docx> --revise <原文.docx>` | w:pPrChange 修订 + trackChanges |
| 序号段落核对 | `python scripts/check_styles.py --input <docx> --check-numbering [--verbose]` | 列序号段落及上下文（**清单属明细，默认落盘**，`--verbose` 内联） |
| **格式核对（只读）** | `python scripts/check_content.py --input <docx> [--checks text\|table\|geo,table_na]` | 十二项核对，出 `_格式核对报告.md` |
| 校验批注（docx） | `python scripts/check_annotations.py --input <带批注.docx 或目录>` | 四件套/4 段无空行/加粗分布/编号 |
| 校验批注（pdf） | `python scripts/check_annotations.py --pdf <带注释.pdf> --expect N` | 需 pymupdf |
| 校验修订稿 | `python scripts/check_revisions.py --input <修订稿.docx> --mode <revise\|clean> [--expect N]` | ins/del 对/author/id/落定 |
| **改脚本后自测** | `python scripts/tests/test_deliver_gate.py` 等七份 | 共 140 项，务必全跑 |

**两条时序铁律**（写在这里，因为都是"动手前"的事）：
1. **文字规范必须在套样式之前查**——`check_content.py --checks text` 先跑（标点全角化/数字空格），再套样式。套样式后才发现文字问题会导致样式重做（实测一份交付件 384 处半角引号一路漏到套样式之后）
2. **交付前一律先跑 `deliver_gate.py`**，不要用分散的多条核验命令替代（实测同一指标被反复统计 5-8 次，输出本身成为 token 大头）


---

## 附 · 入口细则（2026-11-23 自 SKILL.md 迁入，判据不变）

### 1. 场景识别与工具路由

| 场景 | 判据 | 工具 |
|---|---|---|
| **A–H** 套样式／新建／局部改／样式校验／格式核对／批注校验／修订校验／交付核验 | 按输入形态与产物类型分流 | 见 [workflow.md](references/workflow.md) §零·一（决策树 ＋ 调用顺序 ＋ 降级协议） |
| **I** 圈定范围的复核 | 用户**显式圈定**（「只核对X」「X 过一遍」） | 先进门出声明单；域路由：格式→本 skill；内容→`ibd-quality-gates`；财务→`ibd-finance-review`；法律→`ibd-legal-review` |
| **J** 惯例对照（只对照不定性） | 情形无明文／属灰色地带 | 四步法 → [convention-compare.md](references/convention-compare.md)；D 域执行 → `ibd-legal-review` |
| **K** 跨轮收敛（第2轮起） | 上轮 vs 本轮清单五态台账 | `round_diff.py`（→ delivery.md §七之二） |

### 2. 执行流程（S1-S7）

> 七步主线，任一门禁不符 → 返回 S4/S5 修正后重跑，不交付。详规 → [workflow.md](references/workflow.md) §一。

| 步 | 一句话判据 |
|---|---|
| **S1** 识别样式场景 | 含「问题X.」或【发行人说明】→ 反馈回复版；其余正式文档 → 招股书版 |
| **S2** 加载样式资产 | 模板 docx 存在 ＋ 样式体系与场景匹配（[style-map.md](references/style-map.md)） |
| **S3** 工具路由 | 场景 → 工具一一对应；层级与降级见 [toolchain.md](references/toolchain.md) §一 |
| **S4** 样式映射（核心） | 内容段落逐个落 pStyle，按 style-map.md |
| **S5** 序号与表格规则 | 九级链无跳号/重号/倒退；三线表按 [rules.md](references/rules.md) §一／§二 |
| **S6** 校验门禁 | `deliver_gate.py` 零 FAIL（SKIP 须向用户点名）；禁词红线源 ＝ [banned-terms.json](references/banned-terms.json)（按场景） |
| **S7** 三件套交付 | 修订稿 ＋ 格式问题清单 ＋ 修改统计齐备；契约见 [interface.md](references/interface.md) |

### 3. 样式应用铁律（红线）

0. **只改格式、严禁修改原文内容（最高优先级）**：只做样式应用（pStyle／字体／字号／对齐／缩进／间距／边框），**不得增删改移任何文字**（含表内文字、标点、空格、数字、单位）。套用后须 `check_styles.py --verify-content <原文件>` 逐字校验，不一致即 FAIL 重做。内容修改属内容层，本 skill 不做。
1. **模板先行**——动笔前确认 `assets/templates/` 模板存在，优先以模板为基底。
2. **pStyle 优先于手写格式**——能应用命名样式（000-009／0011／001）就不硬编码字体字号。
3. **序号段落判定走双维度算法**（段落长短 ＋ 上下文分段）→ [rules.md](references/rules.md) §一；可 `check_styles.py --check-numbering` 辅助。
4. **反馈回复合规展示**——监管问题原文 001（黑体）、回复正文 000（宋体），黑宋对照即合规展示，不得混用。
5. **不覆盖用户手动格式**——apply-template 前先与用户确认是否保留。
6. **段落间禁止空行/空段落**——间距一律靠样式 spacing；空段落会命中裸段落检查并叠加间距。

> 铁律全文（判据细节与辅助命令）→ [workflow.md](references/workflow.md) §零·二。

### 4. 格式核对模式（check_content.py，只读不改文件）

> - **只读**，适用任意投行 Word；`check_content.py --input <docx>`（模块 content_common／content_text／content_table），出 `<input>_格式核对报告.md`。
> - **两组**：文字 **8** 项 ＋ 表格 **4** 项，按 HIGH/MEDIUM/LOW 分级；**明细矩阵 → [workflow.md](references/workflow.md) §二**（项名与严重度判据以该矩阵为准，本页不复制）。
> - **边界**：本模式查格式层自洽；**数值自洽**与内容质量溯源归 `ibd-quality-gates`；敏感词与表述清单 → [sensitive-terms.json](references/sensitive-terms.json)。

### 5. 批注与修订复核交付模式（规范 + 只读校验）

> - **职责**：本 skill 定规范 ＋ 门禁（只读）；**注入执行 = `ibd-doc-annotate`**（`annotate_docx.py` / `revise_docx.py --mode`）——两 skill 以本 skill 规范为合规依据。
> - **门禁一条命令**：`deliver_gate.py --docx <件> --annotated [--expect-annotated N]` / `--revised [--expect-revised N]`，任一 FAIL → 退回重注入，不交付。
> - **规范单一事实源**：批注 [annotations.md](references/annotations.md)｜修订 [revisions.md](references/revisions.md)｜交付口径 [delivery.md](references/delivery.md)（含报告 Excel 形态与生成器 §八之二，本 skill 不产出）｜schema [problems.schema.json](references/problems.schema.json)（`validate_schema.py` 校验）。
> - 校验项明细（含加粗按语义判定的实测坑）→ [workflow.md](references/workflow.md) §三。
