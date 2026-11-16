// 实机验收：真浏览器点一遍本轮所有 UI 改动，并出截图。
// 用法：node _verify_20261116_ui.mjs <token>
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import fs from 'node:fs';
import path from 'node:path';

const TOKEN = process.argv[2] || '';
const PORT = 9337;
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const ROOT = 'D:\\Meta-DGTF-道生三阶模型';
const USER_DIR = path.join(ROOT, 'dgtf_memory', '_edge_verify');
const OUT = path.join(ROOT, 'docs', 'ui_verify_20261116');
const URL = 'https://127.0.0.1:8765/?t=' + TOKEN;

fs.mkdirSync(OUT, { recursive: true });

const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--ignore-certificate-errors',
  '--no-first-run', '--no-default-browser-check',
  '--user-data-dir=' + USER_DIR,
  '--remote-debugging-port=' + PORT,
  'about:blank',
], { stdio: 'ignore' });

let wsUrl = null;
for (let i = 0; i < 40; i++) {
  await sleep(300);
  try {
    const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
    const list = await r.json();
    const page = list.find(t => t.type === 'page');
    if (page && page.webSocketDebuggerUrl) { wsUrl = page.webSocketDebuggerUrl; break; }
  } catch (_) {}
}
if (!wsUrl) { console.log(JSON.stringify({ ok: false, error: 'no_devtools_ws' })); edge.kill(); process.exit(1); }

const ws = new WebSocket(wsUrl);
let msgId = 0;
const pending = new Map();
ws.addEventListener('message', ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
});
const send = (method, params = {}) => new Promise(res => {
  const id = ++msgId;
  pending.set(id, res);
  ws.send(JSON.stringify({ id, method, params }));
});
await new Promise(res => ws.addEventListener('open', res));

async function evalJs(expr) {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.result && r.result.exceptionDetails) return { __err: r.result.exceptionDetails.text };
  return r.result && r.result.result ? r.result.result.value : null;
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'jpeg', quality: 62, captureBeyondViewport: false });
  const data = r && r.result && r.result.data;
  if (!data) return null;
  const p = path.join(OUT, name);
  fs.writeFileSync(p, Buffer.from(data, 'base64'));
  return p;
}

await send('Page.enable');
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL });
await sleep(3200);
for (let i = 0; i < 25; i++) {
  if (await evalJs("typeof openSheet === 'function' && typeof loadHumanConfirmations === 'function'")) break;
  await sleep(400);
}

const R = { ok: true, shots: [], checks: [] };
const add = (name, pass, detail) => R.checks.push({ name, pass, detail });

// ── 1. 侧边栏：view-agent 只能有一个入口，且没有「调度面板」 ──
const nav = await evalJs(`(() => {
  const btns = [...document.querySelectorAll('.drawer-nav .nav-btn')];
  return JSON.stringify({
    total: btns.length,
    names: btns.map(b => (b.querySelector('.nb-name')||{}).textContent || ''),
    viewAgent: btns.filter(b => b.dataset.sheet === 'view-agent').length,
  });
})()`);
const navObj = JSON.parse(nav);
add('侧边栏 view-agent 入口唯一', navObj.viewAgent === 1, '入口数 ' + navObj.viewAgent);
add('「调度面板」已不再出现', !navObj.names.includes('调度面板'), navObj.names.join(' | '));

// ── 1b. 自主任务归属：必须在配置页，不能在 Agent 面板 ──
const mission = await evalJs(`JSON.stringify({
  inAgent: !!document.querySelector('#view-agent #sa-mission-sec'),
  inConfig: !!document.querySelector('#view-agent-config #sa-mission-sec'),
  logInConfig: !!document.querySelector('#view-agent-config #sa-mission-log'),
  listInConfig: !!document.querySelector('#view-agent-config #sa-mission-list'),
})`);
const mObj0 = JSON.parse(mission);
add('自主任务已离开 Agent 面板', !mObj0.inAgent, JSON.stringify(mObj0));
add('自主任务在 Super Agent 配置页', mObj0.inConfig && mObj0.logInConfig && mObj0.listInConfig,
  '卡片=' + mObj0.inConfig + ' 日志=' + mObj0.logInConfig + ' 列表=' + mObj0.listInConfig);

// ── 2. 进 Agent 面板：标签栏必须在可视区 ──
await evalJs("openSheet('view-agent')");
await sleep(1500);
const tabs = await evalJs(`(() => {
  const t = document.querySelector('.agent-tabs');
  const va = document.querySelector('#view-agent');
  const r = t ? t.getBoundingClientRect() : null;
  const vr = va ? va.getBoundingClientRect() : null;
  const btn = t ? t.querySelector('[data-agent-tab="0"]') : null;
  return JSON.stringify({
    count: t ? t.querySelectorAll('[data-agent-tab]').length : 0,
    texts: t ? [...t.querySelectorAll('[data-agent-tab]')].map(b => b.textContent.trim()) : [],
    tabsTop: r ? Math.round(r.y) : null,
    tabsBottom: r ? Math.round(r.y + r.height) : null,
    viewTop: vr ? Math.round(vr.y) : null,
    viewBottom: vr ? Math.round(vr.y + vr.height) : null,
    innerH: window.innerHeight,
    firstTabClickable: btn ? !!(btn.offsetWidth && btn.offsetHeight) : false,
  });
})()`);
const t = JSON.parse(tabs);
add('标签栏共 10 个', t.count === 10, t.texts.join(' | '));
add('标签栏落在可视区内（不超出底部）',
  t.tabsBottom <= t.innerH && t.tabsTop >= t.viewTop,
  `tabs ${t.tabsTop}~${t.tabsBottom} / view ${t.viewTop}~${t.viewBottom} / 窗口 ${t.innerH}`);
