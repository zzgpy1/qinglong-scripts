#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cron: 30 7,12 * * *
new Env('天翼云盘签到');

============================================================
 天翼云盘 · 每日签到（青龙面板版）
------------------------------------------------------------
 使用说明：https://mp.weixin.qq.com/s/lhBnJT27a4Bihshh7tMWEg
 脚本更新：公众号「Today羊毛」回复 天翼云盘
 作者：公众号「Today羊毛」
 版本：v1.1
============================================================
"""

import datetime
import os
import random
import re
import socket
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
import rsa
import urllib3.util.connection as urllib3_cn

if os.environ.get("TIANYIYUN_FORCE_IPV4", "1").strip() != "0":
    urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

CURRENT_DIR = Path(__file__).resolve().parent
PARENT_DIR = CURRENT_DIR.parent
for p in (CURRENT_DIR, PARENT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

try:
    from notify import send
except ImportError:
    def send(title, content):
        pass


APP_UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)
SIGN_UA = (
    "Mozilla/5.0 (Linux; Android 10; KB2000 Build/QKQ1.191222.002; wv) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/87.0.4280.141 "
    "Mobile Safari/537.36 Ecloud/9.0.6 Android/29 clientId/538135150693412 "
    "clientModel/KB2000 clientChannelId/qq proVersion/1.0.6"
)


def log(msg: str) -> None:
    now_str = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{now_str}] {msg}", flush=True)


def mask_account(account: str) -> str:
    acc = account.strip()
    if len(acc) >= 7:
        return f"{acc[:3]}****{acc[-4:]}"
    if len(acc) >= 4:
        return f"****{acc[-4:]}"
    return "***"


def print_account_banner(idx: int, total: int, tag: str) -> None:
    prefix = f"-------- 账号 {idx}/{total} · {tag} "
    sep = "-" * max(15, 60 - len(prefix.encode("gbk", "ignore")))
    print(f"\n{prefix}{sep}", flush=True)


def load_accounts():
    accounts = []
    single_env = os.environ.get("TIANYIYUN_ACCOUNT", "").strip()
    if single_env:
        raw_items = (
            single_env.replace("\r\n", "\n").replace("\n", "#").split("#")
        )
        for item in raw_items:
            item = item.strip()
            if not item or "&" not in item:
                continue
            user, pwd = item.split("&", 1)
            if user.strip() and pwd.strip():
                accounts.append((user.strip(), pwd.strip()))
        if accounts:
            return accounts

    ty_users = [
        x.strip()
        for x in os.environ.get("ty_username", "").split("&")
        if x.strip()
    ]
    ty_pwds = [
        x.strip()
        for x in os.environ.get("ty_password", "").split("&")
        if x.strip()
    ]
    for user, pwd in zip(ty_users, ty_pwds):
        accounts.append((user, pwd))
    return accounts


def rsa_encrypt(pub_key: str, text: str) -> str:
    pem = f"-----BEGIN PUBLIC KEY-----\n{pub_key}\n-----END PUBLIC KEY-----"
    pubkey = rsa.PublicKey.load_pkcs1_openssl_pem(pem.encode("utf-8"))
    return rsa.encrypt(text.encode("utf-8"), pubkey).hex().upper()


def fetch_encrypt_conf(session: requests.Session):
    resp = session.post(
        "https://open.e.189.cn/api/logbox/config/encryptConf.do",
        data={"appId": "cloud"},
        headers={
            "Referer": "https://open.e.189.cn/",
            "Origin": "https://open.e.189.cn",
        },
        timeout=15,
    )
    resp.raise_for_status()
    payload = resp.json()
    if str(payload.get("result")) != "0" or not payload.get("data"):
        raise RuntimeError(f"获取加密配置失败: {payload}")
    data = payload["data"]
    pub_key = data.get("pubKey")
    pre = data.get("pre", "{NRP}")
    if not pub_key:
        raise RuntimeError("加密配置缺少 pubKey")
    return pub_key, pre


def login(username: str, password: str):
    session = requests.Session()
    session.headers.update({"User-Agent": APP_UA})

    try:
        url_token = (
            "https://m.cloud.189.cn/udb/udb_login.jsp"
            "?pageId=1&pageKey=default&clientType=wap"
            "&redirectURL=https://cloud.189.cn/web/main/"
        )
        r = session.get(url_token, timeout=15)
        r.raise_for_status()
        match = re.search(r"href\s*=\s*'([^']*autoLogin[^']*)'", r.text)
        if not match:
            log("登录失败: 未找到动态登录入口")
            return None

        r = session.get(match.group(1), allow_redirects=True, timeout=15)
        r.raise_for_status()
        parsed = urlparse(r.url)
        params = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        r = session.post(
            "https://open.e.189.cn/api/logbox/oauth2/wap/appConf.do",
            params=params,
            timeout=15,
        )
        r.raise_for_status()
        conf = r.json()
        if str(conf.get("result", "-1")) != "0":
            log(f"登录失败: 获取登录配置失败 ({conf.get('msg', '未知错误')})")
            return None

        conf_data = conf["data"]
        lt = conf_data["lt"]
        return_url = conf_data["returnUrl"]
        param_id = conf_data["paramId"]
        account_type = conf_data.get("accountType", "02")
        session.headers.update({"lt": lt})

        pub_key, pre = fetch_encrypt_conf(session)
        username_enc = rsa_encrypt(pub_key, username)
        password_enc = rsa_encrypt(pub_key, password)

        form_data = {
            "appKey": "cloud",
            "accountType": account_type,
            "userName": f"{pre}{username_enc}",
            "password": f"{pre}{password_enc}",
            "validateCode": "",
            "captchaToken": "",
            "returnUrl": return_url,
            "mailSuffix": "@189.cn",
            "paramId": param_id,
        }
        headers = {
            "Referer": "https://open.e.189.cn/",
            "Origin": "https://open.e.189.cn",
            "lt": lt,
        }
        r = session.post(
            "https://open.e.189.cn/api/logbox/oauth2/loginSubmit.do",
            data=form_data,
            headers=headers,
            timeout=15,
        )
        r.raise_for_status()
        result = r.json()
        if str(result.get("result", -1)) != "0":
            log(f"登录失败: {result.get('msg', '未知错误')}")
            return None

        to_url = result.get("toUrl")
        if not to_url:
            log("登录失败: 响应缺少 toUrl")
            return None

        session.get(to_url, allow_redirects=True, timeout=15)
        log("登录成功")
        return session
    except Exception as exc:
        log(f"登录异常: {exc}")
        return None


def user_sign(session: requests.Session):
    rand = str(round(time.time() * 1000))
    headers = {
        "User-Agent": SIGN_UA,
        "Referer": "https://m.cloud.189.cn/zhuanti/2016/sign/index.jsp?albumBackupOpened=1",
        "Accept": "application/json;charset=UTF-8",
    }
    endpoints = [
        f"https://cloud.189.cn/mkt/userSign.action?rand={rand}&clientType=TELEANDROID&version=9.0.6&model=KB2000",
        f"https://api.cloud.189.cn/mkt/userSign.action?rand={rand}&clientType=TELEANDROID&version=9.0.6&model=KB2000",
    ]
    last_err = None
    for url in endpoints:
        try:
            resp = session.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict) and ("isSign" in data or "netdiskBonus" in data):
                return data
            last_err = f"返回结构异常: {data}"
        except Exception as exc:
            last_err = str(exc)
    raise RuntimeError(last_err or "签到请求失败")


def main() -> None:
    accounts = load_accounts()
    if not accounts:
        log("未检测到天翼云盘账号，请配置 TIANYIYUN_ACCOUNT 或 ty_username/ty_password")
        return

    log(f"天翼云盘签到启动，共加载 {len(accounts)} 个账号")
    summary_lines = []
    total = len(accounts)

    for idx, (username, password) in enumerate(accounts, start=1):
        tag = mask_account(username)
        print_account_banner(idx, total, tag)

        session = login(username, password)
        if not session:
            summary_lines.append(f"账号 {idx} ({tag}): 登录失败")
        else:
            time.sleep(random.uniform(3.0, 5.0))
            try:
                data = user_sign(session)
                is_sign = str(data.get("isSign", "")).lower() == "true"
                bonus = data.get("netdiskBonus", 0)
                if is_sign:
                    msg = f"今日已签到 (+{bonus}M)"
                else:
                    msg = f"签到成功 (+{bonus}M)"
                log(msg)
                summary_lines.append(f"账号 {idx} ({tag}): {msg}")
            except Exception as exc:
                log(f"签到异常: {exc}")
                summary_lines.append(f"账号 {idx} ({tag}): 签到异常 ({exc})")

        if idx < total:
            cooldown = random.uniform(10.0, 16.0)
            log(f"账号间冷却 {cooldown:.1f} 秒")
            time.sleep(cooldown)

    if summary_lines:
        report = "\n".join(summary_lines)
        print("", flush=True)
        log("正在发送青龙通知推送...")
        send("天翼云盘签到", report)
        log("全部账号执行完毕")


if __name__ == "__main__":
    main()
