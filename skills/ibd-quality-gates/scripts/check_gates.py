#!/usr/bin/env python3
"""ibd-quality-gates 自动化扫描器（G1 裸数字粗筛 + G2 绝对化/AI 痕迹扫描）

用法:
    python check_gates.py <文档.md|文档.txt> [--wordlist-dir 目录] [--json] [--out 报告路径]

输出:
    终端报告（HIGH=须改 / WARN=带来源标注或引文需人工确认 / INFO=粗筛提示）
    报告全文**落盘**（默认 <%TEMP%>/<文件名>.check_gates.log），末尾回路径；
    `--json` 走单一结构化出口，含 detail_log 指针（契约见 docs/ENGINEERING.md §4.4）
    退出码: 0=无 HIGH 命中, 1=存在 HIGH 命中, 2=文件/参数错误

边界说明:
    本脚本只做机械初筛。语义问题（来源真实性、口径一致性、论证完整性、
    引文与自撰的区分）必须人工按 references/antipatterns.md 核对，脚本不能替代人工。
"""
import argparse
import json
import os
import re
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_WORDLIST_DIR = os.path.join(os.path.dirname(__file__), "..", "references")

# 带具名来源标记的行，绝对化命中降级为 WARN（人工确认）。
# 单字「据」不作来源标记：数据／依据／根据都含「据」，会把绝对化词误降为 WARN。
SOURCE_RE = re.compile(
    r"(?:来源\s*[：:=]|来源于|援引|引自|"
    r"(?:据|根据)\s*[^，。；;、\n]{0,24}?"
    r"(?:报告|公告|统计|数据|披露|年报|半年报|季报|招股说明书|募集说明书|"
    r"问询|回复|Wind|iFinD|同花顺|榜单|数据库|官网|文件))"
)
# 引文内命中（引号内的原文）降级为 WARN：引文是转述，不按自撰措辞处理。
_QUOTE_RE = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")

# G1 裸数字粗筛：数字后面没有跟常见单位/时点字符，且不是序号/百分比/日期
_UNIT_CHARS = "年月日%％倍页条名只支家轮项个次人亿美元千百十万亿兆吨千米厘分秒股债笔期号版"
_NUMERIC = re.compile(r"\d[\d,，.]*")
_NOT_NUMBER = re.compile(r"^(?:\d{4}[-/年]\d{1,2}|[#*\-+]|\d+[.、)）]\s|\d+\.\d+[.]\d)")


def load_wordlist(path):
    words = []
    if not os.path.exists(path):
        return words
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                words.append(line)
    return words


def _has_source_marker(text):
    return SOURCE_RE.search(text) is not None


def _quote_spans(text):
    return [(m.start(), m.end()) for m in _QUOTE_RE.finditer(text)]


def _all_hits_quoted(text, word, spans):
    """word 的全部出现都落在引号内 → True（引文，不按自撰措辞处理）。"""
    positions = [m.start() for m in re.finditer(re.escape(word), text)]
    return bool(positions) and all(
        any(start <= pos and pos + len(word) <= end for start, end in spans)
        for pos in positions
    )


def scan_wordlist(lines, words, label, source_downgrade=False):
    hits = []
    # 自评表行排除锚点（I-0224 同族机械灰区 · 2026-11-02）：命中行处于
    # 「质量自评/自评报告」表内 ⇒ 该表本就是黑名单词的判据陈列区（逐词说明是否
    # 命中及扣分理由），命中属预期形态而非正文实质使用——降级 INFO 留可见性。
    _SELF_EVAL_HEADER = re.compile(r"自评报告|质量自评")
    in_self_eval = False
    off_row = 0          # 自评表内「连续非表行」计数（局部量，不跨调用留存）
    for lineno, text in lines:
        if _SELF_EVAL_HEADER.search(text):
            in_self_eval = True
            off_row = 0
            continue
        is_row = text.lstrip().startswith("|")
        # 离开自评表：下一个二级标题（## ），或表结束后连续 3 行非表行（与注释同义）
        # ⚠ 状态必须走局部变量：本函数对同一份 lines 会被调用多次（G2／S1 各一次），
        #   用具名属性留存行号会让第二次调用的行号差恒为负 ⇒ 退出条件永不成立
        #   ⇒ 该门禁在整份文件后段被静默降级 INFO（假阴性）。
        if in_self_eval:
            if text.lstrip().startswith("## "):
                in_self_eval = False
                off_row = 0
            elif is_row:
                off_row = 0
            elif text.strip():
                off_row += 1
                if off_row > 3:
                    in_self_eval = False
                    off_row = 0
        row_hits = [w for w in words if w in text]
        if not row_hits:
            continue
        if in_self_eval and text.lstrip().startswith("|"):
            # 自评表内的命中行：降级 INFO（列举行排除的超集，单行 1-2 词也覆盖）
            for w in row_hits:
                hits.append({
                    "gate": label,
                    "line": lineno,
                    "text": text.strip()[:60],
                    "word": w,
                    "severity": "INFO",
                })
            continue
        # 列举行排除（I-0218 同族机械灰区 · 2026-10-26）：
        # 一行内命中 ≥3 个不同黑名单词 ⇒ 大概率是「黑名单条目名列举」（自评表/判据条款/教学语料），
        # 而非正文实际使用——降级 INFO，仍打印留可见性。实质使用（单行 1-2 词）不受影响。
        distinct = len(set(row_hits))
        if distinct >= 3 or "黑名单" in text and distinct >= 2:
            for w in row_hits:
                hits.append({
                    "gate": label,
                    "line": lineno,
                    "text": text.strip()[:60],
                    "word": w,
                    "severity": "INFO",
                })
            continue
        for w in row_hits:
            quoted = _all_hits_quoted(text, w, _quote_spans(text))
            has_source = source_downgrade and _has_source_marker(text)
            hits.append({
                "gate": label,
                "line": lineno,
                "text": text.strip()[:60],
                "word": w,
                "severity": "WARN" if (quoted or has_source) else "HIGH",
            })
    return hits


