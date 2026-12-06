#!/usr/bin/env python3
"""单案稿写入护栏：**归属校验 ＋ 覆盖前自动备份**（2026-11-30 新增 · 判 I-0248）。

**为什么需要**：多 agent 并行写作时，一份成稿被**非 owner** 整篇 `Write` 覆盖、且无备份，
只能由原作者按原始记录重建（2026-11-28 第 8 批宏海科技法律稿 11 条，零数据丢失但整轮返工）。
根因是「谁有权写」只靠**消息约定**保证——消息会投错，工具不会。

用法（**写之前**跑预检，写之后登记归属）：
  python guard_case_write.py --target <稿子> --owner <成员名>            # 预检：允许写 rc=0，且旧版已备份
  python guard_case_write.py --target <稿子> --owner <成员名> --record   # 写完登记归属
  python guard_case_write.py --target <稿子> --owner <成员名> --force     # 越权写（仅用户/主理人裁定后）
  python guard_case_write.py --list                                      # 查看归属表

判据：
  · 目标**不存在**（首次成稿）⇒ 允许，无需备份。
  · 目标**存在**、归属表无记录 ⇒ 允许，但打印「⚠️ 无归属记录」并**强制备份**（历史件无法追溯 owner）。
  · 目标存在、有记录、**owner 不符** ⇒ **拒写 rc=1**（打印现 owner、备份位置、越权写法）。
  · 目标存在、owner 相符 ⇒ 允许，写前备份。
备份：`<methods_root>/state/_bak/<YYYYMMDD>/<文件名>.<HHMMSS>.bak`
归属表：`<methods_root>/state/_writer_owner.json`（relpath → {"owner","updated"}）

退出码：0 = 允许写；1 = 拒写（归属不符）；2 = 前置失败（目标目录不存在等）
"""
import argparse
import io
import json
import os
import shutil
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

OWNER_DB = os.path.join("state", "_writer_owner.json")


def _root(arg):
    root = arg or os.environ.get("METHODS_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for cand in (root, os.path.join(root, "methods")):
        if os.path.isdir(os.path.join(cand, "state")):
            return cand
    return root


def _db_path(root):
    return os.path.join(root, OWNER_DB)


def _load_db(root):
    p = _db_path(root)
    if not os.path.isfile(p):
        return {}
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_db(root, db):
    p = _db_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as w:
        json.dump(db, w, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, p)


def _key(root, target):
    try:
        return os.path.relpath(os.path.abspath(target), os.path.abspath(root)).replace("\\", "/")
    except ValueError:
        return os.path.abspath(target)


def main():
    ap = argparse.ArgumentParser(description="单案稿写入护栏：归属校验 ＋ 覆盖前备份（判 I-0248）")
    ap.add_argument("--target", help="待写文件路径")
    ap.add_argument("--owner", default="", help="本次写入者（成员名/角色名，如 wr-hh）")
    ap.add_argument("--methods-root", default="", help="工作区根（其下有 state/）")
    ap.add_argument("--force", action="store_true", help="越权写（须用户/主理人裁定后显式使用）")
    ap.add_argument("--record", action="store_true", help="写完后登记归属（不做校验分支）")
    ap.add_argument("--no-backup", action="store_true", help="跳过备份（仅新文件场景）")
    ap.add_argument("--list", action="store_true", help="打印归属表")
    ap.add_argument("--json", action="store_true", help="结构化输出")
    a = ap.parse_args()

    root = _root(a.methods_root)
    db = _load_db(root)

    if a.list:
        if a.json:
            print(json.dumps(db, ensure_ascii=False, indent=2))
        else:
            print("归属表：%s（%d 条）" % (_db_path(root), len(db)))
            for k in sorted(db):
                print("  %-70s %s  (%s)" % (k, db[k].get("owner", "?"), db[k].get("updated", "")))
        return 0

    if not a.target or not a.owner:
        print("!! 需 --target 与 --owner（或用 --list 查看归属表）")
        return 2
    target = os.path.abspath(a.target)
    key = _key(root, target)
    exists = os.path.isfile(target)
    rec = db.get(key)
    now = time.strftime("%Y-%m-%d %H:%M:%S")

    if a.record:
        db[key] = {"owner": a.owner, "updated": now}
        _save_db(root, db)
        print("已登记归属：%s → %s" % (key, a.owner))
        return 0

    if not os.path.isdir(os.path.dirname(target)):
        print("!! 目标目录不存在：%s" % os.path.dirname(target))
        return 2

    verdict, backup = "allow", ""
    if exists and not a.no_backup:
        bdir = os.path.join(root, "state", "_bak", time.strftime("%Y%m%d"))
        os.makedirs(bdir, exist_ok=True)
        backup = os.path.join(bdir, "%s.%s.bak" % (os.path.basename(target), time.strftime("%H%M%S")))
        _n = 2
        while os.path.exists(backup):   # 同一秒内多次写：加序号，禁覆盖前一份备份
            backup = os.path.join(bdir, "%s.%s_%d.bak"
                                  % (os.path.basename(target), time.strftime("%H%M%S"), _n))
            _n += 1
        shutil.copy2(target, backup)
        if not os.path.isfile(backup):
            print("!! 备份失败，拒绝继续（宁可停手也不裸覆盖）：%s" % backup)
            return 1

    msg = ""
    if not exists:
        msg = "目标不存在（首次成稿）⇒ 允许写"
    elif rec is None:
        msg = "⚠️ 目标已存在但**无归属记录**（历史件）⇒ 允许写，旧版已备份：%s" % backup
    elif rec.get("owner") == a.owner:
        msg = "归属一致（%s）⇒ 允许写，旧版已备份：%s" % (a.owner, backup)
    elif a.force:
        msg = "⚠️ 归属不符（现 owner=%s）但已 --force ⇒ 允许写，旧版已备份：%s" % (rec.get("owner"), backup)
    else:
        verdict = "deny"
        msg = ("⛔ 拒写：该稿归属 %s（更新于 %s），本次写入者 %s 不符。\n"
               "   —— 如确需改动：先请 owner 改，或由用户/主理人裁定后加 --force（旧版会备份）。\n"
               "   —— 判据出处：I-0248（2026-11-28 宏海科技法律稿被非 owner 整篇覆盖、无备份）。"
               % (rec.get("owner"), rec.get("updated", "?"), a.owner))

    if a.json:
        print(json.dumps({"target": key, "owner": a.owner, "verdict": verdict,
                          "record_owner": (rec or {}).get("owner"), "backup": backup,
                          "message": msg}, ensure_ascii=False))
    else:
        print(msg)
        if verdict == "allow":
            print("（写完请跑 `--record` 登记归属，使下次归属校验生效）")
    return 0 if verdict == "allow" else 1


if __name__ == "__main__":
    sys.exit(main())
