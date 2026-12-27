<div align="center">

<h1>青龙签到脚本集</h1>

<p><strong>7 个站点的每日签到 · 一键装依赖 · 一键收敛任务</strong></p>

<p>
  <img src="https://img.shields.io/badge/%E7%AD%BE%E5%88%B0%E7%AB%99%E7%82%B9-7%20%E4%B8%AA-2ea44f?style=flat-square" alt="签到站点">
  <img src="https://img.shields.io/badge/%E9%9D%92%E9%BE%99-2.x-4f8cff?style=flat-square" alt="青龙 2.x">
  <img src="https://img.shields.io/badge/Python-3.x-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Node.js-18%2B-339933?style=flat-square&logo=nodedotjs&logoColor=white" alt="Node.js">
  <a href="https://github.com/zzgpy1/qinglong-scripts/commits/main"><img src="https://img.shields.io/github/last-commit/zzgpy1/qinglong-scripts?style=flat-square" alt="last commit"></a>
  <a href="https://github.com/zzgpy1/qinglong-scripts"><img src="https://img.shields.io/github/stars/zzgpy1/qinglong-scripts?style=flat-square" alt="stars"></a>
</p>

<p><sub>快速开始 · 仓库内容 · 黑名单 · 三步部署 · 任务清单 · 依赖 · 常见问题</sub></p>

</div>

---

自己用的一套青龙签到脚本。换机器、重装容器时，**订阅一次 + 跑一条命令**就能恢复到能签到的状态。

| 特点 | 具体怎么做 |
| --- | --- |
| **只建该建的任务** | 黑名单覆盖 6 个非任务文件，订阅后定时任务里只有 7 个签到 + 2 个禁用工具 |
| **不靠面板装依赖** | `install_deps.py` 把两套 node 全局目录、Python 包一次补齐，幂等可重跑 |
| **任务收敛不膨胀** | `setup_tasks.py` 按任务名 upsert，改时间改路径都不会越积越多 |
| **排污不靠手动** | 指向本仓库的重复与垃圾任务自动清掉，改 crontab 前自动备份 |

## 快速开始

两种建订阅的方式，任选一种：

| 方式 | 命令 / 操作 | 适用 |
| --- | --- | --- |
| **A. 一键脚本** | `sh bootstrap.sh http://192.168.1.4:5700 用户名 密码` | 推荐，不走剪贴板，不会碰到 alias 报错 |
| **B. 面板手建** | 只粘链接，其余字段手填（含黑名单） | 想自己掌控每个字段 |

不管哪种，建完订阅后都要在面板点一次 **定时任务 → 一键创建任务 → 运行**，把依赖装齐、任务收敛成 9 条。

```bash
# 在 NAS 上执行（青龙容器和飞牛系统自带 curl / sed）
sh bootstrap.sh http://192.168.1.4:5700 zzgpy 面板密码

# 只看不跑
DRY=1 sh bootstrap.sh http://192.168.1.4:5700 zzgpy 面板密码
```

`bootstrap.sh` 会建好订阅（名称 `zzgpy1_qinglong-scripts`、分支 `main`、依赖文件 `dependences`、黑名单已预设、定时 `0 0 * * *`）→ 立即跑一次 → 等到新任务出现 → 打印下一步。重复执行只复用旧订阅，不会建出第二条。

## 仓库里有什么

青龙会把仓库里**每个 `.js` / `.py` / `.sh` 都当脚本**，不区分类库和主程序。所以这里标清楚每个文件的身份：

| 文件 | 作用 | 会建任务？ |
| --- | --- | :---: |
| `feiniu.js` | 飞牛 NAS 每日签到 | ✅ |
| `115_sign.py` | 115 网盘签到 | ✅ |
| `jd/jd_daily.js` | 京东每日任务（签到 + 领豆 + 积分加油站） | ✅ |
| `enshan/enshan_sign.py` | 恩山论坛签到 | ✅ |
| `tianyi.py` | 天翼云盘签到 | ✅ |
| `tieba.py` | 百度贴吧签到 | ✅ |
| `kuake.py` | 夸克网盘签到 | ✅ |
| `install_deps.py` | 一键装齐 Python / Node 依赖 | ✅ 禁用待命 |
| `setup_tasks.py` | 一键收敛任务，清掉重复与垃圾 | ✅ 禁用待命 |
| `notify.py` | 推送库，被各签到脚本 `import` | ⛔ 黑名单 |
| `sendNotify.js` | 推送库，被 `require` | ⛔ 黑名单 |
| `jd/jd_security.js` | 京东签名库，被 `import` | ⛔ 黑名单 |
| `bootstrap.sh` | 建订阅的 shell 脚本 | ⛔ 黑名单 |
| `jd/jd_recharge_gold.py` | 京东充值金活动，已被 `jd_daily.js` 合并 | ⛔ 黑名单 |
| `jd/jd_sign.js` | 京东签到旧版，已被 `jd_daily.js` 取代 | ⛔ 黑名单 |
| `jd/jd_token.json` | 京东签名设备指纹（非脚本） | — 不扫 |

