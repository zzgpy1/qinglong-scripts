/**
 * 京东每日任务（合并版）
 *   1) 签到领京豆   —— order.jd.com 渠道，h5st 签名
 *   2) 积分加油站   —— 浏览任务领充值金，dwapp 平台接口
 * 依赖：jsdom + 同目录 jd_security.js / jd_token.json
 * 环境变量：JD_COOKIE、JD_EID、PUSH_PLUS_TOKEN(可选)
 */
const fs = require('fs');
const path = require('path');
const https = require('https');
const crypto = require('crypto');
const { JSDOM } = require('jsdom');

const DIR = __dirname;
const UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36';
const CK = (process.env.JD_COOKIE || '').trim();
const EID = (process.env.JD_EID || '').trim();
const PUSH = (process.env.PUSH_PLUS_TOKEN || '').trim();

const log = (...a) => console.log(...a);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const rnd = (a, b) => a + Math.floor(Math.random() * (b - a + 1));

if (!CK) { log('❌ 未配置环境变量 JD_COOKIE'); process.exit(1); }
if (!EID) { log('❌ 未配置环境变量 JD_EID'); process.exit(1); }

/* ==================== 一、签名环境 ==================== */
let win;
try {
  const tok = JSON.parse(fs.readFileSync(path.join(DIR, 'jd_token.json'), 'utf8'));
  const dom = new JSDOM('<!doctype html><html><head></head><body></body></html>', {
    url: 'https://order.jd.com/center/list.action',
    referrer: 'https://order.jd.com/center/list.action',
    pretendToBeVisual: true,
    userAgent: UA,
    runScripts: 'outside-only',
  });
  win = dom.window;
  for (const [k, v] of Object.entries(tok.ls || {})) {
    try { win.localStorage.setItem(k, v); } catch (e) {}
  }
  win.eval(fs.readFileSync(path.join(DIR, 'jd_security.js'), 'utf8'));
  win.__JDWEBSIGNHELPER_$DATA__ = tok.data || {};
  if (typeof win.ParamsSignMain !== 'function') throw new Error('签名SDK未初始化');
  log('✅ 签名环境就绪');
} catch (e) {
  log('❌ 签名环境加载失败：' + e.message);
  process.exit(1);
}

function sign(fid, body) {
  return new win.ParamsSignMain({ appId: 'order-jd-com' }).signSync({
    url: 'https://api.m.jd.com/',
    functionId: fid,
    appId: 'order-jd-com',
    body: body,
    client: 'pc',
  });
}

/* ==================== 二、通用请求 ==================== */
function post(host, pathStr, headers, payload) {
  return new Promise((resolve) => {
    const req = https.request({
      host, path: pathStr, method: 'POST', timeout: 15000,
      headers: Object.assign({ 'Content-Length': Buffer.byteLength(payload) }, headers),
    }, (res) => {
      let d = '';
      res.on('data', c => d += c);
      res.on('end', () => {
        try { resolve(JSON.parse(d)); }
        catch (e) { resolve({ code: -1, message: '非JSON: ' + d.slice(0, 120) }); }
      });
    });
    req.on('timeout', () => { req.destroy(); resolve({ code: -1, message: '请求超时' }); });
    req.on('error', e => resolve({ code: -1, message: e.message }));
    req.write(payload);
    req.end();
  });
}

/* 签到渠道 order-jd-com */
function beanPost(fid, body) {
  const s = sign(fid, body);
  const p = '/?client=pc&clientVersion=1.0.0&t=' + Date.now()
    + '&functionId=' + fid
    + '&appid=order-jd-com&loginType=3'
    + '&x-api-eid-token=' + encodeURIComponent(EID)
    + '&body=' + encodeURIComponent(body)
    + '&h5st=' + encodeURIComponent(s.h5st)
    + '&_stk=' + encodeURIComponent(s._stk)
    + '&_ste=' + s._ste;
  return post('api.m.jd.com', p, {
    'User-Agent': UA,
    'Cookie': CK,
    'Referer': 'https://order.jd.com/center/list.action',
    'Origin': 'https://order.jd.com',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Content-Type': 'application/x-www-form-urlencoded',
    'x-api-eid-token': EID,
  }, body);
}

