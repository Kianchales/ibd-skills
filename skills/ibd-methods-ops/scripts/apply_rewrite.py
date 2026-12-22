#!/usr/bin/env python3
"""S7-b 回写执行器（A-Mem 演化）＋ 回写行修复

**用途**：按各案 `共通点映射_<简称>_<日期>.md`「一、回写清单」把 S6a 定稿的
**高／中高重合**条目回写到旧条目（**低重合不回写，改新增**）：

- **高重合** → 目标条目块尾追加 `- **<案名>实证**：<标题> —— <本案实证首句>（<来源>）`
- **中高**   → 追加 `> **适用场景扩展 YYYY-MM-DD（<案名>）**：…`
- **`--repair`**：修正历史回写行的**截断／括号不配对**（旧脚本硬截断 `emp[:180]` 所致）——
  按源文件重抽「**括号深度为 0 的首句**」，禁硬截断（2026-09-22 实证：205 行受损）

**安全纪律**：
- 默认 **dry-run**；`--apply` 才写盘
- **幂等**：目标条目块内已出现该案名 ⇒ 跳过（重跑不重复追加）
- 只**追加**不删改；按文件分组、行号**降序**插入防漂移
- 写盘一律 `newline="\\n"`（库内行尾统一 LF；见 `docs/ENV-PITFALLS.md` §八）
- **写盘台账**（2026-11-30）：`--apply` 时把每条实际写入行追加到
  `state/回写台账.csv`（run／案／新案条目／目标／grade／日期／卷／行号），供「本批 vs 历史」对账；
  台账只记已写盘行，不记幂等跳过与待判
- 执行后必须 `--refresh-index` ＋ 护栏 0 ERROR ＋ 清单销项（**回写会改变后续条目行号**）

用法：
    python <skill>/scripts/apply_rewrite.py --methods-root <工作区根>              # dry-run 统计
    python <skill>/scripts/apply_rewrite.py --methods-root <工作区根> --apply
    python <skill>/scripts/apply_rewrite.py --methods-root <工作区根> --repair --apply
"""
import argparse
import collections
import datetime
import glob
import io
import json
import os
import re
import sys
import os as _lo, sys as _ls
_ls.path.insert(0, _lo.path.dirname(_lo.path.abspath(__file__)))
from _lib.layout import (METHODS_NAME, VOLUME_NAME, DIR_DOMAIN, DIR_LANG, DIR_INDUSTRY,
                         FINANCE_DOMAIN_FILE, LAW_DOMAIN_FILE, INDUSTRY_DOMAIN_FILE,
                         STYLE_DOMAIN_FILE, LANG_W_FILE, LANG_P_FILE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 2026-09-27 修：库内 WL 条目**混用两种形态** —— `### WL-xxxxxx …`（h3）与 `- **WL-xxxxxx**｜…`（粗体列表项，
# 历史存量（2026-09-27 实测 `20_语言专项/投行语言专项_回复WL系列.md` 中 132 行为 h3、另有大量 `**` 形；2026-09-28 正文已外置至 `50_分卷/投行语言专项_回复WL系列_卷NN_*.md`）。原正则只认 h3
# ⇒ 凡目标为 `**` 形条目者一律报 `target_not_in_library`（本批 229/255 条被误判）。现两形态并收。
HDR = re.compile(r'^(?:#{2,4}\s+|-\s+\*\*|\*\*)([A-Z]{1,2})-(\d{2})(\d{4})(?!\d)')
# 行业类内编号（`I-CL{类号2}-{序2}`）另立一条：HDR 的 `{前缀}-{族2}{序4}` 形态吃不下它。
HDR_CL = re.compile(r'^(?:#{2,4}\s+|-\s+\*\*|\*\*)(I-CL\d{2}-\d{2})(?!\d)')
ENTRY = re.compile(r'^###\s+[FLI]-AN\d{4}-\d{2}\s*[｜|]\s*(.+?)\s*$')
#   ⚠️ 2026-10-02 审计：本常量为**未使用（dead）** —— 全 skill 面无任何引用（读源由
#      `entry_text()` 的转义字面匹配承担）。**保留仅作「案例层条目形态」参考**；
#      勿据此判断称其生效（且其形态已滞后：不含 `W-AN…-{类}` 字母位，见规范 §2.2）。
ANCHOR = re.compile(r'-\s*\*\*对照锚点\*\*\s*[:：]\s*(.+?)\s*$')
REL = re.compile(r'\[(强化|扩展|新增)\s*([A-Z]{1,2}-\d{5,6})?\s*([^\]]*)\]')
LINE = re.compile(r'^(- \*\*(?P<n1>\S+?)实证\*\*：|> \*\*适用场景扩展 \d{4}-\d{2}-\d{2}（(?P<n2>\S+?)）\*\*：)')
PAT = re.compile(r'^(?P<head>- \*\*\S+?实证\*\*：|> \*\*适用场景扩展 \d{4}-\d{2}-\d{2}（\S+?）\*\*：)'
                 r'(?P<title>.*?)\s+——\s+(?P<rest>.*)$')
# 占位符行识别（2026-10-01 · D5／I-0148）：实证行正文被写成 `……（本案产出文件）` 空壳
STUB = re.compile(r'——\s*……\s*（本案产出文件）\s*$')


def read_text(p):
    return io.open(p, encoding='utf-8', newline='').read()


def write_text(p, t):
    io.open(p, 'w', encoding='utf-8', newline='\n').write(t)


def target_files(root):
    m = os.path.join(root, METHODS_NAME)
    out = [os.path.join(m, DIR_DOMAIN, x) for x in (FINANCE_DOMAIN_FILE, LAW_DOMAIN_FILE,
                                                    INDUSTRY_DOMAIN_FILE, STYLE_DOMAIN_FILE)
           if os.path.isfile(os.path.join(m, DIR_DOMAIN, x))]
    out += [os.path.join(m, DIR_LANG, x) for x in (LANG_W_FILE, LANG_P_FILE)
            if os.path.isfile(os.path.join(m, DIR_LANG, x))]
    out += sorted(glob.glob(os.path.join(m, VOLUME_NAME, '*.md')))
    # 2026-11-30 补写面：`30_行业版/行业方法论_{16 类}.md` 承载行业类内编号 `I-CL{类2}-{序2}`
    #   （HDR 形态之外的另一支），原不在写面内 ⇒ 该类目标一律 target_not_in_library，
    #   历史上只能手工回写（R-0066 记 11 条）。第 8 批实测 14 条卡在此处。
    #   风险控制：该类文件与 `10_跨案域/通用方法论_行业域.md` 无同编号并存（实测 I-CL06-89
    #   仅存于 30_行业版），故不产生「同号多命中」；若将来并存，唯一匹配门会拦成 target_ambiguous。
    out += sorted(glob.glob(os.path.join(m, DIR_INDUSTRY, '行业方法论_*.md')))
    return out


def build_index(files):
    idx = collections.defaultdict(list)
    for p in files:
        for i, ln in enumerate(read_text(p).split('\n')):
            m = HDR.match(ln)
            if m:
                idx[m.group(1) + '-' + m.group(2) + m.group(3)].append((p, i))
                continue
            # 2026-11-30 补：行业类内编号 `I-CL06-89` 不在 HDR 的 `{前缀}-{族2}{序4}` 形态内
            #   ⇒ 目标恒判 target_not_in_library。第 8 批实测 14 条（鑫巨宏 7／傲拓 5／泓毅 1／
            #   其他 1）挂在 I-CL03／I-CL04／I-CL06 上，条目在 30_行业版 内实际存在。
            m2 = HDR_CL.match(ln)
            if m2:
                idx[m2.group(1)].append((p, i))
    return idx


_CASE_NAMES = None


def _load_case_names(root):
    """载入「案名规范表」（表一＋表二）的规范案名集合 —— 与门禁 A4 同源。"""
    global _CASE_NAMES
    if _CASE_NAMES is not None:
        return _CASE_NAMES
    _CASE_NAMES = set()
    mroot = os.path.join(root, METHODS_NAME)
    for fn in (os.path.join(mroot, '方法论_案名规范表.md'),
               os.path.join(mroot, 'state', '单案索引对照表.md'),
               os.path.join(root, 'state', '单案索引对照表.md')):
        if not os.path.isfile(fn):
            continue
        for ln in read_text(fn).split('\n'):
            if not ln.strip().startswith('|'):
                continue
            cells = [c.strip().strip('*').strip() for c in ln.strip().strip('|').split('|')]
            if len(cells) >= 3 and re.match(r'^AN\d{4}$', cells[2]):
                if cells[0] and cells[0] not in ('规范案名', '---'):
                    _CASE_NAMES.add(cells[0])
    return _CASE_NAMES


def _case_name(case, root=None):
    """回写标签案名位 —— 用「案名规范表」的规范案名（禁自拟 / 禁截断简称）。

    门禁 `check_entry_contract.py` **A4** 以「案名规范表 表一＋表二」为白名单；
    本函数使**回写器产出的标签天然符合 A4**（2026-09-27 用户裁定固化标签形态；
    本轮 246 行曾触发 A4「未按登记案名」）。
    查不到时**原样返回**（不静默改写），交由 A4 门禁在 S7 收尾拦下。
    """
    if root:
        names = _load_case_names(root)
        # 「case」既可能是简称也可能是公司全称 —— 取匹配项（简称优先，命中即返回）
        if case in names:
            return case
        for n in names:
            if n and (n in case or case in n):
                return n
    return case


def entry_text(case_dir, code):
    """在案目录的专家产出里按编号取条目原文。

    2026-10-01 扩域（A 案批第一子批暴露）：原只循环 `('财务','法律','行业')` ⇒
    **体例域无回写通路**（`产出_体例_<案名>蒸馏.md` 读不到，22 条体例 R1/R2 无法入库）。
    现补 `'体例'`（`产出_体例_*蒸馏.md` ＋ `产出_*_体例蒸馏.md` 双 glob）。

    2026-11-12 修（补学案整批漏读）：原 glob 要求文件名**以「蒸馏.md」结尾**
    ⇒ `产出_财务_微容科技蒸馏_补学.md`（补学件以 `_补学` 收尾）整批匹配不上，
    `entry_text` 返回 None ⇒ 该案全部行判 `source_missing` 静默落「待人工」。
    本批实证：微容科技 21 行（AN0009 补学）全军覆没。修法：glob 放宽为
    `*蒸馏*.md`，兼容 `_补学`／`_补蒸馏` 等后缀。
    """
    for role in ('财务', '法律', '行业', '体例'):
        for f in glob.glob(os.path.join(case_dir, '产出_%s_*蒸馏*.md' % role)) + glob.glob(os.path.join(case_dir, '产出_*_%s蒸馏*.md' % role)):
            t = read_text(f)
            m = re.search(r'^#{3,4}\s+' + re.escape(code) + r'\s*[｜|]?\s*(.+?)\s*$', t, re.M)
            if m:
                return m.group(1), t[m.end():m.end() + 4000]
    # 2026-11-30 补读路径（写作范式 W-ANxxxx 整批落 source_missing）：`W-AN0173-A02` 等写作范式
    #   条目落在 `产出_单案范式_<案>_综合成文.md`，既不在上述四类 `*蒸馏*.md` 内，标题也是 **h4**
    #   ⇒ `entry_text` 恒返 None。第 8 批实测 26 条（宏远 7／酉立 5／星图 4／宏海 3／方正 3／
    #   天工 2／交大 1／开发 1）。修：补该通路（仅在四类蒸馏件确无该编号时才走到，故不改既有解析）。
    # 2026-11-30 补读路径（PL/S 主库形态条目）：`PL-010326`／`S-010288` 落在案目录的
    #   `招股书向提炼_PL_<案>.md`／`体例向提炼_S_<案>.md`，既不在 `*蒸馏*.md` 也不在单案范式件内
    #   ⇒ 与上一条同族（编号形态放行后仍 `source_missing`）。实测仅鼎佳精密 15 行用到。
    for _pat in ('招股书向提炼_PL_*.md', '体例向提炼_S_*.md', '回复向提炼_WL_*.md'):
        for f in sorted(glob.glob(os.path.join(case_dir, _pat))):
            t = read_text(f)
            m = re.search(r'^#{3,4}\s+' + re.escape(code) + r'\s*[｜|]?\s*(.+?)\s*$', t, re.M)
            if m:
                return m.group(1), t[m.end():m.end() + 4000]
    for f in sorted(glob.glob(os.path.join(case_dir, '产出_单案范式_*综合成文*.md'))):
        t = read_text(f)
        m = re.search(r'^#{3,4}\s+' + re.escape(code) + r'\s*[｜|]?\s*(.+?)\s*$', t, re.M)
        if m:
            return m.group(1), t[m.end():m.end() + 4000]
    return None, None


_PGTOK = re.compile(r'(?<![A-Za-z])(?:PAGE|P)\s*(\d+(?:\s*[-–—]\s*\d+)?)')
_HAS_CARRIER = re.compile(r'(招股说明书|招股书|招|问\s*\d|落实函|反馈|注册稿|上会稿|申报稿|发行稿'
                          r'|一轮问询|二轮问询|第\s*\d+\s*轮)\s*(?:PAGE|P)?\s*\d')
_PRE_CARRIER = [
    (re.compile(r'招股说明书|招股书\s*$'), '招'),
    (re.compile(r'(?:招·)?注册稿\s*$'), '招·注册稿'),
    (re.compile(r'(?:招·)?上会稿\s*$'), '招·上会稿'),
    (re.compile(r'(?:招·)?申报稿\s*$'), '招·申报稿'),
    (re.compile(r'第\s*(\d+)\s*轮(?:回复|问询)?\s*$'), '问%s'),
    (re.compile(r'问\s*(\d)\s*$'), '问%s'),
    (re.compile(r'一轮问询\s*$'), '问1'),
    (re.compile(r'二轮问询\s*$'), '问2'),
    (re.compile(r'(?:落实函|意见落实函)\s*$'), '落实函'),
    (re.compile(r'反馈(?:意见|回复)?\s*$'), '反馈'),
]


def qualify_cites(body, default_code):
    """把正文里的**裸页码括注**补上来源代号（`（PAGE 56、PAGE 57）` → `（招 P 56、57）`）。

    为什么必须补：契约「凡引用必写来源代号」，第 24 项按增量比对基线，写一条裸页码就报一处。
    第 8 批清账实测：老案源稿正文内联大量 `（PAGE 322）`／`（PAGE 56、PAGE 57、PAGE 58）`，
    原样落库一次进 27 处（含一括注内多 token 的形态，单 token 正则够不到）。
    代号判定：优先看括注**前 12 字内的载体词**（`第 1 轮回复（P10）` → 问1）；无线索则用
    **本条实证自身的 src 代号**（同一句证据通常同一份文件）。括注内已有代号的，一字不动。
    """
    if not body:
        return body

    def _rep(m):
        inner = m.group(1)
        if not _PGTOK.search(inner):
            return m.group(0)
        if _HAS_CARRIER.search(inner):      # 括注内已署代号 ⇒ 不动
            return m.group(0)
        pre = body[max(0, m.start() - 12):m.start()]
        code = None
        for rx, pat in _PRE_CARRIER:
            mm = rx.search(pre)
            if mm:
                code = pat % mm.group(1) if '%s' in pat else pat
                break
        code = code or default_code
        if not code:
            return m.group(0)
        # 逐 token 加代号；首个 token 写「码 P n」，后续沿用写「n」（与库内 `招 P 20、202` 同形），
        #   但 token 之间夹了散文（`如 PAGE 57-58 持股表、PAGE 60 变动表`）时每个都写全码，避免歧义。
        first = [True]

        def _tok(mm):
            n = re.sub(r'\s+', '', mm.group(1))
            if first[0]:
                first[0] = False
                return '%s P %s' % (code, n)
            return '%s P %s' % (code, n)

        _out = _PGTOK.sub(_tok, inner)
        # 同码连续列举收敛为「招 P 56、57、58」（与库内既有写法同形）；中间夹散文时不收敛。
        _out = _out.replace('、%s P ' % code, '、').replace('，%s P ' % code, '，')
        return '（%s）' % _out

    return re.sub(r'（([^（）]*)）', _rep, body)


def clean_body(body, src=''):
    """实证正文净化：剥**行首引注前缀**与**与 src 重复的行尾括注**，收尾标点归位。

    老案（2026-09 月批）实证行常以 `PAGE 44（问2）"…"` 起头——前缀是定位不是内容，
    原样落库会变成 `—— PAGE 44（问2）"…"（问2 P 44）`（重复引用、观感错乱）。
    本函数只做**去重与标点归位**，不改一字内容。
    """
    b = body.strip()
    b = re.sub(r'^\s*(?:PAGE|P)\s*\d+(?:\s*[-–、]\s*\d+)*\s*（[^（）]{0,24}）\s*[—－-]{0,2}\s*', '', b)
    b = re.sub(r'^\s*第\s*\d+\s*轮(?:回复|问询)?\s*(?:PAGE|P)\s*\d+\s*[—－-]{0,2}\s*', '', b)
    if src:
        b = re.sub(r'\s*（\s*' + re.escape(src).replace('\\ ', r'\s*') + r'\s*）\s*$', '', b)
    b = re.sub(r'[；;，,]\s*……\s*$', '……', b)
    b = re.sub(r'[；;，,]\s*$', '', b)
    b = b.strip()
    if b and b[-1] not in '。！？…"」』”':
        b += '。'
    return b


def label_content(seg):
    """实证行「标签后的内容」：内联正文优先，两行式取缩进子项。抽不到即抛 `emp_missing`。

    2026-11-30 从 `sentence()` 抽出（与 `first_sentence()` 同批）：核对类工具要先拿到**正文**
    再决定去哪份原文找页码，原先只能靠 catch 异常后自行重写标签正则，口径易漂。
    """
    # 2026-11-30 补两式（第 8 批实测 16 条 emp_missing，纯标签／正文位置问题，与内容无关）：
    #   ① 标签后带**页码括注**：`- **本案实证（问2 P 49-50／问2 P 57-59）**：` —— 括注里含
    #      `／`、数字、`P`，原 `[^*：:\n]{0,20}?` 只容 20 字且被 `*` 截断 ⇒ 整行判不可识别；
    #   ② **两行式**：`- **本案实证**（招 P 22、…）：` 冒号后为空，正文在下一行缩进子列表
    #      （`  - ①一级（大盘）：…`）。库内两行式是**体例**（不是空句），存量 4,448 处。
    # 括注可出现在 `**` 之后（`- **本案实证**（招 P 22）：`），故 `\*{0,2}` 先行再吃括注。
    # 2026-11-30 补式 ③：括注用**方头／双书名括号**——`- **本案实证**〔A 批原位刷新 20261001·R1〕：`
    #   天博智能 F-AN0046-16 实测：先落 `**本案实证**`、再落 〔刷新批注〕、再落冒号，
    #   原 `（…）` 单族只认圆括号 ⇒ 标签整行不可识别、判 emp_missing。全库现仅 1 处，
    #   但与「括注在 `**` 前后」同源，属族补齐而非特例。
    m = re.search(r'^(?:-\s*)?\*{0,2}[^*：:\n]{0,20}?(?:本案|原文|多案|实证)\*{0,2}'
                  r'(?:[（〔【][^（）〔〕【】\n]{0,80}[）〕】])?\*{0,2}[^*：:\n]{0,20}?\*{0,2}\s*[:：][ \t]*(.*)$', seg, re.M)
    if not m:
        raise ValueError('emp_missing：实证行标签不可识别（禁写占位）')
    et = (m.group(1) or '').strip()
    if not et:
        # 两行式：取标签行之后、下一个顶层 `- **` 标签之前的**缩进子项**
        rest = seg[m.end():]
        buf = []
        for ln in rest.split('\n')[1:]:
            s = ln.rstrip()
            if not s.strip():
                if buf:
                    break
                continue
            if re.match(r'^\s{2,}[-*+]\s', s) or re.match(r'^\s{2,}\S', s):
                buf.append(re.sub(r'^\s*[-*+]\s*', '', s).strip())
                continue
            break
        if not buf:
            raise ValueError('emp_missing：实证标签为空且无缩进正文（禁写占位）')
        et = '；'.join(buf)
    return et


def first_sentence(et):
    """从实证行正文 `et` 切出**首句**（所有括号族深度为 0 的第一个 `。`；无句号则截断加省略号）。

    2026-11-30 从 `sentence()` 抽出：`sentence()` 同时做「取句＋抽来源」，而核对类工具
    （回原文核载体／逐目标取句）只需要取句、不关心来源是否合规 —— 原先只能靠 catch
    `src_no_code` 再自行重写切分逻辑，实测导致探针取错（邦泽创科 L-AN0085-08 页 49 明明命中却判未命中）。
    抽成独立函数后口径唯一。
    """
    # 首句切分：取「**所有括号族**深度为 0 的第一个 。」（2026-10-01 修 · D5 截断病灶）。
    #   原实现只追踪圆括号 `（`／`）` ⇒ 引号族内的句号被误判为句末：
    #     实证 `……「…更加公允体现市场份额情况。（基于 FP16）` 被切成
    #     `……。（` 后紧跟孤立 `（基于 FP16）`；`"…断层领先的优势。（问2 P 13）` 同病。
    #   ⇒ 切点落在引号中间，正文被腰斩、尾部残片（`（基于 FP16）`）又被第 24 项误判为「裸页码」。
    #   修：**圆括号 ＋ 全角引号（「」『』）＋ 直角引号（"" ''）四族同追**，任一族未闭合即不算句末；
    #   截断兜底（无句号分支）同用该深度口径。
    _OPEN, _CLOSE = '（「『"‘', '）」』"’'
    # 2026-11-30 修（ASCII 双引号单向入栈 ⇒ 首句被截在引号处）：
    #   `_OPEN` 含 ASCII `"`（U+0022），`_CLOSE` 只含弯引号 `"`（U+201D）。案例层大量产出件用
    #   **ASCII `"` 作开闭两侧**（如 `市占率"定量—限定—来源"三件套`）⇒ 深度只加不减，句号恒判
    #   「引号内」，首句切分落到兜底分支、正文被截在首个引号前。
    #   实证：第 8 批回写 393 行落库即截断（`招 P 131——按 GB/T 4754-2017 属……`），另有 201 行
    #   被判 `empty_sentence` 转待人工（剥引注后只剩 `——……`）。
    #   修：ASCII `"` 按**同字符开闭**处理（置位/复位切换），弯引号族仍按 OPEN/CLOSE 归类。
    # 2026-12-01 修（截断根源 · 必修 18）：原实现在 `et[:400]` 内找句号，找不到就
    #   `et[:260]` 硬截再补 `……`。实测 6,429 条源条目里 **634 条**落此分支，分两因：
    #     ① **594 条**是长列举句（分项用 `；`／`，`，全句只在末尾一个 `。`），句号落在 400 字外；
    #     ② **37 条**是引号不对称（ASCII `"` 只开不闭）⇒ 深度恒 ≥1，永不归零。
    #   ⇒ 落库即半句，且「半句副本」与「完整句」在库内并存，是截断行反复长出来的根因。
    #   修：① 扫描窗口放到全文（4,000 字封顶，防超长段拖慢）；
    #       ② 深度不归零时，退到**最小深度**处的第一个 `。` —— 引号只多开一个时，真实句末
    #          深度就是 1，此退法与「深度归零」等价，不会切在句中；
    #       ③ 真无句号（全文无 `。`）才走兜底，兜底同样不再按 260 硬截，取到末位深度归零点。
    scan = et[:4000]
    depth, _asc = 0, False
    marks = []                                  # (位置, 该处深度) —— 全部句号
    for k, ch in enumerate(scan):
        if ch == '"':
            depth, _asc = (depth - 1, False) if _asc else (depth + 1, True)
        elif ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        elif ch == '。':
            marks.append((k, depth))
    cut = -1
    if marks:
        _mind = min(d for _, d in marks)
        cut = next(k for k, d in marks if d == _mind)
    if cut >= 0:
        body = et[:cut + 1]
    else:
        # 全文确实无句号（141/6,429，源稿即写成无句号片段，中位 299 字、最长 822 字）：
        #   **直接返回全文，不补 `……`**。此处补省略号是假标注——它暗示「后面还有内容」，
        #   而真相是原文到此即止；收尾标点交给 `clean_body()` 按库内惯例补 `。`。
        d, last, _a2 = 0, 0, False
        for k, ch in enumerate(scan):
            if ch == '"':                       # 同前：ASCII `"` 同字符开闭
                d, _a2 = (d - 1, False) if _a2 else (d + 1, True)
            elif ch in _OPEN:
                d += 1
            elif ch in _CLOSE:
                d -= 1
            if d == 0:
                last = k
        body = scan[:last + 1].rstrip()
    return body


_SUBST_CACHE = {}


def substantive_len(s):
    """实质字符数（剥**纯引注**括号与裸页码后的「汉字＋数字＋字母」数）。

    判据唯一来源是 `guard_rewrite.substantive`（口径不复制、只薄封装）：本模块在函数内
    导入以避免与 guard_rewrite 形成模块级循环依赖（guard_rewrite 不 import 本模块）。
    缺件时退化为同口径正则，保证回退逻辑在单文件环境下仍可跑。
    """
    if 'f' not in _SUBST_CACHE:
        try:
            from guard_rewrite import substantive
            _SUBST_CACHE['f'] = substantive
        except ImportError:                                  # pragma: no cover
            _SUBST_CACHE['f'] = lambda s: len(re.sub(r'[^\u4e00-\u9fa5A-Za-z0-9]', '', s or ''))
    return _SUBST_CACHE['f'](s)


_LEAD_CITE = re.compile(r'^\s*（[^（）]{0,60}）\s*')
_CITE_MARK = re.compile(r'(?:PAGE|招股说明书|招股书|招|问\s*\d|一轮|二轮|落实函|反馈|注册稿|上会稿)'
                        r'\s*(?:PAGE|P)?\s*\d')


def _strip_lead_cites(s):
    """剥句首「纯引注括号」（按 `。` 切分时，前句尾部的引注会漂到后句开头）。

    只剥**含来源词＋页码**的括号组；括号里是实质内容（如「（含子公司）」）一律保留，
    否则会把正文削掉。剥后重判，直到句首不再是纯引注。
    """
    while True:
        m = _LEAD_CITE.match(s)
        if not m:
            return s
        inner = m.group(0).strip()[1:-1]
        if not _CITE_MARK.search(inner):
            return s
        s = s[m.end():]


def fallback_sentence(et, min_len=15, cap=240):
    """首句退化为空壳时，回退取实证行里**实质内容最多**的一句（2026-12-09 内置）。

    病灶（原以 `tasks/_rw_fix_20261114.py` 猴补丁兜底，未进包）：`first_sentence` 取
    「括号族深度为 0 的第一个 。」，字段以整段引文起头且引号开闭字符不匹配时深度恒 >0
    ⇒ 落到截断兜底，抽出的 body 只剩 `……` 之类（实质字符 0），整行被判 `empty_sentence`
    转待判（第 8 批实测 201 条）。
    处置：按 `。` 粗切实证行正文，取实质字符最多的一句；超 `cap` 字截断补省略号，
    否则剥尾部悬空标点补句号。返回 `''` 表示无可用候选（调用方保留原 body）。
    """
    cands = [_strip_lead_cites(s.strip()) for s in re.split(r'。', et or '')]
    cands = [s for s in cands if substantive_len(s) >= min_len]
    if not cands:
        return ''
    best = max(cands, key=substantive_len).strip()
    if len(best) > cap:
        return best[:cap] + '……'
    return best.rstrip('，；、：,;:') + '。'


def print_gate_rejects(rejected, per_group=3):
    """闸门拒收明细**按 reason 分栏**打印（2026-12-09 工具化，I-0240 裁定③）。

    原实现是「前 5 条流水」，成因混排且截断 ⇒ 每批都要人工反推「这条为什么被拦」，
    第 6 条起因直接不显形。分栏后同类并列、每栏附处置提示，栏内默认打前 `per_group`
    条并**显式报「同类另有 N 处」**（不静默丢条）；逐条全量走 `--json` 报告。
    reason 自带括注时按首个括号归栏，同一判据不被拆散。
    """
    _TIP = {
        'empty_sentence': '取句退化成空壳／占位符 → 改写实证行为完整句，并复核上方取句回退日志',
        'multi_target_same_sentence': '一句要灌多目标 → 拆行逐目标取句，或书面声明「双投／两处均贴」',
        'sentence_duplicated_beyond_plan': '计划外语料重复 → 删重复行或把该目标补进计划',
    }
    _by = collections.defaultdict(list)
    for _x in rejected:
        _by[re.split(r'[（(]', _x['reason'])[0]].append(_x)
    for _rsn, _xs in sorted(_by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        print('  ▸ %s ×%d —— %s' % (
            _rsn, len(_xs), _TIP.get(_rsn, '判据见 references/distill-methods.md')))
        for _x in _xs[:per_group]:
            print('     [拦] %s %s → %s ｜ %s'
                  % (_x['case'], _x['new'], '/'.join(_x['targets']), _x['emp'][:46]))
        if len(_xs) > per_group:
            print('     ……同类另有 %d 处（--json 取全量）' % (len(_xs) - per_group))


def sentence(seg):
    """本案实证首句：取「括号深度为 0 的第一个 。」；抽不到即抛错（**禁静默写占位**）。

    标签正则**容忍任意括号限定词与任意前缀**（2026-10-01 修 · D2②）：
      - `- **本案实证**：`            （标准）
      - `- **本案实证（注册稿）**：`   （稿别限定 —— I-0148 病灶）
      - `- **本案实证（AN0044）**：`   （案号限定）
      - `- **本案实证（森峰激光）**：` （案名限定）
      - `- **原文实证**：` / `- **多案实证**：` / `- **实证**：`（库内共 2,450＋260 处）
    原正则 `r'-\\s*\\*\\*本案实证\\*\\*\\s*[:：]'` 只认标准形态 ⇒ 其余一律 `et=''`
    ⇒ body 落 `……`、src 回退 `'本案产出文件'`，**在库写出 233 处空壳且门禁全绿**（I-0148）。
    """
    # 实证行三形态全收（2026-10-01 实测库内分布）：
    #   ① 加粗列表项  `- **本案实证**：` / `- **原文实证（注册稿）**：`   （1,916＋576 处）
    #   ② 纯文本列表项 `- 本案实证：`                                   （1,358＋468 处）
    #   ③ 无前缀行    `本案实证：`（江苏展芯等案产出件形态）              （少数）
    et = label_content(seg)
    # 2026-11-30 修（CRLF 文件把 `\r` 带进正文）：`read_text` 用 `newline=''` 保留原始行尾，
    #   `.split('\n')` 后每行尾留 `\r`；正则 `(.+)` 不吃 `\n` 但**吃 `\r`** ⇒ 实证句尾沾 CR，
    #   落库后写成「…。」⟨CR⟩…（来源）」把一行劈成两行。第 8 批实测 5 处（卷02／卷02-1／
    #   卷02-5／卷04-3／法律域卷01）。修：取句前先剥 `\r`。
    et = et.replace('\r', '')
    body = first_sentence(et)
    # 2026-12-09 内置（原 `tasks/_rw_fix_20261114.py` 猴补丁，未进包 ⇒ 每批靠外部脚本兜）：
    #   首句实质字符 <15 即判「退化空壳」（典型 `……`、裸占位符），回退取实证行实质最多句。
    #   判据走 guard_rewrite.substantive（同一把尺子），回退仅换 body、不动 src。
    if substantive_len(body) < 15:
        _fb = fallback_sentence(et)
        if _fb:
            print('   [取句回退] %s → %s' % (body[:16] or '（空）', _fb[:40]))
            body = _fb

    # 来源代号抽取（2026-10-01 修 · D5 假裸页码病灶）：
    #   原实现 `（[^（）]{0,40}?(?:PAGE|P)\s*\d+…）` 取**第一个**命中 ⇒ 会被正文中的
    #   `（基于 FP16）` 抢走（`FP16` 里含 `P16`，被当成 `P 16`）⇒ 落成来源代号 `基于 FP16`，
    #   既污染 src，又让第 24 项把该行判成「裸页码」（新增 47 处假差）。
    #   修：① 取**最后一个**命中（来源标注惯例在句末，取尾部最符合）；② 命中须以
    #   **来源词打头**（招/问1/问2/PAGE/P/一轮问询/二轮问询 等），排除 `FP16` 这类技术串。
    _CITE = re.compile(r'（[^（）]{0,50}?（?[^（）]{0,20}?）?[^（）]{0,50}?）')
    src = []
    for _c in re.findall(r'（[^（）]{0,60}）', et):
        _inner = _c[1:-1]
        if re.match(r'\s*(?:PAGE|P|招股书|招|问1|问2|问\s*1|问\s*2|一轮问询|二轮问询|落实函|意见落实函|第\s*\d+\s*轮)'
                    r'\s*[^\u4e00-\u9fff]{0,3}\s*\d', _inner) or \
                re.search(r'(?:PAGE|招|问\d|一轮问询|二轮问询|落实函)\s*P?\s*\d', _inner):
            src.append(_c)
    if not src:
        # 2026-10-01 修（二轮复核 III · Fix C）：
        #   ① `P?` 不认多字母 `PAGE` ⇒ `一轮问询 PAGE 46` 整串读不到、只剩裸 `PAGE 46`
        #      （长括号超 60 字时 paren 分支够不到）。改 `(?:PAGE|P)?`。
        #   ② 补 `第N轮(回复|问询)?`（案例层实存 `第1轮回复 P8`／`第 2 轮 P 22`）——
        #      paren 分支的 `[^\u4e00-\u9fff]{0,3}` 跨不过中文「回复」，故回退串一并补上。
        #   ③ 加固（2026-10-01 复核 IV）：`第N轮` 分支的 `(?:PAGE|P)` **必选**——否则散文
        #      `第 1 轮 3,000 万元` 会被拼成伪 src `问1 3`（旧回退串不含 `第N轮`，属本次新增风险）。
        src = re.findall(r'(?:(?:PAGE|招|问\d|一轮问询|二轮问询|落实函)\s*(?:PAGE|P)?\s*\d+(?:[-–、]\d+)?'
                         r'|第\s*\d+\s*轮(?:回复|问询)?\s*(?:PAGE|P)\s*\d+(?:[-–、]\d+)?)', et)
    src = re.sub(r'[（）]', '', src[-1]) if src else '本案产出文件'
    # 2026-11-30 补（内联载体优先 · PL/S 族回写）：体例向/招股书向条目的实证惯用**内联语序**
    #   `招 P 19「…」；招 P 29「…」`（载体在句前），而尾部标注体例是「正文＋（载体 P n）」。
    #   上面按「取最后一个括注」的规则在混合体里会抓到后文页码 ⇒ 首句与来源不对应
    #   （实测鼎佳 15 条 PL/S 行中 9 条张冠李戴）。判据：**实证正文以载体词＋页码起首** ⇒
    #   首句的来源就是该载体，直接以它为准；非此形态者一律维持原抽取，零影响。
    _m0 = re.match(r'\s*((?:招股说明书|招股书|招|问\s*\d|一轮问询|二轮问询|落实函|反馈|注册稿|上会稿))'
                   r'\s*(?:PAGE|P)\s*(\d+(?:\s*[-–、]\s*\d+)*)', et)
    if _m0:
        src = '%s P %s' % (re.sub(r'招股说明书|招股书', '招', _m0.group(1)), _m0.group(2))
    if src == '本案产出文件':
        # 2026-11-30 补（第 8 批实测 12 条）：源稿把定位写在**标签括注**里
        #   （`- **本案实证**（招 P 22、招 P 91-92、招 P 109）：` ＋ 正文 ①②③），正文不再重复引注。
        #   原实现整条丢进待判。取标签括注的**第一个页码**——与正文 ①②③ 同序，首句即对应首处定位。
        _lp = re.search(r'(?:本案|原文|多案|实证)\*{0,2}（([^（）\n]{0,80})）', seg)
        if _lp:
            _lc = re.findall(r'(?:PAGE|招股说明书|招股书|招|问\s*\d|一轮问询|二轮问询|落实函'
                             r'|第\s*\d+\s*轮)\s*(?:PAGE|P)?\s*\d+(?:[-–、]\d+)?', _lp.group(1))
            if _lc:
                src = _lc[0]
    # 来源归一 ＋ 无代号禁静默（2026-10-01 · A 案批 S7 回归修复）：
    #   源举证句若用中文来源名＋PAGE（「招股书 PAGE 50」），直落库即触发第 19 项
    #   条目契约（30 处）＋ 第 24 项裸页码（+29）——同源。此处统一归一为简称。
    #   归一后仍无来源代号（如裸「（PAGE 215）」）⇒ 抛错入待判，**禁写无代号引注**。
    if src != '本案产出文件':
        # 轮次前缀换问N（2026-10-01 二轮 · 契约第 19 项「轮次前缀未换『问N P』」）：`第N轮回复`→`问N`。
        src = re.sub(r'第\s*(\d+)\s*轮(回复|问询|回复意见)?', r'问\1', src)
        src = re.sub(r'招股说明书|招股书', '招', src)
        src = re.sub(r'审核问询回复|问询回复', '问1', src)
        src = re.sub(r'PAGE', 'P', src)
        src = re.sub(r'\s+', ' ', src).strip()
        # 白名单与抽取端（L204/209）口径对齐：`第 N 轮` 亦为合法代号（补 2026-10-01 复核 I）。
        # 2026-10-24 修（I-0216）：「落实函」漏在白名单外，但 `_generated/来源代号映射.json`
        #   的 aliases 里**有** `落实函`（＝意见落实函／审核中心意见落实函）。两处口径不一致 ⇒
        #   凡以「（落实函 P x）」引注的实证行一律抛 emp_missing，整批写不进库。
        #   本批实证：保伦股份 F-AN0001-05／-14 两条待判，其余 238 条正常——正因该案是本批唯一
        #   有落实函的案子。修法：白名单与别名表**对齐**（`落实函` 作子串亦覆盖「意见落实函」）。
        #   与第 24 项裸页码判据同源：该项以别名表为准，故此处以别名表为准即两处自洽。
                # 2026-11-07 修（承 I-0216 同族）：原白名单为 问\s*[12]，只认第 1/2 轮；
                #   第 3/4 轮引注（问3 P 33、问4 P 159）因不匹配而抛 src_no_code 转人工待判。
                #   但 来源代号映射.json 的合法代号本就含 问3，两处口径不一致，与 I-0216
                #   「落实函漏在白名单外」完全同型。修法：[12] 改为 \d，与别名表、抽取端口径对齐。
                #   本批实证：巍特环境 F-AN0159-07/-08、爱舍伦 I-AN0156-13、科马材料 F-AN0158-13 共 4 条误判。
        _CODE = r'招|问\s*\d|一轮|二轮|第\s*\d+\s*轮|注册稿|上会稿|反馈|路演|落实函'
        if not re.search(_CODE, src):
            # 「页码在前＋来源在尾括号」体例（如 `PAGE 300（问1）`）：抽取端只认来源词打头，
            #   此处按 src 的页码回读同行紧随括号内的来源词，拼成 `问1 P 300`（补 2026-10-01 复核 II）。
            _pg = re.search(r'P\s*(\d+(?:[-–、]\d+)*)', src)
            if _pg:
                _m2 = re.search(r'(?:PAGE|P)\s*' + re.escape(_pg.group(1)) +
                                r'\s*（\s*(招股说明书|招股书|审核问询回复|问询回复|一轮问询|二轮问询|落实函'
                                r'|第\s*\d+\s*轮|招|问\s*[12])\s*）', et)
                if _m2:
                    _code = re.sub(r'招股说明书|招股书', '招', _m2.group(1))
                    _code = re.sub(r'审核问询回复|问询回复', '问1', _code)
                    src = '%s %s' % (_code.strip(), src)
        if not re.search(_CODE, src):
            # 2026-11-30 补（第 8 批 46 条 src_no_code 实测）：源稿把载体写在**正文内联**、不在括号里——
            #   `招股书 PAGE 50、44 列示 3 名国有股东…`（安达股份）／`第 1 轮回复 PAGE 438-439 与
            #   第 2 轮回复 PAGE 145-146：…`（安达股份）／`招·**注册稿** PAGE 8（…`（宇特光电）。
            #   抽取端只扫括号，`_pg` 回读只认「页码在前＋来源在尾括号」体例 ⇒ 两条都够不到，整行抛错。
            #   兜底：按行内「载体词紧接 PAGE/P 数字」（中间只容 `*·` 与空格 ≤4 字）取**最后一处**
            #   （与尾部标注意例一致），再按 `来源代号映射.json` 别名表归一为契约简称。
            #   只在「当前已判无代号」分支内生效 ⇒ 对既有可执行条目零影响。
            _INL = re.findall(
                r'(招股说明书|招股书|招(?=\s*(?:PAGE|P)\s*\d)|注册稿|上会稿|申报稿|发行稿'
                r'|审核问询回复|问询回复'
                r'|一轮问询|二轮问询|落实函|反馈回复|第\s*\d+\s*轮(?:回复|问询)?)'
                r'[\s*·]{0,4}(?:PAGE|P)\s*(\d+(?:\s*[-–、]\s*\d+)*)', et)
            if _INL:
                # 2026-11-30 修（内联载体取**首个**而非末个）：内联体的语序是「载体＋页码＋正文」，
                #   与尾部标注「正文＋（载体 P 页码）」相反 ⇒ 取末个会把首句的来源写成后文的页码。
                #   实证：鼎佳 PL-010326 首句出自「招 P 19」，末个载体是「招 P 29」⇒ 落库即张冠李戴。
                #   本路径只在「已判无代号」时进入（存量 46 条已写盘，幂等跳过），改取首个不回溯。
                _c, _n = _INL[0]
                _c = re.sub(r'第\s*(\d+)\s*轮(?:回复|问询)?', r'问\1', _c)
                _c = re.sub(r'审核问询回复|问询回复|一轮问询', '问1', _c)
                _c = re.sub(r'二轮问询', '问2', _c)
                _c = re.sub(r'招股说明书|招股书', '招', _c)
                _c = re.sub(r'^(注册稿|上会稿|申报稿|发行稿)$', r'招·\1', _c)
                src = '%s P %s' % (_c.strip(), re.sub(r'\s+', '', _n))
        if not re.search(_CODE, src):
            raise ValueError('src_no_code：来源缺代号（禁写无代号引注）：%s' % src)
        # 正文位同源归一（2026-10-01 二轮 · Fix B）：追加行的**正文**同样会带中文来源名
        #   （`招股书 PAGE 300`），直落库触发同一门禁。只碰「来源词＋PAGE＋数字」引注形态：
        #   已合规串（`招 P 22`／`问1 P 16`）不含 `招股书`／`PAGE` ⇒ 一字不动；散文「招股书披露…」无 PAGE ⇒ 不动。
        #   加固（2026-10-01 复核 IV）：`PAGE` 后加 `(?=\d)`，防 `招股书 PAGE 索引` 这类非引注散文被误改。
        body = re.sub(r'(招股说明书|招股书)\s*PAGE\s*(?=\d)', '招 P ', body)
        body = re.sub(r'(审核问询回复|问询回复)\s*PAGE\s*(?=\d)', '问1 P ', body)
        body = re.sub(r'第\s*(\d+)\s*轮(回复|问询)?\s*PAGE\s*(?=\d)', r'问\1 P ', body)
        # 2026-11-30 补两式（第 8 批实测触发第 19 项条目契约 4 处）：
        #   ① `注册稿 PAGE 31` —— 白名单外，须归一为契约简称 `招·注册稿 P 31`；
        #   ② `招股书 P96`（来源词＋P 直接接数字，无 PAGE）—— 原三条只认 `PAGE`，漏此式。
        body = re.sub(r'注册稿\s*PAGE\s*(?=\d)', '招·注册稿 P ', body)
        body = re.sub(r'(招股说明书|招股书)\s*(?=P\s*\d)', '招 ', body)
        # 2026-11-30 补：来源简称叠加（`招股书招·注册稿`／`招·招·注册稿`）与「落实 PAGE」归一，
        #   首例来自老案源码，落库后触发第 19 项「来源简称叠加（写入损坏）」。
        body = re.sub(r'招股书(?=招·)', '', body)
        body = re.sub(r'招·招·', '招·', body)
        body = re.sub(r'(落实函?|反馈意见?)\s*PAGE\s*(?=\d)', r'\1 P ', body)
        _dc = re.match(r'(招·[\u4e00-\u9fff]+|招|问\s*\d|落实函|反馈|上会)', src)
        body = qualify_cites(body, _dc.group(1).replace(' ', '') if _dc else None)
    if body.strip() in ('……', '') or src == '本案产出文件':
        raise ValueError('emp_missing：抽出正文/来源为空（禁写占位）')
    return body, src


def unclosed(line):
    """截断特征判据：**行末括号深度 > 0**（＝某处 `（` 未闭合，实为硬截断）。

    不用「开闭数量不等」——合法嵌套 `（（一）（二））` 与引文中的孤立 `）`（如「1）中大型 PLC」）
    都会造成数量不等，但**深度归零/为负**，属正常文本（2026-09-22 实证：粗判据误报 1 行）。
    """
    depth = 0
    for ch in line:
        if ch == '（':
            depth += 1
        elif ch == '）':
            depth -= 1
    return depth > 0


def plans(root):
    out = []
    for mp in sorted(glob.glob(os.path.join(root, 'cases', '*', '共通点映射_*_*.md'))):
        case_dir = os.path.dirname(mp)
        name = os.path.basename(case_dir).split('_')[1] if '_' in os.path.basename(case_dir) else ''
        t = read_text(mp)
        if '一、回写清单' not in t:
            continue
        sec = t.split('一、回写清单')[1].split('## 二、')[0]
        for ln in sec.split('\n'):
            # 2026-11-12 修（I-0235 配套）：补第 4 组「说明」列 —— 闸门 `guard_rewrite.py`
            #   需读该列判断该行是否**书面声明许双投**（`双投`／`两处均贴`／`双条目`／
            #   `准许多投`）。缺此字段时多目标行一律被硬拦，无法区分「有意双投」与「盲投」。
            # 2026-11-30 修（说明列恒读空）：原第 4 组用 `([^|]*?)` **惰性**量词，尾部 `\s*\|?`
            #   可以匹配空 ⇒ 正则引擎永远取最短的组 4＝空串。实测 **全部映射表的「说明」列都读成空**
            #   （`note 非空 0/186`），连带 `guard_rewrite` 的「双投」书面声明判据永久失效——
            #   这就是 91 组多目标无一能声明双投、只能整组转待判的底因。
            #   修：组 4 改**贪婪**，尾部限界去掉（多余列由后续 `[^|]` 自然截断，不参与解析）。
            m = re.match(r'^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*(高|中高)\s*\|\s*([^|]*)', ln)
            if not m or '---' in m.group(1) or m.group(1).strip() in ('新案条目', '新案条目 '):
                continue
            nt, field, grade = m.group(1).strip(), m.group(2).strip(), m.group(3)
            note = (m.group(4) or '').strip()
            # 源编号闸（2026-10-01 扩域 · A 案批第一子批暴露）：原 `^([FLI]-AN\d{4}-\d{2})`
            #   只认 F/L/I 三域案例层编号 ⇒ **体例域源条目（`PL-AN0053-08`／`S-AN0053-04`）
            #   即使入表也被静默丢弃**（22 条体例 R1/R2 无法入库）。
            #   改为 `[A-Z]{1,2}` 并可选字母位（兼容案例层范式 `W-AN0020-A05` 形态）。
            #   2026-10-02 审计再修：字母位原写死 `[A-D]` ⇒ 与规范 §2.2「类 = A-D 句法族／
            #   **F-L-I 业务域**」不一致（全库实测 F322／I288／L305 处，占三类字母近半）
            #   ⇒ `W-AN0080-F01`／`-I03`／`-L10` 全被拒。放宽为 `[A-DFIL]`。
            # 2026-11-30 补（下批必修第 10 项 · PL/S 源条目整族不可执行）：源编号闸只认
            #   `域-AN…`（案例层），而**体例向/招股书向条目**是主库形态 `PL-010326`／`S-010288`
            #   ⇒ 映射表里 15 行（鼎佳精密全部 PL/S 行）永远进不了计划。实测全库仅此 15 行，
            #   属该族唯一的存量，补上不致批量改库。
            nc = re.match(r'^((?:[A-Z]{1,2}-AN\d{4}-[A-DFIL]?\d{2})|(?:(?:PL|WL|S)-\d{2}\d{4}))', nt)
            # 目标编号闸（2026-10-01 修 · D2①）：原 `r'\b([FLIWS]{1,2}-\d{2}\d{4})\b'` 有两处失效 ——
            #   ① `I-CL04-06`（CL 为字母）不匹配 ⇒ 第二批 11 条 I-CL 目标未被识别、只能手工回写（R-0066）；
            #   ② `\b` 在 `PL-010097` 的 `-01` 前不成立 ⇒ PL/S 形态同险。
            # 改为**显式枚举前缀 + 只禁左侧字母数字**：既保全 `PL-`/`WL-` 双字母前缀，
            # 又阻止 `L-010097` 从中截断，且支持从「见 PL-010097 条」等句中提取。
            # 2026-11-01 修（对账暴露）：原 `re.search` **只取首个目标编号** ⇒ 映射表一行写
            #   「F-110002／F-110003」这类多目标时，**第二个及以后目标静默不写**。
            #   本批实测 2 行多目标，漏写 1 条（悦龙×F-110003，案次级对账 182 对 vs 181 对查出）。
            #   改为 `findall` 全量展开，一条目对应多个目标时逐目标各记一行。
            tcs = re.findall(r'(?<![A-Za-z0-9])(?:PL-\d{2}\d{4}|WL-\d{2}\d{4}|S-\d{2}\d{4}'
                             r'|F-\d{2}\d{4}|L-\d{2}\d{4}|I-\d{2}\d{4}'
                             r'|I-CL\d{2}-\d{2}|W-AN\d{4}-[A-DFIL]\d{2})', field)
            if not (nc and tcs):
                continue
            for _t in dict.fromkeys(tcs):          # 去重保序
                out.append({'case': name, 'dir': case_dir, 'new': nc.group(1),
                            'target': _t, 'grade': grade, 'note': note})
    return out


def multiplicity_report(root):
    """S6a 合行（1:N）盘点与展开对账（2026-12-07 · I-0259 建议①）。

    为什么需要：2026-12-05 瑞华技术一案里，映射表第 26 行是**一行三源对三目标**，
    回写器按 1:1 抽句后一句灌三目标 ⇒ 被闸门整组拦下 ⇒ 三条全未落库，而结项证据是
    「回写 324 条、待判 0、门禁 5/5」——**两侧都不显形**（见 I-0259）。根因是
    「合行组数×目标数」这一层从来没有被显式报出来，漏没漏只能靠人翻映射表。

    本函数把该层变成可读数，并对「展开后计划行数 == Σ目标数」做恒等断言
    （`plans()` 用 `findall` 逐目标展开、`dict.fromkeys` 去重，两值必须相等；
    不相等说明展开逻辑被人改坏——2026-11-01 前就是 `search` 只取首个目标，
    第二个及以后目标静默不写）。
    """
    ps = plans(root)
    groups = collections.defaultdict(set)
    for r in ps:
        groups[(os.path.basename(r['dir']), r['new'])].add(r['target'])
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    expect = sum(len(v) for v in groups.values())
    return {
        'plans': len(ps),                                  # 展开后的计划行数
        'groups': len(groups),                             # 映射组（案×新案条目）
        'multi_groups': len(multi),                        # 其中多目标（合行/双挂）组数
        'multi_targets': sum(len(v) for v in multi.values()),
        'expect': expect,                                  # Σ每组目标数
        'multi_detail': [(k[0], k[1], sorted(v)) for k, v in sorted(multi.items())],
    }


def _block_at(lines, i):
    """取第 i 行（0-based）起的条目块：到下一个 `#` 开头行为止。"""
    j = i + 1
    while j < len(lines) and not lines[j].startswith('#'):
        j += 1
    return '\n'.join(lines[i:j])


def target_self_verify(root, status, emp_of, apply_):
    """目标级落库自证（2026-12-07 · I-0259 建议①）。

    设计前提：**「写入 N 条」只证明写了行，不证明每个目标都拿到本批该有的内容。**
    本函数要求每个计划目标都有明确结局，且「声明已写」的目标必须能读回本次抽出的句子：

    | 结局 | 判据 | 处理 |
    |---|---|---|
    | `written` / `replaced` | 写后重建索引，目标块内可检出 `emp`（去空白去载体前缀归一） | 读不回 ⇒ **自证失败** |
    | `existed` | 幂等判定已命中（块内本就有同句） | 视为已落，不重复核 |
    | `dup` / `pend` / `skip_rule` | 已进同义待判／待人工判定／裁定不投 | **明示未落**，须在结项时逐条对账 |
    | （无记录） | 计划里有、结局表里没有 | **静默缺失** ⇒ rc=1 |

    返回 `(stats, bad)`；`bad` 非空即自证不通过。
    """
    stats = collections.Counter(v for v in status.values())
    stats['planned'] = len(status) + 0
    unresolved = sorted(k for k, v in status.items() if v in ('dup', 'pend', 'skip_rule'))
    silent = sorted(k for k, v in status.items() if v not in
                    ('written', 'existed', 'replaced', 'dup', 'pend', 'skip_rule'))
    bad = []
    if apply_:
        idx = build_index(target_files(root))
        for key, tag in sorted(status.items()):
            if tag not in ('written', 'replaced'):
                continue
            emp = emp_of.get(key)
            hits = idx.get(key[2]) or []
            if not emp or not hits:
                bad.append((key, 'target_or_emp_missing'))
                continue
            p, i = hits[0]
            if _norm_emp(emp) not in _norm_emp(_block_at(read_text(p).split('\n'), i)):
                bad.append((key, 'written_but_not_readable'))
    print('[目标级自证%s] 计划 %d 个目标：已落 %d ／ 已在库 %d ／ 截断替换 %d ／ '
          '明示未落 %d（同义待判 %d・待判定 %d・裁定不投 %d）｜ 静默缺失 %d'
          % ('' if apply_ else '·dry-run', len(status), stats['written'], stats['existed'],
             stats['replaced'], len(unresolved), stats['dup'], stats['pend'],
             stats['skip_rule'], len(silent)))
    if unresolved:
        print('   ↳ 明示未落的 %d 个目标（结项证据必须逐条交代，不得只报「写入 N 条」）：'
              % len(unresolved))
        for k in unresolved[:15]:
            print('      [%s] %s %s → %s' % (status[k], k[0], k[1], k[2]))
        if len(unresolved) > 15:
            print('      … 另 %d 个（清单见 state/回写自证_*.json）' % (len(unresolved) - 15))
    if silent:
        print('   ✗ 静默缺失 %d 个（计划里有、结局表里没有 ⇒ 逻辑漏记，须修脚本）：' % len(silent))
        for k in silent[:10]:
            print('      %s %s → %s' % (k[0], k[1], k[2]))
        bad.extend([(k, 'no_verdict') for k in silent])
        for k in silent:
            status[k] = 'silent'
    if bad and apply_:
        print('   ✗ 落库自证失败 %d 处（声明已写但读不回 / 目标或证据缺失）：' % len(bad))
        for k, why in bad[:10]:
            print('      %s %s → %s ｜ %s' % (k[0], k[1], k[2], why))
    return dict(stats), bad, unresolved


_CARRIER_PREFIX = re.compile(r'(?:问\s*\d|第\s*\d+\s*轮(?:回复|问询)?|招·[\u4e00-\u9fff]{1,4}|招|落实函|反馈意见|反馈|上会)\s*P?\s*(?=\d)')

# 尾部「载体＋页码」引注（2026-11-30 立）：`（招 P 16、42、43）`／`（问1 P 18）`／`（招 P 88—89）。`
#   命中即认定 emp 自带来源，回写时不再追加 `（<来源>）`，避免 `（X）。（X）` 式重复。
#   2026-12-01 修：原判据只认 `P\s*\d`，`（招 PAGE 64）` 这种长写法识别不出 ⇒ 判「无来源」⇒
#   追加 `（招 P 64）` ⇒ 尾部 `（招 PAGE 64）。（招 P 64）`。存量实测 10 行。与 `FP16`／
#   `P1071176` 同一族错：**按字面匹配、不按语义归一**。此处补 `PAGE` 长写法。
_CITE_TAIL = re.compile(r'（[^（）]{1,60}?(?:(?:PAGE|P)\s*\d|\d\s*[-–—]\s*\d)[^（）]{0,40}）[。]?\s*$')


def _norm_emp(s):
    """幂等比较用的归一：去空白 ＋ `PAGE`→`P` ＋ 去载体前缀（`问1 P 182` ⇒ `182`）。

    2026-11-30 立：`qualify_cites()` 会给裸页码补载体前缀，同一句在补丁前后抽出的 `emp`
    必然不同（库内 `（P182-P184）` vs 本次 `（问1 P 182-问1 P 184）`），逐字比较即判「未写过」。
    两侧同法归一后，引注体例差异不再影响「是否已入库」的判定；**只用于比较，不用于写入**。
    实测 24 条待写中 22 条属此类假阴性（库内早已有同句、仅尾部引注不同），修后仅剩 2 条真新增。
    """
    s = re.sub(r'\s+', '', s)
    s = s.replace('PAGE', 'P')
    for _ in range(3):                      # 叠置载体（`第1轮回复 问1 P 182`）须多轮才剥净
        t = _CARRIER_PREFIX.sub('', s)
        if t == s:
            break
        s = t
    s = re.sub(r'P(?=\d)', '', s)
    return s


# 块内实证行（用于二级判定「同义不同句」）：两种落库形态都认
_EV_LINE = re.compile(r'^(?:- \*\*(?P<n1>[^*]{1,40}?)实证\*\*：'
                      r'|> \*\*适用场景扩展 \d{4}-\d{2}-\d{2}（(?P<n2>[^*]{1,40}?)）\*\*：)'
                      r'(?P<rest>.*)$')

# 同义判定的近似阈值（必修 14）：首 30 字或标题近似达此值即视为疑同句
_DUP_TH = 0.80

# 截断残行替换开关（必修 19）：默认**关闭**。开启后，若块内已有同案的**截断副本**
#   （实证句以 `……` 收尾、且是本条整句的前缀），则**就地把该行换成整句**，而非新增。
#   语义覆盖既有实证属高危动作，只在明确知道「库里是截断版」时用 `--replace-trunc` 显式开启。
REPLACE_TRUNC = False


def _head30(s):
    return re.sub(r'\s+', '', s)[:30]


def _find_near_dup(block, case_name, title, emp):
    """二级幂等判定：块内已有**同案**实证行，且标题或实证首 30 字近似 ⇒ 返回该行。

    逐字判据（`_norm_emp`）抓不到「同一事实、措辞不同」的重复：库内实测积 161 行
    （2026-11-30 清理，见 `state/同义重复清理_20261130.md`）。本函数只**报**不判：
    同案同目标也可能并存**不同事实**（如「持股比例」与「一致行动人」），
    故命中者不写盘、转人工，禁自动删并。
    """
    import difflib
    t_new, e_new = _head30(title), _head30(emp)
    for ln in block.split('\n'):
        m = _EV_LINE.match(ln.strip())
        if not m:
            continue
        seen = (m.group('n1') or m.group('n2') or '').strip()
        if seen != case_name:
            continue
        rest = m.group('rest')
        if ' —— ' in rest:
            t_old, e_old = rest.split(' —— ', 1)
        else:
            t_old, e_old = rest, ''
        rt = difflib.SequenceMatcher(None, _head30(t_old), t_new).ratio()
        re_ = difflib.SequenceMatcher(None, _head30(e_old), e_new).ratio()
        if max(rt, re_) >= _DUP_TH:
            return ln.strip()
    return None


def _trunc_stem(s):
    """实证句的「去引注、去空白、去尾省略号与句号」主干，用于判前缀关系。"""
    s = _CITE_TAIL.sub('', s or '').strip().rstrip('。').rstrip()
    s = re.sub(r'\s+', '', s)
    return s.rstrip('…')


def _trunc_pages(s):
    return set(re.findall(r'\d+', s or ''))


def _replace_trunc_target(lines, lo, hi, dup_text, new_emp, new_line=''):
    """判「既有行是本条实证的**截断版**」：命中则返回其行下标，否则 None。

    仅用于 `--replace-trunc` 显式模式。四条硬门（缺一不动）：
      ① 既有行实证句以 `……` 收尾（截断标记）；
      ② 去引注归一后，**既有句是新句的严格前缀**（允许相同——那说明旧行多挂了个假省略号）；
      ③ **引注不得改变**（只补句子，不换出处）：旧行尾引注须与新行尾引注一致；
      ④ 区块内命中唯一。
    """
    idxs = [k for k in range(lo, hi) if lines[k].strip() == dup_text]
    if len(idxs) != 1:
        return None
    k = idxs[0]
    m = _EV_LINE.match(lines[k].strip())
    if not m:
        return None
    rest = m.group('rest')
    if ' —— ' not in rest:
        return None
    old = rest.split(' —— ', 1)[1]
    old_body = _CITE_TAIL.sub('', old).strip().rstrip('。').rstrip()
    # 截断的两种形态：① 带 `……` 标记；② 句中即断（句尾无句末标点）。
    #   ② 必是「严格前缀」才成立——完整句不可能成为另一句的前缀。
    _ends_clean = bool(old_body) and old_body[-1] in '。！？…”」』'
    if not old_body.endswith('……') and _ends_clean:
        return None
    stem, new = _trunc_stem(old_body), _trunc_stem(new_emp)
    if not stem or not new.startswith(stem):
        return None
    # 引注门：比「旧行尾引注」与「将要写出的新行尾引注」**文本**，不是比页码集合。
    #   新句末尾常无引注，回写器会照样追加 `（src）`——与旧行同一出处，属只补句子；
    #   真正要拦的是换了出处（旧 `问2 P 41 至问2 P 44` vs 新 `问1 P 276`）。
    _TAILP = re.compile(r'（[^（）]*）[。]?\s*$')
    _o, _n = _TAILP.search(old), _TAILP.search(new_line or '')
    if _o and _n:
        _norm = lambda x: re.sub(r'\s+', '', x).replace('PAGE', 'P')
        if _norm(_o.group(0)) != _norm(_n.group(0)):
            return None
    return k


def _append_ledger(path, rows):
    """追加写盘台账（CSV · utf-8-sig，Excel 直开）。
    台账是**追加**的：每次 `--apply` 追加本次实际写入行，靠 `run`（时间戳）分组。
    纪律：台账只记「已写盘」行，不记幂等跳过／待判——它的用途是**回答本批写了什么、
    写到哪一卷哪一行**，不是全量计划表（计划表＝映射表，见 `plans()`）。
    """
    import csv
    head = ['run', 'case', 'new', 'target', 'grade', 'date', 'volume', 'line']
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    with io.open(path, 'a', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=head)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, '') for k in head})


