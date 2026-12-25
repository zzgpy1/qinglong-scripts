"""
cron "13 18 * * *" script-path=quark_sign_fixed.py,tag=夸克签到
new Env('夸克签到-修复版')

改动要点（相对原脚本）：
1. 请求带手机 UA / Referer。drive-m.quark.cn 对 python-requests 默认 UA 很敏感，
   裸请求经常直接返回 data:null，账号能认出来但拿不到签到信息。
2. 支持把抓包得到的 kps / sign / vcode 拼在 cookie 后面：
       QUARK_COOKIE = 一串cookie;kps=xxx&sign=xxx&vcode=xxx
   现在的 growth/info 大多要这三个参数，光有网页版 cookie 基本签不动。
3. growth/info 失败不再静默：打印 HTTP 状态码和接口返回的 code/message，
   然后仍然尝试直接调 growth/sign 兜底。
4. 所有接口字段取值都做了保护，字段改版不会直接抛 KeyError 中断整个脚本。
5. 每个账号独立 try，一个号炸了不影响后面的号。
6. 默认不再随机延迟（MAX_RANDOM_DELAY 默认 0），青龙里看到的就是真实耗时。
"""
import os
import re
import sys
import json
import time
import random
import requests
from datetime import datetime, timedelta

# ---------------- 通知 ----------------
hadsend = False
send = None
try:
    from notify import send          # noqa: F401
    hadsend = True
    print("✅ 已加载notify.py通知模块")
except ImportError:
    print("⚠️  未加载通知模块，跳过通知功能")


def Push(contents):
    if hadsend:
        try:
            send('夸克签到', contents)
            print('✅ notify.py推送成功')
        except Exception as e:                                   # noqa: BLE001
            print(f'❌ notify.py推送失败: {e}')
    else:
        print('📢 夸克签到')
        print(f'📄 {contents}')


# ---------------- 随机延迟 ----------------
max_random_delay = int(os.getenv("MAX_RANDOM_DELAY", "0"))
random_signin = os.getenv("RANDOM_SIGNIN", "false").lower() == "true"


def format_time_remaining(seconds):
    if seconds <= 0:
        return "立即执行"
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if hours > 0:
        return f"{hours}小时{minutes}分{secs}秒"
    if minutes > 0:
        return f"{minutes}分{secs}秒"
    return f"{secs}秒"


def wait_with_countdown(delay_seconds):
    if delay_seconds <= 0:
        return
    print(f"夸克签到需要等待 {format_time_remaining(delay_seconds)}")
    remaining = delay_seconds
    while remaining > 0:
        if remaining <= 10 or remaining % 10 == 0:
            print(f"倒计时: {format_time_remaining(remaining)}")
        step = 1 if remaining <= 10 else min(10, remaining)
        time.sleep(step)
        remaining -= step


# ---------------- 环境变量 ----------------
def get_env():
    raw = os.environ.get("QUARK_COOKIE") or ""
    if not raw.strip():
        print('❌未添加QUARK_COOKIE变量')
        sys.exit(0)
    # 一行一个账号，也支持 && 分隔；顺手清掉粘贴时带进来的回车和空格
    parts = re.split(r'\n|&&', raw)
    cookies = []
    for p in parts:
        p = p.strip().strip('"').strip("'").strip()
        if p:
            cookies.append(p)
    if not cookies:
        print('❌QUARK_COOKIE是空的')
        sys.exit(0)
    return cookies


# 手机端 UA：drive-m 这套接口按移动端处理，带 PC 或 requests 默认 UA 容易被拒绝
UA = ("Mozilla/5.0 (Linux; Android 13; SM-G988N) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36 Quark/6.9.5.360")