/* 积分加油站 dwapp 渠道 */
const DW_KEY = 'e9c398ffcb2d4824b4d0a703e38yffdd';
const DW_REF = 'https://prodev.m.jd.com/mall/active/eEcYM32eezJB7YX4SBihziJCiGV/index.html';
function dwPost(fid, params, src) {
  const t = Date.now();
  const body = Object.assign({}, params, {
    t,
    encStr: crypto.createHash('md5').update(String(src) + String(t) + DW_KEY).digest('hex'),
  });
  const data = 'appid=h5-sep&body=' + encodeURIComponent(JSON.stringify(body))
    + '&client=pc&clientVersion=6.0.0&loginType=3';
  return post('api.m.jd.com', '/api?functionId=' + fid, {
    'User-Agent': UA,
    'Cookie': CK,
    'Referer': DW_REF,
    'Origin': 'https://prodev.m.jd.com',
    'Content-Type': 'application/x-www-form-urlencoded',
    'x-api-eid-token': EID,
  }, data);
}

/* ==================== 三、推送 ==================== */
function push(title, content) {
  if (!PUSH) return Promise.resolve(false);
  return new Promise((resolve) => {
    const data = JSON.stringify({ token: PUSH, title, content, template: 'html' });
    const req = https.request({
      host: 'www.pushplus.plus', path: '/send', method: 'POST', timeout: 15000,
      headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) },
    }, (res) => { res.on('data', () => {}); res.on('end', () => resolve(true)); });
    req.on('timeout', () => { req.destroy(); resolve(false); });
    req.on('error', () => resolve(false));
    req.write(data);
    req.end();
  });
}

/* ==================== 四、签到模块 ==================== */
async function checkAlive() {
  const r = await beanPost('pc_interact_queryMyAccountInfo', '{}');
  if (r.code === 0 && r.data && typeof r.data.jingDouTotalAmount !== 'undefined') {
    return { ok: true, bean: r.data.jingDouTotalAmount, text: r.data.jingDouDeductAmountText || '' };
  }
  return { ok: false, raw: JSON.stringify(r).slice(0, 200) };
}

async function querySign() {
  const r = await beanPost('pc_interact_querySignDetail', JSON.stringify({ source: 'topbar' }));
  if (r.code === 0 && r.data) {
    const d = r.data;
    const today = (d.signInfoPeerDayList || []).find(x => x.currentDay === 1);
    return {
      ok: true,
      name: d.assignmentName,
      signed: (today && today.signStatus === 1) || d.completionFlag === true,
      days: d.signedInDays,
      cycle: d.signCycleDays,
    };
  }
  return { ok: false, raw: JSON.stringify(r).slice(0, 200) };
}

async function doSign() {
  return beanPost('pc_interact_doSign', JSON.stringify({ source: 'topbar', itemId: '1' }));
}

/* ==================== 五、积分加油站模块 ==================== */
async function rechargeGold() {
  const out = { ok: false, done: 0, gain: 0, rows: [], msg: '' };
  const lst = await dwPost('dwapp_task_dwList', {}, '');
  if (String(lst.code) !== '200') {
    out.msg = '任务列表读取失败 code=' + lst.code + ' ' + (lst.msg || '');
    return out;
  }
  const tasks = lst.data || [];
  if (!tasks.length) { out.msg = '当前没有任务'; out.ok = true; return out; }
  out.ok = true;

  for (const t of tasks) {
    const tid = t.id, tt = t.taskType, name = String(t.name || '').trim();
    await dwPost('dwapp_task_dwRecord',
      { id: tid, taskType: tt, agentNum: 'm', followChannelStatus: '' },
      String(tid) + String(tt));
    await sleep(rnd(2000, 3000));
    const r2 = await dwPost('dwapp_task_dwReceive', { id: tid }, String(tid));
    const d = r2.data || {};
    if (d.success) {
      const g = Number(d.giveScoreNum || 0);
      out.done++;
      out.gain += g;
      out.rows.push('✅ ' + name + ' +' + g.toFixed(2) + ' 充值金');
    } else if (String(d.errorCode) === '441') {
      out.rows.push('☑️ ' + name + ' 今日已完成');
    } else {
      out.rows.push('⚠️ ' + name + ' ' + (d.errorMsg || r2.msg || '未知'));
    }
    await sleep(rnd(1500, 2500));
  }
  return out;
}

