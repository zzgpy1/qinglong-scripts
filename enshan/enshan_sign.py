# -*- coding: utf-8 -*-
"""
恩山论坛（right.com.cn）每日自动签到 —— 青龙终版 v4

【为什么这么写】
2026-12-23 用真实登录 cookie 实测过这个站：
  · plugin.php?id=erling_qd（二〇签到）以及 dsu_paulsign / k_misign / qiandao
    一律返回「插件不存在或已关闭」——站上已经没有签到插件，POST 签到这条路彻底死了。
  · home.php 的任何模块（个人中心 / 任务 / 积分明细）都被阿里云 ESA 人机验证拦住，
    纯 HTTP 进不去，滑块只有真浏览器能过。
  · 只有 forum.php 稳定放行（桌面 UA，约 10 万字节正常页，带昵称 / UID / 积分）。
所以本脚本做的是这个站真正能做的动作：每天自动访问论坛首页保持登录与活跃，
并读出昵称、UID、当前积分。不会再发无效的签到请求，也不会假装签到成功。

【cookie 从哪来】
优先级 1：环境变量 ES_COOKIE（青龙「环境变量」里配，多账号用换行分隔）
优先级 2：同目录 config.json 里的 "cookie" 字段
cookie 失效时脚本会明确报「cookie 已失效」，回电脑双击「恩山cookie_导出工具.py」重导即可。

【推送】
ES_PUSHPLUS_TOKEN / PUSHPLUS_TOKEN / config.json 的 PUSHPLUS_TOKEN，填了才推。

依赖：requests（青龙自带）
"""
import json
import os
import random
import re
import time

import requests

BASE = "https://www.right.com.cn/forum"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")

COOKIE_ENV = ("ES_COOKIE", "EN_COOKIE", "ENSHAN_COOKIE", "enshanck")
TOKEN_ENV = ("ES_PUSHPLUS_TOKEN", "PUSHPLUS_TOKEN")


def log(*a):
    print(*a, flush=True)


def env_first(names):
    for n in names:
        v = os.getenv(n)
        if v and v.strip():
            return v.strip()
    return ""


def load_config():
    for p in (CONFIG_PATH, os.path.join(os.getcwd(), "config.json")):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:                                        # noqa: BLE001
            continue
    return {}


def split_accounts(raw):
    """按 auth 票据个数判断账号数量，避免把 cookie 值里的 & 拆坏。"""
    raw = (raw or "").strip().strip('"').strip("'")
    if not raw:
        return []
    if raw.count("rHEX_2132_auth=") > 1:
        parts = re.split(r"[&\n]+", raw)
    else:
        parts = re.split(r"\n+", raw)
    return [p.strip() for p in parts if p.strip() and "rHEX_2132_auth=" in p]


def collect_accounts(cfg):
    accounts, seen = [], set()
    for ck in split_accounts(env_first(COOKIE_ENV)):
        m = re.search(r"rHEX_2132_auth=([^;]+)", ck)
        key = m.group(1) if m else ck[:40]
        if key not in seen:
            seen.add(key)
            accounts.append((ck, "环境变量"))
    for ck in split_accounts(str(cfg.get("cookie") or "")):
        m = re.search(r"rHEX_2132_auth=([^;]+)", ck)
        key = m.group(1) if m else ck[:40]
        if key not in seen:
            seen.add(key)
            accounts.append((ck, "config.json"))
    return accounts


def build_session(cookie_str):
    s = requests.Session()
    s.headers.update({
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": BASE + "/forum.php",
    })
    for kv in cookie_str.split(";"):
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        s.cookies.set(k.strip(), v.strip(), domain="www.right.com.cn")
    return s


def blocked(html):
    if not html:
        return "响应为空"
    if "nocaptcha" in html or "验证您是真人" in html:
        return "阿里云 ESA 人机验证页"
    if len(html) < 3000:
        return f"疑似拦截页（{len(html)} 字节）"
    return ""


def parse_nick(html):
    m = re.search(r'class="vwmy[^"]*"[^>]*>\s*<a[^>]*>([^<]{1,24})</a>', html or "")
    return m.group(1).strip() if m else ""


def parse_uid(html):
    m = re.search(r"space-uid-(\d+)\.html", html or "")
    return m.group(1) if m else ""


