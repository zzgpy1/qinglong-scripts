# 青龙签到脚本集

自己用的一套青龙签到脚本，7 个站点 + 一键装依赖 + 一键建任务。

换机器、重装容器时，**订阅一次 + 跑一条命令**就恢复到能签到的状态，不用再一个个往面板里敲。

---

## 里面有什么

| 脚本 | 作用 |
|---|---|
| `feiniu.js` | 飞牛 NAS 每日签到 |
| `115_sign.py` | 115 网盘签到 |
| `jd/jd_daily.js` | 京东每日任务（含签到、领豆） |
| `enshan/enshan_sign.py` | 恩山论坛签到 |
| `tianyi.py` | 天翼云盘签到 |
| `tieba.py` | 百度贴吧签到 |
| `kuake.py` | 夸克网盘签到 |
| `install_deps.py` | **一键装齐所有 Python / Node 依赖** |
| `setup_tasks.py` | **一键把这 7 个脚本注册成定时任务** |

附带 `notify.py`、`sendNotify.js`、`jd/jd_security.js` 等运行依赖文件。

---

## 新机器怎么用

### 第 1 步：订阅

青龙面板 →「订阅管理」→ 新建订阅：

| 字段 | 填什么 |
|---|---|
| 名称 | 签到脚本 |
| 类型 | 公开仓库 |
| 链接 | `https://github.com/zzgpy1/qinglong-scripts.git` |
| 分支 | `main` |
| 定时类型 | crontab |
| 定时规则 | `0 0 * * *` |
| 白名单 | 留空（全量同步） |

保存后点「运行」。脚本会拉到 `/ql/data/repo/qinglong-scripts/`。

> 想用命令行也行：`ql repo https://github.com/zzgpy1/qinglong-scripts.git`

**仓库是私有的怎么订阅**：青龙拉私有仓库要把 PAT 塞进 URL：

```
https://<你的PAT>@github.com/zzgpy1/qinglong-scripts.git
```

PAT 用 fine-grained token，只勾这一个仓库的 `Contents: Read` 就够。别用会过期的临时 token，否则订阅同步会突然失败。

### 第 2 步：一键装依赖 + 建任务

容器里跑这一条：

```bash
docker exec qinglong sh -c 'cd /ql/data/repo/qinglong-scripts && python3 install_deps.py && python3 setup_tasks.py'
```

跑完打开面板，7 个任务已经躺在「定时任务」里，状态是启用。

也可以分两步：先只装依赖（`install_deps.py`），确认没问题再建任务（`setup_tasks.py`）。

### 第 3 步：填环境变量

面板 →「环境变量」，按下面这张表填。**变量名必须一字不差。**

| 变量名 | 对应任务 | 说明 |
|---|---|---|
| `FN_COOKIE` | 飞牛签到 | 飞牛 NAS 登录 cookie |
| `115_COOKIE` | 115签到 | 115 网盘 cookie |
| `JD_COOKIE` | 京东每日任务 | 京东 cookie，需含 `thor`、`light_key`、`pin` |
| `JD_EID` | 京东每日任务 | 京东设备 eid（可选） |
| `ES_COOKIE` | 恩山签到 | 恩山 cookie，或用 `enshan/config.json` 的 `cookie` 字段 |
| `TIANYIYUN_ACCOUNT` | 天翼云盘 | 账号，格式见脚本头部注释 |
| `TIANYIYUN_FORCE_IPV4` | 天翼云盘 | 填 `1` 强制 IPv4（可选） |
| `QUARK_COOKIE` | 夸克签到 | 夸克网盘 cookie |
| `TIEBA_COOKIE` | 百度贴吧 | 贴吧 cookie |
| `PUSH_PLUS_TOKEN` | 全部 | PushPlus 推送 token，不填就不推送 |

恩山不想用环境变量的话，复制 `enshan/config.example.json` 为 `enshan/config.json` 再填：

