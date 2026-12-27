# 青龙签到脚本集

自己用的一套青龙签到脚本，7 个站点 + 一键装依赖 + 一键收敛任务。

换机器、重装容器时，**订阅一次 + 跑一条命令**就能恢复到能签到的状态。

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
| `setup_tasks.py` | **一键收敛任务：建 9 个任务 + 清掉订阅产生的重复任务** |

附带 `notify.py`、`sendNotify.js`、`jd/jd_security.js`、`jd/jd_token.json` 等运行依赖文件。

---

## 新机器怎么用

### 最省事：一条命令（不会碰到粘贴报错）

在 NAS 上执行：

```bash
sh bootstrap.sh http://192.168.1.4:5700 zzgpy 面板密码
```

它做的事：直接调面板 API 建好订阅（名称 `zzgpy1_qinglong-scripts`、分支 `main`、依赖文件 `dependences`、**黑名单 `notify|sendNotify|jd_security`**、定时 `0 0 * * *` 全部预设）→ 立即运行一次 → 轮询到新定时任务出现 → 打印下一步。

重复执行只会复用已有订阅再跑一次，不会建出第二条，也**不会去改已有订阅的字段**。只看不跑：`DRY=1 sh bootstrap.sh ...`

> 脚本被订阅拉到 `/ql/data/repo/zzgpy1_qinglong-scripts_main/bootstrap.sh` 后，也可以直接 `docker exec qinglong sh /ql/data/repo/zzgpy1_qinglong-scripts_main/bootstrap.sh http://127.0.0.1:5700 用户名 密码`。

### 面板里粘一串（会遇到 alias 报错，看下面那条）

新建订阅弹窗的「名称」框提示语就是"支持拷贝 ql repo/raw 命令，粘贴导入"——青龙对 **window 的 paste 事件**做了监听，弹窗开着时把下面整行粘到任意输入框，就会自动解析并填好类型/链接/白名单/黑名单/依赖文件/分支/唯一值：

```
ql repo https://github.com/zzgpy1/qinglong-scripts.git "" "notify|sendNotify|jd_security" "dependences" "main"
```

粘完只剩「名称」要手填一个（例如 `青龙签到`），点确定，再点运行即可。

**黑名单那一栏是必须的**：青龙订阅是「仓库里每个脚本文件建一条任务」，`notify.py`、`sendNotify.js`、`jd/jd_security.js` 只是被 import 的运行库，不拉黑就会在定时任务里多出 `notify.py`、`sendNotify.js`、`jd_security.js` 这类条目，每跑一次必报错。黑名单只决定「建不建任务」，文件照常拉取，任务里的 import 不受影响。

**空参数必须写 `""` 占位，不能省略**：参数按位置解析（第 3 个白名单、第 4 个黑名单、第 5 个依赖文件、第 6 个分支），少写一个 `""`，`dependences` 就会被当成黑名单，分支也会跟着错位。

#### 粘完点确定报错（`Invalid subscription alias`）

**症状**：弹窗里看着都填对了，点确定就是提交不了，报唯一值非法。

**原因**：不是参数写错，是从聊天窗口/网页复制过来的串里混进了看不见的字符（零宽空格 U+200B、BOM U+FEFF 等，属 Unicode `Cf` 类）。青龙后端校验唯一值用的是 `/^[^\s\\\p{C}]+$/u`，这类字符直接判非法返回 400；而前端只有「链接」框有格式校验，「分支」「唯一值」不校验，所以界面上完全看不出问题。

**已验证有效的解法（两步）**：

1. **把「分支」框整个删空，手打 `main`**——唯一值会跟着重算成干净的 `仓库名_main`
2. 若链接框漏了 `.git` 也会报同类错（此时链接框下方会有红字「链接与模式不匹配」，唯一值只剩 `_main`），补上 `.git` 即可

**根治**：别整串粘。只把仓库链接粘进「链接」框，其余字段按下面表格手填；或者直接用 `bootstrap.sh`，它走 API，根本不经过剪贴板。

### 手动建：第 1 步 订阅

青龙面板 →「订阅管理」→ 新建订阅：

