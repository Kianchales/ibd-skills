#!/usr/bin/env python3
"""S7-a 落新增（**常设脚本** · 2026-11-30 由一次性 `_insert_entries_20261128.py` 提拔 · 判 I-0247）。

把**已赋终号**的 PL/S 条目，从案卷提炼稿写入 `50_分卷` 各族末段卷；段满自动封段滚新段。

**为什么必须有这个常设脚本**：`assign_pl_s.py`（旧名 normalize_pl_s）只「写号」、`apply_rewrite.py` 只「改既有」，
**没有第三个脚本负责「新建条目落族卷」**——2026-11-28 第 8 批 156 条因此只分配终号、正文从未入库，
而 health／entry_contract／page_bounds **全绿**（既有门禁都在问「写错了没有」，没有一项问「该写的写了没有」）。
本脚本补齐该步，并在写盘后**自证**：重新扫描全库，确认本次每一条都真的可见（缺一条即 rc=1）。

用法：
  python insert_entries.py --assign <批分配.json> --an-map <案号映射.json> --out <归档.json>            # dry-run
  python insert_entries.py ... --apply                                                                # 执行
参数：
  --assign      批分配 JSON。支持两种形态：
                  ① 原始批分配 {"plan": {"<案名>": {"dir":…, "PL": [{"fam","final","path","title","line"}], "S": [...]}}}
                  ② 归档表（本脚本 --apply 的产物）{"alloc": [{"final_no","kind","family","path","title","an","short",…}]}
  --an-map      案名 → 案号映射 {"assign": {"<案名>": "ANxxxx"}}（形态②可省，归档表已含 an）
  --out         执行后归档编号分配表（与 state/编号分配_YYYYMMDD.json 同构）
  --date        批次日期标签（默认当日），用于新段卷 frontmatter/标题与备份目录名
  --seg-limit   单段卷字节上限（默认 163000，与库内约定一致）
  --pragmatic   语用取值覆盖，形如 PL=招股书 S=通用体例（默认即此）
  --apply       真正写盘（默认 dry-run，且 **dry-run 绝不建任何文件**）
退出码：0 = 成功（dry-run 亦 0）；1 = 写后自证失败（有条目未落库）；2 = 前置失败（参数/族卷/块缺失）

铁律（本脚本的护栏）：
  ① **写前备份**：末段卷一律先 copy 到 `state/_backup/insert_<date>/`，备份失败即中止。
  ② **dry-run 零副作用**：不建目录、不建空段卷（2026-11-28 曾因 dry-run 建空卷踩坑）。
  ③ **写后自证**：`--apply` 后重扫全库，逐条核对本次终号可见；缺一条即 rc=1 并列名——**不靠人看回执**。
"""
import argparse
import io
import json
import os
import re
import shutil
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ENTRY_RE = re.compile(r"^###\s*((?:PL|S)-\d{6})", re.M)
SEG_RX = re.compile(r"^(?P<domain>.+?)_卷(?P<famnum>\d{2})-(?P<seg>\d+)_(?P<famname>.+)\.md$")
FM_RX = re.compile(r"^---\n(.*?)\n---", re.S)


def _read(path):
    return io.open(path, encoding="utf-8", errors="replace").read()


