// 真机验收：完成徽章立即回首屏 + mock 跑完自动回首屏。
// 在浏览器里用真实 DOM / 真实 finishSaConversationHome 逻辑，拦截 complete 请求
// 模拟后端慢（1500ms），验证 UI 不被它拖住。
// 用法：node _verify_20261117_home.mjs <token>
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import fs from 'node:fs';
import path from 'node:path';

const TOKEN = process.argv[2] || '';
const PORT = 9341;
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const ROOT = 'D:\\Meta-DGTF-道生三阶模型';
const USER_DIR = path.join(ROOT, 'dgtf_memory', '_edge_verify_home');
const OUT = path.join(ROOT, 'docs', 'ui_verify_20261117');
const URL = 'https://127.0.0.1:8765/?t=' + TOKEN;
fs.mkdirSync(OUT, { recursive: true });

const edge = spawn(EDGE, [
  '--headless=new', '--disable-gpu', '--ignore-certificate-errors',
  '--no-first-run', '--no-default-browser-check',
  '--user-data-dir=' + USER_DIR,
  '--remote-debugging-port=' + PORT, 'about:blank',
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
async function waitFor(expr, timeout = 8000, step = 100) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (await evalJs(expr)) return Date.now() - t0;
    await sleep(step);
  }
  return -1;
}

await send('Page.enable');
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1500, height: 950, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url: URL });
await sleep(3200);
for (let i = 0; i < 25; i++) {
  if (await evalJs("typeof finishSaConversationHome === 'function' && typeof renderTasks === 'function'")) break;
  await sleep(400);
}

const R = { ok: true, checks: [], shots: [] };
const add = (name, pass, detail) => R.checks.push({ name, pass, detail });

// ── 准备：拦 complete 请求，人为延迟 1500ms；同时计数 ──
await evalJs(`(() => {
  window.__completeHits = 0;
  const _fetch = window.fetch.bind(window);
  window.fetch = function (url, opts) {
    if (String(url).indexOf('/api/dsh/app_state/action') >= 0
        && opts && String(opts.body || '').indexOf('"complete"') >= 0) {
      window.__completeHits++;
      return new Promise(function (res) {
        setTimeout(function () {
          res(new Response(JSON.stringify({ok:true, state:{}}),
            {status:200, headers:{'Content-Type':'application/json'}}));
        }, 1500);
      });
    }
    return _fetch(url, opts);
  };
  return true;
})()`);

const setStage = (cls) => evalJs(`(() => {
  document.body.classList.remove('stage-empty','stage-run');
  document.body.classList.add('${cls}');
  const rl = document.getElementById('runlog');
  if (rl) rl.classList.toggle('hidden', '${cls}' === 'stage-empty');
  return true;
})()`);

// ── 场景1：完成徽章点击 → 立即回首屏（不被 1500ms complete 拖住）──
await setStage('stage-run');
await evalJs(`(() => {
  const bd = document.getElementById('rl-badge');
  if (bd) { bd.className = 'badge done'; bd.textContent = '完成'; }
  return true;
})()`);
const before1 = await evalJs("JSON.stringify({stage: document.body.className, completeHits: window.__completeHits})");
const t1 = Date.now();
await evalJs("document.getElementById('rl-badge').click()");
const elapsed1 = await waitFor("document.body.classList.contains('stage-empty')", 5000, 50);
R.shots.push(await shot('01-after-badge-click.png'));
const after1 = await evalJs("JSON.stringify({stage: document.body.className, completeHits: window.__completeHits, runlogHidden: document.getElementById('runlog').classList.contains('hidden')})");
const a1 = JSON.parse(after1);
add('点完成徽章后立即回首屏（<800ms，complete 被拦 1500ms）',
  elapsed1 >= 0 && elapsed1 < 800, `实测 ${elapsed1}ms；前=${before1} 后=${after1}`);
add('回首屏时 complete 请求已发出（后台落盘，不阻塞）',
  a1.completeHits >= 1, 'completeHits=' + a1.completeHits);
add('日志区同步收起', a1.runlogHidden === true, 'hidden=' + a1.runlogHidden);