def do_rewrite(root, apply_, overrides=None, ledger_path=None):
    files = target_files(root)
    idx = build_index(files)
    # === S6a 合行盘点（2026-12-07 · I-0259 建议①）===
    #   合行/双挂组数与目标数必须先报出来：2026-12-05 瑞华一行三源对三目标被闸门整组
    #   拦下、三条全未落库，而「待判 0＋门禁 5/5」两侧都看不见——缺的就是这一层读数。
    _mr = multiplicity_report(root)
    print('S6a 合行盘点：映射组 %d（多目标 %d 组、承载 %d 个目标）｜展开计划 %d 条 ｜ 展开对账 %s'
          % (_mr['groups'], _mr['multi_groups'], _mr['multi_targets'], _mr['plans'],
             'PASS（Σ目标数＝计划行数）' if _mr['expect'] == _mr['plans']
             else 'FAIL（Σ目标数 %d ≠ 计划行数 %d，展开逻辑被改坏）' % (_mr['expect'], _mr['plans'])))
    for _c, _n, _ts in _mr['multi_detail'][:8]:
        print('   [合行] %s %s → %s' % (_c, _n, '／'.join(_ts)))
    if len(_mr['multi_detail']) > 8:
        print('   … 另 %d 组' % (len(_mr['multi_detail']) - 8))
    rows, pend = [], []
    # 目标结局表（2026-12-07 · I-0259）：每个计划目标必须落到一个明确结局，
    #   否则「写入 N 条」永远无法证明「该写的都写了」。
    status, emp_of = {}, {}
    skipped_by_rule = 0
    # 逐目标取句裁定表（2026-11-30 补 · 多目标唯一的合规出口）：
    #   一句多目标被判据 A 拦下后，两种合法解——① 声明双投（映射表「说明」列）② **逐目标分别取句**。
    #   ② 原先无落地通道（须手改源稿或手改库），实测卡住 91 组。此处读 `--overrides` JSON：
    #     `[{"case":"九目化学","new":"I-AN0077-09","target":"I-110002","emp":"<该目标对应分段>","src":"问1 P 20"}]`
    #   命中即**以裁定句替换**同组共用的首句；未命中的目标仍走原句 ⇒ 同组句子不再相同，判据 A 自然放行。
    #   纪律：裁定表只由「逐目标取句」工具生成 + 人工复核后写入，禁手填无出处句。
    _OVR = {}
    for _o in (overrides or []):
        _OVR[(_o['case'], _o['new'], _o['target'])] = _o
    for r in plans(root):
        _key = (r['case'], r['new'], r['target'])
        title, seg = entry_text(r['dir'], r['new'])
        if not title:
            pend.append((r['case'], r['new'], 'source_missing'))
            status[_key] = 'pend'
            continue
        # 裁定「不投」须在建索引**之前**判：目标编号在库内不存在（`target_not_in_library`）时，
        #   原实现先判索引命中、走不到裁定表 ⇒ 已裁定不投的行仍留在待判里。
        if (_OVR.get((r['case'], r['new'], r['target'])) or {}).get('skip'):
            skipped_by_rule += 1
            status[_key] = 'skip_rule'
            continue
        # 唯一匹配门（2026-09-26 · 属「**定点定位类**」前置门）
        #   **恰好 1 处命中才改；0 处／多处一律转人工判定。**
        #   原实现直接取 `idx[r['target']][0]` ⇒ 同编号在库内多处出现时**静默选第一个**写入
        #   （多解越权；与「招·招·注册稿」84 处误伤同族：**在无唯一确定性时动手**）。
        #   注意：本门**只适用于「按编号定位唯一位置」的脚本**；批量改名类（normalize_case_names
        #   ／fix_volume_case_by_segment）**本来就要改多处同串**，套用本门会改坏 —— 见
        #   `references/govern/fix-tools.md`「唯一匹配门」节的**分类前置门**表。
        _hits = idx.get(r['target'], [])
        if not _hits:
            pend.append((r['case'], r['new'], 'target_not_in_library:' + r['target']))
            status[_key] = 'pend'
            continue
        if len(_hits) != 1:
            pend.append((r['case'], r['new'],
                         'target_ambiguous:%s x%d（多处命中，须人工定目标）' % (r['target'], len(_hits))))
            status[_key] = 'pend'
            continue
        # 裁定优先于自动取句（2026-11-30 修）：原实现先跑 `sentence()` 再查裁定表，
        #   而「回原文核载体」类裁定的对象恰恰是 `sentence()` **抛错**的那些行
        #   （`src_no_code`）⇒ 裁定永远轮不到执行，49 条核出的载体一条也落不了地。
        _ov = _OVR.get((r['case'], r['new'], r['target']))
        if _ov and _ov.get('skip'):
            # 裁定「不投」：映射表把一条证据挂到 2 个目标，其中次目标（表内标「强化/扩展」）
            #   经判定未被该证据覆盖 ⇒ 本次不写。依据 `references/distill-methods.md`
            #   「主题不贴宁可不写——错挂比不回写更严重」。**记录在裁定表里，不是静默丢弃。**
            skipped_by_rule += 1
            status[_key] = 'skip_rule'
            continue
        if _ov:
            body, src = _ov['emp'].strip(), _ov['src'].strip()
            if not body or not src:
                pend.append((r['case'], r['new'], 'override_empty:%s' % r['target']))
                status[_key] = 'pend'
                continue
        else:
            try:
                body, src = sentence(seg)
            except ValueError as e:
                # 禁静默降级（2026-10-01）：抽不到正文即入待判清单，**绝不写占位符**。
                pend.append((r['case'], r['new'], str(e)))
                status[_key] = 'pend'
                continue
        r.update({'title': title, 'emp': body, 'src': src,
                  'file': _hits[0][0], 'line': _hits[0][1]})
        emp_of[_key] = body
        rows.append(r)
    # === 回写闸门（2026-11-12 · I-0235 代码级落地）===
    #   病灶就在本函数上游：`plans()` 自 2026-11-01 起用 `findall` 展开多目标（修「第二个目标
    #   静默不写」），但**每个目标取的都是同一个 `r['new']` 的同一个 `seg`** ⇒ 抽出的 `emp`
    #   完全相同 ⇒ 同一句被写进该行全部目标条目。这正是 2026-11-12 清账中 27 组「一句灌多
    #   条目」＋19 行张冠李戴的机制来源（当时由临时脚本触发，本脚本同构）。
    #   闸门按 `(案, 新案条目, 句)` 分组：目标 ≥2 且无「双投／两处均贴／双条目／准许多投」
    #   书面声明 ⇒ **整组转待判**（不做「留一个」：无依据判断该留哪个，属多解越权）。
    #   覆盖率只排序告警，不参与取舍（阈值删除实测会误杀，见 references/distill-methods.md）。
    try:
        from guard_rewrite import guard_rows
        _ok, _rej, _warn = guard_rows(rows, root)
        for x in _rej:
            for _t in x['targets']:
                pend.append((x['case'], x['new'],
                             'multi_target_same_sentence:%s（整组 %d 处，须逐目标取句或声明双投）'
                             % (_t, len(x['targets']))))
                status[(x['case'], x['new'], _t)] = 'pend'
        if _rej:
            _rc = collections.Counter(x['reason'] for x in _rej)
            print('闸门拦下 %d 处（%s）→ 转待人工判定' % (
                len(_rej), '，'.join('%s %d' % (k, v) for k, v in _rc.items())))
            print_gate_rejects(_rej)
        if _warn:
            _warn.sort(key=lambda v: v['cov'])
            print('闸门（主题覆盖度）：%d 条低于 %.2f，**仅告警不拦**（阈值删除会误杀）；最低 3 条：'
                  % (len(_warn), 0.15))
            for w in _warn[:3]:
                print('   [低 %.2f] %s → %s ｜ %s' % (w['cov'], w['case'], w['target'], w['emp'][:40]))
        rows = _ok
        globals()['_GUARD_REJECTED'] = _rej
    except ImportError:                                   # pragma: no cover
        print('[WARN] guard_rewrite.py 缺失 ⇒ **回写闸门未生效**（语义盲区无人拦），请先补脚本')
    print('可执行回写 %d 条 ｜ 待人工判定 %d 条' % (len(rows), len(pend)))
    c = collections.Counter(x['grade'] for x in rows)
    print('分布：高 %d ／ 中高 %d' % (c['高'], c['中高']))
    for x in pend[:8]:
        print('   [待判]', x[0], x[1], x[2])
    # 写前基线（2026-11-12）：判据 C 只报「本次新增的意料之外重复」。不带基线时历史存量
    #   会全被报成重复（实测 146 条噪音），那样自检等于失效。
    _base = None
    if apply_:
        try:
            from guard_rewrite import occurrence
            _base = occurrence([r for r in rows if r.get('emp')], root)
        except Exception as _e:                            # pragma: no cover
            print('   [基线] 取不到（%s），写后自检将含历史存量噪音' % _e)
    byfile = collections.defaultdict(list)
    for r in rows:
        byfile[r['file']].append(r)
    written, skipped, replaced = 0, 0, 0
    dup_suspect = []
    # 写盘台账（2026-11-30 · 下批必修第 11 项）：原 `--apply` 只打印「写入 N 条」，
    #   不落逐行台账 ⇒ 「本批 vs 历史」只能靠中高行的日期戳倒推，**高行无日期戳不可核**
    #   （第 8 批收尾即因此留 37 行残差，只能写「约 37」）。此处对每条实际写入行留
    #   「运行批次／案／新案条目／目标／grade／日期／卷／行号」，下批起可自动出拆分。
    _RUN = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    ledger = []
    for p, rs in byfile.items():
        lines = read_text(p).split('\n')
        ins = collections.defaultdict(list)
        repl = {}
        for r in rs:
            i = r['line']
            j = i + 1
            while j < len(lines) and not lines[j].startswith('#'):
                j += 1
            _blk = '\n'.join(lines[i:j])
            # 2026-10-24 修（I-0216）：幂等判据原为「目标块内出现**案名** ⇒ 跳过」，在
            #   **复归案／补学案**场景必然假阳性——案名早已在条目标题或历史实证里
            #   （实证：`F-070007` 标题即含「【保伦新增·通用】」），致该案全部回写被判
            #   「已写过」而**静默跳过**。本批实测 2 条受害：保伦 `F-AN0001-05`／`-14`，
            #   门禁全绿（写入 0／跳过 247）但正文从未落库——属「防线存在≠生效」同族。
            #   修：改按**实证首句**判幂等（`add` 行内 `r['emp']` 逐字落盘 ⇒ 精确可比）；
            #   案名不再作判据。跨案同名句风险：首句含本案具体数值/主体，实测无同形。
            # 2026-11-30 修（幂等假阴性 ⇒ 同句写两遍）：判据原为**逐字相等**，而 v1.42.2 新增的
            #   `qualify_cites()` 会给裸页码补载体前缀，同一句在新旧两次运行中抽出的 `emp` 不同：
            #   库内已写 `（第 1 轮回复 P182-P184，行 7413-7460）`，本次抽出
            #   `（第 1 轮回复 问1 P 182-问1 P 184，行 7413-7460）` ⇒ 判「未写过」，实测 19 条
            #   会被重写一遍（正落在「超出计划的新增重复」这一类）。修：比较前**去空白＋去载体前缀**
            #   （载体前缀＝问N／招／招·版本／落实函＋可选 P），两侧同法归一 ⇒ 引注体例差异不再影响判定。
            #   语义边界：两句若仅引注不同即视为同句（同案同事实不重复入库），符合幂等本意。
            if _norm_emp(r['emp']) in _norm_emp(_blk):
                skipped += 1
                status[(r['case'], r['new'], r['target'])] = 'existed'
                continue
            # 2026-11-30 立（必修 14 · 同义不同句）：逐字判据抓不到「同案同目标、措辞不同」的
            #   同一事实——库内实测积 161 行此类冗余（本轮已清）。此处加二级判定：命中即
            #   **不写盘**、计入 `dup_suspect` 转人工。宁可少写一行待判，不可静默写重一行：
            #   同案同目标也可能并存不同事实，自动写会掩盖、自动删会误伤。
            _dup = _find_near_dup(_blk, _case_name(r['case'], root), r['title'], r['emp'])
            # 尾引注去重（2026-11-30 立）：`emp` 自身常以引注收尾（`…（招 P 16、42、43）。`），
            #   原实现无条件再追加 `（<来源>）` ⇒ 落库成 `（招 P 16、42、43）。（招 P 16、42、43）`，
            #   库内实测存量 148 行是此形。emp 已自带「载体＋页码」引注时**不再追加**（来源即该引注）。
            _tail = '' if _CITE_TAIL.search(r['emp']) else '（%s）' % r['src']
            if r['grade'] == '高':
                # 标签形态（2026-09-27 用户裁定固化）：`- **<案名>实证**：<标题> —— <本案实证首句>（<来源>）`
                # 案名位取「登记案名」（案名规范表简称，与门禁 A4 同源），非自拟；本轮 246 行曾触发 A4 未按登记案名。
                add = '- **%s实证**：%s —— %s%s' % (
                    _case_name(r['case'], root), r['title'][:60], r['emp'], _tail)
            else:
                add = '> **适用场景扩展 %s（%s）**：%s —— %s%s' % (
                    datetime.date.today().isoformat(),
                    _case_name(r['case'], root), r['title'][:60], r['emp'], _tail)
            # 2026-12-01 立（必修 19 · 截断残行替换，**须 --replace-trunc 显式开启**）：
            #   抽取器修复（`first_sentence` 不再 260 字硬截）后，同一源条目抽出的句子变长，
            #   库内「半句」与队列「整句」不再逐字相等 ⇒ 落到上面的二级判定、积 169 条待判。
            #   正解是**用完整版替换那半句**（不是新增、也不是丢弃）。默认关闭：语义覆盖既有实证
            #   属高危动作，只在明确知道「库里是截断版」时开；四条硬门见 `_replace_trunc_target`。
            if REPLACE_TRUNC:
                _k = _replace_trunc_target(lines, i, j, _dup, r['emp'], add)
                if _k is not None:
                    repl[_k] = add
                    replaced += 1
                    status[(r['case'], r['new'], r['target'])] = 'replaced'
                    continue
            if _dup is not None:
                dup_suspect.append({'case': _case_name(r['case'], root),
                                    'new': r.get('new', ''), 'target': r['target'],
                                    'volume': os.path.basename(p), 'exist': _dup})
                status[(r['case'], r['new'], r['target'])] = 'dup'
                continue
            ins[j - 1].append((add, r))
        # 替换先于插入执行：替换不改行数，插入才改；顺序反了会让插入位错位。
        for _k, _line in repl.items():
            lines[_k] = _line
        _pos = sorted(ins)
        for pos in sorted(ins, reverse=True):
            for add, _r in ins[pos]:
                lines.insert(pos + 1, add)
                written += 1
                status[(_r['case'], _r['new'], _r['target'])] = 'written'
        if apply_ and (ins or repl):
            # 行号回填：降序插入会让**后插的低位行**把已插的高位行往下推，
            #   故某 pos 处第 k 条最终行号（1-based）＝ pos+2+k + 更低 pos 的插入条数。
            for pos in _pos:
                _shift = sum(len(ins[q]) for q in _pos if q < pos)
                for k, (add, _r) in enumerate(ins[pos]):
                    ledger.append({
                        'run': _RUN,
                        'case': _case_name(_r['case'], root),
                        'new': _r['new'],
                        'target': _r['target'],
                        'grade': _r['grade'],
                        'date': datetime.date.today().isoformat(),
                        'volume': os.path.basename(p),
                        'line': pos + 2 + k + _shift,
                    })
            # 注意：**不要**再 + 尾换行。lines 由 `read_text(p).split('\n')` 得来，
            #   原文若以换行结尾，末元素即空串，join 已原样还原；再加一个会逐次多出空行
            #   （2026-12-01 实测：45 个文件各多 1 行）。
            write_text(p, '\n'.join(lines))
    print('写入 %d 条 ｜ 幂等跳过 %d 条 ｜ 截断替换 %d 条 ｜ 同义待判 %d 条 ｜ 写盘: %s'
          % (written, skipped, replaced, len(dup_suspect), '是' if apply_ else '否（dry-run）'))
    if replaced:
        print('   ↳ 截断替换（--replace-trunc）：库内半句已换成整句 %d 行' % replaced)
    if dup_suspect:
        # 同义待判一律转人工：程序不判「是否同一事实」，只负责把候选摆出来
        print('⚠ 同义待判（块内已有同案近似实证，未写盘；请核后二选一：改判新增／合并措辞）：')
        for d in dup_suspect[:20]:
            print('   %s → %s（%s） 案:%s' % (d['new'], d['target'], d['volume'], d['case']))
            print('      既有：%s' % d['exist'][:110])
        if len(dup_suspect) > 20:
            print('   … 另 %d 条（已截断）' % (len(dup_suspect) - 20))
    if apply_ and ledger:
        _lp = ledger_path or os.path.join(root, 'state', '回写台账.csv')
        _append_ledger(_lp, ledger)
        print('   台账 %d 行 → %s' % (len(ledger), _lp))
    # 写后自检（判据 C，2026-11-12 · I-0235）：同一句在库内出现次数 > 计划处数 ⇒ 重复投放。
    #   只在 --apply 后跑：dry-run 时库内尚无本次写入，计数必然为 0，跑它无意义。
    if apply_:
        try:
            from guard_rewrite import verify_rows
            _bad = verify_rows([r for r in rows if r.get('emp')], root, baseline=_base)
            if _bad:
                print('   [写后自检] 超出计划的新增重复 %d 条（须逐处判主题）：' % len(_bad))
                for b in _bad[:5]:
                    print('      %s 原 %d ＋ 计划 %d → 现 %d（%d 块）｜ %s'
                          % (b['case'], b['base'], b['want'], b['found'], b['blocks'], b['emp'][:46]))
            else:
                print('   [写后自检] 同句重复 0 条 ✓')
        except Exception as _e:                            # pragma: no cover
            print('   [写后自检] 跳过：%s' % _e)
    # === 目标级自证（2026-12-07 · I-0259 建议①）===
    #   放在最后：此时每个计划目标都已有结局（写／已在库／替换／同义待判／待判定／不投）。
    #   任何「没有结局」的目标＝脚本漏记，直接 rc=1；「声明已写但读不回」同样 rc=1。
    _st, _bad, _unres = target_self_verify(root, status, emp_of, apply_)
    globals()['_SELF_VERIFY_BAD'] = _bad
    if apply_:
        try:
            _sp = os.path.join(root, 'state',
                               '回写自证_%s.json' % (_RUN.replace('-', '') if apply_
                                                    else datetime.datetime.now().strftime('%Y%m%d-%H%M%S').replace('-', '')))
            _os = os
            _os.makedirs(os.path.dirname(_sp), exist_ok=True)
            _out = {
                'run': _RUN if apply_ else 'dry-run',
                'multiplicity': {k: v for k, v in _mr.items() if k != 'multi_detail'},
                'planned_targets': len(status),
                'outcomes': dict(_st),
                'unresolved': [{'status': status[k], 'case': k[0], 'new': k[1], 'target': k[2]}
                               for k in _unres],
                'self_verify_fail': [{'case': k[0], 'new': k[1], 'target': k[2], 'why': w}
                                     for k, w in _bad],
            }
            with io.open(_sp, 'w', encoding='utf-8') as _f:
                _f.write(json.dumps(_out, ensure_ascii=False, indent=1))
            print('   自证清单 → %s' % _sp)
        except Exception as _e:                            # pragma: no cover
            print('   [自证清单] 落盘失败：%s' % _e)
    return written