| 字段 | 填什么 |
|---|---|
| 名称 | `zzgpy1_qinglong-scripts`（**必须用这个名**，见下方说明） |
| 类型 | 公开仓库 |
| 链接 | `https://github.com/zzgpy1/qinglong-scripts.git` |
| 分支 | `main` |
| 白名单 | 留空（全量同步） |
| 黑名单 | `notify|sendNotify|jd_security`（**必填**） |
| 依赖文件 | `dependences` |
| 定时类型 | crontab |
| 定时规则 | `0 0 * * *` |

保存后点「运行」。实测落地目录是 `/ql/data/repo/zzgpy1_qinglong-scripts_main/`——分支名被拼进了目录名。`setup_tasks.py` 以自己所在目录为准生成任务路径，所以带不带 `_main` 都能对上；但别照本文手抄绝对路径去建任务。

> 命令行订阅：`ql repo https://github.com/zzgpy1/qinglong-scripts.git "" "notify|sendNotify|jd_security" "dependences" "main"`

**容器连不上 GitHub 的情况**：青龙订阅走的是容器内 git，国内直连经常 135 秒超时。实测走宿主机代理可通：

```bash
docker exec -e https_proxy=http://192.168.1.175:7890 -e http_proxy=http://192.168.1.175:7890 \
  qinglong sh -c 'ql repo https://github.com/zzgpy1/qinglong-scripts.git'
```

（代理地址按自己环境改。也可以常驻：在 compose 里给 qinglong 加 `environment: - https_proxy=...`。）

### ⚠️ 订阅会自动建一堆乱七八糟的任务

青龙同步仓库时，会扫每个脚本头部的 `new Env('xxx')` 自动建定时任务，排程取脚本注释里的 cron。结果是：

- 没写 `new Env` 的脚本，任务名直接用文件名（`feiniu.js`、`115_sign.py`、`jd_daily.js`、`enshan_sign.py`、`jd_recharge_gold.py`）
- 没写黑名单时，`notify.py`、`sendNotify.js`、`jd_security.js` 这种辅助文件也被当成任务
- `sendNotify.js` 还会解析出错名（出现过 `d.assignmentName,`、`` `${AIBOTK_NAME}`, `` 这种）

**不用手动删，第 2 步的脚本会一次性收敛掉。**

### 第 2 步：一键装依赖 + 收敛任务

面板「定时任务」里点一次 **一键创建任务** 的「运行」就行（`setup_tasks.py` 里已经合进依赖检查，跑完依赖和任务一起到位）。

也可以用命令行：

```bash
docker exec qinglong sh -c 'cd /ql/data/repo/zzgpy1_qinglong-scripts_main && python3 setup_tasks.py'
```

跑完到面板看「定时任务」：只有 9 条，7 个签到任务启用，2 个工具任务禁用待命，重复的垃圾任务全清掉了。

也可以分两步：先只装依赖，确认没问题再收敛任务。

### 第 3 步：填环境变量

面板 →「环境变量」，变量名必须一字不差：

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

恩山不想用环境变量的话：

```bash
cp /ql/data/repo/zzgpy1_qinglong-scripts_main/enshan/config.example.json \
   /ql/data/repo/zzgpy1_qinglong-scripts_main/enshan/config.json
```

> `config.json` 在 `.gitignore` 里，不会被提交。**别把真实 cookie 提交到仓库。**

---

## 任务清单

`setup_tasks.py` 收敛后的结果：

| 任务名 | 排程 | 时间 | 状态 |
|---|---|---|---|
| 飞牛签到 | `0 0 * * *` | 每天 00:00 | 启用 |
| 115签到 | `10 7 * * *` | 每天 07:10 | 启用 |
| 京东每日任务 | `20 7 * * *` | 每天 07:20 | 启用 |
| 恩山签到 | `30 8 * * *` | 每天 08:30 | 启用 |
| 天翼云盘 | `15 9 * * *` | 每天 09:15 | 启用 |
| 百度贴吧 | `15 9 * * *` | 每天 09:15 | 启用 |
| 夸克签到 | `0 10 * * *` | 每天 10:00 | 启用 |
| 一键安装依赖 | `0 0 1 1 *` | 不自动跑 | **禁用**，面板手动点运行 |
| 一键创建任务 | `0 0 1 1 *` | 不自动跑 | **禁用**，面板手动点运行 |

两个工具任务平时禁用，需要重装依赖或重建任务时，在面板里点一次「运行」就行。