// 等后台 complete 落地，确认 UI 没被它的响应改回去
await sleep(1900);
const stable = await evalJs("JSON.stringify({stage: document.body.className, hits: window.__completeHits})");
add('后台 complete 落地后仍停在首屏',
  JSON.parse(stable).stage.indexOf('stage-empty') >= 0, stable);

// 拦 /api/tasks/<fake>/log 与 outputs/stat：让假任务走完 pollTask 不报错
await evalJs(`(() => {
  const _f = window.fetch.bind(window);
  window.fetch = function (url, opts) {
    const u = String(url);
    if (u.indexOf('/api/tasks/__verify_') >= 0 && u.indexOf('/log?') >= 0) {
      return Promise.resolve(new Response(JSON.stringify(
        {ok:true, text:'演练日志', offset:10, hidden:0}),
        {status:200, headers:{'Content-Type':'application/json'}}));
    }
    // 任务本体 GET /api/tasks/__verify_xxx —— 按 id 后缀区分 mock / 真实
    if (u.indexOf('/api/tasks/__verify_') >= 0) {
      const isMock = u.indexOf('__verify_mock_') >= 0;
      return Promise.resolve(new Response(JSON.stringify({
        ok:true, id:'__verify_', status:'done', mock:isMock,
        question:'验收', created_at:Date.now()/1000, opts:{mock:isMock}}),
        {status:200, headers:{'Content-Type':'application/json'}}));
    }
    if (u.indexOf('/api/outputs') >= 0) {
      return Promise.resolve(new Response(JSON.stringify({ok:true, items:[]}),
        {status:200, headers:{'Content-Type':'application/json'}}));
    }
    return _f(url, opts);
  };
  return true;
})()`);

// ── 场景2：mock 任务完成 → 自动回首屏；不写 complete ──
await evalJs("window.__completeHits = 0");
await setStage('stage-run');
// 造一个 mock done 任务，走真实 pollTask 完成分支
await evalJs(`(async () => {
  const id = '__verify_mock_' + Date.now();
  window.__verifyMockId = id;
  if (typeof taskData === 'undefined') return false;
  taskData[id] = { id: id, question: '演练验收', status: 'done',
                   created_at: Date.now()/1000, mock: true, opts: {mock:true} };
  activeChat = id; followLatest = false;
  await pollTask(id);
  return true;
})()`);
const elapsed2 = await waitFor("document.body.classList.contains('stage-empty')", 6000, 100);
const after2 = await evalJs("JSON.stringify({stage: document.body.className, hits: window.__completeHits, badge: (document.getElementById('rl-badge')||{}).textContent})");
R.shots.push(await shot('02-mock-auto-home.png'));
add('演练(mock)完成自动回首屏', elapsed2 >= 0, `实测 ${elapsed2}ms；${after2}`);
add('演练回首屏不写 SA complete 状态（skipServer 生效）',
  JSON.parse(after2).hits === 0, after2);

// ── 场景3：真实任务完成 → 不自动回首屏（保留产物查看）──
await setStage('stage-run');
const realResult = await evalJs(`(async () => {
  const id = '__verify_real_' + Date.now();
  if (typeof taskData === 'undefined') return 'no-taskData';
  taskData[id] = { id: id, question: '真实验收', status: 'done',
                   created_at: Date.now()/1000, mock: false, opts: {} };
  activeChat = id; followLatest = false;
  await pollTask(id);
  return 'ok';
})()`);
await sleep(1200);
const after3 = await evalJs("JSON.stringify({stage: document.body.className, mock: !!(taskData[window.__verifyMockId]||{}).mock})");
add('真实任务完成仍保留展开视图（不改既有行为）',
  realResult === 'ok' && JSON.parse(after3).stage.indexOf('stage-run') >= 0,
  realResult + ' / ' + after3);

R.ok = R.checks.every(c => c.pass);
R.summary = R.checks.filter(c => c.pass).length + '/' + R.checks.length;
console.log(JSON.stringify(R, null, 2));
ws.close();
edge.kill();
process.exit(0);