def do_repair(root, apply_, cases_root=None):
    croot = cases_root or os.path.join(root, 'cases')
    cases = {}
    # 案目录 glob（2026-10-01 修）：原 `*_*_2026*` 只覆盖 2026 年披露案，
    # 把 2025 年披露的案（沐曦 20251024／高特 20251229／大普微 20251229 等）整批漏掉
    # ⇒ 其占位符永远配不到源。改为 `*_*_20[0-9][0-9]*`（四位年份通配）。
    for d in glob.glob(os.path.join(croot, '*_*_20[0-9][0-9]*')):
        if '_discarded' in os.path.basename(d):
            continue
        b = os.path.basename(d)
        if '_' in b:
            cases[b.split('_')[1]] = d
    idx = {}
    for name, d in cases.items():
        for role in ('财务', '法律', '行业'):
            for f in glob.glob(os.path.join(d, '产出_%s_*蒸馏*.md' % role)) + glob.glob(os.path.join(d, '产出_*_%s蒸馏*.md' % role)):
                t = read_text(f)
                for m in re.finditer(r'^###\s+[FLI]-AN\d{4}-\d{2}\s*[｜|]\s*(.+?)\s*$', t, re.M):
                    try:
                        body, src = sentence(t[m.end():m.end() + 4000])
                    except ValueError:
                        continue
                    idx[(name, m.group(1)[:18])] = (m.group(1), body, src)
    fixed, stub_hit, stub_skip = 0, 0, 0
    for p in target_files(root):
        lines = read_text(p).split('\n')
        out, changed = [], False
        for l in lines:
            # 分支一（2026-10-01 增 · D5）：**占位符行** —— `—— ……（本案产出文件）`。
            # 触发源＝旧 `sentence()` 静默降级（标签不识别 ⇒ et='' ⇒ 写占位），I-0148；
            # 存量 233 处（09-27 批遗留），门禁无扫描项故长期未拦。
            if STUB.search(l):
                m = PAT.match(l)
                nm = LINE.match(l)
                name = (nm.group('n1') or nm.group('n2')) if nm else ''
                hit = idx.get((name, m.group('title').strip()[:18])) if m else None
                if hit:
                    out.append('%s%s —— %s（%s）' % (m.group('head'), hit[0], hit[1], hit[2]))
                    stub_hit += 1
                    changed = True
                else:
                    stub_skip += 1
                    out.append(l)
                continue
            # 分支二（既有）：截断／括号不配对的回写行
            if PAT.match(l) and unclosed(l):
                m = PAT.match(l)
                nm = LINE.match(l)
                name = (nm.group('n1') or nm.group('n2')) if nm else ''
                hit = idx.get((name, m.group('title').strip()[:18]))
                if hit:
                    out.append('%s%s —— %s（%s）' % (m.group('head'), hit[0], hit[1], hit[2]))
                else:
                    rest = re.sub(r'（（.*$', '（', m.group('rest')).rstrip('；，、 ')
                    out.append('%s%s —— %s）' % (m.group('head'), m.group('title'), rest))
                fixed += 1
                changed = True
                continue
            out.append(l)
        if changed and apply_:
            write_text(p, '\n'.join(out) + '\n')
    print('修复回写行 %d 行 ｜ 占位符回填 %d 行 ｜ 占位符待人工 %d 行 ｜ 写盘: %s'
          % (fixed, stub_hit, stub_skip, '是' if apply_ else '否（dry-run）'))
    return fixed + stub_hit


