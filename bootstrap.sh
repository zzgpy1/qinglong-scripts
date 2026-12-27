#!/bin/sh
# 青龙一键订阅
# 作用：自动建好「zzgpy1_qinglong-scripts」订阅（名称/分支/依赖文件/黑名单/定时全部预设），并立即运行一次，
#      把脚本和定时任务拉进面板。之后在面板点一次「一键创建任务」即可补齐依赖并收敛任务。
#
# 为什么不用面板里粘贴 ql repo：粘进去的串里只要混进一个零宽字符，
# 青龙就会算出一个非法 alias，报 Invalid subscription alias。本脚本直接调 API，不经过剪贴板。
#
# 用法：
#   sh bootstrap.sh <面板地址> <用户名> <密码>
#   例：sh bootstrap.sh http://192.168.1.4:5700 zzgpy 你的面板密码
#
#   只看不跑：DRY=1 sh bootstrap.sh http://192.168.1.4:5700 zzgpy 密码
#
# 依赖：curl、sed（青龙容器和飞牛系统都自带）

BASE="${1:-http://127.0.0.1:5700}"
USER_NAME="$2"
PASS="$3"
SUB_NAME="zzgpy1_qinglong-scripts"
SUB_URL="https://github.com/zzgpy1/qinglong-scripts.git"
# 运行库不能被建成定时任务，否则每次同步都多出必报警的任务
SUB_BLACKLIST="notify|sendNotify|jd_security"

if [ -z "$USER_NAME" ] || [ -z "$PASS" ]; then
  echo "用法: sh bootstrap.sh <面板地址> <用户名> <密码>"
  echo "例:   sh bootstrap.sh http://192.168.1.4:5700 zzgpy 面板密码"
  exit 1
fi

BASE=$(echo "$BASE" | sed 's:/*$::')

echo "→ 登录 $BASE"
LOGIN=$(curl -s -m 15 -X POST "$BASE/api/user/login" \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"$USER_NAME\",\"password\":\"$PASS\"}")
TOKEN=$(echo "$LOGIN" | sed -n 's/.*"token":"\([^"]*\)".*/\1/p')
if [ -z "$TOKEN" ]; then
  echo "❌ 登录失败，返回：$LOGIN"
  echo "   检查地址/账号/密码，以及面板是否开了登录加密"
  exit 1
fi
echo "  ✅ 已登录"
AUTH="Authorization: Bearer $TOKEN"

echo "→ 检查订阅是否存在"
SUBS=$(curl -s -m 15 "$BASE/api/subscriptions?searchValue=&page=1&pageSize=50" -H "$AUTH")
SUB_ID=$(echo "$SUBS" | tr '{' '\n' | grep "\"name\":\"$SUB_NAME\"" | sed -n 's/.*"id":\([0-9]*\).*/\1/p' | head -1)

if [ -n "$SUB_ID" ]; then
  echo "  ✅ 已有同名订阅 id=$SUB_ID，直接复用（不重复创建）"
  echo "  顺便把黑名单补成 $SUB_BLACKLIST（旧版脚本建的可能为空）"
  curl -s -m 15 -X PUT "$BASE/api/subscriptions" -H "$AUTH" \
    -H 'Content-Type: application/json' \
    -d "{\"id\":$SUB_ID,\"blacklist\":\"$SUB_BLACKLIST\"}" >/dev/null
else
  echo "  没有，创建中..."
  BODY="{\"name\":\"$SUB_NAME\",\"alias\":\"${SUB_NAME}_main\",\"type\":\"public-repo\",\"url\":\"$SUB_URL\",\"branch\":\"main\",\"whitelist\":\"\",\"blacklist\":\"$SUB_BLACKLIST\",\"dependences\":\"dependences\",\"schedule\":\"0 0 * * *\",\"schedule_type\":\"crontab\",\"autoAddCron\":true,\"autoDelCron\":true}"
  CREATE=$(curl -s -m 20 -X POST "$BASE/api/subscriptions" -H "$AUTH" \
    -H 'Content-Type: application/json' -d "$BODY")
  SUB_ID=$(echo "$CREATE" | sed -n 's/.*"id":\([0-9]*\).*/\1/p' | head -1)
  if [ -z "$SUB_ID" ]; then
    echo "❌ 建订阅失败，返回：$CREATE"
    echo "   若提示 Invalid subscription alias，说明 alias 里有非法字符（零宽空格/BOM）。"
    echo "   本脚本的 alias 固定为 ${SUB_NAME}_main，不应出现该错；请把上面返回贴出来排查。"
    exit 1
  fi
  echo "  ✅ 已创建 id=$SUB_ID（名称/分支 main/依赖文件 dependences/黑名单 $SUB_BLACKLIST/定时 0 0 * * *）"
fi

BEFORE=$(curl -s -m 10 "$BASE/api/crons?searchValue=&page=1&pageSize=200" -H "$AUTH" | sed -n 's/.*"total":\([0-9]*\).*/\1/p')
[ -z "$BEFORE" ] && BEFORE=0
echo "  当前定时任务数：$BEFORE"

if [ "$DRY" = "1" ]; then
  echo
  echo "DRY=1，到此为止，没有触发运行。"
  exit 0
fi

echo "→ 运行订阅（拉脚本 + 自动建定时任务）"
curl -s -m 30 -X PUT "$BASE/api/subscriptions/run" -H "$AUTH" \
  -H 'Content-Type: application/json' -d "[$SUB_ID]" >/dev/null

echo "  等待完成（容器连 GitHub 有时慢，最多等 3 分钟）..."
i=0
OK=0
while [ $i -lt 18 ]; do
  sleep 10
  i=$((i+1))
  NOW=$(curl -s -m 10 "$BASE/api/crons?searchValue=&page=1&pageSize=200" -H "$AUTH" | sed -n 's/.*"total":\([0-9]*\).*/\1/p')
  [ -z "$NOW" ] && NOW=0
  if [ "$NOW" -gt "$BEFORE" ]; then
    echo "  ✅ 完成：定时任务 $BEFORE → $NOW 条（约 $((i*10)) 秒）"
    OK=1
    break
  fi
done

if [ "$OK" != "1" ]; then
  echo "  ⚠️ 3 分钟内没看到新任务，去「订阅管理」看这条订阅的日志。"
  echo "     常见原因：容器连不上 github.com（日志里 Failed to connect ... 133 秒超时）。"
  echo "     处理办法：删掉 /ql/data/repo/zzgpy1_qinglong-scripts_main 目录，再点一次运行。"
fi

echo
echo "下一步（面板里点一次）：定时任务 → 找「一键创建任务」→ 运行"
echo "  它会补齐 Python / Node 依赖，并把订阅自动生成的重复任务收敛成 9 条"
echo "  之后填环境变量（JD_COOKIE 等），再把要用的任务启用"