def scan_bare_numbers(lines):
    """G1 粗筛：找出后面没跟单位/时点字符的独立数字（仅提示，需人工复核）。"""
    hits = []
    for lineno, text in lines:
        for m in _NUMERIC.finditer(text):
            start, end = m.span()
            if _NOT_NUMBER.match(text[start:]):
                continue
            nxt = text[end] if end < len(text) else " "
            prev = text[start - 1] if start > 0 else " "
            if nxt in _UNIT_CHARS or prev in "第.、:：/－-" or prev.isdigit():
                continue
            ctx = text[max(0, start - 12):min(len(text), end + 12)].strip()
            hits.append({
                "gate": "G1-粗筛",
                "line": lineno,
                "text": ctx,
                "word": m.group(),
                "severity": "INFO",
            })
    return hits


def main():
    ap = argparse.ArgumentParser(description="ibd-quality-gates 自动化扫描")
    ap.add_argument("file", help="待扫描的 .md / .txt 文件")
    ap.add_argument("--wordlist-dir", default=DEFAULT_WORDLIST_DIR, help="黑名单目录")
    ap.add_argument("--json", action="store_true", help="输出结构化 JSON（供上层消费）")
    ap.add_argument("--out", default=None,
                    help="报告落盘路径（默认 <%%TEMP%%>/<文件名>.check_gates.log）")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print(f"错误：文件不存在 {args.file}", file=sys.stderr)
        sys.exit(2)

    with open(args.file, encoding="utf-8") as f:
        lines = [(i + 1, l) for i, l in enumerate(f)]

    abs_words = load_wordlist(os.path.join(args.wordlist_dir, "wordlist-absolute.txt"))
    ai_words = load_wordlist(os.path.join(args.wordlist_dir, "wordlist-ai-flavor.txt"))

    hits = []
    hits += scan_wordlist(lines, abs_words, "G2-绝对化", source_downgrade=True)
    hits += scan_wordlist(lines, ai_words, "S1-AI痕迹")
    hits += scan_bare_numbers(lines)

    order = {"HIGH": 0, "WARN": 1, "INFO": 2}
    hits.sort(key=lambda h: order[h["severity"]])

    has_high = any(h["severity"] == "HIGH" for h in hits)
    payload = {
        "tool": "check_gates", "target": args.file,
        "verdict": "FAIL" if has_high else "PASS",
        "error": sum(1 for h in hits if h["severity"] == "HIGH"),
        "warn": sum(1 for h in hits if h["severity"] == "WARN"),
        "info": sum(1 for h in hits if h["severity"] == "INFO"),
        "scanned": len(lines),
        "issues": [{"level": h["severity"], "gate": h["gate"],
                    "where": "L%d" % h["line"], "word": h["word"], "msg": h["text"]}
                   for h in hits],
    }

    # 报告落盘（明细的落盘面）：报告全文 → 文件，stdout 末行回路径（§4.4 三则 ③）
    rp = args.out or os.path.join(
        tempfile.gettempdir(),
        (os.path.splitext(os.path.basename(args.file))[0] or "check_gates") + ".check_gates.log")
    report = [f"=== ibd-quality-gates 扫描报告：{os.path.basename(args.file)} ===",
              f"扫描行数：{len(lines)}；命中：{len(hits)}"
              f"（HIGH {payload['error']} / WARN {payload['warn']} / INFO {payload['info']}）"]
    report += [f"[{h['severity']}] {h['gate']} | L{h['line']} | 词:「{h['word']}」| {h['text']}"
               for h in hits]
    if not hits:
        report.append("无命中。注意：脚本只查机械项，语义项（来源/口径/论证）仍需人工按 antipatterns.md 核对。")
    report += ["---",
               "提醒：HIGH=须改；WARN=带来源标注或引文，人工确认；INFO=裸数字粗筛，多数为正常序号，请人工复核。"]
    body = json.dumps(payload, ensure_ascii=False, indent=2) if args.json else "\n".join(report)
    try:
        with open(rp, "w", encoding="utf-8") as f:
            f.write(body + "\n")
    except OSError:
        rp = None
    payload["detail_log"] = rp

    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        for ln in report:
            print(ln)
        if rp:
            print(f"[结果] 报告全文 → {rp}")
    sys.exit(1 if has_high else 0)


if __name__ == "__main__":
    main()