add('第一个标签可见可点', t.firstTabClickable, 'offset 非零');
R.shots.push(await shot('01-agent-panel.png'));

// ── 3. 逐个点 10 个标签，记录可见区块 ──
const perTab = await evalJs(`(() => {
  const all = [...document.querySelectorAll('#view-agent .agent-sec')];
  const grid = [...document.querySelectorAll('#view-agent .agent-grid .agent-sec')];
  const vis = el => !el.classList.contains('agent-tab-hidden');
  const head = el => {
    const h = el.querySelector('.agent-sec-h');
    return h ? h.textContent.trim().split(/\\s+/)[0] : '(no-head)';
  };
  const out = [];
  for (const b of [...document.querySelectorAll('[data-agent-tab]')]) {
    b.click();
    out.push({ tab: b.textContent.trim(), shown: all.filter(vis).map(head) });
  }
  return JSON.stringify({ rows: out, gridHeads: grid.map(head) });
})()`);
const ptab = JSON.parse(perTab);
const tabRows = ptab.rows;
let allMatch = true;
tabRows.forEach((r, i) => {
  const expected = ptab.gridHeads[i];
  const hit = r.shown.includes(expected);
  if (!hit) allMatch = false;
  R.checks.push({ name: `点「${r.tab}」→ 显示 ${r.shown.join(' + ')}`, pass: hit, detail: '期望含 ' + expected });
});
add('10 个标签逐一对应正确', allMatch, '共 ' + tabRows.length + ' 个标签');

// 回到第一个标签并截图（内容区）
await evalJs("document.querySelector('[data-agent-tab=\"0\"]').click()");
// 切换标签会触发一次懒加载（先把列表清成「读取中…」再回填），必须等它真的回填完
async function waitFor(expr, timeout = 9000, step = 250) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (await evalJs(expr)) return true;
    await sleep(step);
  }
  return false;
}
const rendered = await waitFor("document.querySelectorAll('#agent-tasks .agent-item').length > 0");
await sleep(300);
const listInfo = await evalJs(`(() => {
  const box = document.querySelector('#agent-tasks');
  return JSON.stringify({
    n: (document.querySelector('#agent-task-n')||{}).textContent || '',
    items: box ? box.querySelectorAll('.agent-item').length : 0,
    firstText: box && box.querySelector('.agent-item') ? box.querySelector('.agent-item').innerText.slice(0, 60) : '',
  });
})()`);
const li = JSON.parse(listInfo);
add('任务队列真的渲染出条目', li.items > 0, `${li.items} 条，计数 ${li.n}`);
R.shots.push(await shot('02-agent-queue.png'));

// ── 4. CADF 卡片确实没了 ──
const cadf = await evalJs(`JSON.stringify({
  node: !!document.querySelector('#sa-cadf-blind-sec'),
  text: document.body.innerText.indexOf('CADF 盲评') >= 0,
})`);
const cadfObj = JSON.parse(cadf);
add('CADF 盲评卡片已从界面消失', !cadfObj.node && !cadfObj.text, JSON.stringify(cadfObj));

// ── 5. 配置页：待人工确认入口 + 弹窗 ──
await evalJs("openSheet('view-agent-config')");
await sleep(1200);
const cfg = await evalJs(`(() => {
  const btn = document.querySelector('#view-agent-config #sa-human-confirm-open');
  return JSON.stringify({
    cfgActive: !!document.querySelector('#view-agent-config.active'),
    btn: !!btn,
    btnText: btn ? btn.textContent.trim() : '',
    modal: !!document.querySelector('#view-agent-config #sa-human-confirm-modal'),
  });
})()`);
const cfgObj = JSON.parse(cfg);
add('配置页打开', cfgObj.cfgActive, '');
add('「待人工确认」在配置页', cfgObj.btn, cfgObj.btnText);
add('弹窗也在配置页', cfgObj.modal, '');
R.shots.push(await shot('03-sa-config.png'));

await evalJs("document.querySelector('#sa-human-confirm-open').click()");
await sleep(900);
const modal = await evalJs(`(() => {
  const m = document.querySelector('#sa-human-confirm-modal');
  const box = document.querySelector('#sa-human-confirm-box');
  return JSON.stringify({
    display: m ? m.style.display : null,
    items: document.querySelectorAll('#sa-human-confirm-box input[data-hc-key]').length,
    stats: (document.querySelector('#sa-human-confirm-stats')||{}).textContent || '',
    boxText: box ? box.innerText.slice(0, 160) : '(no-box)',
  });
})()`);
const mObj = JSON.parse(modal);
add('点开弹窗真的展开', mObj.display === 'flex', 'display=' + mObj.display);
add('确认清单加载出 5 项', mObj.items === 5,
  mObj.items + ' 项；stats=' + mObj.stats + '；box=' + mObj.boxText.replace(/\n/g, ' / '));
R.shots.push(await shot('04-human-confirm.png'));

// 关掉弹窗，回到 Agent 面板收尾截图
await evalJs("document.querySelector('#sa-human-confirm-close').click()");
await sleep(300);
await evalJs("openSheet('view-agent')");
await sleep(1000);
R.shots.push(await shot('05-agent-tabs.png'));

R.ok = R.checks.every(c => c.pass);
R.summary = R.checks.filter(c => c.pass).length + '/' + R.checks.length;
console.log(JSON.stringify(R, null, 2));
ws.close();
edge.kill();
process.exit(0);
