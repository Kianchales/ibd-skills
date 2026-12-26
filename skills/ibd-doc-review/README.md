<p align="center">
  <img src="https://img.shields.io/badge/IBD%20Doc%20Review-%E6%A0%BC%E5%BC%8F%E5%A4%8D%E6%A0%B8-2e6cc4" alt="ibd-doc-review">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/IBD%20%E6%8A%95%E8%A1%8C%E6%A0%BC%E5%BC%8F%E5%A4%8D%E6%A0%B8-blue" alt="displayName">
  <img src="https://img.shields.io/badge/version-0.82.4-green" alt="version">
  <img src="https://img.shields.io/badge/%E9%9B%B6%E7%AC%AC%E4%B8%89%E6%96%B9%E4%BE%9D%E8%B5%96-3776AB" alt="stdlib">
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT">
</p>

<h4 align="center">样式应用 · 格式核对 · 批注/修订规范与校验</h4>

> **DSH 现势注**：本包在 DSH 当前 `modelInvocable:false` / `userInvocable:false`，不能自动调用；以下旧 WorkBuddy 工具链中的 `tencent-docx` / `tencent-docs-routing` / `tencent-local-office-edit` 当前 DSH 不可用，仅作旧环境记录。

## 💡 这是什么

A 股投行文档的**格式层单一事实源**：样式规范化、格式核对、批注与修订的规范与产物校验——全链路管「文件长得好不好、对不对版」，**只改格式，不改内容**。

> 套样式、查格式、验批注——三个动作一个 skill，规则只维护一份。

## ✨ 快速开始

```
「把这个 docx 按招股书版式套样式」      → 样式应用（模板驱动）
「核对一下这份文档的序号/日期/标点」     → 格式核对（10 个核对项）
「校验批注版/修订稿是否符合规范」        → 产物校验门禁
```

## 🧩 核心能力

### 🎨 样式应用
对 Word 文档套用招股书版 / 反馈回复版样式体系，适用于招股书、反馈回复、报告、备忘录、尽调报告等正式文档。样式以模板为源——**改模板 = 定制输出样式**。

### 🔍 格式核对（只读）
标题序号连续性、日期写法统一、标点全半角、释义简称、表格规范等 10 个核对项，输出按严重程度分级的问题清单（位置/原文/问题/建议）。

### 📝 批注与修订规范 + 校验
复核结论落到原文（批注/修订稿）的**格式规范单一事实源**：批注 4 行紧凑结构、编号体系、类型词表、字体、锚点规则；修订三模式、rev 字段、修订落定。配套产物只读校验门禁（check_annotations / check_revisions）——不合规即 exit 1 不交付。

> 注：批注/修订的**注入执行**（把意见打进原文）归 `ibd-doc-annotate`——本 skill 是规范与校验侧。

### 📤 章节复核交付约定
章节复核交付的**默认形态与执行链路**单一事实源（见 [references/delivery.md](references/delivery.md)）：默认「**批注版原文 + 复核报告（Excel，按问题性质分表）**」，批注总览 md 为**中间件**（恒只产 md、不交付用户，**无 Word 版**）；链路 = 复核清单 → 注入 → 门禁（`deliver_gate.py --annotated/--revised`）→ 交付；含批注/修订职权划分、触发语路由、批注全量覆盖纪律、复核报告形态规格（§八之二）。

> 注：除非明确说「生成修订稿」，不主动生成修订稿、不主动推进后续复核环节。

### 🗂️ 复核工作区结构
复核产物**放在哪**的单一事实源（见 [references/workspace-layout.md](references/workspace-layout.md)）。**两档**：只核一份文档 ⇒ 源文件同级建 `<文件名>_复核/`（参考资料／问题记录／复核结果／过程文件）；同时核 **≥2 个不同文档** ⇒ 五层作业区（`01_待复核材料` → `05_过程文件`）。含**基准识别**（`00_基准说明.md` 置顶，六项留痕）、**参考资料四类与引用纪律**（法规＞项目组书面口径＞惯例范例；缺件必须声明）、换基准三步、**反模式六条**。一键建目录：`python scripts/new_workspace.py --mode multi|single`（幂等、零依赖）。

## 🚀 典型场景

**场景：正文定稿 → 申报格式**