def parse_point(html):
    m = re.search(r"积分[:：]\s*(\d+)", html or "")
    return m.group(1) if m else "未知"


def get(s, path, **kw):
    last = ""
    for _ in range(2):
        try:
            r = s.get(BASE + path, timeout=25, allow_redirects=True, **kw)
            if not r.encoding or r.encoding.lower() in ("iso-8859-1", "ascii"):
                r.encoding = r.apparent_encoding or "utf-8"
            if r.status_code == 200:
                return r.text, r.status_code
            last = f"HTTP {r.status_code}"
        except Exception as e:                                   # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        time.sleep(2)
    return "", last


def push(token, content):
    if not token or "填入" in token:
        log("⚠️ 没配推送 token，跳过")
        return
    try:
        r = requests.post("https://www.pushplus.plus/send",
                          json={"token": token, "title": "恩山每日签到",
                                "content": content, "template": "html"},
                          timeout=15)
        j = r.json() if "json" in r.headers.get("content-type", "") else {}
        log("📨 PushPlus 已发送" if j.get("code") == 200 else f"⚠️ 推送返回：{r.text[:150]}")
    except Exception as e:                                       # noqa: BLE001
        log(f"❌ 推送失败：{e}")


def run_one(cookie_str, source, idx, total):
    log(f"\n===== 【{idx}/{total}】来源：{source} =====")
    s = build_session(cookie_str)

    log("· 访问 forum.php（本站签到 = 每日登录，这一步就是签到）")
    html, code = get(s, "/forum.php")
    b = blocked(html)
    if b:
        return False, f"❌ 账号{idx}：首页被拦（{b}，{code}）"
    if "action=logout" not in html:
        return False, (f"❌ 账号{idx}：cookie 已失效（游客态，{len(html)} 字节）\n"
                       f"　回电脑双击『恩山cookie_导出工具.py』重新导出，"
                       f"把新 cookie 换到 ES_COOKIE 或 config.json")
    nick = parse_nick(html)
    uid = parse_uid(html)
    point = parse_point(html)
    log(f"  ✅ 已登录：{nick or '未知'}{f'（UID {uid}）' if uid else ''}｜积分 {point}")

    log("· 顺带核对积分明细页（该站 home.php 挂 ESA，进不去不算失败）")
    credit, _ = get(s, "/home.php?mod=spacecp&ac=credit&showcredit=1")
    cb = blocked(credit)
    if cb:
        log(f"  ⚠️ 积分页被风控挡住（{cb}），跳过")
    else:
        p2 = parse_point(credit)
        if p2 != "未知":
            point = p2
        log(f"  积分明细页正常，积分 {point}")

    text = (f"✅ 账号{idx} {nick or ''} 签到完成<br>"
            f"UID：{uid or '未知'}<br>"
            f"当前积分：{point}<br>"
            f"说明：恩山无签到插件，签到即每日登录，已自动访问首页")
    return True, text


def main():
    if os.getenv("NO_RANDOM_DELAY") != "1":
        d = random.randint(0, 15)
        if d:
            log(f"🎲 随机延迟 {d} 秒…")
            time.sleep(d)

    cfg = load_config()
    accounts = collect_accounts(cfg)
    if not accounts:
        log("❌ 没找到 cookie：请到青龙「环境变量」新建 ES_COOKIE，"
            "值填电脑上『恩山cookie_导出工具.py』输出的那一整行")
        return

    token = env_first(TOKEN_ENV) or str(cfg.get("PUSHPLUS_TOKEN") or "")
    log(f"✅ 共 {len(accounts)} 个账号")

    results = []
    for i, (ck, src) in enumerate(accounts, 1):
        try:
            ok, text = run_one(ck, src, i, len(accounts))
        except Exception as e:                                   # noqa: BLE001
            import traceback
            traceback.print_exc()
            ok, text = False, f"❌ 账号{i} 异常：{type(e).__name__}: {e}"
        results.append((ok, text))
        if i < len(accounts):
            time.sleep(random.uniform(3, 8))

    log("\n===== 汇总 =====")
    for ok, t in results:
        log(("[成功] " if ok else "[失败] ") + t.replace("<br>", " / ").split("\n")[0])

    push(token, "<br>".join(t for _, t in results))


if __name__ == "__main__":
    main()
