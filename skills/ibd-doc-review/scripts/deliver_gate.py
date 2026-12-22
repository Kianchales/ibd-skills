#!/usr/bin/env python3
"""交付前综合核验（一次跑完 · 极简输出）

把交付前反复核验的物理项**合并为一次调用**，输出「一行一指标」：
PASS 不展开、FAIL 才给明细 —— 避免核验输出本身吃掉上下文。

为什么要有这个脚本：实测一次交付前核验中，同一指标被反复统计（引号 8 次、
XML/结构核验 6 次、锚点 5 次），每次脚本输出都进上下文，成为 token 消耗大头。
把常用核验合并成一次调用、并约定「只输出结论行」，可显著压缩这部分开销。

两种模式（两个参数至少给一个）:
    ① 交付件全套十项（给 --docx）—— 交付前跑:
       python deliver_gate.py --docx 交付件.docx --md 内容源.md --anchors "36,507.55;19.96"
       （查: 标点 / 样式 / vMerge / 锚点 / 禁用词 / 占位符 / 结构 / 同源核验 / 指纹 / 标点用法）
    ② md 侧预检（只给 --md）—— 套样式「之前」跑，把文字规范门禁前移:
       python deliver_gate.py --md 草稿.md --anchors "36,507.55;19.96"
       （查: 标点全半角 / 禁用词红线 / 占位符 / 锚点计数 / 文档结构）

复核产物挂载（与 ① 叠加，开关式）:
    --annotated          批注版交付件 → 追加两项（批注部件 / 批注结构·含编号），共十二项:
                         python deliver_gate.py --docx 批注版.docx --annotated --expect-annotated 42
    --revised            修订版交付件 → 追加两项（修订成对 / 修订落定·含计数），共十二项:
                         python deliver_gate.py --docx 修订稿.docx --revised --expect-revised 18
    注: 批注版与修订版互斥，不要同时给两个开关（同给即报错）。

物理层扫描挂载（与 ① 叠加，开关式 · officecli 驱动）:
    --officecli          追加「物理扫描」一项：OpenXML 架构校验（validate）+
                         渲染层缺陷扫描（view issues）。共十一项。
                         python deliver_gate.py --docx 交付件.docx --officecli
    注: officecli 是**可选外部二进制**，未安装时该项输出 [SKIP] 且**不阻断交付**
        （退出码不受影响）；不给 --officecli 时同样输出 [SKIP] 一行——
        **目的就是让「未跑物理扫描」在交付输出里可见**，不靠人记。
        用 --officecli-path 显式指定二进制位置；--expect-issues N 设定可接受的
        缺陷条数（默认 0，即有任何渲染层缺陷即 FAIL）。

三态输出:
    [PASS]  该项通过
    [FAIL]  该项不通过（计入退出码，1）
    [SKIP]  该项未执行（**不计入退出码**；原因写在结论行里）

可选参数:
    --anchors "A;B"      关键数字锚点，分号分隔（勿用逗号——数字含千分位逗号）
    --ban "词1,词2"      禁用词**临时追加**（阻断档），逗号/分号分隔；不传则纯按
                         --scenario 从 references/banned-terms.json 装载（行为禁语仅招股书）
    --scenario 反馈回复|招股书|报告   必备样式集合，默认 反馈回复
    --expect-vmerge N    期望的纵向合并标记数
    --expect-annotated N 期望批注条数（配 --annotated；不传则只查三方自洽）
    --expect-revised N   期望已修订条数（配 --revised；不传则仅报告）
    --officecli-path P   officecli 可执行文件路径（默认自动探测）
    --expect-issues N    可接受的渲染层缺陷条数上限，默认 0（配 --officecli）
    --detail N           FAIL 时最多展开几条明细，默认 5
    --out P              全量结果落盘路径（默认 <%TEMP%>/<交付件名>.deliver_gate.log）
    --json               输出结构化 JSON（供上层消费）；开启后不打印人读报告
    --host-gate          追加与 DSH 投行插件同源的 Host DOCX 硬门禁（inspectDocxFile：
                         字体可用性/正文 run 分页/字号/大纲/顺序等）；投行模式交付前必带
    --host-gate-module P 指定 Host DOCX 门禁模块路径（默认从 DSH_PROFILE_DIR 的
                         @local/dsh-ibd-expert-pool 或 ~/.dsh/profiles/desktop 发现）

输出分层（上下文卫生 · docs/ENGINEERING.md §1 P10）:
    · stdout 只出**结论行**（PASS 不展开、FAIL 才给明细，最多 `--detail` 条）
    · **全量明细（不截断）落盘**到 `--out` 报告，stdout 末行给路径 —— 可定向读
    · `--json` 走单一结构化出口，含 `detail_log` 指针（契约见 §4.4）

退出码: 0 = 无 FAIL（含全 SKIP）；1 = 存在 FAIL（可直接作为交付门禁判断依据）

设计约定（配合低 token 消耗）:
    · 只输出结论行；FAIL 明细默认最多 5 条
    · 不做全量文本 dump；需要明细时用 check_styles.py / check_content.py 单独跑
    · 零第三方依赖（zipfile + xml.etree 即可），与 skill「内置脚本零依赖」承诺一致
    · officecli 走 subprocess（可选路径，缺省不影响零依赖承诺）
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runlog      # noqa: E402  运行指纹（_run.json）
import docxio      # noqa: E402  docx 读取公共层（0.54.0）；zipfile/ET 仍供批注/修订/物理扫描用
import check_styles as _cs   # noqa: E402  样式判据唯一实现（0.57.0 起门禁改为调用它）

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

STYLE_BY_SCENARIO = {
    "反馈回复": ["000", "0011", "001"],
    "招股书": ["000", "001"],
    "报告": ["000", "001"],
}

# 投行文档禁用词红线（默认启用；传 --ban 可覆盖）
# 单一事实源 = references/banned-terms.json。三层：behavior（行为禁语·文档类型敏感）
# / absolute（绝对化用语·全场景）/ legacy_ban（宣传语·全场景）。
# 此处仅保留「json 缺失时的兜底内置」；json 存在时以 json 为准（装载函数见下）。
DEFAULT_BAN_FALLBACK = [
    "颠覆", "革命性", "领先全球", "世界第一", "国内首创", "填补空白",
    "唯一", "最先进", "必将", "确保上市", "大力", "赋能", "护城河",
]
BANNED_TERMS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "references", "banned-terms.json")

# 档位策略：阻断档拉红门禁；提示档仅提示（不阻断面是硬要求——提示类词「本身合规」，
# 若拉红则把合规文本判为不合格，属门禁误报）
BLOCKING_LEVELS = ("CRITICAL", "IMPORTANT")
ADVISORY_LEVELS = ("MINOR",)

def load_ban_rules(scenario=None):
    """禁词装载（**文档类型敏感**）。返回 [(pattern, level, note, suggestion)]。

    - legacy_ban / absolute：全场景适用（绝对化用语红线与文档类型无关）；
    - behavior：仅当 scenario ∈ behavior.applies_to 时装载。
      理由：「经核查，保荐机构认为……」是**反馈回复规范句式**，却是**招股书正文零容忍禁区**
      ——同一词表的合法性随文档类型变化，摊平到全场景即大面积假阳性（2026-09-28 回归事故）。
    - scenario 为 None（模块级默认）时按「最严场景」装载，行为禁语全带上。
    - **同词多层命中 ⇒ 按 legacy_ban < absolute < behavior 优先级覆盖（高者胜）**；
      behavior 不适用该场景时不参与，此时 absolute 覆盖 legacy_ban。
    - json 缺失/损坏 ⇒ 兜底 legacy 13 词（纯词，无档位，按 IMPORTANT 计）。
    """
    try:
        with open(BANNED_TERMS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return [(w, "IMPORTANT", "兜底内置红线", "") for w in DEFAULT_BAN_FALLBACK]

    # 装载优先级（低 → 高）：legacy_ban < absolute < behavior；同词被**更高优先级**
    # 定义命中时**覆盖**前者。原实现「先到先得（seen 去重）」会让先装的 legacy_ban
    # 泛化 IMPORTANT 静默吃掉后装 absolute 的档位与说明——「唯一」在 absolute 里已
    # 降 MINOR（提示·不阻断），却被覆盖回 IMPORTANT 变成硬阻断，与 2026-10-05
    # 「降档＋上下文输出」的设计意图相悖（静默失效，2026-10-09 修）。
    ordered = {}          # pattern -> (level, note, suggestion)；dict 保序，重复键原位覆盖

    def _put(p, level, note, suggestion):
        if p:
            ordered[p] = (level, note, suggestion)

    # ① 最低：legacy_ban（纯词 + 泛化说明）
    for w in data.get("legacy_ban", []):
        _put(str(w), "IMPORTANT", "宣传语/承诺语红线（全场景）", "改为事实陈述或删除")

    # ② 中：absolute（显式档位 + 说明）
    abs_grp = data.get("absolute")
    if isinstance(abs_grp, list):
        for item in abs_grp:
            if isinstance(item, dict):
                _put(item.get("pattern", ""), item.get("level", "IMPORTANT"),
                     item.get("note", ""), item.get("suggestion", ""))
            else:
                _put(str(item), "IMPORTANT", "", "")

    # ③ 最高：behavior（文档类型敏感 · 显式档位 + 说明 · 仅适用场景装载）
    beh = data.get("behavior") if isinstance(data.get("behavior"), dict) else {}
    beh_scope = beh.get("applies_to")
    beh_on = (beh_scope is None) if scenario is None else (scenario in (beh_scope or []))
    if beh_on:
        for item in list(beh.get("strong", [])) + list(beh.get("weak", [])):
            if isinstance(item, dict):
                _put(item.get("pattern", ""), item.get("level", "IMPORTANT"),
                     item.get("note", ""), item.get("suggestion", ""))
            else:
                _put(str(item), "IMPORTANT", "", "")

    rules = [(p, lv, nt, sg) for p, (lv, nt, sg) in ordered.items()]
    if not rules:
        return [(w, "IMPORTANT", "兜底内置红线", "") for w in DEFAULT_BAN_FALLBACK]
    return rules

# 模块级默认：最严场景（行为禁语全带上）——调用方应按 --scenario 重算
DEFAULT_BAN_RULES = load_ban_rules(None)

# 中文标点成对表
DQ_HALF, DQ_L, DQ_R = '"', "\u201c", "\u201d"
LP_HALF, RP_HALF = "(", ")"
LP_FULL, RP_FULL = "\uff08", "\uff09"

# 数字前后不加空格（2026-09-11 用户裁定，rules.md 三·3）
# 西文缩写与数字之间（GB 35114）不匹配——前邻字符为字母而非汉字，天然豁免
RE_SPACE_CJK_NUM = re.compile(r"[\u4e00-\u9fff][ \t]+\d|\d[ \t]+[\u4e00-\u9fff]")
# 中英文之间不加空格（2026-09-16 用户扩裁，与数字条款同口径）
# 英文词与词之间（Total Solution）不匹配——两侧均为字母，天然豁免
RE_SPACE_CJK_ALPHA = re.compile(r"[\u4e00-\u9fff][ \t]+[A-Za-z]|[A-Za-z][ \t]+[\u4e00-\u9fff]")


# ----------------------------------------------------------------- 读取

def read_docx(path):
    """返回 (全文文本, 根节点, 包内 document.xml 原文)。

    文本口径走 docxio.flat_text 默认档（**含表格、跨段无分隔、不映射 tab/br**）——
    与旧实现逐字一致，已由 test_docxio_parity 对拍。
    """
    b = docxio.open_docx(path)
    return docxio.flat_text(b), b.root, b.xml


def read_md(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def norm_for_compare(s):
    """内容比对用的归一化：去 markdown/HTML 标记与全部空白（用于 md↔docx 同源核验）

    注：md 侧的 <sup> 标记在 docx 中已转为原生上标，故一并剥离，
    否则会产生 4 处「伪差异」（实测 2026-09-10）。
    """
    s = re.sub(r"`+", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[#>*|]+", "", s)
    s = re.sub(r"[-]{3,}", "", s)
    return re.sub(r"\s|\u3000", "", s)


def strip_punct(s):
    """去掉成对标点字符，用于「零内容改动」指纹"""
    return re.sub("[" + re.escape(DQ_HALF + DQ_L + DQ_R + LP_HALF + RP_HALF + LP_FULL + RP_FULL) + "]", "", s)


# ----------------------------------------------------------------- 核验项

def check_punct(docx_text):
    half = docx_text.count(DQ_HALF) + docx_text.count(LP_HALF) + docx_text.count(RP_HALF)
    nspace = RE_SPACE_CJK_NUM.findall(docx_text)
    nalpha = RE_SPACE_CJK_ALPHA.findall(docx_text)
    ok = half == 0 and not nspace and not nalpha
    detail = (f"半角引号 {docx_text.count(DQ_HALF)} / 半角括号 "
              f"{docx_text.count(LP_HALF)}+{docx_text.count(RP_HALF)}；"
              f"全角引号 {docx_text.count(DQ_L)}+{docx_text.count(DQ_R)} / "
              f"全角括号 {docx_text.count(LP_FULL)}+{docx_text.count(RP_FULL)}；"
              f"数字前后空格 {len(nspace)} 处；中英文之间空格 {len(nalpha)} 处")
    fails = [] if half == 0 else [f"残留半角标点 {half} 处（中文语境须用全角）"]
    if nspace:
        sample = "；".join(f"「{s}」" for s in nspace[:5])
        more = f"（另有 {len(nspace) - 5} 处）" if len(nspace) > 5 else ""
        fails.append(
            f"中文与数字之间出现空格 {len(nspace)} 处（数字前后不加空格，"
            f"rules.md 三·3）：{sample}{more}")
    if nalpha:
        sample = "；".join(f"「{s}」" for s in nalpha[:5])
        more = f"（另有 {len(nalpha) - 5} 处）" if len(nalpha) > 5 else ""
        fails.append(
            f"中文与英文之间出现空格 {len(nalpha)} 处（中英文之间不加空格，"
            f"rules.md 三·3）：{sample}{more}")
    return "标点规范", ok, detail, fails


def check_styles(docx_path, scenario):
    """样式规范：**调用 check_styles.collect**，不再自己算一遍。

    0.57.0 合并：此前门禁内建一套判定、`check_styles.py` 又一套，靠一致性测试对账。
    现只有一套规则——改判据只改一处，门禁自动跟随。
    """
    d = _cs.collect(docx_path, scenario)
    if d.get("error"):
        return "样式规范", False, d["error"], [d["error"]]
    missing, bare, empty = d["missing"], d["n_bare"], d["n_empty"]
    # 「pStyle 分布」只列**有样式**的段落（旧口径：从 w:pStyle 元素统计，不含裸段）；
    # collect 的 dist 里带 "(裸)" 计数（供 check_styles 人读输出用），此处剔除以保持门禁文案不变
    top = " ".join(f"{k}:{v}" for k, v in
                   sorted(((k, v) for k, v in d["dist"].items() if k != "(裸)"),
                          key=lambda x: -x[1])[:8])
    ok = (not missing) and bare == 0 and empty == 0
    detail = (f"pStyle {d['n_styled']} 段（{top}）；"
              f"必备 {'齐备' if not missing else '缺 ' + ','.join(missing)}；"
              f"裸 {bare} / 空 {empty}")
    fails = []
    if missing:
        # 最常见的误报：核招股书／报告却忘了传 --scenario（默认按反馈回复查，会要求 0011）
        hint = ""
        if "0011" in missing and scenario == "反馈回复":
            hint = "（提示：0011 属反馈回复样式；若核的是招股书／报告，请加 --scenario 招股书 重跑）"
        fails.append(f"缺少必备样式: {missing}{hint}")
    if bare:
        fails.append(f"裸正文段落 {bare} 个")
    if empty:
        fails.append(f"空段落 {empty} 个")
    return "样式规范", ok, detail, fails


def check_merge(root, expect):
    vm = sum(1 for _ in root.iter(W + "vMerge"))
    gs = sum(1 for _ in root.iter(W + "gridSpan"))
    if expect is None:
        return "合并标记", True, f"vMerge {vm} / gridSpan {gs}（未设期望值，仅报告）", []
    ok = vm == expect
    fails = [] if ok else [f"vMerge 期望 {expect}，实测 {vm}"]
    return "合并标记", ok, f"vMerge {vm} / gridSpan {gs}", fails


def check_anchors(docx_text, md_text, anchors):
    if not anchors:
        return None
    fails, parts, n_ok = [], [], 0
    for a in anchors:
        a = a.strip()
        if not a:
            continue
        c1, c2 = docx_text.count(a), md_text.count(a)
        if c1 == c2 and c1 > 0:
            n_ok += 1
            parts.append(f"{a}:{c1}")
        else:
            fails.append(f"{a} docx={c1} md={c2}")
    ok = not fails
    detail = f"{n_ok}/{len([a for a in anchors if a.strip()])} 项一致（{' '.join(parts[:6])}{' …' if len(parts) > 6 else ''}）"
    return "关键锚点", ok, detail, fails


def _scan_hits(text, w, maxhits=2, span=14):
    """一次扫描：返回 (命中数, 上下文片段列表)。

    上下文供人工核对「描述对象」——同一绝对化词用于发行人自身（红线）与用于
    第三方/事实陈述（合规）判然不同（方法论库 WL-150040），纯字符匹配无法区分，
    故把原文片段一并带出，由复核者一眼判定。
    """
    n, ctxs = 0, []
    for m in re.finditer(re.escape(w), text):
        n += 1
        if len(ctxs) < maxhits:
            s, e = max(0, m.start() - span), min(len(text), m.end() + span)
            ctxs.append(re.sub(r"\s+", " ", text[s:e]))
    return n, ctxs


def check_ban(docx_text, rules):
    """禁用词红线（档位感知）。

    rules：[("词", "档位", "说明", "建议")]，由 load_ban_rules(scenario) 按文档类型装载。
    阻断档（CRITICAL/IMPORTANT）命中 ⇒ FAIL；提示档（MINOR）命中 ⇒ 只提示不阻断。
    命中附**上下文片段**（供人工核对描述对象：自身 / 第三方 / 事实陈述）。
    """
    if not rules:
        return None
    blocking, advisory = [], []
    for entry in rules:
        if isinstance(entry, (list, tuple)):
            w, level = entry[0], (entry[1] if len(entry) > 1 else "IMPORTANT")
            note = entry[2] if len(entry) > 2 else ""
        else:
            w, level, note = str(entry), "IMPORTANT", ""
        n, ctxs = _scan_hits(docx_text, w) if w else (0, [])
        if not n:
            continue
        line = f"{w}: {n} 处"
        if note:
            line += f" — {note}"
        if ctxs:
            line += "｜" + " ／ ".join(f"…{c}…" for c in ctxs)
        (advisory if level in ADVISORY_LEVELS else blocking).append((line, w, n))
    if blocking:
        detail = f"命中 {sum(x[2] for x in blocking)} 处" + \
                 (f"（另有提示 {len(advisory)} 项）" if advisory else "")
        fails = [x[0] for x in blocking] + [f"（提示·不阻断）{x[0]}" for x in advisory]
        return "禁用词红线", False, detail, fails
    detail = "0 处命中" if not advisory else \
        f"0 处硬禁；提示 {len(advisory)} 项（不阻断）——核对描述对象：自身→整改，第三方/事实陈述→放行"
    fails = [f"（提示·不阻断）{x[0]}" for x in advisory]
    return "禁用词红线", True, detail, fails


def check_placeholder(docx_text):
    n = len(re.findall(r"【待补[^】]*】", docx_text))
    return "占位符", True, f"【待补…】{n} 处（须与附表一逐条对应）", []


def check_structure(root, docx_text):
    tbl = len(list(root.iter(W + "tbl")))
    par = len(list(root.iter(W + "p")))
    return "文档结构", True, f"表格 {tbl} / 段落 {par} / 文本 {len(docx_text):,} 字符", []


def check_fingerprint(docx_text, md_text):
    """md↔docx 同源核验：归一化后比对（含差异定位）"""
    if not md_text:
        return None
    a, b = norm_for_compare(md_text), norm_for_compare(docx_text)
    if a == b:
        return "同源核验", True, f"归一化后逐字一致（{len(b):,} 字符）", []
    from difflib import SequenceMatcher
    sm = SequenceMatcher(None, a, b, autojunk=False)
    diffs = [o for o in sm.get_opcodes() if o[0] != "equal"]
    samples = []
    for tag, i1, i2, j1, j2 in diffs[:3]:
        samples.append(f"{tag}: md[{a[i1:i2][:20]!r}] vs docx[{b[j1:j2][:20]!r}]")
    return ("同源核验", False, f"归一化后不一致：{len(diffs)} 处差异（md {len(a):,} / docx {len(b):,} 字符）",
            samples)


def check_footer_hash(docx_xml_punct_stripped):
    h = hashlib.sha256(docx_xml_punct_stripped.encode("utf-8")).hexdigest()[:16]
    return "指纹(去标点)", True, f"document.xml 去标点 sha256[:16] = {h}", []


# ------------------------------------------------ 批注版挂载（--annotated）

CT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
LABEL_PAT = re.compile(r"^【([A-Z]{1,2})-(\d{2})｜(.+?)｜(高|中|低)】")
# 批注每条固定 4 行紧凑排版：标签行 / 标题行 / 问题描述行 / 建议行
ANN_LEADS = ("问题描述：", "建议：")


def _z_read(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name)


def _is_bold(run):
    """run 是否加粗 —— 语义判定：<w:b/> 或无 val 的 <w:b> 为加粗；<w:b w:val="0"> 为显式不加粗

    注意 w:b 与 w:pStyle 同用 w:val 属性，属性名就是 `w:val`（无内层前缀）。
    只判元素存在会把「显式取消加粗」误判为加粗（实测 2026-09-11）。
    """
    el = run.find(W + "rPr/" + W + "b")
    if el is None:
        return False
    v = el.get(W + "val")
    return v is None or str(v).strip() not in ("0", "false", "off")


def check_annotated_parts(docx_path):
    """批注部件：comments.xml 本体 + Content_Types Override + document.xml.rels 关系

    comments.xml 缺失时不再继续读其余部件（否则 KeyError 打断整轮核验）。
    """
    with zipfile.ZipFile(docx_path) as z:
        names = set(z.namelist())
        has_ct = has_rel = False
        if "word/comments.xml" in names:
            ct = z.read("[Content_Types].xml").decode("utf-8")
            rels = (z.read("word/_rels/document.xml.rels").decode("utf-8")
                    if "word/_rels/document.xml.rels" in names else "")
            has_ct = "comments.xml" in ct
            has_rel = "comments.xml" in rels
    if "word/comments.xml" not in names:
        return ("批注部件", False, "缺 word/comments.xml",
                ["交付件不含批注部件（非批注版？）"])
    fails = []
    if not has_ct:
        fails.append("[Content_Types].xml 缺 comments Override")
    if not has_rel:
        fails.append("document.xml.rels 缺 → comments.xml 关系")
    ok = not fails
    detail = f"comments.xml 在包 ✅ / Override {'✅' if has_ct else '❌'} / rels {'✅' if has_rel else '❌'}"
    return "批注部件", ok, detail, fails


def check_annotated_structure(docx_path, expect):
    """批注结构 + 编号合一：条数自洽、cid 唯一、每条 4 段无空行、加粗规则、编号格式与唯一性"""
    with zipfile.ZipFile(docx_path) as z:
        names = set(z.namelist())
        if "word/comments.xml" not in names:
            return ("批注结构", False, "无 comments.xml，跳过结构核验",
                    ["缺 word/comments.xml——批注结构无法核验"])
        cxml = z.read("word/comments.xml")
        dxml = z.read("word/document.xml")
    root = ET.fromstring(cxml)
    comments = root.findall(f"{W}comment")
    n = len(comments)
    doc = ET.fromstring(dxml)
    cs = len(doc.findall(f".//{W}commentRangeStart"))
    ce = len(doc.findall(f".//{W}commentRangeEnd"))
    ref = len(doc.findall(f".//{W}commentReference"))
    fails = []

    cids = [c.get(f"{W}id") for c in comments]
    if len(set(cids)) != n:
        fails.append(f"comment id 重复：{n} 条中唯一 {len(set(cids))}")
    if not (cs == ce == ref == n):
        fails.append(f"锚定对数不齐：cs={cs} ce={ce} ref={ref} 期望={n}")

    numbers = []
    for c in comments:
        cid = c.get(f"{W}id")
        paras = c.findall(f"{W}p")
        if len(paras) != 4:
            fails.append(f"cid {cid}：段落数 {len(paras)} ≠ 4（须 4 行紧凑无空行）")
            continue

        def ptext(p):
            return "".join(t.text or "" for r in p.findall(f"{W}r") for t in r.findall(f"{W}t"))

        def bolds(p):
            return [(_is_bold(r), "".join(t.text or "" for t in r.findall(W + "t")))
                    for r in p.findall(W + "r")]

        texts = [ptext(p) for p in paras]
        if any(not t.strip() for t in texts):
            fails.append(f"cid {cid}：含空段落（批注内禁空行）")
            continue
        # 行1 标签：整行加粗 + 编号格式
        rb0 = bolds(paras[0])
        if not rb0 or not all(b for b, _ in rb0):
            fails.append(f"cid {cid}：行1 标签行未整行加粗")
        m = LABEL_PAT.match(texts[0])
        if not m:
            fails.append(f"cid {cid}：行1 非 【前缀-序号｜类型｜严重度】：{texts[0][:30]}")
        else:
            numbers.append(f"{m.group(1)}-{m.group(2)}")
        # 行2 标题：整行加粗
        rb1 = bolds(paras[1])
        if not rb1 or not all(b for b, _ in rb1):
            fails.append(f"cid {cid}：行2 标题行未整行加粗")
        # 行3/4 引导词加粗、正文常规
        for idx, lead in ((2, ANN_LEADS[0]), (3, ANN_LEADS[1])):
            if not texts[idx].startswith(lead):
                fails.append(f"cid {cid}：行{idx + 1} 应以「{lead}」开头")
                continue
            rb = bolds(paras[idx])
            first = rb[0] if rb else (None, "")
            if not first[0] or not first[1].startswith(lead):
                fails.append(f"cid {cid}：行{idx + 1} 引导词「{lead}」未加粗")
            if [b for b, t in rb[1:] if b and t.strip()]:
                fails.append(f"cid {cid}：行{idx + 1} 正文存在加粗 run（仅引导词可加粗）")

    if len(set(numbers)) != len(numbers):
        dup = sorted({x for x in numbers if numbers.count(x) > 1})
        fails.append(f"批注编号重复：{dup}")
    if expect is not None and n != expect:
        fails.append(f"批注条数 {n} ≠ 期望 {expect}")

    ok = not fails
    detail = (f"{n} 条 / 锚定 cs{cs}=ce{ce}=ref{ref} / 编号唯一 {len(set(numbers))}"
              f"{' / 期望 ' + str(expect) if expect is not None else ''}")
    return "批注结构", ok, detail, fails


# ------------------------------------------------ 修订版挂载（--revised）

def _rev_clean_text(root):
    """接受全部修订后的全文（删 w:del、解包 w:ins），用于「落定证明」"""
    copy = ET.fromstring(ET.tostring(root, encoding="unicode"))
    parent = {}
    stack = [(None, copy)]
    while stack:
        p, c = stack.pop()
        parent[id(c)] = p
        stack.extend((c, ch) for ch in reversed(list(c)))
    nodes = list(copy.iter())
    for c in nodes:
        if c.tag == W + "del" and parent.get(id(c)) is not None:
            parent[id(c)].remove(c)
    for i in reversed([c for c in nodes if c.tag == W + "ins"]):
        p = parent.get(id(i))
        if p is None:
            continue
        children = list(p)
        idx = children.index(i)
        for child in list(i):
            p.insert(idx, child)
            idx += 1
        p.remove(i)
    return "".join(t.text or "" for t in copy.iter(W + "t"))


def check_revised(docx_path, expect):
    """修订成对 + 落定证明 + 计数（三项合一，判定维度不混算）"""
    root = ET.fromstring(_z_read(docx_path, "word/document.xml"))
    settings = ""
    with zipfile.ZipFile(docx_path) as z:
        if "word/settings.xml" in z.namelist():
            settings = z.read("word/settings.xml").decode("utf-8")

    ins_els = list(root.iter(W + "ins"))
    del_els = list(root.iter(W + "del"))

    # --- 修订成对
    fails_pair = []
    if len(ins_els) != len(del_els):
        fails_pair.append(f"ins({len(ins_els)}) != del({len(del_els)})——修订未成对")
    bad_author = sum(1 for e in ins_els + del_els if not (e.get(W + "author") or "").strip())
    if bad_author:
        fails_pair.append(f"{bad_author} 处修订缺 author（复核人归责缺失）")
    ins_ids = [i.get(W + "id") for i in ins_els]
    del_ids = [i.get(W + "id") for i in del_els]
    if len(set(ins_ids)) != len(ins_ids):
        fails_pair.append("ins 修订 id 重复")
    if set(ins_ids) != set(del_ids):
        fails_pair.append("ins/del 修订 id 不成对（应共享同一 id）")
    ok_pair = not fails_pair
    detail_pair = f"ins {len(ins_els)} / del {len(del_els)} 对；author 缺失 {bad_author}"
    res_pair = ("修订成对", ok_pair, detail_pair, fails_pair)

    # --- 修订落定
    fails_settle = []
    empty = 0
    for d in del_els:
        if not "".join(t.text or "" for t in d.iter(W + "delText")).strip():
            empty += 1
    for i in ins_els:
        if not "".join(t.text or "" for t in i.iter(W + "t")).strip():
            empty += 1
    if empty:
        fails_settle.append(f"{empty} 处修订文本为空（delText/ins 内容缺失）")
    if "w:trackRevisions" not in settings:
        fails_settle.append("settings 未开启 w:trackRevisions（修订可能不显示）")
    if "revisionView" not in settings:
        fails_settle.append("settings 缺 w:revisionView")
    clean_txt = _rev_clean_text(root)
    lost = []
    for i in ins_els:
        t = "".join(x.text or "" for x in i.iter(W + "t"))
        if t and t not in clean_txt:
            lost.append(t[:24])
    if lost:
        fails_settle.append(f"{len(lost)} 条 ins 文本 clean 化后缺失（修订未落定）: {lost}")
    ok_settle = not fails_settle
    res_settle = ("修订落定", ok_settle,
                  f"空修订 {empty} / trackRevisions {'✅' if 'w:trackRevisions' in settings else '❌'} / "
                  f"clean 化后 {len(clean_txt):,} 字符", fails_settle)

    # --- 修订计数
    fails_cnt = [] if expect is None or len(ins_els) == expect else [
        f"ins 条数 {len(ins_els)} != 期望 {expect}（与修改清单「已修订」数不一致）"]
    res_cnt = ("修订计数", not fails_cnt,
               f"ins {len(ins_els)}" + (f" / 期望 {expect}" if expect is not None else "（未设期望，仅报告）"),
               fails_cnt)
    return [res_pair, res_settle, res_cnt]


# ----------------------------------------------------------------- officecli 物理扫描

# 探测顺序：显式路径 → PATH → 平台常见安装位置 → 脚本同目录
# 自定义安装位置：用 --officecli-path 指定，或用环境变量 OFFICECLI_HOME 指向安装目录
def _officecli_candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    home = os.path.expanduser("~")
    local = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    cands = []
    extra = os.environ.get("OFFICECLI_HOME")
    if extra:
        cands += [os.path.join(extra, "officecli.exe"), os.path.join(extra, "officecli")]
    cands += [
        os.path.join(home, ".officecli", "officecli.exe"),
        os.path.join(home, ".officecli", "officecli"),
        os.path.join(home, ".local", "bin", "officecli"),
        os.path.join(home, "bin", "officecli"),
        os.path.join(local, "Programs", "officecli", "officecli.exe"),
        os.environ.get("OFFICECLI_PATH") or "",
        shutil.which("officecli") or "",
        os.path.join(here, "officecli.exe"),
    ]
    return cands


def find_officecli(explicit=None):
    """返回可用 officecli 路径；未找到返回 None。不抛异常。"""
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    found = shutil.which("officecli")
    if found:
        return found
    for c in _officecli_candidates():
        if os.path.isfile(c):
            return c
    return None


def _run_oc(binary, args, timeout=120):
    """执行 officecli 并返回 (ok, stdout)。异常一律吞掉转 False —— 软门禁不得中断主流程。"""
    try:
        p = subprocess.run([binary] + args, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        return p.returncode == 0, (p.stdout or "") + (p.stderr or "")
    except Exception:
        return False, ""


def check_physical(docx_path, enabled, explicit_path=None, expect_issues=0):
    """物理层扫描（架构校验 + 渲染缺陷）—— officecli 软门禁

    三态语义：
      · 未启用（没给 --officecli）→ SKIP，不阻断
      · 启用但 officecli 不在     → SKIP，不阻断（这是「可见的未跑」，不是失败）
      · 启用且跑出问题             → FAIL（架构不合法 或 缺陷数 > expect_issues）
    """
    if not enabled:
        return ("物理扫描", None, "未启用（加 --officecli 启用）", [])

    binary = find_officecli(explicit_path)
    if not binary:
        return ("物理扫描", None, "未执行——未找到 officecli（装好或 --officecli-path 指定）", [])

    fails = []
    # ① 架构校验
    ok_v, out_v = _run_oc(binary, ["validate", docx_path, "--json"])
    arch = "架构合法"
    if ok_v:
        try:
            j = json.loads(out_v.strip() or "{}")
            if j.get("success") is False:
                arch = f"架构校验失败：{str(j.get('error', ''))[:80]}"
                fails.append(arch)
        except Exception:
            pass  # 非 JSON 但退出码 0 → 视为通过
    else:
        arch = f"架构校验未通过（officecli exit≠0）"
        fails.append(arch)

    # ② 渲染层缺陷
    ok_i, out_i = _run_oc(binary, ["view", docx_path, "issues", "--json"])
    n_issue, kinds = 0, []
    if ok_i:
        try:
            j = json.loads(out_i.strip() or "{}")
            items = (j.get("data") or {}).get("issues") or []
            n_issue = int((j.get("data") or {}).get("count", len(items)) or 0)
            kinds = sorted({str(i.get("type", "?")) for i in items if isinstance(i, dict)})[:5]
        except Exception:
            n_issue = 0
    if n_issue > expect_issues:
        msg = f"渲染层缺陷 {n_issue} 条（> 期望 {expect_issues}）"
        if kinds:
            msg += f"：{'、'.join(kinds)}"
        fails.append(msg)

    detail = f"{arch}；渲染缺陷 {n_issue} 条" + (f"（{'、'.join(kinds)}）" if kinds else "")
    return ("物理扫描", not fails, detail, fails)


# ----------------------------------------------------------------- 主流程

def check_punct_usage_gate(text):
    """标点用法（GB/T 15834—2011）：数值范围浪纹线 / 省略号不与「等」并用 / 表下注末尾句号。

    规范源复用 `content_text.check_punct_usage`（**单一事实源**，勿在本文件另写判据）。
    严重度：HIGH / MEDIUM 计入 PASS-FAIL；**LOW（数值范围用短横线）仅提示、不阻断**
    —— 实务语料该写法基数大（2026-09-24 实测 1132 : 46），判阻断会致门禁失效（同 R-0015 教训）。
    """
    if not text:
        return None
    try:
        _d = os.path.dirname(os.path.abspath(__file__))
        if _d not in sys.path:
            sys.path.insert(0, _d)
        from content_text import check_punct_usage
    except Exception:
        return "标点用法", None, "跳过（content_text 不可导入）", []
    # 按行切分为独立 item —— 表下注判据依赖【行首】匹配，整篇当一行会静默失效
    items = [("para", {"text": ln}) for ln in text.split("\n") if ln.strip()]
    issues = check_punct_usage(items)
    n_hi = sum(1 for i in issues if i.severity == "HIGH")
    n_med = sum(1 for i in issues if i.severity == "MEDIUM")
    n_low = sum(1 for i in issues if i.severity == "LOW")
    fails = [f"{i.severity} {i.snippet} → {i.suggestion}"
             for i in issues if i.severity in ("HIGH", "MEDIUM")]
    return ("标点用法", n_hi == 0 and n_med == 0,
            f"HIGH {n_hi} / MED {n_med} / LOW {n_low}（LOW=数值范围短横线，仅提示）",
            fails)


def check_md_structure(md_text):
    """md 阶段：标题/表格行/行数/字符规模（仅报告，不作 FAIL）"""
    n_head = len(re.findall(r"^#{1,6} ", md_text, re.M))
    n_tbl = len(re.findall(r"^\|.*\|$", md_text, re.M))
    return ("文档结构", True,
            f"标题 {n_head} / 表格行 {n_tbl} / 行 {md_text.count(chr(10)) + 1:,} / 字符 {len(md_text):,}", [])


def check_anchor_count(md_text, anchors):
    """md 阶段：只报锚点出现次数（此时无 docx 可比对），计数为 0 即 FAIL"""
    if not anchors:
        return None
    parts, zero = [], []
    for a in anchors:
        a = a.strip()
        if not a:
            continue
        c = md_text.count(a)
        parts.append(f"{a}:{c}")
        if c == 0:
            zero.append(a)
    detail = f"{len(parts)} 项（{' '.join(parts[:6])}{' …' if len(parts) > 6 else ''}）"
    return "锚点计数", not zero, detail, [f"锚点未出现: {a}" for a in zero]


def run_md_precheck(md_text, anchors, ban):
    """md 阶段预检 —— 套样式之前就能查的项（标点/禁用词/占位符/锚点/结构）

    用途：把「文字规范」门禁前置到写作链，避免标点问题拖到套样式之后才发现
    （套样式后再改文字会导致样式重做）。
    """
    results = [
        check_punct(md_text),
        check_ban(md_text, ban),
        check_placeholder(md_text),
        check_anchor_count(md_text, anchors),
        check_md_structure(md_text),
        check_punct_usage_gate(md_text),
    ]
    return [r for r in results if r is not None]


def _apply_baseline(results, base_fail):
    """基线差分：源件本来就 FAIL 的项，不计入本次交付结论。

    为什么要这条：复核是**只读**的——源件的半角标点、裸段、空段、禁词都在，
    我不改源件。若门禁把它们当成本次 FAIL，批注版就永远交不出去，门禁形同废纸。
    判据：交付件 FAIL 且**基线（源件）同项亦 FAIL** ⇒ 标〔源件遗留〕，不计入结论；
    交付件 FAIL 但基线 PASS ⇒ 是本次注入引入的，照旧 FAIL。
    """
    out, legacy = [], []
    for name, ok, detail, fails in results:
        if ok is False and name in base_fail:
            legacy.append(name)
            out.append((name + "〔源件遗留〕", True,
                        detail + " ｜ 基线同项亦 FAIL，属源件自带",
                        ["（源件遗留，非本次引入，不计入交付结论）"] + list(fails)))
        else:
            out.append((name, ok, detail, fails))
    return out, legacy


def _diff_physical(cur, base):
    """物理扫描的基线差分：架构问题属源件就归遗留，**缺陷数增量算本次引入**。

    为什么单独处理：物理扫描是聚合项（一条），不能像标点/样式那样按"同名同判"整项豁免。
    实测注入批注后缺陷数 188 → 191（+3，重复样式名 annotation text），若整项按遗留放过，
    就会把「注入引入的缺陷」也一并豁免掉——那正是基线差分最该防的误放。
    """
    if not cur or not base or cur[1] is None or base[1] is None:
        return cur
    name, ok, detail, fails = cur
    if ok:                      # 交付件本身已过，无需处理
        return cur
    b_ok, b_detail = base[1], base[2]
    m_cur = re.search(r"缺陷\s*(\d+)", detail) or re.search(r"(\d+)\s*处", detail)
    m_base = re.search(r"缺陷\s*(\d+)", b_detail) or re.search(r"(\d+)\s*处", b_detail)
    n_cur = int(m_cur.group(1)) if m_cur else None
    n_base = int(m_base.group(1)) if m_base else None
    arch_only = fails and all("架构" in f for f in fails)
    if arch_only and b_ok is False:
        return (name + "〔源件遗留〕", True,
                detail + " ｜ 架构错误基线同存", ["（源件遗留，非本次引入）"] + fails)
    if n_cur is not None and n_base is not None and n_cur > n_base:
        return (name, False, detail + f" ｜ 基线 {n_base} 处，本次引入 {n_cur - n_base} 处",
                [f"本次注入引入 {n_cur - n_base} 处渲染层缺陷（须修注入器，不得归为源件遗留）"] + fails)
    return (name + "〔源件遗留〕", True, detail + f" ｜ 基线 {n_base} 处，无增量",
            ["（源件遗留，非本次引入）"] + fails)


def infer_scenario(docx_text):
    """按文档特征推断场景，返回 (场景, 依据说明)。

    为什么不再默认「反馈回复」：核招股书时忘传参数会假报「缺 0011」（反馈回复样式），
    实测每次都要排查一遍。改为推断＋打印依据，猜错也能一眼看出该显式传参。
    """
    n_sec = len(re.findall(r"第[一二三四五六七八九十百]+节", docx_text))
    n_q = len(re.findall(r"问题\s*\d+\s*[.、．]|问题\s*\d+\s*[:：]", docx_text))
    if n_q >= 2 and n_q >= n_sec:
        return "反馈回复", f"命中「问题N」{n_q} 处、第X节 {n_sec} 处"
    if n_sec >= 3:
        return "招股书", f"命中「第X节」{n_sec} 处、问题N {n_q} 处"
    return "报告", f"未命中典型特征（第X节 {n_sec} 处／问题N {n_q} 处），按报告处理"


def run_full(args, md_text, anchors, ban):
    """交付件核验：基础十项 + 按开关追加批注/修订两项 + 物理扫描一项"""
    docx_text, root, xml = read_docx(args.docx)
    if not args.scenario:
        args.scenario, why = infer_scenario(docx_text)
        # 推断必须**可见**：否则就成了另一种"隐性默认"。
        # 但 `--json` 契约要求 stdout 只有一行 JSON、且不得混人类输出 —— JSON 模式下
        # 改为写进 payload 的 scenario_inferred 字段（消费者照样看得见）。
        if not args.json:
            print(f"[场景] 未指定 --scenario，按文档特征推断为「{args.scenario}」（{why}）"
                  f"；不符请显式传 --scenario", file=sys.stderr)
        else:
            args._scenario_inferred = why
    results = [
        check_punct(docx_text),
        check_styles(args.docx, args.scenario),
        check_merge(root, args.expect_vmerge),
        check_anchors(docx_text, md_text, anchors),
        check_ban(docx_text, ban),
        check_placeholder(docx_text),
        check_structure(root, docx_text),
        check_fingerprint(docx_text, md_text),
        check_footer_hash(strip_punct(xml)),
        check_punct_usage_gate(docx_text),
    ]
    if args.annotated:
        results.append(check_annotated_parts(args.docx))
        results.append(check_annotated_structure(args.docx, args.expect_annotated))
    if args.revised:
        results.extend(check_revised(args.docx, args.expect_revised))
    # 物理扫描：常驻一行（未启用/未安装 → SKIP，让「未跑」可见）
    results.append(check_physical(args.docx, args.officecli,
                                  args.officecli_path, args.expect_issues))
    return [r for r in results if r is not None]


# ----------------------------------------------------------------- 报告渲染

def _render(results, title, head, tail, detail_limit):
    """渲染人读报告（行列表）。`detail_limit=None` ⇒ 明细**不截断**，供落盘用。

    这保证「上下文里看到的」永远只是摘要，而「盘上的」是全量——`--out` 报告是
    那条可定向读的落盘凭据（§4.4 上下文卫生三则 ③）。
    """
    L = ["=" * 72, title] + list(head) + ["=" * 72]
    n_fail = n_skip = 0
    for name, ok, detail, fails in results:
        tag = "SKIP" if ok is None else ("PASS" if ok else "FAIL")
        L.append(f"[{tag}] {name:<10} {detail}")
        if ok is None:
            n_skip += 1
            continue
        if not ok:
            n_fail += 1
        # FAIL 明细必展开；PASS 带提示档明细也要可见（否则等于静默丢弃）
        if not fails:
            continue
        shown = fails if detail_limit is None else fails[:detail_limit]
        for f in shown:
            L.append(f"         └─ {f}")
        if detail_limit is not None and len(fails) > detail_limit:
            L.append(f"         └─ …另有 {len(fails) - detail_limit} 条"
                     f"（全量见落盘报告，见 --out）")
    L.append("-" * 72)
    total = len(results)
    n_run = total - n_skip
    skip_note = f"（{n_skip} 项 SKIP 未执行）" if n_skip else ""
    if n_fail == 0:
        L.append(f"结论 {n_run - n_fail}/{n_run} PASS ✅  {tail}{skip_note}")
    else:
        L.append(f"结论 {n_run - n_fail}/{n_run} PASS ❌  有 {n_fail} 项 FAIL，修复后重跑{skip_note}")
    return L, n_fail, n_skip


def _report_path(args):
    src = args.docx or args.md or "deliver_gate"
    base = os.path.splitext(os.path.basename(str(src)))[0] or "deliver_gate"
    return os.path.join(tempfile.gettempdir(), base + ".deliver_gate.log")


def _json_payload(results, target, n_fail, n_skip, detail_log,
                  scenario=None, scenario_inferred=None):
    """`--json` 契约（docs/ENGINEERING.md §4.4）：基础字段 ＋ items/skipped/detail_log。"""
    issues = []
    for name, ok, _, fails in results:
        if ok is None:
            continue
        level = "WARN" if ok else "ERROR"
        for f in fails:
            issues.append({"level": level, "gate": name, "msg": f})
    return {
        "tool": "deliver_gate", "target": target,
        "verdict": "FAIL" if n_fail else "PASS",
        # 场景：显式传入则 scenario_inferred 为 None；推断得来则记下依据（供消费者追溯）
        "scenario": scenario, "scenario_inferred": scenario_inferred,
        "error": n_fail, "warn": sum(1 for i in issues if i["level"] == "WARN"),
        "skipped": n_skip, "detail_log": detail_log,
        "items": [{"gate": n, "status": "SKIP" if ok is None else ("PASS" if ok else "FAIL"),
                   "detail": d, "n_issues": len(fs)} for n, ok, d, fs in results],
        "issues": issues,
    }


def _resolve_host_gate_module(explicit=None):
    """Locate the plugin's Host DOCX gate module (single source of truth)."""
    candidates = []
    if explicit:
        # An explicit path is authoritative: do not silently fall back when
        # the caller pointed at a missing module.
        return os.path.abspath(explicit) if os.path.isfile(explicit) else None
    env_module = os.environ.get("DSH_IBD_HOST_GATE_MODULE")
    if env_module:
        candidates.append(env_module)
    profile_dir = os.environ.get("DSH_PROFILE_DIR")
    if profile_dir:
        candidates.append(os.path.join(
            profile_dir, "node_modules", "@local", "dsh-ibd-expert-pool",
            "lib", "docx-delivery-gate.mjs"))
    candidates.append(os.path.join(
        os.path.expanduser("~"), ".dsh", "profiles", "desktop",
        "node_modules", "@local", "dsh-ibd-expert-pool", "lib", "docx-delivery-gate.mjs"))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def check_host_gate(docx_path, module_path=None):
    """Run the same deterministic Host DOCX gate via Node.

    This is the authority for IBD-mode delivery (font availability, run-level
    page breaks, OOXML order/size/outline/keep rules).  It is opt-in because
    the skill is used standalone without the plugin; in DSH IBD mode callers
    must pass --host-gate.  Missing Node/module fails closed: an old
    deliver_gate PASS must never masquerade as a Host gate pass.
    """
    module = _resolve_host_gate_module(module_path)
    if not module:
        msg = ("IBD_HOST_GATE_MODULE_MISSING: 未找到 Host DOCX 门禁模块；"
               "设置 DSH_IBD_HOST_GATE_MODULE 或传入 --host-gate-module，"
               "或确认投行插件已安装。不能把旧版 deliver_gate PASS 当 Host 门禁通过。")
        return ("Host DOCX门禁", False, msg, [msg])
    node = shutil.which("node") or os.environ.get("DSH_NODE_EXECUTABLE")
    if not node:
        msg = "IBD_HOST_GATE_NODE_MISSING: 未找到 node/DSH_NODE_EXECUTABLE，无法运行 Host DOCX 门禁。"
        return ("Host DOCX门禁", False, msg, [msg])
    probe = (
        "import { pathToFileURL } from 'node:url';"
        "const mod = await import(pathToFileURL(process.argv[2]).href);"
        "const result = mod.inspectDocxFile(process.argv[1]);"
        "process.stdout.write(JSON.stringify(result));"
    )
    try:
        proc = subprocess.run(
            [node, "--input-type=module", "-e", probe,
             os.path.abspath(docx_path), module],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=120)
    except Exception as exc:  # noqa: BLE001 - turn any launcher failure into a FAIL row
        msg = f"IBD_HOST_GATE_EXEC_FAILED: {exc}"
        return ("Host DOCX门禁", False, "Host DOCX 门禁未能运行（fail-closed）", [msg])
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[-800:]
        msg = f"IBD_HOST_GATE_EXEC_FAILED: node exit={proc.returncode}: {detail}"
        return ("Host DOCX门禁", False, "Host DOCX 门禁调用失败（fail-closed）", [msg])
    try:
        result = json.loads(proc.stdout)
    except Exception as exc:  # noqa: BLE001
        msg = f"IBD_HOST_GATE_BAD_OUTPUT: {exc}: {proc.stdout[:300]}"
        return ("Host DOCX门禁", False, "Host DOCX 门禁输出无法解析", [msg])
    errors = result.get("errors") or []
    if result.get("ok") is True:
        policy = (result.get("policy") or {}).get("id", "?")
        return ("Host DOCX门禁", True,
                f"Host inspectDocxFile ok；policy={policy}；errors=0（=确定性门禁通过，不等于人工版式签收）",
                [])
    grouped = {}
    for err in errors:
        grouped.setdefault(str(err.get("code", "UNKNOWN")), []).append(str(err.get("message", "")))
    fails = [f"{code}×{len(msgs)}: {msgs[0]}" for code, msgs in grouped.items()]
    summary = "、".join(f"{code}×{len(msgs)}" for code, msgs in grouped.items()) or "CHECK_FAILED"
    return ("Host DOCX门禁", False,
            f"Host inspectDocxFile 拒绝：{len(errors)} 个错误（{summary}）",
            fails)