内容校验过门后 → 声明样式场景（招股书版/反馈回复版）→ 套样式 → 校验内容一致性（只改格式不丢字）→ 格式核对 → 交付。

## 🔗 与生态内其他 skill 的分工

```
doc-write 写草稿 → quality-gates 内容校验 → doc-review 格式复核 → 交付
finance-review 复核清单 → doc-annotate 注入批注 → doc-review 校验批注
```

- **内容质量与数值自洽**（数字五要素/反模式/G1-G5）→ `ibd-quality-gates`
- **批注/修订执行器**（Word/PDF 原位注入）→ `ibd-doc-annotate`（本 skill 校验其产物）
- **写作草稿** → `ibd-doc-write`（引用本 skill 做格式落地）

## 📦 安装与依赖

- 🔴 **必须（旧 WorkBuddy 环境）**：任一 Word 处理工具（tencent-docx（旧 WorkBuddy；当前 DSH 不可用） / minimax-docx 至少一，样式套用/新建用）+ 内置校验脚本（随包自带，纯标准库）
- 🟡 **推荐**：本地 Office 编辑（局部微调，体验最佳）
- 🟢 **可选**：外部数据源（交叉验证）；officecli（渲染层物理缺陷扫描，独立二进制按需自备）

校验脚本默认全部 Python 3 标准库（zipfile + xml.etree），解压即跑。**唯一例外**：`check_cq.py`（C-Q 机械勾稽）读 `.xlsx` 需 `openpyxl`——**按需装**（`pip install openpyxl`）；未装则打印提示并以 exit 2 退出，不抛堆栈、不静默给「全平」。

## 📁 目录结构

```
ibd-doc-review/
├── SKILL.md              # 主文件：场景导航表 / S1-S7 步骤判据 / 样式应用铁律 / 资源索引
├── README.md             # 本文件
├── CHANGELOG.md          # 版本记录（0.40.0+；更早见 references/changelog-archive.md）
├── assets/templates/     # 样式源模板（报告/反馈回复/表格）
├── references/           # 规范与规则（workflow/read-docx/annotations/revisions/style-map/delivery/toolchain 等）
└── scripts/              # 校验门禁脚本（含自测）
```

> SKILL.md 只留**常读**部分（场景导航表 + S1-S7 步骤判据 + 铁律）；**执行细则**（进门决策树 / S1-S7 / 格式核对矩阵 / 复核交付模式 / 命令全表）在 [references/workflow.md](references/workflow.md)；**工具层级说明与踩坑全文**在 [references/toolchain.md](references/toolchain.md)。
>
> 版本记录见 [CHANGELOG.md](CHANGELOG.md)（**0.40.0 起**）；**0.40.0 之前的历史版本**已归档至 [references/changelog-archive.md](references/changelog-archive.md)。

## 📌 近期更新

> **滚动窗口**：只列最近若干版，够看出「现在是什么状态」；**完整版本账（0.40.0 起 70 版）见 [CHANGELOG.md](CHANGELOG.md)**。