/* ==================== 六、主流程 ==================== */
(async () => {
  const t0 = Date.now();
  log('================ 京东每日任务 ================');

  const alive = await checkAlive();
  if (!alive.ok) {
    log('❌ 登录态失效或接口异常：' + alive.raw);
    await push('京东任务失败', '登录态可能已失效，请重新导出 Cookie 和 EID');
    process.exit(1);
  }
  const beanBefore = alive.bean;
  log(`✅ 登录态正常｜京豆 ${beanBefore}（${alive.text}）`);

  /* --- 1. 签到 --- */
  log('');
  log('【1/2】签到领京豆');
  let signMsg = '';
  const q = await querySign();
  if (!q.ok) {
    signMsg = '状态查询失败';
    log('⚠️ 签到状态查询失败：' + q.raw);
  } else {
    log(`📋 ${q.name}｜已连签 ${q.days} 天 / 周期 ${q.cycle} 天｜今日${q.signed ? '已签' : '未签'}`);
    if (q.signed) {
      signMsg = `今日已签（连签 ${q.days} 天）`;
      log('☑️ 今日已签到，无需重复');
    }
  }
  if (!signMsg) {
    await sleep(1200);
    const r = await doSign();
    const sub = String(r.subCode || '');
    const msg = r.message || '';
    if (msg.indexOf('已签到') >= 0 || sub === '5008') {
      signMsg = '今日已签';
      log('☑️ 今日已签到');
    } else if (r.code === 0 && r.subCode === 0) {
      signMsg = '签到成功';
      log('🎉 签到成功！' + JSON.stringify(r.data || {}).slice(0, 160));
    } else {
      signMsg = `未成功(${sub})${msg}`;
      log(`⚠️ 签到返回：subCode=${sub} ${msg}`);
    }
  }

  /* --- 2. 积分加油站 --- */
  log('');
  log('【2/2】积分加油站（充值金）');
  const g = await rechargeGold();
  if (!g.ok) {
    log('❌ ' + g.msg);
  } else {
    g.rows.forEach(r => log('  ' + r));
    log(`  小计：完成 ${g.done} 个任务，获得 ${g.gain.toFixed(2)} 充值金`);
  }

  /* --- 3. 汇总 --- */
  await sleep(800);
  const after = await checkAlive();
  const beanAfter = after.ok ? after.bean : beanBefore;
  const diff = after.ok ? (Number(beanAfter) - Number(beanBefore)) : 0;

  log('');
  log('================ 汇总 ================');
  log(`京豆：${beanBefore} → ${beanAfter}${diff ? '（+' + diff + '）' : ''}`);
  log(`签到：${signMsg}`);
  log(`充值金：${g.ok ? '+' + g.gain.toFixed(2) + '（' + g.done + ' 个任务）' : '未执行'}`);
  log(`耗时：${((Date.now() - t0) / 1000).toFixed(0)} 秒`);

  const html = [
    `<b>京豆</b>：${beanBefore} → ${beanAfter}${diff ? `（+${diff}）` : ''}`,
    `<b>签到</b>：${signMsg}`,
    `<b>充值金</b>：${g.ok ? `+${g.gain.toFixed(2)}（完成 ${g.done} 个任务）` : '未执行'}`,
    g.rows.length ? '<hr>' + g.rows.join('<br>') : '',
  ].join('<br>');
  await push('京东每日任务', html);
})();