def main():
    ap = argparse.ArgumentParser(description='S7-b 回写执行器（＋ --repair 修历史截断行）')
    ap.add_argument('--methods-root', default=os.getcwd(), help='工作区根（其下含 methods/ 与 cases/）')
    ap.add_argument('--cases-root', default=None,
                    help='材料根（含各案目录；缺省＝<工作区根>/cases）。'
                         '库与 cases 分置时必传（如「工作区根/cases」）')
    ap.add_argument('--repair', action='store_true', help='只跑「回写行修复」模式')
    ap.add_argument('--replace-trunc', action='store_true',
                    help='把库内「截断半句」就地换成整句（默认关；四条硬门见 _replace_trunc_target）')
    ap.add_argument('--apply', action='store_true', help='实际写盘（缺省 dry-run）')
    ap.add_argument('--overrides', default=None,
                    help='逐目标取句裁定表 JSON（[{case,new,target,emp,src}]）；一句多目标组专用')
    ap.add_argument('--ledger', default=None,
                    help='写盘台账 CSV 路径（缺省＝<工作区根>/state/回写台账.csv；每次 --apply 追加）')
    a = ap.parse_args()
    global REPLACE_TRUNC
    REPLACE_TRUNC = bool(a.replace_trunc)
    root = a.methods_root
    if not os.path.isdir(os.path.join(root, METHODS_NAME)):
        print('[ENV-ERROR] 未找到方法论库: %s' % os.path.join(root, METHODS_NAME), file=sys.stderr)
        return 2
    if a.repair:
        cr = a.cases_root or os.path.join(root, 'cases')
        if not os.path.isdir(cr):
            print('[ENV-ERROR] --repair 需可读的材料根（案目录所在）: %s' % cr, file=sys.stderr)
            print('  提示：库与 cases 分置时传 --cases-root，如 '
                  '--cases-root /path/to/cases', file=sys.stderr)
            return 2
        do_repair(root, a.apply, cr)
    else:
        _ovr = None
        if a.overrides:
            _ovr = json.load(io.open(a.overrides, encoding='utf-8'))
            print('[overrides] %d 条逐目标取句裁定' % len(_ovr))
        do_rewrite(root, a.apply, _ovr, a.ledger)
    print('\n下一步（强制）：① 回写清单销项 ② `daily_distill.py --refresh-index` '
          '③ `check_methods_health.py` 0 ERROR ④ `replay_gate_report.py` 四项门禁')
    # 目标级自证失败 ⇒ 非 0（2026-12-07 · I-0259）：让「静默缺失」在流水线层就断，
    #   不靠人事后翻映射表。拦下判待判属设计行为，不在此列（只由上面的自证清单留痕）。
    if globals().get('_SELF_VERIFY_BAD'):
        print('[FAIL] 目标级自证未通过 %d 处 —— 见 state/回写自证_*.json'
              % len(globals()['_SELF_VERIFY_BAD']), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
