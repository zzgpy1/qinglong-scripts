#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青龙一键创建定时任务
new Env('一键创建任务')

把仓库里的 7 个签到脚本注册成青龙定时任务，直接写数据库 + 重建
/ql/data/config/crontab.list + 重新加载系统 crontab，跑完立刻生效，
不用重启容器、不用手点面板。

幂等：同名任务已存在就更新命令和排程，不会重复创建。
脚本路径取本文件所在目录（repo 目录或 scripts 目录都行）。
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

# (任务名, 脚本相对路径, 排程, 日志名)
TASKS = [
    ("飞牛签到",     "feiniu.js",             "0 0 * * *",   "feiniu"),
    ("115签到",      "115_sign.py",           "10 7 * * *",  "115_sign"),
    ("京东每日任务", "jd/jd_daily.js",        "20 7 * * *",  "jd_jd_sign"),
    ("恩山签到",     "enshan/enshan_sign.py", "30 8 * * *",  "enshan_enshan_sign"),
    ("天翼云盘",     "tianyi.py",             "15 9 * * *",  "tianyi"),
    ("百度贴吧",     "tieba.py",              "15 9 * * *",  "tieba"),
    ("夸克签到",     "kuake.py",              "0 10 * * *",  "kuake"),
]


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


def upsert(conn, root, name, rel, sched, log_name):
    abs_script = os.path.join(root, rel)
    cmd = "task " + abs_script

    row = conn.execute("select id from Crontabs where name=?", (name,)).fetchone()
    if row:
        conn.execute(
            "update Crontabs set command=?, schedule=?, log_name=?, status=1, "
            "isDisabled=0, saved=1, updatedAt=datetime('now') where id=?",
            (cmd, sched, log_name, row[0]),
        )
        return row[0], "已更新"

    cur = conn.execute(
        "insert into Crontabs "
        "(name, command, schedule, saved, status, isSystem, isDisabled, isPinned, "
        " labels, log_name, allow_multiple_instances, createdAt, updatedAt) "
        "values (?,?,?,1,1,0,0,0,'[]',?,0,datetime('now'),datetime('now'))",
        (name, cmd, sched, log_name),
    )
    return cur.lastrowid, "新建"


def rebuild_crontab(conn):
    """按数据库里启用的任务重建 crontab.list，再让系统 crontab 加载"""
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
        log_name = log_name or "task"
        lines.append(
            "%s real_time=false no_tee=true ID=%s log_name=%s %s"
            % (schedule, tid, log_name, command)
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

    conn = sqlite3.connect(DB)
    try:
        missing = []
        for name, rel, sched, log_name in TASKS:
            if not os.path.exists(os.path.join(root, rel)):
                missing.append(rel)
                log("⚠️ 缺脚本，跳过：%s（%s）" % (name, rel))
                continue
            tid, action = upsert(conn, root, name, rel, sched, log_name)
            log("✅ %-12s id=%-3s %-6s %s" % (name, tid, action, sched))
        conn.commit()

        total, reloaded = rebuild_crontab(conn)
        log("")
        log("crontab.list 已重建：%d 条任务" % total)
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