def main():
    ap = argparse.ArgumentParser(description="交付前综合核验（一次跑完 · 极简输出）")
    ap.add_argument("--docx", help="交付件 docx（给了跑全套十项）")
    ap.add_argument("--md", help="内容源 md；只给 --md 则跑「套样式前」的 md 侧预检（标点/禁用词/占位符/锚点/结构）")
    ap.add_argument("--annotated", action="store_true", help="批注版交付件：追加批注部件/结构/编号三项")
    ap.add_argument("--revised", action="store_true", help="修订版交付件：追加修订成对/落定/计数三项")
    ap.add_argument("--anchors", default="",
                    help="关键数字锚点，分号分隔（勿用逗号——数字含千分位逗号），如 '36,507.55;19.96'")
    ap.add_argument("--ban", default="",
                    help="临时追加禁用词（逗号或分号分隔）；不传则按 --scenario 装载 banned-terms.json 红线")
    ap.add_argument("--scenario", default=None, choices=list(STYLE_BY_SCENARIO),
                    help="文档类型：决定样式集与**禁词作用域**（行为禁语『经核查』等仅招股书适用）")
    ap.add_argument("--expect-vmerge", type=int, default=None)
    ap.add_argument("--expect-annotated", type=int, default=None, help="期望批注条数（配 --annotated）")
    ap.add_argument("--expect-revised", type=int, default=None, help="期望已修订条数（配 --revised）")
    ap.add_argument("--officecli", action="store_true",
                    help="物理层扫描（officecli validate + view issues）；未安装则输出 SKIP 不阻断")
    ap.add_argument("--officecli-path", default=None, help="officecli 可执行文件路径（默认自动探测）")
    ap.add_argument("--expect-issues", type=int, default=0,
                    help="可接受的渲染层缺陷条数上限，默认 0（配 --officecli）")
    ap.add_argument("--baseline", default=None,
                    help="源件路径：与交付件同项比对，源件本就 FAIL 的项标〔源件遗留〕不计入结论"
                         "（复核只读场景必传，否则源件自带的格式问题会让批注版永远交不出去）")
    ap.add_argument("--detail", type=int, default=5, help="FAIL 时最多展开明细条数")
    ap.add_argument("--out", default=None,
                    help="全量结果落盘路径（默认 <%%TEMP%%>/<交付件名>.deliver_gate.log）")
    ap.add_argument("--json", action="store_true",
                    help="输出结构化 JSON（供上层消费）；开启后不打印人读报告")
    ap.add_argument("--host-gate", action="store_true",
                    help="追加与投行插件同源的 Host DOCX 硬门禁（inspectDocxFile：字体可用性/正文分页/字号/大纲/顺序等）；投行模式交付前必带")
    ap.add_argument("--host-gate-module", default=None,
                    help="Host DOCX 门禁模块路径（默认从 DSH_PROFILE_DIR 或 ~/.dsh/profiles/desktop 的 @local/dsh-ibd-expert-pool 发现，也可设 DSH_IBD_HOST_GATE_MODULE）")
    args = ap.parse_args()

    if not args.docx and not args.md:
        ap.error("至少提供 --docx 或 --md 之一")
    if args.annotated and args.revised:
        ap.error("--annotated 与 --revised 互斥（批注版/修订版不会同时存在）")
    if args.annotated and not args.docx:
        ap.error("--annotated 需配 --docx（批注校验只在交付件上做）")
    if args.revised and not args.docx:
        ap.error("--revised 需配 --docx（修订校验只在交付件上做）")

    anchors = [a.strip() for a in args.anchors.split(";") if a.strip()]
    extra = [b.strip() for b in re.split(r"[;,]", args.ban) if b.strip()]
    ban = load_ban_rules(args.scenario) + [
        (w, "IMPORTANT", "临时追加（--ban）", "") for w in extra]
    md_text = read_md(args.md) if args.md else ""

    legacy_note = ""
    if args.docx:
        results = run_full(args, md_text, anchors, ban)
        if getattr(args, "baseline", None):
            base_text, base_root, _bx = read_docx(args.baseline)
            base_res = [check_punct(base_text), check_styles(args.baseline, args.scenario),
                        check_ban(base_text, ban), check_placeholder(base_text),
                        check_punct_usage_gate(base_text)]
            base_fail = {r[0] for r in base_res if r and r[1] is False}
            results, _legacy = _apply_baseline(results, base_fail)
            if args.officecli:
                base_phys = check_physical(args.baseline, True, args.officecli_path,
                                           args.expect_issues)
                results = [_diff_physical(r, base_phys) if r[0] == "物理扫描" else r
                           for r in results]
            if _legacy:
                legacy_note = ("；另有 %d 项为源件遗留（%s），已标〔源件遗留〕不计入结论"
                               % (len(_legacy), "／".join(_legacy)))
        if args.host_gate:
            results.append(check_host_gate(args.docx, args.host_gate_module))
        kind = " · 批注版" if args.annotated else (" · 修订版" if args.revised else "")
        title, tail = f"交付前综合核验（交付件全套 {len(results)} 项{kind}）", "可交付" + legacy_note
    else:
        results = run_md_precheck(md_text, anchors, ban)
        title, tail = "内容源预检（md 阶段 · 套样式前）", "可进入套样式"

    head = []
    if args.docx:
        head.append(f"  交付件: {args.docx}")
    if args.md:
        head.append(f"  内容源: {args.md}")

    # 落盘：全量明细（不截断）。上下文里只留摘要，盘上留全量并可定向读（§4.4 三则 ③）
    rp = args.out or _report_path(args)
    try:
        full, _, _ = _render(results, title, head, tail, None)
        with open(rp, "w", encoding="utf-8") as f:
            f.write("\n".join(full) + "\n")
    except OSError:
        rp = None

    lines, n_fail, n_skip = _render(results, title, head, tail, args.detail)

    if args.json:
        print(json.dumps(_json_payload(results, args.docx or args.md, n_fail, n_skip, rp,
                                       args.scenario,
                                       getattr(args, "_scenario_inferred", None)),
                         ensure_ascii=False), file=sys.__stdout__)
        return 1 if n_fail else 0

    for ln in lines:
        print(ln)
    if rp:
        print(f"  [结果] 全量明细（不截断） → {rp}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    _rc = main()
    _argv = sys.argv[1:]
    _target = None
    for _flag in ("--docx", "--baseline", "--annotated", "--revised"):
        if _flag in _argv:
            _i = _argv.index(_flag) + 1
            if _i < len(_argv) and not _argv[_i].startswith("--"):
                _target = _target or _argv[_i]
    runlog.autolog("deliver_gate", _argv, _rc, _target)
    sys.exit(_rc)