## 订阅必须填黑名单

> [!IMPORTANT]
> 黑名单填这一整串，一个都不能少：
> `notify|sendNotify|jd_security|bootstrap|recharge_gold|jd_sign`

黑名单只决定「建不建任务」，**文件照常全量拉取**，主程序里的 `import` / `require` 完全不受影响。

| 片段 | 对应文件 | 不拉黑会怎样 |
| --- | --- | --- |
| `notify` | `notify.py` | 纯函数库，当任务跑无任何输出 |
| `sendNotify` | `sendNotify.js` | `require('undici')`，缺包报 `Cannot find module 'undici'` |
| `jd_security` | `jd/jd_security.js` | 混淆签名库，顶层执行即报错 |
| `bootstrap` | `bootstrap.sh` | 建订阅的 shell，不该当日任务 |
| `recharge_gold` | `jd/jd_recharge_gold.py` | 旧活动脚本，功能已合并 |
| `jd_sign` | `jd/jd_sign.js` | 旧版京东签到，已被取代 |

## 三步部署

### 第 1 步：建订阅

面板 →「订阅管理」→ 新建订阅：

| 字段 | 填什么 |
| --- | --- |
| 名称 | `zzgpy1_qinglong-scripts` |
| 类型 | 公开仓库 |
| 链接 | `https://github.com/zzgpy1/qinglong-scripts.git` |
| 分支 | `main`（**手打，别右键粘贴**） |
| 白名单 | 留空 |
| 黑名单 | `notify\|sendNotify\|jd_security\|bootstrap\|recharge_gold\|jd_sign` |
| 依赖文件 | `dependences` |
| 定时类型 | crontab |
| 定时规则 | `0 0 * * *` |

命令行等价写法：

```bash
ql repo https://github.com/zzgpy1/qinglong-scripts.git "" "notify|sendNotify|jd_security|bootstrap|recharge_gold|jd_sign" "dependences" "main"
```

参数按位置排：**仓库 → 白名单 → 黑名单 → 依赖文件 → 分支**。空参数必须写 `""` 占位，少写一个，后面的值全部错位。

> [!NOTE]
> 落地目录是 `/ql/data/repo/zzgpy1_qinglong-scripts_main/`——分支名会被拼进目录名。`setup_tasks.py` 以自己所在目录为准生成任务路径，带不带 `_main` 都能对上；但别照本文手抄路径去建任务。

容器连不上 GitHub（日志里 135 秒超时）时，可以借宿主机代理跑一次：

```bash
docker exec -e https_proxy=http://192.168.1.175:7890 -e http_proxy=http://192.168.1.175:7890 \
  qinglong sh -c 'ql repo https://github.com/zzgpy1/qinglong-scripts.git "" "notify|sendNotify|jd_security|bootstrap|recharge_gold|jd_sign" "dependences" "main"'
```

### 第 2 步：装依赖 + 收敛任务

面板「定时任务」里找 **一键创建任务**，点一次「运行」。它内部已合进依赖检查，一次把两件事做完。

命令行：

```bash
docker exec qinglong sh -c 'cd /ql/data/repo/zzgpy1_qinglong-scripts_main && python3 setup_tasks.py'
```

跑完「定时任务」应该只有 9 条：7 个签到启用，2 个工具禁用待命。

### 第 3 步：填环境变量

面板 →「环境变量」，变量名必须一字不差：

| 变量名 | 对应任务 | 说明 |
| --- | --- | --- |
| `FN_COOKIE` | 飞牛签到 | 飞牛 NAS 登录 cookie |
| `115_COOKIE` | 115签到 | 115 网盘 cookie，多账号用 `#` 分隔 |
| `JD_COOKIE` | 京东每日任务 | 需含 `thor`、`light_key`、`pin` |
| `JD_EID` | 京东每日任务 | 京东设备 eid |
| `ES_COOKIE` | 恩山签到 | 或用 `enshan/config.json` 的 `cookie` 字段 |
| `TIANYIYUN_ACCOUNT` | 天翼云盘 | 格式见脚本头部注释 |
| `TIANYIYUN_FORCE_IPV4` | 天翼云盘 | 填 `1` 强制 IPv4（可选） |
| `QUARK_COOKIE` | 夸克签到 | 夸克网盘 cookie |
| `TIEBA_COOKIE` | 百度贴吧 | 贴吧 cookie |
| `PUSH_PLUS_TOKEN` | 全部 | 不填就不推送 |

恩山不想用环境变量：

```bash
cp /ql/data/repo/zzgpy1_qinglong-scripts_main/enshan/config.example.json \
   /ql/data/repo/zzgpy1_qinglong-scripts_main/enshan/config.json
```

`config.json` 在 `.gitignore` 里，不会被提交。**别把真实 cookie 提交到仓库。**

## 任务清单

