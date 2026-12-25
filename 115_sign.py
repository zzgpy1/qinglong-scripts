#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
115 签到（青龙版 v1）

环境变量
  115_COOKIE       必填，浏览器里 115.com 的完整 cookie；多账号用 # 分隔
  PUSH_PLUS_TOKEN  可选，推送用

说明
  115 官方已关闭网页端签到，POST /user/sign 固定回 180002「请用App进行签到」。
  本脚本每天做四件事：验登录 → 查签到状态 → 尝试签到 → 推送结果。
  官方哪天恢复网页签到，这里不用改代码就会自动签上。
"""
import os
import sys
import time

import requests

BASE = "https://webapi.115.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36")
TIMEOUT = 20

try:
    from notify import send as _push
except Exception:
    _push = None


def mask(text):
    text = str(text or "")
    if len(text) <= 4:
        return text
    if len(text) <= 8:
        return text[:2] + "***" + text[-1]
    return text[:3] + "*****" + text[-3:]


def load_cookies():
    raw = (os.getenv("115_COOKIE") or os.getenv("CK115_COOKIE")
           or os.getenv("PAN115_COOKIE") or "").strip()
    if not raw:
        return []
    raw = raw.replace("\r", "\n")
    items = []
    for block in raw.split("\n"):
        for piece in block.split("#"):
            piece = piece.strip()
            if not piece:
                continue
            for prefix in ("Cookie:", "cookie:"):
                if piece.startswith(prefix):
                    piece = piece[len(prefix):].strip()
            items.append(piece)
    return items


def new_session(cookie):
    s = requests.Session()
    s.trust_env = False
    s.headers.update({
        "User-Agent": UA,
        "Cookie": cookie,
        "Referer": "https://115.com/?ct=sign",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
    })
    return s


def run_one(cookie, index):
    out = []
    s = new_session(cookie)

    # 1. 登录校验
    try:
        info = s.get(BASE + "/user/info", timeout=TIMEOUT).json()
    except Exception as exc:
        return [f"账号{index}｜❌ 请求异常：{exc}"]
    if not info.get("state"):
        return [f"账号{index}｜❌ Cookie 失效：{info.get('error')}"]

    account = mask(info.get("data"))
    out.append(f"账号{index}｜👤 已登录：{account}")

    # 2. 签到状态
    status = {}
    try:
        status = s.get(BASE + "/user/check_sign", timeout=TIMEOUT).json()
    except Exception:
        pass
    if status.get("state"):
        data = status.get("data") or {}
        out.append(f"账号{index}｜📋 签到状态：可签到={data.get('is_new_sign')}")

    # 3. 尝试签到
    try:
        resp = s.post(BASE + "/user/sign", timeout=TIMEOUT).json()
    except Exception as exc:
        out.append(f"账号{index}｜❌ 签到请求异常：{exc}")
        return out

    if resp.get("state"):
        reward = resp.get("data") or {}
        out.append(f"账号{index}｜✅ 签到成功：{reward}")
        return out

    code = resp.get("error_code") or resp.get("errno")
    msg = resp.get("error") or ""
    if code == 180002 or "App" in msg:
        out.append(f"账号{index}｜⚠️ 115 官方已关闭网页签到（{code}：{msg}），只能等官方恢复")
    elif code == 990001:
        out.append(f"账号{index}｜❌ 登录态已过期，请重新导出 cookie")
    else:
        out.append(f"账号{index}｜❌ 签到失败（{code}：{msg}）")
    return out


def main():
    cookies = load_cookies()
    if not cookies:
        print("❌ 没有找到 115_COOKIE 环境变量")
        sys.exit(1)

    print(f"==== 115 签到开始｜共 {len(cookies)} 个账号 ====")
    report = []
    for i, ck in enumerate(cookies, 1):
        lines = run_one(ck, i)
        for line in lines:
            print(line)
        report.extend(lines)
        if i < len(cookies):
            time.sleep(3)

    print("\n==== 结果汇总 ====")
    body = "\n".join(report)
    print(body)

    if _push:
        try:
            _push("115 签到结果", body)
            print("📨 已推送")
        except Exception as exc:
            print(f"📨 推送失败：{exc}")


if __name__ == "__main__":
    main()