```bash
cp /ql/data/repo/qinglong-scripts/enshan/config.example.json /ql/data/repo/qinglong-scripts/enshan/config.json
```

> `config.json` 已在 `.gitignore` 里，不会被提交。**别把真实 cookie 提交到仓库。**

---

## 任务清单

`setup_tasks.py` 建出来的排程：

| 任务名 | 排程 | 时间 |
|---|---|---|
| 飞牛签到 | `0 0 * * *` | 每天 00:00 |
| 115签到 | `10 7 * * *` | 每天 07:10 |
| 京东每日任务 | `20 7 * * *` | 每天 07:20 |
| 恩山签到 | `30 8 * * *` | 每天 08:30 |
| 天翼云盘 | `15 9 * * *` | 每天 09:15 |
| 百度贴吧 | `15 9 * * *` | 每天 09:15 |
| 夸克签到 | `0 10 * * *` | 每天 10:00 |

想改时间，直接在面板里改，或者改 `setup_tasks.py` 里的 `TASKS` 再跑一次（会按任务名覆盖，不会重复建）。

---

## 为什么要单独写装依赖的脚本

青龙面板「依赖管理」里这几项本来是空的，依赖是"野装"的 —— 直接装进容器目录，面板不登记。重装容器就全没了。

而且 **Node 依赖只装在脚本目录是不够的**：

青龙跑 `task` 时，`jsdom` 是从全局依赖目录 `/ql/data/dep_cache/node/global/<n>/node_modules` 加载的。如果只把 `@napi-rs/canvas` 装在脚本自己的 `node_modules` 里，任务运行时会报找不到 canvas（京东任务会掉验证码相关能力）。

所以 `install_deps.py` 会同时处理：

- **Python**：`requests`、`rsa` → 装进 `/ql/data/dep_cache/python3/lib/python3.*/site-packages`
- **Node**：`axios`、`cheerio`、`jsdom`、`@napi-rs/canvas` → 装进所有 `/ql/data/dep_cache/node/global/*` 目录

脚本是幂等的，已经装好会跳过，重复跑没有副作用。跑完自动做一遍自检，逐项打印 OK / FAIL。

青龙容器是 Alpine（musl），canvas 装的是 `@napi-rs/canvas-linux-arm64-musl`（ARM 机器）或 `-x64-musl`（x86），由 npm 自动选平台包，不用手动指定。

---

## 常见问题

**任务跑起来报 `getaddrinfo EAI_AGAIN`**
容器 DNS 挂了。检查 `/etc/resolv.conf` 是否只有 `127.0.0.11`，在 compose 里加：

```yaml
dns:
  - 192.168.1.1
  - 223.5.5.5
```

然后 `docker compose up -d` 重建容器。

**`setup_tasks.py` 跑完面板里没看到任务**
先刷新页面。还不行说明 crontab 重载失败，重启一次容器：

```bash
docker restart qinglong
```

**京东任务报签名失败**
`JD_COOKIE` 要含 `thor` 和 `light_key`（`pt_key` 不是必须的）。从 `m.jd.com` 的 Application → Cookies 里整段复制。

**订阅后脚本在哪**
`/ql/data/repo/qinglong-scripts/`。`setup_tasks.py` 会把任务的命令写成绝对路径，所以脚本在 repo 目录也能正常跑，不需要往 `/ql/data/scripts/` 里搬。

---

## 回滚

`setup_tasks.py` 每次改 crontab 前会备份成 `/ql/data/config/crontab.list.bak-setup`。

依赖装坏了就删掉重装：

```bash
rm -rf /ql/data/dep_cache/node/global/*/node_modules/jsdom
python3 /ql/data/repo/qinglong-scripts/install_deps.py
```

---

## 免责

这些脚本是自用配置，参考了多个开源签到脚本项目的思路。cookie 等凭据一律通过青龙环境变量注入，仓库里不留任何真实凭据。