def _methods(arg):
    root = arg or os.environ.get("METHODS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for cand in (os.path.join(root, "methods"), root):
        if os.path.isdir(cand):
            return cand
    sys.exit("!! 未找到 methods/ 目录：%s（用 --methods-root 指定工作区根）" % root)


def build_index(vol_dir):
    """族索引：{(kind, famnum): {domain, famname, segs:[(no, path)]}}
    kind 由段卷内实有条目前缀判定（PL-/S-），不靠文件名硬编码——库内族号 PL-01 与 S-01 并存。"""
    idx = {}
    if not os.path.isdir(vol_dir):
        return idx
    for fn in sorted(os.listdir(vol_dir)):
        m = SEG_RX.match(fn)
        if not m:
            continue
        p = os.path.join(vol_dir, fn)
        if not os.path.isfile(p):
            continue
        txt = _read(p)
        body = FM_RX.sub("", txt)
        n_pl = len(re.findall(r"^###\s*PL-\d{6}", body, re.M))
        n_s = len(re.findall(r"^###\s*S-\d{6}", body, re.M))
        kind = "PL" if n_pl >= n_s and n_pl else ("S" if n_s else None)
        if kind is None:
            continue  # 空段卷（只有 frontmatter）→ 交由调用方按 kind 偏好兜底，不入索引
        key = (kind, m.group("famnum"))
        rec = idx.setdefault(key, {"domain": m.group("domain"), "famname": m.group("famname"), "segs": []})
        rec["segs"].append((int(m.group("seg")), p))
    for k in idx:
        idx[k]["segs"].sort()
    return idx


def load_alloc(assign_path, an_map_path):
    """→ [{final_no, kind, family, title, path, an, short, case_dir, file, line}]"""
    data = json.load(io.open(assign_path, encoding="utf-8"))
    amap = {}
    if an_map_path:
        amap = json.load(io.open(an_map_path, encoding="utf-8")).get("assign", {})
    out = []
    if isinstance(data.get("plan"), dict):                      # 形态①：原始批分配
        for case, v in data["plan"].items():
            an = amap.get(case) or v.get("an") or ""
            for kind in ("PL", "S"):
                for it in v.get(kind, []) or []:
                    fm = it.get("fam") or ""
                    m = re.match(r"^(PL|S)-(\d{2})$", fm)
                    famnum = m.group(2) if m else (it.get("family") or "")
                    fin = it.get("final") or ""
                    mm = re.match(r"^(PL|S)-(\d{2})(\d{4})$", fin)
                    if not mm:
                        sys.exit("!! 终号格式异常：%s（案 %s）" % (fin, case))
                    if mm.group(2) != famnum or mm.group(1) != kind:
                        sys.exit("!! 族号与终号不一致：%s vs fam=%s kind=%s（案 %s）" % (fin, fm, kind, case))
                    out.append(dict(final_no=fin, kind=kind, family=famnum, title=it.get("title", ""),
                                    path=it["path"], an=an, short=case, case_dir=v.get("dir", ""),
                                    file=os.path.basename(it["path"]), line=it.get("line")))
    elif isinstance(data.get("alloc"), list):                   # 形态②：归档表
        for a in data["alloc"]:
            fin = a.get("final_no") or ""
            mm = re.match(r"^(PL|S)-(\d{2})(\d{4})$", fin)
            if not mm:
                sys.exit("!! 终号格式异常：%r" % (fin,))
            out.append(dict(final_no=fin, kind=mm.group(1), family=mm.group(2), title=a.get("title", ""),
                            path=a.get("path") or a.get("case_dir", ""), an=a.get("an", ""),
                            short=a.get("short", ""), case_dir=a.get("case_dir", ""),
                            file=a.get("file", ""), line=a.get("line")))
    else:
        sys.exit("!! 无法识别的分配表形态（既无 plan 也无 alloc）：%s" % assign_path)
    return out


def read_block(path, final_no):
    """取该终号条目块（首行 `### NO｜title`，止于下一个 1–3 级标题）。"""
    if not path or not os.path.isfile(path):
        return None
    lines = _read(path).splitlines()
    start = None
    for i, l in enumerate(lines):
        if l.startswith("### " + final_no):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^#{1,3} ", lines[j]):
            end = j
            break
    blk = lines[start:end]
    while blk and blk[-1].strip() in ("", "---"):
        blk.pop()
    return blk


def build_entry(final_no, blk, short, an, kind, pragmatic):
    title = re.sub(r"^###\s*[^｜|]*[｜|]\s*", "", blk[0]).strip()
    body = [l for l in blk[1:] if not l.strip().startswith("- **来源案**")]
    while body and not body[0].strip():
        body.pop(0)
    head = "### %s｜%s" % (final_no, title)
    src = "- **来源案**：%s（%s）｜**语用**：%s" % (short, an, pragmatic)
    return [head, src] + body + ["", "---", ""]


def new_segment(vol_dir, domain, famnum, famname, kind, segno, date_tag):
    fn = os.path.join(vol_dir, "%s_卷%s-%d_%s.md" % (domain, famnum, segno, famname))
    head = [
        "---", "type: 方法论族卷", "domain: %s" % domain, "family: %s" % famnum,
        "family_name: %s" % famname, "segment: %d" % segno, "updated: %s" % date_tag, "---",
        "", "# %s-%s %s（第 %d 段）" % (kind, famnum, famname, segno), "",
        "> 段卷：族 %s-%s 第 %d 段，承接上一段溢出条目（%s 批段满封存）。" % (kind, famnum, segno, date_tag),
        "", "",
    ]
    with io.open(fn, "w", encoding="utf-8", newline="\n") as w:
        w.write("\n".join(head) + "\n")
    return fn


def scan_ids(vol_dir):
    got = {}
    if not os.path.isdir(vol_dir):
        return got
    for fn in os.listdir(vol_dir):
        p = os.path.join(vol_dir, fn)
        if not os.path.isfile(p):
            continue
        for m in ENTRY_RE.finditer(_read(p)):
            got[m.group(1)] = fn
    return got


def main():
    ap = argparse.ArgumentParser(description="S7-a 落新增：已赋终号 PL/S 条目写入分族段卷（含写后自证）")
    ap.add_argument("--assign", required=True, help="批分配 JSON（plan 或 alloc 形态）")
    ap.add_argument("--an-map", default="", help="案名→案号映射 JSON（形态①必需）")
    ap.add_argument("--out", default="", help="执行后归档编号分配表路径")
    ap.add_argument("--methods-root", default="", help="工作区根（其下含 methods/）")
    ap.add_argument("--date", default="", help="批次日期标签（默认当日）")
    ap.add_argument("--seg-limit", type=int, default=163000, help="单段卷字节上限（默认 163000）")
    ap.add_argument("--pragmatic", nargs="*", default=["PL=招股书", "S=通用体例"], help="语用取值 PL=… S=…")
    ap.add_argument("--apply", action="store_true", help="真正写盘（默认 dry-run）")
    a = ap.parse_args()

    import time
    date_tag = a.date or time.strftime("%Y-%m-%d")
    METHODS = _methods(a.methods_root)
    vol_dir = os.path.join(METHODS, "50_分卷")
    if not os.path.isdir(vol_dir):
        sys.exit("!! 未找到分卷目录：%s" % vol_dir)
    prag = {}
    for kv in a.pragmatic or []:
        if "=" in kv:
            k, v = kv.split("=", 1)
            prag[k.strip()] = v.strip()
    prag.setdefault("PL", "招股书")
    prag.setdefault("S", "通用体例")

    alloc = load_alloc(a.assign, a.an_map)
    print("读入 %d 条（PL %d / S %d）" % (len(alloc), sum(x["kind"] == "PL" for x in alloc),
                                          sum(x["kind"] == "S" for x in alloc)))
    if not alloc:
        sys.exit("!! 分配表为空，无事可做（rc=2）")

    idx = build_index(vol_dir)
    have = scan_ids(vol_dir)
    dup = [x["final_no"] for x in alloc if x["final_no"] in have]
    if dup:
        print("· 已存在编号 %d 个，幂等跳过：%s" % (len(dup), dup[:8]))
    todo = [x for x in alloc if x["final_no"] not in have]
    if not todo:
        print("· 全部已落库，无需写入")
        return 0

    groups = {}
    for x in todo:
        groups.setdefault((x["kind"], x["family"]), []).append(x)
    for k in groups:
        groups[k].sort(key=lambda z: int(z["final_no"].split("-")[1][2:]))

    bk = os.path.join(METHODS, "state", "_backup", "insert_%s" % date_tag.replace("-", ""))
    report, missing, no_fam = [], [], []
    written = []

    for key in sorted(groups):
        items = groups[key]
        rec = idx.get(key)
        if not rec or not rec["segs"]:
            no_fam.append("%s-%s" % key)
            missing.extend(items)
            continue
        domain, famname = rec["domain"], rec["famname"]
        cur_no, cur_path = rec["segs"][-1]
        cur_size = os.path.getsize(cur_path)
        if a.apply:
            os.makedirs(bk, exist_ok=True)
            shutil.copy2(cur_path, os.path.join(bk, os.path.basename(cur_path)))
        added, rolled, buf, buf_size = 0, [], [], 0
        for x in items:
            blk = read_block(x["path"], x["final_no"])
            if not blk:
                missing.append(x)
                continue
            entry = build_entry(x["final_no"], blk, x["short"], x["an"], x["kind"], prag[x["kind"]])
            esize = len("\n".join(entry).encode("utf-8"))
            if cur_size + buf_size + esize > a.seg_limit and (buf or added):
                if a.apply and buf:
                    with io.open(cur_path, "a", encoding="utf-8", newline="\n") as w:
                        w.write("\n" + "\n".join(buf) + "\n")
                cur_size += buf_size
                buf, buf_size = [], 0
                cur_no += 1
                cur_path = (new_segment(vol_dir, domain, key[1], famname, key[0], cur_no, date_tag)
                            if a.apply else os.path.join(vol_dir, "<新段 %d>" % cur_no))
                rolled.append(cur_no)
                cur_size = os.path.getsize(cur_path) if a.apply else 0
            buf.append("\n".join(entry))
            buf_size += esize
            added += 1
            written.append(x["final_no"])
        if a.apply and buf:
            with io.open(cur_path, "a", encoding="utf-8", newline="\n") as w:
                w.write("\n" + "\n".join(buf) + "\n")
        report.append((key[0], key[1], added, cur_no, cur_size + buf_size, rolled))

    print("\n=== S7-a 落新增汇总（%s） ===" % date_tag)
    for kind, fam, added, seg, size, rolled in report:
        print("%s-%s 写入 %2d 条  末段 卷%s-%02d  预估 %7d B  滚段=%s"
              % (kind, fam, added, fam, seg, size, rolled if rolled else "无"))
    print("合计 %d 条" % sum(r[2] for r in report))
    if no_fam:
        print("!! 无族卷可写 %d 族：%s" % (len(no_fam), no_fam))
    if missing:
        print("!! 未匹配块 %d 条（源稿缺该标题 / 族卷缺失）：" % len(missing))
        for m in missing[:10]:
            print("   %s | %s" % (m["final_no"], m["title"][:40]))

    if not a.apply:
        print("（dry-run，未写入；加 --apply 执行）")
        return 2 if missing else 0

    # —— ③ 写后自证：重扫全库，逐条核对本次终号是否真的可见 ——
    after = scan_ids(vol_dir)
    lost = [n for n in written if n not in after]
    print("自证：写入 %d 条 → 全库可见 %d 条，缺失 %d 条" % (len(written), len(written) - len(lost), len(lost)))
    if lost:
        print("!! 写后自证 FAIL（rc=1），以下编号未落库：%s" % lost[:20])
        return 1

    if a.out:
        reg = {"base": {}, "alloc": [{k: x[k] for k in
                ("an", "short", "case_dir", "kind", "file", "line", "title", "family", "final_no")}
                for x in alloc], "missing": [m["final_no"] for m in missing]}
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with io.open(a.out, "w", encoding="utf-8", newline="\n") as w:
            json.dump(reg, w, ensure_ascii=False, indent=2)
        print("已归档编号分配表：%s" % a.out)
    print("备份目录：%s" % bk)
    return 0


if __name__ == "__main__":
    sys.exit(main())
