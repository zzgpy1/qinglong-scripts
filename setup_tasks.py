#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青龙一键创建定时任务
new Env('一键创建任务')

把仓库里的签到脚本注册成规范的青龙定时任务，并清掉 `ql repo` 订阅时
自动建出来的那堆重复/垃圾任务。

为什么需要清理：青龙订阅仓库时，会扫描每个脚本头部的 `new Env('xxx')`
自动建任务，排程取脚本注释里的 cron。结果就是同名脚本建两遍、非任务
脚本（sendNotify.js 之类）也被当成任务，还会解析出错名。
这个脚本以本文件所在目录为唯一真源，重新收敛成 7 个签到任务 + 2 个工具任务。

幂等：重复跑结果一致。执行前自动备份 crontab.list。
"""

import os
import sys
import glob
import shutil
import sqlite3
import subprocess

QL_DATA = "/ql/data"
DB = QL_DATA + "/db/database.sqlite"
CRONTAB = QL_DATA + "/config/crontab.list"

# (任务名, 脚本相对路径, 排程, 日志名, 是否禁用)
# 禁用的工具任务排程给到 1 月 1 日，等于不自动跑，但能在面板里手动点「运行」
TASKS = [
    ("飞牛签到",     "feiniu.js",             "0 0 * * *",   "feiniu",            0),
    ("115签到",      "115_sign.py",           "10 7 * * *",  "115_sign",          0),
    ("京东每日任务", "jd/jd_daily.js",        "20 7 * * *",  "jd_jd_sign",        0),
    ("恩山签到",     "enshan/enshan_sign.py", "30 8 * * *",  "enshan_enshan_sign", 0),
    ("天翼云盘",     "tianyi.py",             "15 9 * * *",  "tianyi",            0),
    ("百度贴吧",     "tieba.py",              "15 9 * * *",  "tieba",             0),
    ("夸克签到",     "kuake.py",              "0 10 * * *",  "kuake",             0),
    ("一键安装依赖", "install_deps.py",       "0 0 1 1 *",   "install_deps",      1),
    ("一键创建任务", "setup_tasks.py",        "0 0 1 1 *",   "setup_tasks",       1),
]

# 老路径（手工投放时用过），也要一起清理
# 注意：不要把 /ql/data/scripts/ 放进来，那里可能有用户自建的其他任务，会被误删
LEGACY_PATHS = ["/ql/data/repo/qinglong-scripts/"]


def log(*a):
    print(*a, flush=True)


def hr(t=""):
    log("=" * 58)
    if t:
        log(t)


def script_root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.exists(os.path.join(here, "tieba.py")):
        return here
    for p in glob.glob(QL_DATA + "/repo/*"):
        if os.path.exists(os.path.join(p, "tieba.py")):
            return p
    return QL_DATA + "/scripts"


def is_our_repo_cmd(cmd, root):
    """判断这个任务是不是指向本仓库的脚本（含历史路径、相对路径两种写法）"""
    if not cmd:
        return False
    cmd = cmd.strip()
    base = os.path.basename(root.rstrip("/"))
    if root in cmd:
        return True
    if base:
        # ql repo 自动建任务时用的是相对写法：task <owner_repo>/xxx.py
        if cmd.startswith("task " + base + "/"):
            return True
        if ("/repo/" + base + "/") in cmd:
            return True
    for legacy in LEGACY_PATHS:
        if legacy in cmd:
            return True
    return False


def sub_id_for(conn, root):
    """找出本仓库对应的订阅 id。

    青龙删订阅时执行的是 `delete from Crontabs where sub_id = 订阅id`，
    所以任务必须写上 sub_id，否则删订阅时带不走，会留下一堆孤儿任务。

    订阅的 alias 由面板按 `仓库名_分支` 生成（如 zzgpy1_qinglong-scripts_main），
    而 name 可能只写了仓库名，所以这里用前缀匹配兜住两种情况。
    """
    alias = os.path.basename(root.rstrip("/"))
    try:
        rows = conn.execute("select id, name, alias from Subscriptions").fetchall()
    except Exception:
        return 0
    for sid, name, al in rows:
        for cand in (al or "", name or ""):
            cand = cand.strip()
            if not cand:
                continue
            if cand == alias or alias.startswith(cand) or cand.startswith(alias):
                return sid
    return 0


def upsert(conn, root, name, rel, sched, log_name, disabled, sub_id=0):
    cmd = "task " + os.path.join(root, rel)

    row = conn.execute("select id from Crontabs where name=?", (name,)).fetchone()
    if row:
        conn.execute(
            "update Crontabs set command=?, schedule=?, log_name=?, status=1, "
            "isDisabled=?, saved=1, sub_id=?, updatedAt=datetime('now') where id=?",
            (cmd, sched, log_name, disabled, sub_id, row[0]),
        )
        return row[0], "已更新"

    cur = conn.execute(
        "insert into Crontabs "
        "(name, command, schedule, saved, status, isSystem, isDisabled, isPinned, "
        " labels, log_name, sub_id, allow_multiple_instances, createdAt, updatedAt) "
        "values (?,?,?,1,1,0,?,0,'[]',?,?,0,datetime('now'),datetime('now'))",
        (name, cmd, sched, disabled, log_name, sub_id),
    )
    return cur.lastrowid, "新建"


def cleanup(conn, root, keep_ids):
    """删掉指向本仓库、但不在规范清单里的任务（ql repo 自动建的重复与垃圾）"""
    rows = conn.execute("select id, name, command from Crontabs").fetchall()
    removed = []
    for tid, name, cmd in rows:
        if tid in keep_ids:
            continue
        if is_our_repo_cmd(cmd, root):
            conn.execute("delete from Crontabs where id=?", (tid,))
            removed.append("%s (id=%s)" % (name, tid))
    return removed


def rebuild_crontab(conn):
    rows = conn.execute(
        "select id, command, schedule, log_name, isDisabled, status "
        "from Crontabs order by id"
    ).fetchall()

    lines = []
    for tid, command, schedule, log_name, disabled, status in rows:
        if status != 1 or disabled == 1:
            continue
        if not command or not schedule:
            continue
        lines.append(
            "%s real_time=false no_tee=true ID=%s log_name=%s %s"
            % (schedule, tid, log_name or "task", command)
        )

    if os.path.exists(CRONTAB):
        shutil.copy(CRONTAB, CRONTAB + ".bak-setup")

    os.makedirs(os.path.dirname(CRONTAB), exist_ok=True)
    with open(CRONTAB, "w") as f:
        f.write("\n".join(lines) + "\n")

    rc, _ = subprocess.getstatusoutput("crontab " + CRONTAB)
    return len(lines), rc == 0


def main():
    hr("青龙一键创建任务")
    if not os.path.exists(DB):
        log("❌ 找不到数据库:", DB)
        return 1

    root = script_root()
    log("脚本目录:", root)
    log("")

    # 先把依赖补齐（幂等，已装会跳过），再收敛任务：
    # 新容器里这两件事通常要一起做，合成一步省得在面板里点两次。
    try:
        sys.path.insert(0, root)
        import install_deps
        log("--- 依赖检查 ---")
        install_deps.main()
        log("--- 依赖检查结束 ---")
        log("")
    except Exception as e:
        log("⚠️ 依赖安装步骤异常，继续收敛任务：%s" % e)
        log("")

    conn = sqlite3.connect(DB)
    try:
        sid = sub_id_for(conn, root)
        if sid:
            log("关联订阅: id=%s（删订阅时会连带删除这些任务）" % sid)
        else:
            log("⚠️ 没找到对应订阅，任务将不会随订阅一起删除")
        log("")

        keep_ids = set()
        missing = []
        for name, rel, sched, log_name, disabled in TASKS:
            if not os.path.exists(os.path.join(root, rel)):
                missing.append(rel)
                log("⚠️ 缺脚本，跳过：%s（%s）" % (name, rel))
                continue
            tid, action = upsert(conn, root, name, rel, sched, log_name, disabled, sid)
            keep_ids.add(tid)
            tag = "（禁用，手动运行）" if disabled else sched
            log("✅ %-14s id=%-3s %-6s %s" % (name, tid, action, tag))

        removed = cleanup(conn, root, keep_ids)
        conn.commit()

        if removed:
            log("")
            log("🧹 清理订阅时自动生成的重复任务 %d 个：" % len(removed))
            for r in removed:
                log("   -", r)

        total, reloaded = rebuild_crontab(conn)
        log("")
        log("crontab.list 已重建：%d 条生效任务" % total)
        log("系统 crontab 重载：", "成功" if reloaded else "失败（可重启容器生效）")

        if missing:
            log("")
            log("缺 %d 个脚本，检查仓库是否完整" % len(missing))
            return 1
    finally:
        conn.close()

    hr("完成")
    log("打开青龙面板「定时任务」即可看到，无需重启")
    return 0


if __name__ == "__main__":
    sys.exit(main())
