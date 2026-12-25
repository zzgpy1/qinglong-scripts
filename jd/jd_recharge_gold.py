# -*- coding: utf-8 -*-
"""
京东「积分加油站」每日任务 —— 自动领取充值金

活动页: https://prodev.m.jd.com/mall/active/eEcYM32eezJB7YX4SBihziJCiGV/index.html
接口:   https://api.m.jd.com/api?functionId=dwapp_task_dwList / _dwRecord / _dwReceive
登录态: 用 JD_COOKIE（PC 端 .jd.com 全套 cookie 即可，实测 loginType=3 认 thor）
"""
import os
import sys
import json
import time
import random
import hashlib

try:
    import requests
except ImportError:
    print("缺少 requests，请先 pip install requests")
    sys.exit(1)

API = "https://api.m.jd.com/api?functionId="
APPID = "h5-sep"
CLIENT = "pc"
CLIENT_VERSION = "6.0.0"
LOGIN_TYPE = "3"
KEY = "e9c398ffcb2d4824b4d0a703e38yffdd"
REFERER = "https://prodev.m.jd.com/mall/active/eEcYM32eezJB7YX4SBihziJCiGV/index.html"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36")


def log(msg):
    print(msg, flush=True)


def sign_params(params, src):
    """复刻页面 zt()：业务参数原序 + t + encStr = md5(值拼接 + t + KEY)"""
    t = int(time.time() * 1000)
    c = "".join(str(v) for v in src)
    out = dict(params)
    out["t"] = t
    out["encStr"] = hashlib.md5((c + str(t) + KEY).encode("utf-8")).hexdigest()
    return out


def call(fid, params, src, cookie, eid=""):
    body = sign_params(params, src)
    data = {
        "appid": APPID,
        "body": json.dumps(body, separators=(",", ":"), ensure_ascii=False),
        "client": CLIENT,
        "clientVersion": CLIENT_VERSION,
        "loginType": LOGIN_TYPE,
    }
    headers = {
        "Cookie": cookie,
        "Referer": REFERER,
        "Origin": "https://prodev.m.jd.com",
        "User-Agent": UA,
        "Content-Type": "application/x-www-form-urlencoded",
    }
    if eid:
        headers["x-api-eid-token"] = eid
    last = None
    for i in range(3):
        try:
            r = requests.post(API + fid, headers=headers, data=data, timeout=15)
            return json.loads(r.text)
        except Exception as e:
            last = e
            time.sleep(2 + i)
    return {"code": -1, "msg": "网络异常: %s" % last}


def pick_pin(cookie):
    for part in cookie.split(";"):
        p = part.strip()
        if p.startswith("pin=") or p.startswith("pt_pin="):
            return p.split("=", 1)[1]
    return "未知账号"


def run_account(idx, cookie, eid):
    pin = pick_pin(cookie)
    log("=" * 46)
    log("账号[%d] %s" % (idx, pin))

    lst = call("dwapp_task_dwList", {}, [], cookie, eid)
    if str(lst.get("code")) != "200":
        log("  读取任务失败：code=%s msg=%s" % (lst.get("code"), lst.get("msg")))
        if str(lst.get("code")) == "201":
            log("  → 登录态已失效，请更新青龙环境变量 JD_COOKIE")
        return 0.0

    tasks = lst.get("data") or []
    if not tasks:
        log("  当前没有可做任务（活动可能已结束）")
        return 0.0
    log("  任务 %d 条" % len(tasks))

    total = 0.0
    done = 0
    for t in tasks:
        tid = t.get("id")
        ttype = t.get("taskType")
        name = (t.get("name") or "").strip()

        r1 = call("dwapp_task_dwRecord",
                  {"id": tid, "taskType": ttype, "agentNum": "m", "followChannelStatus": ""},
                  [tid, ttype], cookie, eid)
        if str(r1.get("code")) == "440":
            log("  · %s ｜ 已达参与上限" % name)
            time.sleep(random.uniform(1.5, 2.5))
            continue

        time.sleep(random.uniform(2.0, 3.2))

        r2 = call("dwapp_task_dwReceive", {"id": tid}, [tid], cookie, eid)
        d = r2.get("data") or {}
        gain = float(d.get("giveScoreNum") or 0)
        if d.get("success"):
            total += gain
            done += 1
            log("  · %s ｜ ✅ +%.2f 充值金" % (name, gain))
        else:
            em = d.get("errorMsg") or r2.get("msg") or ""
            if str(d.get("errorCode")) == "441":
                log("  · %s ｜ 今日已完成" % name)
            else:
                log("  · %s ｜ ❌ %s(%s)" % (name, em, d.get("errorCode")))
        time.sleep(random.uniform(1.8, 3.0))

    log("  小计：完成 %d 个任务，获得 %.2f 充值金" % (done, total))
    return total


def main():
    raw = os.environ.get("JD_COOKIE", "").strip()
    if not raw:
        log("未配置环境变量 JD_COOKIE")
        return 1
    cookies = [c.strip() for c in raw.replace("\n", "&").split("&") if c.strip()]
    eids = [e.strip() for e in os.environ.get("JD_EID", "").split("&")] if os.environ.get("JD_EID") else []

    log("京东·积分加油站 每日任务  共 %d 个账号" % len(cookies))
    grand = 0.0
    for i, ck in enumerate(cookies, 1):
        eid = eids[i - 1] if len(eids) >= i else ""
        try:
            grand += run_account(i, ck, eid)
        except Exception as e:
            log("  账号[%d] 异常：%s" % (i, e))
        if i < len(cookies):
            time.sleep(random.uniform(3, 6))

    log("=" * 46)
    log("全部完成，本次共获得 %.2f 充值金" % grand)
    return 0


if __name__ == "__main__":
    sys.exit(main())
