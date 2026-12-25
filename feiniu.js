const axios = require('axios');
const cheerio = require('cheerio');

// ================= 配置区 =================
const FN_COOKIE = process.env.FN_COOKIE || '';           // 从环境变量获取Cookie
const PUSH_PLUS_TOKEN = process.env.PUSH_PLUS_TOKEN || ''; // PushPlus Token
const PUSH_KEY = process.env.PUSH_KEY || '';             // Server酱 SendKey
const ENABLE_DEBUG = true;                               // 调试模式开关

const USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36';

// ================= 推送模块 =================
async function sendNotify(title, content) {
    if (PUSH_PLUS_TOKEN) {
        try {
            await axios.post('http://www.pushplus.plus/send', {
                token: PUSH_PLUS_TOKEN,
                title: title,
                content: content,
                template: 'markdown'
            });
            console.log('✅ PushPlus 推送成功');
        } catch (e) {
            console.log('❌ PushPlus 推送失败:', e.message);
        }
    }
    
    if (PUSH_KEY) {
        try {
            await axios.post(`https://sctapi.ftqq.com/${PUSH_KEY}.send`, new URLSearchParams({
                title: title,
                desp: content
            }));
            console.log('✅ Server酱 推送成功');
        } catch (e) {
            console.log('❌ Server酱 推送失败:', e.message);
        }
    }
}

// ================= 核心逻辑模块 =================
async function runTask(cookie) {
    let headers = {
        'Cookie': cookie,
        'User-Agent': USER_AGENT,
        'Referer': 'https://club.fnnas.com/'
    };

    let resultMsg = '';
    let isSuccess = false;

    try {
        // 1. 获取签到页面并解析动态 sign 参数
        const pageRes = await axios.get('https://club.fnnas.com/plugin.php?id=zqlj_sign', { headers, timeout: 10000 });
        const $ = cheerio.load(pageRes.data);

        // 多重匹配策略：先找特定按钮，找不到再用正则全局抓取页面里的 sign 链接
        let signLink = $('a.btna').attr('href') || 
                       $('a:contains("打卡")').attr('href') || 
                       $('[onclick*="sign"]').attr('href');
        
        let sign = null;
        if (signLink) {
            const match = signLink.match(/sign=([a-zA-Z0-9]+)/);
            if (match) sign = match[1];
        }

        // 如果按钮里没找到，直接去整个网页源代码里正则匹配（终极兜底方案）
        if (!sign) {
            const pageMatch = pageRes.data.match(/sign=([a-zA-Z0-9]{8,})/i);
            if (pageMatch) sign = pageMatch[1];
        }

        if (ENABLE_DEBUG) console.log(`🔍 解析到的 sign 参数: ${sign || '未找到'}`);

        // 2. 执行签到
        if (sign) {
            const signUrl = `https://club.fnnas.com/plugin.php?id=zqlj_sign&sign=${sign}`;
            const signRes = await axios.get(signUrl, { 
                headers: { ...headers, 'Referer': 'https://club.fnnas.com/plugin.php?id=zqlj_sign' }, 
                timeout: 10000 
            });
            
            if (signRes.data.includes('恭喜您，打卡成功')) {
                resultMsg = '✅ 签到成功';
                isSuccess = true;
            } else if (signRes.data.includes('您今天已经打过卡了')) {
                resultMsg = '⏭️ 今日已签到';
                isSuccess = true;
            } else {
                resultMsg = '⚠️ 签到请求已发送，但未检测到成功提示（可能Cookie失效或风控）';
            }
        } else {
            // 如果完全没有 sign，可能已经签过，或者页面变了，或者 Cookie 失效
            if (pageRes.data.includes('您今天已经打过卡了')) {
                resultMsg = '⏭️ 今日已签到';
                isSuccess = true;
            } else {
                resultMsg = '❌ 未找到签到入口，Cookie可能已过期或页面结构变更';
            }
        }

        // 3. 获取统计信息
        if (isSuccess) {
            console.log('⏳ 等待服务器更新数据...');
            await new Promise(r => setTimeout(r, 2000)); // 延迟2秒
            
            const statRes = await axios.get('https://club.fnnas.com/plugin.php?id=zqlj_sign', { headers, timeout: 10000 });
            const stat$ = cheerio.load(statRes.data);
            const bodyText = stat$('body').text();

            resultMsg += '\n\n📊 签到统计：';
            let hasStat = false;
            
            // 正则匹配打卡统计
            const continuous = bodyText.match(/连续打卡[：:\s]*(\d+)\s*天/);
            if (continuous) { resultMsg += `\n- 连续打卡: ${continuous[1]} 天`; hasStat = true; }
            
            const total = bodyText.match(/(本月打卡|累计打卡)[：:\s]*(\d+)/);
            if (total) { resultMsg += `\n- ${total[1]}: ${total[2]}`; hasStat = true; }
            
            const coins = bodyText.match(/飞牛币[：:\s]*(\d+)/);
            if (coins) { resultMsg += `\n- 飞牛币余额: ${coins[1]}`; hasStat = true; }

            if (!hasStat) {
                resultMsg += '\n- 未能解析到统计信息，但签到已成功';
            }
        }

    } catch (error) {
        resultMsg = `❌ 执行异常: ${error.message}`;
    }

    console.log(resultMsg);
    return { status: isSuccess, message: resultMsg };
}

// ================= 主程序 =================
(async () => {
    if (!FN_COOKIE) {
        console.error('❌ 未设置环境变量 FN_COOKIE，请先配置');
        process.exit(1);
    }

    // 处理多账号（支持 & 或换行分隔）
    const cookies = FN_COOKIE.split(/[\n&]/).map(c => c.trim()).filter(c => c);
    console.log(`🚀 检测到 ${cookies.length} 个账号，开始执行飞牛签到...\n`);

    let pushContent = '';
    let overallSuccess = false;

    for (let i = 0; i < cookies.length; i++) {
        console.log(`\n--- 正在执行账号 [${i + 1}] ---`);
        const res = await runTask(cookies[i]);
        
        // 如果只有1个账号，直接推送内容；多个账号则拼接
        const accountName = cookies.length > 1 ? `【账号 ${i + 1}】\n` : '';
        pushContent += accountName + res.message + '\n\n';
        
        if (res.status) overallSuccess = true;
        
        // 多账号之间延迟 2 秒防封
        if (i < cookies.length - 1) await new Promise(r => setTimeout(r, 2000));
    }

    const timeStr = new Date().toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai' });
    const pushTitle = overallSuccess ? '飞牛社区签到 - 成功' : '飞牛社区签到 - 失败';
    
    await sendNotify(pushTitle, `${pushContent}⏰ 执行时间: ${timeStr}`);
    console.log('\n🏁 任务执行完毕');
})();