- **2026-12-25 · v0.82.3**：**主体依赖绝对化与字面量匹配修复** —— 世界第一、国内领先等主体依赖绝对化词按 `_口径_自身与他人` 统一降为 MINOR（提示不阻断，带上下文交复核）；`[故刻]意` 因 `deliver_gate` 按字面量扫描实际零命中，拆为「故意」「刻意」两条纯词；`test_deliver_gate.py` 新增第三方绝对化与主观触发词回归例。
- **2026-12-12 · v0.82.0**：**敏感词表扩容 15 → 54 条 ＋ 核对项改名** —— 原词表 15 条**全是涉台涉港**，而实务清单里压倒性多数是另一回事：`国产替代`「卡脖子」「产能过剩」「中国制造2025」「千人计划」属政治/涉军/经贸红线，**一条都没有**。补三类（政治涉军 11／经贸 18／涉疫 2），note 统一加 `【涉台】【涉军】【经贸表述】` 类别前缀**直接进报告**；`万众一心`／`众志成城` 归 `legacy_ban`、`元宇宙` 归 `absolute`（MINOR 提示档·带「改虚拟现实」精确改法），均不进本表。同时修一条存量**假阳**：`台湾.*国家` 跨句匹配，实测「…中国台湾地区。股东为国家…」被判「将台湾列为国家」直接拉红门禁，改为同句近距离＋排除「台湾地区」。核对项 6 处同改「国家/城市表述合规」→「**敏感词与表述合规**」，否则报告分类与词表内容对不上。「板块」列未作过滤轴（同词换板块不改变红线性）
- **2026-12-06 · v0.81.2**：**「近期更新」改为滚动窗口** —— 这一节原是**全量版本账**（63 条、占 README 85%），而 v0.60.0–v0.81.0 **断档 35 个版本**——不是漏更新一次，是「每版一条 ＋ 与 CHANGELOG 双份维护」接不住。改为留最近几版、完整账指向 CHANGELOG（0.40.0 起 69 版，一字未动）：README **23,306 → 5,637 字符（−76%）**，此后每版只加 1 删 1。顺带纠正「CHANGELOG 记 0.15.0 起」为 **0.40.0 起**（卷首自述即如此，原写法把归档起点说早了）
- **2026-12-06 · v0.81.1**：**`check_cq.py` 的 `openpyxl` 改惰性导入** —— 发布冷启动冒烟（P6.5）报该脚本的 `openpyxl`「出现在未声明的包」。真问题是**声明≠实现**：README 写「校验脚本纯标准库、解压即跑」，而它是模块顶层裸 import，未装库的新使用者一跑就是堆栈。改：`try/except ImportError` ＋ `load()` 首行判空 ⇒ 提示并 **exit 2**（不抛堆栈、不静默给「全平」）；自测组 `skipUnless`；`toolchain.md §一` 与安装节明写「唯一按需依赖」。**未动冒烟白名单**——把包名塞白名单只会让同类缺口下次继续静默通过
- **2026-11-24 · v0.80.0–0.81.0**：**B9 引用名称 ＋ 简称释义** —— ① 新增 `check_content --checks titles`（B 域 8→9）：书名号三判据 **不成对／空书名号／同物异名**；刻意**不**报「法规名是否官方全称」（白名单永远不全，实测 20/20 全误报），改由 `law_names` 权威清单驱动 ② 简称是否释义按两类定级：**外部法规缺释义＝提示**（《公司法》业内惯用），**内部制度缺释义＝须改**（读者无从核对，制度名须与附件目录一一对应）；两条护栏排除 `《2025年度审计报告》`、`《…协议之补充协议》` 这类非简称误判。实测招股书 52 万字：命中 4 条（中 2／低 2），清掉 33 条误报
- **2026-11-23 · v0.72.0–0.79.1**：**报告与声明单：让看的人看得懂** —— ① 四档深度**全列**、本轮那行加粗标「【本轮使用】」（此前只写一个档名，读者看不出选择的含义）② 回执增 `read`，报告如实写「**实读 N/M 节**」（机器层跑完也能填满回执，不写清＝把机检说成逐段读）；声明 L4 却无 finance/legal 运行痕迹 → `check_runlog` **R3b WARN**「L4 实际只到 L3」③ 封面定稿：域清单列逐项名称、档位染色、`subject_short`／`baseline`／`method` 各压一行 ④ 去行话：「覆盖对账／运行指纹／25 节回执」改成读者能懂的说法，缺材料改为「第N项 检查项　缺：材料　影响：后果」⑤ 修 Markdown 星号漏进 Excel、声明单双冒号、报告被 Excel 占用时另存并回报真实路径
- **2026-11-20 · v0.59.0**：**声明单校验 ＋ 金样本可移植 ＋ 类型化** —— ① `check_scope_decl.py`：抽核须写明抽了哪些＋理由命中白名单，`--strict` 时"量大/时间紧"直接不过；写"全文逐段"却抽核判 ERROR ② 金样本支持相对路径、`--copy`、`sha256`＋`--seal`（篡改即 FAIL，防长期假绿）③ `Unit/Batch/Stats` TypedDict 标注 plan_review，docxio 补齐签名。234 例 / 62.8s
- **更早 52 版**（v0.40.0–v0.71.0）→ [CHANGELOG.md](CHANGELOG.md)；v0.40.0 之前 → [references/changelog-archive.md](references/changelog-archive.md)
- **更早 52 版**（v0.40.0–v0.71.0）→ [CHANGELOG.md](CHANGELOG.md)；v0.40.0 之前 → [references/changelog-archive.md](references/changelog-archive.md)

## ⚖️ 许可

MIT