def split_sign_params(raw):
    """从 cookie 串里拆出 kps / sign / vcode，剩下的才是真正的 Cookie 头。

    支持的写法（从夸克 APP 抓包 growth/info 的完整 URL 里取）：
        ...;kps=xxxx&sign=xxxx&vcode=xxxx
    """
    kps = sign = vcode = ''
    m = re.search(r'[;&]?\s*kps=([^&;\s]+)', raw)
    if m:
        kps = m.group(1)
    m = re.search(r'[;&]?\s*sign=([^&;\s]+)', raw)
    if m:
        sign = m.group(1)
    m = re.search(r'[;&]?\s*vcode=([^&;\s]+)', raw)
    if m:
        vcode = m.group(1)
    # 把参数段从 cookie 里摘掉，Cookie 头只留真正的键值对
    cookie = re.sub(r'[;&]?\s*kps=[^&;\s]+', '', raw)
    cookie = re.sub(r'[;&]?\s*sign=[^&;\s]+', '', cookie)
    cookie = re.sub(r'[;&]?\s*vcode=[^&;\s]+', '', cookie)
    cookie = cookie.strip().strip(';').strip()
    return cookie, kps, sign, vcode


class Quark:
    def __init__(self, raw):
        self.raw = raw
        self.cookie, self.kps, self.sign, self.vcode = split_sign_params(raw)
        self.sess = requests.Session()

    # ---------- 基础 ----------
    def _headers(self, extra=None):
        h = {
            "content-type": "application/json",
            "cookie": self.cookie,
            "user-agent": UA,
            "referer": "https://pan.quark.cn/",
            "origin": "https://pan.quark.cn",
            "accept": "application/json, text/plain, */*",
        }
        if extra:
            h.update(extra)
        return h

    def _growth_query(self):
        q = {"pr": "ucpro", "fr": "pc", "uc_param_str": "",
             "__t": str(int(time.time() * 1000))}
        if self.kps:
            q["kps"] = self.kps
        if self.sign:
            q["sign"] = self.sign
        if self.vcode:
            q["vcode"] = self.vcode
        return q

    def _req(self, method, url, **kw):
        """统一请求：超时、异常都收成 (json, err)，不让一个账号把整个脚本带崩。"""
        kw.setdefault("timeout", 15)
        try:
            r = self.sess.request(method, url, **kw)
        except Exception as e:                                   # noqa: BLE001
            return None, f"请求异常 {type(e).__name__}: {e}"
        txt = (r.text or "")[:300]
        try:
            j = r.json()
        except ValueError:
            return None, f"HTTP {r.status_code}，返回的不是 JSON：{txt}"
        if r.status_code != 200:
            return j, f"HTTP {r.status_code}，{txt}"
        return j, ""

    # ---------- 三个接口 ----------
    def get_account_info(self):
        j, err = self._req("GET", "https://pan.quark.cn/account/info",
                           headers=self._headers(),
                           params={"fr": "pc", "platform": "pc"})
        if j and j.get("data"):
            return j["data"], ""
        if j:
            code = j.get("code")
            m = j.get("message") or ""
            return None, err or f"code={code} message={m}"
        return None, err or "接口无响应"

    def get_growth_info(self):
        j, err = self._req("GET",
                           "https://drive-m.quark.cn/1/clouddrive/capacity/growth/info",
                           headers=self._headers(), params=self._growth_query())
        if j and j.get("data"):
            return j["data"], ""
        msg = err or ""
        if j:
            code = j.get("code")
            m = j.get("message") or ""
            if not msg:
                msg = f"code={code} message={m}" if (m or code != 0) else \
                      "code=0 但 data 为空（多半是缺 kps/sign/vcode）"
            hint = ""
            if str(code) in ("401", "40001", "-1") or "param" in str(m).lower():
                hint = "（多半是缺 kps/sign/vcode，见脚本开头的说明）"
            return None, msg + hint
        return None, msg or "未知错误"

    def growth_sign(self):
        payload = {"sign_cyclic": True}
        j, err = self._req("POST",
                           "https://drive-m.quark.cn/1/clouddrive/capacity/growth/sign",
                           headers=self._headers(), params=self._growth_query(),
                           json=payload)
        if j and j.get("data") is not None:
            return True, j["data"], ""
        code = (j or {}).get("code")
        m = (j or {}).get("message") or err or "未知错误"
        return False, None, f"code={code} message={m}"

    # ---------- 主流程 ----------
    def do_sign(self):
        lines = []

        account, err = self.get_account_info()
        if not account:
            return f"❌ 登录失败，cookie 无效：{err}"

        nick = account.get("nickname") or account.get("nick_name") or "未知昵称"
        lines.append(f"昵称: {nick}（UID {account.get('user_id') or account.get('uid') or '-'}）")

        growth, gerr = self.get_growth_info()
        cap = (growth or {}).get("cap_sign") or {}

        # 1) 能读到签到信息：按状态决定签还是不签
        if growth and cap:
            total = growth.get("total_capacity")
            if total:
                lines.append(f"当前容量: {int(total) / 1024 / 1024 / 1024:.2f} GB")
            if cap.get("sign_daily"):
                reward = int(cap.get("sign_daily_reward") or 0) / 1024 / 1024
                lines.append(f"✅ 今日已签到（今日 +{reward:.0f}MB），"
                             f"连签 {cap.get('sign_progress')}/{cap.get('sign_target')}")
                return "\n".join(lines)

            ok, data, serr = self.growth_sign()
            if ok:
                reward = 0
                if isinstance(data, dict):
                    reward = int(data.get("sign_daily_reward") or 0) / 1024 / 1024
                prog = cap.get("sign_progress") or 0
                target = cap.get("sign_target") or 0
                lines.append(f"✅ 签到成功，领取 +{reward:.0f}MB，"
                             f"连签 {int(prog) + 1}/{target}")
            else:
                lines.append(f"❌ 签到失败：{serr}")
            return "\n".join(lines)

        # 2) 读不到签到信息：照样试一次 sign，把服务端的原话带回来
        lines.append(f"⚠️ 读取签到状态失败：{gerr}")
        ok, data, serr = self.growth_sign()
        if ok:
            d = data if isinstance(data, dict) else {}
            raw = json.dumps(d, ensure_ascii=False)[:200]
            if "sign_daily_reward" in d:
                reward = int(d.get("sign_daily_reward") or 0) / 1024 / 1024
                lines.append(f"✅ 签到成功，领取 +{reward:.0f}MB（回执：{raw}）")
            elif d:
                lines.append(f"✅ 签到接口已受理，回执：{raw}")
            else:
                lines.append("ℹ️ 签到接口回执为空：今天已经签过（或已在手机上领过），"
                             "明天不用手动，脚本自己会领")
        else:
            if "已签" in str(serr) or "already" in str(serr).lower():
                lines.append(f"ℹ️ 服务端说今天已经签过了：{serr}")
            else:
                lines.append(f"❌ 签到失败：{serr}")
                if not (self.kps and self.sign and self.vcode):
                    lines.append("   这条 cookie 里没有 kps/sign/vcode，"
                                 "现在的签到接口大多要这三个参数，"
                                 "按下面说明抓一次补上再跑。")
        return "\n".join(lines)


