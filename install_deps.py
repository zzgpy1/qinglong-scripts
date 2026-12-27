#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青龙一键安装依赖
new Env('一键安装依赖')

适配青龙 2.x（Debian/Alpine 容器）。幂等：已装好的不会重复折腾。

装两种：
  Python: requests, rsa
  Node  : axios, cheerio, jsdom, undici, @napi-rs/canvas

Node 依赖必须装进青龙的全局依赖目录（/ql/data/dep_cache/node/global/<n>/），
不能只装在脚本目录——青龙 task 运行时 jsdom 优先从全局目录解析，
装在脚本目录会导致 @napi-rs/canvas 找不到（踩过这个坑）。
"""

import os
import re
import sys
import glob
import subprocess

QL_DATA = "/ql/data"
PY_DEPS = ["requests", "rsa"]
NODE_DEPS = ["axios", "cheerio", "jsdom", "undici", "@napi-rs/canvas"]
CANVAS = "@napi-rs/canvas"
PY_MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"
NPM_MIRROR = "https://registry.npmmirror.com"


def log(*a):
    print(*a, flush=True)


def hr(title=""):
    log("=" * 58)
    if title:
        log(title)


def sh(cmd, cwd=None, timeout=1200):
    """执行命令，返回 (rc, 合并输出)"""
    try:
        r = subprocess.run(
            cmd, shell=True, cwd=cwd, timeout=timeout,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        return r.returncode, r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, "命令超时"
    except Exception as e:
        return 1, str(e)


# ---------------- Python ----------------

def py_site_packages():
    cands = sorted(glob.glob("%s/dep_cache/python3/lib/python3.*/site-packages" % QL_DATA))
    if cands:
        return cands[-1]
    import site
    paths = site.getsitepackages()
    return paths[0] if paths else "/usr/local/lib/python3.11/site-packages"


def py_ready():
    code = "import " + ", ".join(PY_DEPS)
    rc, _ = sh('%s -c "%s"' % (sys.executable, code), timeout=120)
    return rc == 0


def install_python():
    hr("Python 依赖")
    log("目标:", ", ".join(PY_DEPS))
    if py_ready():
        log("✅ 已齐全，跳过")
        return True

    site_dir = py_site_packages()
    log("安装目录:", site_dir)
    last = ""
    for extra in ("-i " + PY_MIRROR, ""):
        cmd = "%s -m pip install --target=%s --upgrade %s %s" % (
            sys.executable, site_dir, extra, " ".join(PY_DEPS))
        log("→ pip install %s" % ("(清华源)" if extra else "(官方源)"))
        rc, out = sh(cmd)
        last = out
        if rc == 0 and py_ready():
            log("✅ Python 依赖安装完成")
            return True

    log("❌ Python 依赖安装失败")
    log(last[-1200:])
    return False


# ---------------- Node ----------------

def node_major():
    """当前容器的 node 主版本号，青龙按它分全局依赖目录"""
    rc, out = sh("node -v", timeout=60)
    m = re.match(r"v(\d+)", out.strip())
    return m.group(1) if m else None


def node_globals():
    """列出青龙所有 node 全局依赖目录；全新容器还没跑过 node 任务时目录不存在，按 node 主版本自建"""
    base = "%s/dep_cache/node/global" % QL_DATA
    dirs = [p for p in glob.glob("%s/*" % base) if os.path.isdir(p)]
    if not dirs:
        major = node_major()
        if not major:
            return []
        target = os.path.join(base, major)
        os.makedirs(os.path.join(target, "node_modules"), exist_ok=True)
        log("⚠️ 全局依赖目录不存在，已按 node %s 自建: %s" % (major, target))
        dirs = [target]
    return sorted(dirs, key=lambda p: int(os.path.basename(p)) if os.path.basename(p).isdigit() else -1)


def node_ready(global_dir):
    code = ";".join("require('%s')" % d for d in NODE_DEPS)
    rc, _ = sh("node -e \"%s\"" % code, cwd=global_dir, timeout=180)
    return rc == 0


def ensure_system_deps():
    """
    青龙容器里有两套 node 全局目录：
      /ql/data/dep_cache/node/global/<n>/node_modules  → pnpm 管，task 运行时用这份
      /usr/local/lib/node_modules                      → npm 管，SSH / docker exec 手跑时用这份
    两套都补齐，才能保证"面板点运行"和"命令行手动跑"都不报模块缺失。
    """
    sys_dir = "/usr/local/lib/node_modules"
    if not os.path.isdir(sys_dir):
        return True

    missing = []
    for dep in NODE_DEPS:
        if not os.path.isdir(os.path.join(sys_dir, *dep.split("/"))):
            missing.append(dep)

    if not missing:
        log("  ✅ 系统目录已齐全")
        return True

    log("  → 系统目录补装: %s" % ", ".join(missing))
    rc, out = sh("npm i -g %s" % " ".join(missing), timeout=1200)
    if rc != 0:
        log("  ⚠️ 系统目录补装失败（不影响面板 task 运行，可忽略）")
        log(out[-600:])
        return False
    log("  ✅ 系统目录补装完成")
    return True


def install_node():
    hr("Node 依赖")
    log("目标:", ", ".join(NODE_DEPS))
    dirs = node_globals()
    if not dirs:
        log("❌ 没找到 /ql/data/dep_cache/node/global，确认这是青龙容器")
        return False

    ok_all = True
    for g in dirs:
        log("")
        log("▸ 目录:", g)
        if node_ready(g):
            log("  ✅ 已齐全，跳过")
            continue

        _, node_v = sh("node -v", timeout=60)
        log("  node:", node_v.strip() or "?")

        installed = False
        if sh("which pnpm")[0] == 0:
            rc, out = sh("pnpm add %s" % " ".join(NODE_DEPS), cwd=g)
            if rc == 0:
                installed = True
            else:
                log("  pnpm 失败，改用 npm")
        if not installed:
            rc, out = sh("npm i --no-save --no-package-lock --registry=%s %s"
                         % (NPM_MIRROR, " ".join(NODE_DEPS)), cwd=g)
            if rc != 0:
                log("  ❌ npm 失败")
                log(out[-1200:])
                ok_all = False
                continue

        if node_ready(g):
            log("  ✅ 安装完成")
        else:
            log("  ⚠️ 安装后仍加载异常，输出尾部：")
            rc2, out2 = sh("node -e \"require('jsdom')\"", cwd=g, timeout=120)
            log(out2[-800:])
            ok_all = False

    log("")
    log("▸ 系统全局目录 /usr/local/lib/node_modules")
    ensure_system_deps()

    return ok_all


# ---------------- 自检 ----------------

def report():
    hr("自检")
    rc, out = sh('%s -c "import requests, rsa, sys; print(sys.version.split()[0])"' % sys.executable)
    log("Python:", "OK" if rc == 0 else "FAIL")

    for g in node_globals():
        code = ("const p=['%s'];" % "','".join(NODE_DEPS)) + \
               "for(const m of p){try{require(m);console.log('  '+m+' OK')}catch(e){console.log('  '+m+' FAIL')}}"
        rc, out = sh("node -e \"%s\"" % code, cwd=g, timeout=120)
        log("Node (%s):" % os.path.basename(g))
        log(out.rstrip())


def main():
    hr("青龙一键安装依赖")
    log("时间:", subprocess.run(["date", "+%F %T"], stdout=subprocess.PIPE).stdout.decode().strip())
    log("Python:", sys.executable)

    p = install_python()
    n = install_node()
    report()

    hr("结果")
    log("Python 依赖:", "✅ 通过" if p else "❌ 失败")
    log("Node 依赖  :", "✅ 通过" if n else "❌ 失败")
    if p and n:
        log("全部就绪，可以跑签到任务了")
        return 0
    log("有失败项，往上翻日志，常见原因：网络不通 / 镜像源不可用")
    return 1


if __name__ == "__main__":
    sys.exit(main())