想改时间，直接改面板或改 `setup_tasks.py` 里的 `TASKS` 再跑一次（按任务名覆盖，不会重复建）。

---

## 为什么要单独写装依赖的脚本

青龙面板「依赖管理」里这几项本来是空的，依赖是"野装"的 —— 直接装进容器目录，面板不登记。重装容器就全没了。

更麻烦的是青龙容器里有**两套** node 全局目录，两套都要有：

| 目录 | 谁管的 | 什么时候用 |
|---|---|---|
| `/ql/data/dep_cache/node/global/<n>/node_modules` | pnpm | 面板点「运行」执行 task 时 |
| `/usr/local/lib/node_modules` | npm | `docker exec` 进去手动跑时 |

只装一套的典型症状：面板能跑但命令行报 `Cannot find module 'axios'`，或者反过来。`@napi-rs/canvas` 更隐蔽——jsdom 会跨目录找它，缺了只在日志里出一条警告。

`install_deps.py` 两套都补：

- **Python**：`requests`、`rsa` → `/ql/data/dep_cache/python3/lib/python3.*/site-packages`
- **Node**：`axios`、`cheerio`、`jsdom`、`undici`、`@napi-rs/canvas` → dep_cache 所有 global 目录 + `/usr/local/lib/node_modules`（只补缺的）

幂等，已装好会跳过。跑完自动自检，逐项打印 OK / FAIL。

青龙容器是 Alpine（musl），canvas 会自动选 `linux-arm64-musl` 或 `linux-x64-musl` 平台包，不用手动指定。

> `undici` 是 `sendNotify.js` 的必需依赖（它用 undici 而不是原生 fetch）。以前 `dependences` 里漏了这一项，一旦 `sendNotify.js` 被当成任务跑就报 `Cannot find module 'undici'`，现已补上。

---

## 常见问题

**新建订阅提交报 `Invalid subscription alias`**
见上方「粘完点确定报错」一节：把「分支」框删空手打 `main` 即可，根因是粘贴带进了零宽字符。

**订阅跑完多出 `notify.py` / `sendNotify.js` / `jd_security.js` 任务**
订阅没填黑名单。补上 `notify|sendNotify|jd_security` 再跑一次；旧的那几条跑一次 `setup_tasks.py` 就清掉了。

**`jd/jd_token.json` 是干什么的，能不能删**
不能删。它是 `jd/jd_daily.js` 签名用的设备指纹（localStorage 里的 `WQ_*`、`JDst_rac_*` 等，**不含任何 cookie 或账号凭据**）。删了脚本会在启动阶段直接退出：`签名环境加载失败`。它跟本机环境绑定，换机器需要重新抓一份。

**任务报 `getaddrinfo EAI_AGAIN`**
容器 DNS 挂了。看 `/etc/resolv.conf` 是不是只有 `127.0.0.11`，在 compose 里加：

```yaml
dns:
  - 192.168.1.1
  - 223.5.5.5
```

然后 `docker compose up -d` 重建容器。

**`setup_tasks.py` 跑完面板里没看到变化**
刷新页面。还不行说明 crontab 重载失败，`docker restart qinglong` 一次。

**京东任务报签名失败**
`JD_COOKIE` 要含 `thor` 和 `light_key`（`pt_key` 不是必须的）。从 `m.jd.com` 的 Application → Cookies 整段复制。

**订阅后脚本在哪、任务路径为什么要写绝对路径**
脚本在 `/ql/data/repo/zzgpy1_qinglong-scripts_main/`。`task` 命令的路径解析规则在不同青龙版本上不一致（绝对路径、相对 `/ql/data/scripts`、相对 `/ql/data/repo` 都有），所以 `setup_tasks.py` 统一写成绝对路径，最稳。

---

## 回滚

`setup_tasks.py` 每次改 crontab 前会备份成 `/ql/data/config/crontab.list.bak-setup`。

依赖装坏了，删掉重装：

```bash
rm -rf /ql/data/dep_cache/node/global/*/node_modules/jsdom
python3 /ql/data/repo/zzgpy1_qinglong-scripts_main/install_deps.py
```

---

## 免责

自用配置，参考了多个开源签到脚本项目的思路。cookie 等凭据一律通过青龙环境变量注入，仓库里不留任何真实凭据。