def main():
    cookies = get_env()
    print(f"✅检测到共 {len(cookies)} 个夸克账号\n")
    blocks = []
    for i, ck in enumerate(cookies):
        head = f"🙍🏻‍♂️ 第{i + 1}个账号"
        try:
            body = Quark(ck).do_sign()
        except Exception as e:                                   # noqa: BLE001
            body = f"❌ 这个账号处理时出异常：{type(e).__name__}: {e}"
        blocks.append(head + "\n" + body)
        if i < len(cookies) - 1:
            delay = random.uniform(3, 8)
            print(f"随机等待 {delay:.1f} 秒后处理下一个账号...")
            time.sleep(delay)

    msg = "\n\n".join(blocks)
    print(msg)
    Push(msg)
    return msg


if __name__ == "__main__":
    print(f"==== 夸克网盘签到开始 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ====")
    if random_signin and max_random_delay > 0:
        delay_seconds = random.randint(0, max_random_delay)
        if delay_seconds > 0:
            signin_time = datetime.now() + timedelta(seconds=delay_seconds)
            print(f"随机模式: 延迟 {format_time_remaining(delay_seconds)} 后签到")
            print(f"预计签到时间: {signin_time.strftime('%H:%M:%S')}")
            wait_with_countdown(delay_seconds)
    print("----------夸克网盘开始尝试签到----------")
    main()
    print("----------夸克网盘签到执行完毕----------")
    print(f"==== 夸克签到完成 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ====")