`setup_tasks.py` 收敛后的结果：

| 任务名 | 排程 | 时间 | 状态 |
| --- | --- | --- | --- |
| 飞牛签到 | `0 0 * * *` | 00:00 | 启用 |
| 115签到 | `10 7 * * *` | 07:10 | 启用 |
| 京东每日任务 | `20 7 * * *` | 07:20 | 启用 |
| 恩山签到 | `30 8 * * *` | 08:30 | 启用 |
| 天翼云盘 | `15 9 * * *` | 09:15 | 启用 |
| 百度贴吧 | `15 9 * * *` | 09:15 | 启用 |
| 夸克签到 | `0 10 * * *` | 10:00 | 启用 |
| 一键安装依赖 | `0 0 1 1 *` | 不自动跑 | 禁用待命 |
| 一键创建任务 | `0 0 1 1 *` | 不自动跑 | 禁用待命 |

两个工具任务不会自动跑，需要时在面板手动点「运行」。想改时间，改面板或改 `setup_tasks.py` 里的 `TASKS` 再跑一次（按任务名覆盖，不会重复建）。

## 为什么要单独装依赖

青龙「依赖管理」里这几项本来是空的，依赖是野装的——直接装进容器目录，面板不登记，重装容器全没。

更麻烦的是青龙容器里有**两套** node 全局目录，两套都要有：

| 目录 | 谁管的 | 什么时候用 |
| --- | --- | --- |
| `/ql/data/dep_cache/node/global/<n>/node_modules` | pnpm | 面板点「运行」时 |
| `/usr/local/lib/node_modules` | npm | `docker exec` 手动跑时 |

只装一套的典型症状：面板能跑、命令行报 `Cannot find module 'axios'`，或者反过来。`@napi-rs/canvas` 更隐蔽——jsdom 会跨目录找它，缺了只在日志里多一条警告。

`install_deps.py` 两套都补：

- **Python**：`requests`、`rsa` → `/ql/data/dep_cache/python3/lib/python3.*/site-packages`
- **Node**：`axios`、`cheerio`、`jsdom`、`undici`、`@napi-rs/canvas` → dep_cache 全部 global 目录 + `/usr/local/lib/node_modules`（只补缺的）

幂等，已装好会跳过；跑完自动自检，逐项打 OK / FAIL。青龙容器是 Alpine（musl），canvas 会自动选 `linux-arm64-musl` 或 `linux-x64-musl` 平台包。

> [!TIP]
> `undici` 是 `sendNotify.js` 的必需依赖（它用 undici 而不用原生 fetch）。以前漏了这一项，一旦 `sendNotify.js` 被当成任务跑就报 `Cannot find module 'undici'`。

## 常见问题

> [!WARNING]
> **新建订阅提交就报 `Invalid subscription alias`**
> 不是参数写错，是粘贴带进了零宽字符（U+200B / U+FEFF）。后端校验唯一值用 `/^[^\s\\\p{C}]+$/u`，这类字符直接判非法 400；前端只有「链接」框有校验，所以界面看着全对。
> **解法**：把「分支」框删空，手打 `main`，唯一值会跟着重算成干净的 `仓库名_main`。根治办法是不整串粘，或直接用 `bootstrap.sh`。

| 问题 | 原因与做法 |
| --- | --- |
| 订阅跑完多出 `notify.py`、`bootstrap.sh` 这类任务 | 黑名单没填。补上那一串，再跑一次 `setup_tasks.py` |
| `jd/jd_token.json` 能删吗 | **不能**。它是京东签名用的设备指纹（`WQ_*`、`JDst_rac_*`），不含 cookie；删了 `jd_daily.js` 启动就退，报 `签名环境加载失败` |
| 任务报 `getaddrinfo EAI_AGAIN` | 容器 DNS 挂了。在 compose 里加 `dns: [192.168.1.1, 223.5.5.5]`，再 `docker compose up -d` |
| `setup_tasks.py` 跑完面板没变化 | 刷新页面；仍不对就 `docker restart qinglong` 一次 |
| 京东任务报签名失败 | `JD_COOKIE` 要含 `thor` 和 `light_key`（`pt_key` 不是必须） |
| 任务路径为什么要写绝对路径 | 不同青龙版本对 `task` 路径解析不一致（绝对 / 相对 `scripts` / 相对 `repo`），`setup_tasks.py` 统一写绝对路径最稳 |

## 回滚

`setup_tasks.py` 每次改 crontab 前会备份成 `/ql/data/config/crontab.list.bak-setup`。

依赖装坏了，删掉重装：

```bash
rm -rf /ql/data/dep_cache/node/global/*/node_modules/jsdom
python3 /ql/data/repo/zzgpy1_qinglong-scripts_main/install_deps.py
```

## 免责

自用配置，参考了多个开源签到脚本项目的思路。cookie 等凭据一律通过青龙环境变量注入，仓库里不留任何真实凭据。签到行为的风险自行承担。
