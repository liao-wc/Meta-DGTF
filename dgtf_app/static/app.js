'use strict';

const $ = (s) => document.querySelector(s);


const esc = (s) => String(s ?? '').replace(/[&<>"]/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

let dshMode = false;
let dshViewActive = false;  // 只有显式发起/打开 DSH 会话后才切进 DSH 视图
let dgtfAgentViewActive = false;  // Super Agent 结果占用对话展开页时，普通任务轮询不得覆盖
let dgtfAgentMode = false;        // 选中后：输入问题 → 发送才运行
let dgtfAgentCfgLoaded = false;
let dgtfAgentBusy = false;
let dgtfAgentStreaming = false;
let dgtfAgentRunId = '';
let dgtfAgentLastTask = '';
let dgtfAgentHasUI = false;
let modeView = {active: '', sa: null, dsh: null};
let historyView = {sa: false, dsh: false};
let historyReturn = {sa: null, dsh: null};
let dgtfAgentSession = '';
let dgtfAgentCfg = {mode: 'super', profile: 'standard', model: 'deepseek-flash', thinking: 'off', mcp_config: '', max_tool_steps: 6, self_review: true, backend: 'dgtf_super_agent', permission: 'workspace-write', rounds: 1, outer_rounds: 0, layer_spiral_rounds: 0, layer_retrieval: 'auto', advanced_auto: true, advanced_params_bridge: true, dgtf_engine_bridge: true, all_on_profile: true, production_engine_enabled: true, long_term_memory: true, self_feedback: true, answer_llm: true, autonomy_enabled: true, llm_base_url: 'http://127.0.0.1:8773/v1', llm_model: 'local', max_steps: 8, max_tokens: 80000, max_wall_seconds: 300, price_cny_per_m: 0};
let dshSession = "";
let dshCurrent = null;
let dshAttachTaskId = null;
let dshConversationId = null;
let dshConversation = null;
let dshConvTimer = null;
let dshChats = [];
let dshHistoryOpen = false;
let dshHistoryTimer = null;
let v2AutoBooted = false;
let taskDsh = {};
let agentTaskMode = false;
let logFollow = true;   // 日志/对话是否跟随最新内容
let _lastUserScrollAt = 0;
let dshHistoryStatusLabel = "";
let dgtfSessionId = 'dgtf-' + Date.now().toString(36);
const DSH_PERM_KEY = 'dgtf_dsh_perm';

let _csrfCache = '';
function _csrfFromCookie() {
  try {
    const m = document.cookie.match(/(?:^|;\s*)dgtf_csrf=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  } catch (_) { return ''; }
}
async function ensureCsrf(force) {
  if (!force && _csrfCache) return _csrfCache;
  try {
    const r = await fetch('/api/csrf', { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    const t = String(j.csrf || '');
    if (t) { _csrfCache = t; return t; }
  } catch (_) { /* 回退 cookie */ }
  const c = _csrfFromCookie();
  if (c) { _csrfCache = c; return c; }
  throw new Error('CSRF token 不可用');
}

async function _csrfRetryFetch(path, opts) {
  const r = await fetch(path, opts);
  if (r.status !== 403) return r;
  let msg = '';
  try { msg = await r.clone().text(); } catch (_) {}
  if (!/csrf|CSRF|令牌/i.test(msg)) return r;
  const t = await ensureCsrf(true);
  const headers = Object.assign({}, (opts && opts.headers) || {});
  headers['X-CSRF-Token'] = t;
  return fetch(path, Object.assign({}, opts, { headers: headers }));
}

async function streamPost(path, payload, onMsg) {
  const csrf = await ensureCsrf();
  let r = await fetch(path, { method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(payload) });
  if (r.status === 403) {
    let msg = '';
    try { msg = await r.clone().text(); } catch (_) {}
    if (/csrf|CSRF|令牌/i.test(msg)) {
      const t = await ensureCsrf(true);
      r = await fetch(path, { method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': t },
        body: JSON.stringify(payload) });
    }
  }
  if (!r.ok) throw new Error('HTTP ' + r.status);
  if (!r.body) throw new Error('浏览器不支持流式读取');
  const reader = r.body.getReader();
  const dec = new TextDecoder('utf-8');
  let buf = '';
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const lines = buf.split('\n');
    buf = lines.pop();
    for (const line of lines) {
      const s = line.trim();
      if (s) { try { onMsg(JSON.parse(s)); } catch (_) {} }
    }
  }
  buf += dec.decode();
  const tail = buf.trim();
  if (tail) { try { onMsg(JSON.parse(tail)); } catch (_) {} }
}

async function api(path, opts) {
  opts = opts || {};
  const method = String(opts.method || 'GET').toUpperCase();
  const _mutate = (method !== 'GET' && method !== 'HEAD');
  if (_mutate) {
    const csrf = await ensureCsrf();
    const headers = Object.assign({}, opts.headers || {});
    headers['X-CSRF-Token'] = csrf;
    opts = Object.assign({}, opts, { headers: headers });
  }
  // 前端请求超时：避免后端卡住时界面永远转圈。
  // DSH 整段会话读取可能较慢，给 90s；Abort 时换成可读提示，避免暴露
  // 浏览器原始 "signal is aborted without reason"。
  const _slowRead = /\/api\/dsh\/current\/(events|messages)/.test(path);
  const _libraryRead = /\/api\/(library\/web|outputs)(\?|$)/.test(path);
  const _dashboardRead = /\/api\/dashboard(\?|$)/.test(path);
  const _agentRun = /\/api\/agent\/team\/run(?:\?|$)/.test(path);
  /* ★ 20261129：允许调用方用 opts.timeout_ms 覆盖（DSH 深探要 45s，
     而 /api/dsh/governed 默认只有 30s —— 后端一次「发现 20s + 提交 25s」
     会先撞前端超时，用户看到「读取超时」而不是真实原因）。 */
  const _timeoutMs = (opts && opts.timeout_ms) ? Number(opts.timeout_ms)
    : (_agentRun ? 300000
      : ((_slowRead || _dashboardRead) ? 60000 : (_libraryRead ? 60000 : 30000)));
  const _ctrl = new AbortController();
  const _timer = setTimeout(function () { _ctrl.abort(); }, _timeoutMs);
  if (!opts.signal) opts = Object.assign({}, opts, { signal: _ctrl.signal });
  let r;
  try {
    try {
      r = await fetch(path, opts);
    } catch (e) {
      if (e && (e.name === 'AbortError' || /aborted/i.test(String(e.message || '')))) {
        throw new Error('读取超时（本地库较大或后端忙），请点刷新重试');
      }
      throw e;
    }
  } finally {
    clearTimeout(_timer);
  }
  if (r.status === 401) {
    throw new Error('未授权：请使用带访问口令的网址重新打开本应用');
  }
  // 偶发 501/502/503（服务重启/路由未就绪）自动重试一次，避免面板出现原始 501
  if (r.status === 501 || r.status === 502 || r.status === 503) {
    await new Promise(function (res) { setTimeout(res, 350); });
    r = await fetch(path, opts);
  }
  if (_mutate && r.status === 403) {
    let msg = '';
    try { msg = await r.clone().text(); } catch (_) {}
    if (/csrf|CSRF|令牌/i.test(msg)) {
      const t = await ensureCsrf(true);
      const headers = Object.assign({}, (opts && opts.headers) || {});
      headers['X-CSRF-Token'] = t;
      r = await fetch(path, Object.assign({}, opts, { headers: headers }));
    }
  }
  let j = null;
  try { j = await r.json(); } catch (_) { /* 非 JSON */ }
  if (!r.ok) {
    const friendly = r.status === 501 ? '接口暂不可用（501）' : ('HTTP ' + r.status);
    throw new Error((j && j.error) || friendly);
  }
  return j;
}

/* ── 高级参数（留空 = 不传给引擎，走 auto）───────────────────────── */
const ADV = [
  ['route',       'route（层组合）',            '如 1 或 0,1,both,all'],
  ['rounds',      'rounds（圈数上限）',          '如 2 或 2,2,2,3'],
  ['channels',    'channels（三通道）',          '如 all 或 content,context,self'],
  ['parallel',    'parallel（并行模式）',        'auto / serial / B / C …'],
  ['web',         'web（联网）',                'auto / on / off'],
  ['thinking',    'thinking（思考）',            'auto / on / off'],
  ['effort',      'effort（强度）',             'auto / low / medium / high / max'],
  ['orientation', 'orientation（取向）',         'auto / decision / boundary'],
  ['landing',     'landing（落地层模板）',       'auto / decision / boundary'],
  ['decidability','decidability（可判定性）',     'auto / decidable / partial / undecidable'],
  ['appendix',    'appendix（附录）',           'inline / file'],
  ['keep',        'keep（保留名单）',            '逗号分隔'],
];

/* yaml 配置面板：`/api/params` 把**生效配置**（出厂 `dgtf_config.yaml` + 用户配置覆盖）
   摊平后按组渲染。**三个动作**：
     · 「保存」       → POST /api/params，持久化写回**用户配置** dgtf_config.user.yaml
                        （出厂 yaml 是只读基线，前端永不改它；刷新/重启后仍在）；
     · 「仅本次」     → 只记进 `advOverrides`，启动时生成一份临时 config 用 `--config`
                        传给引擎（原文件不动）；
     · 「恢复默认配置」→ POST /api/params/reset，删掉用户配置 ⇒ 全部键回落到出厂 yaml。
   ★ 为什么必须分成这几条路：早先只有一个「保存」，但它**只写内存**（临时 config 那条路），
     用户点完「保存」以为存进配置了，一刷新（R28 起刷新回首屏是常用动作）改动全丢 ——
     反馈就是「参数填了保存不了」。「保存」这个词在用户心里就是持久化，别偷换语义。
   ★ 为什么改成写「另一份配置」而不是直接改出厂 yaml：出厂那份是**恢复默认的基线**，
     改了它就没有「默认」可回了（用户明确要求「恢复后端原始默认配置 yaml」）。 */
/* 自绘下拉：原生 select 在页面底部 / 滚动容器里的弹层会跑到窗口左上角，
   这里改成页内菜单 —— 贴触发控件左上角、向右展开，位置由 openDD() 现算。
   真实值仍存在 <input type="hidden" data-cfg> 里，collectOpts() 不用改。 */
function ddField(key, value, options, free, defaultValue) {
  const v = value == null ? '' : String(value);
  const dv = defaultValue == null ? '' : String(defaultValue);
  const opts = (options || []).map(o => {
    const s = String(o);
    const lab = (dv !== '' && s === dv) ? s + '（默认）' : s;
    return `<button type="button" class="dd-opt${s === v ? ' on' : ''}" data-v="${esc(s)}">`
      + `${esc(lab)}</button>`;
  }).join('');
  if (free) {
    return `<div class="dd dd-free">`
      + `<input type="text" class="dd-input" data-cfg="${esc(key)}" value="${esc(v)}">`
      + `<button type="button" class="dd-btn" aria-label="选择预设值"><i class="dd-car" aria-hidden="true"></i></button>`
      + (dv !== '' ? `<span class="dd-def" title="默认值：${esc(dv)}">默认</span>` : '')
      + `<div class="dd-menu">${opts}</div></div>`;
  }
  const cur = (dv !== '' && v === dv) ? v + '（默认）' : v;
  return `<div class="dd">`
    + `<input type="hidden" data-cfg="${esc(key)}" value="${esc(v)}">`
    + `<button type="button" class="dd-btn"><span class="dd-cur">${esc(cur)}</span>`
    + `<i class="dd-car" aria-hidden="true"></i></button>`
    + `<div class="dd-menu">${opts}</div></div>`;
}

/* 参数分组：`/api/params` 的结果 + 前面那一组 CLI 参数（随任务传） */
let advGroups = [];

/* ★ 用户改过的参数值**累积记在这里**（`key -> 值`）。
   为什么必须自己记：分组页是**按需重建**的（点开一组才渲染那一组），
   DOM 里同时只有一个分组的控件 —— 不记的话，① 切到别的组再切回来，改的值被
   `/api/params` 的原始值盖掉；② `collectOpts()` 只扫得到当前这一组的控件，
   别的组的改动**根本传不出去**（用户报的「参数改了没保存」就是这两个叠加）。 */
const advOverrides = {};

/* 打开某个分组时的**快照**，供「不保存直接关闭」把这一组的改动整组回滚 */
let advBackup = null;    // { key: {had, val} }

/* ★ 已经**保存进 yaml** 的键（`key -> 值`）。
   用来算分组按钮上的「已改 M 项」小标 —— 只有"因为没保存而只是暂时记着"的键
   才算「待保存」，不然用户看不出到底存住了没有（这正是他报「保存不了」的由来）。 */
let advSaved = {};

/* ★ R38：CLM（任务级）参数**已保存**的值（来自用户配置的 `cli:` 段，随 /api/params 下发）。
   在 `advOverrides` 里没有对应键时，面板回显它 ⇒「用户保存的参数，数字显示在参数设置框里」。 */
let advCliSaved = {};

/* 这一组里「改了但还没持久化」的键有几个 */
function advDirtyCount(g) {
  let n = 0;
  (g.items || []).forEach(it => {
    if (!it.key || !(it.key in advOverrides)) return;
    if (advSaved[it.key] !== advOverrides[it.key]) n++;
  });
  return n;
}

/* ★ R38：两个数据属性都认 —— `data-cfg`（yaml 键）+ `data-adv`（CLM/CLI 任务级参数）。
   都进同一个 `advOverrides`，于是「保存所有参数」自然把它们一起覆盖到。 */
function rememberAdv(el) {
  if (!el || !el.dataset) return;
  const key = el.dataset.cfg || el.dataset.adv;
  if (key) advOverrides[key] = el.value;
}

/* 渲染**一项**参数（下拉 / 开关 / 输入框 / 只读结构值） */
function renderAdvItem(it) {
  // 有改过的值就用改过的（分组页重建时不会把用户的输入抹掉）
  const dv = (it.default == null) ? '' : String(it.default);
  let v = (it.key in advOverrides) ? advOverrides[it.key]
            : (it.value == null ? '' : String(it.value));
  if (it.placeholder == null && v === '' && dv !== '') v = dv;
  let field, dropdown = false, plain = false;
  if (it.placeholder != null) {
    /* ★★ R38：CLM（CLI）参数 —— 是 12 个**任务级**参数（route/rounds/channels/…），
       它们不写 yaml、只随任务当命令行 flag 传给引擎。
       修法（原实现三个断点一起补）：
         ① 值**回显**（原来只给 `placeholder` ⇒ 切走再切回，用户填的就没了）；
         ② 真值同时挂 `data-adv`（收集用）—— 事件委托那边要认它（见 init）；
         ③ **不**挂 `data-cfg` —— 它不属于 yaml 覆盖表，挂了会被塞进 `opts.overrides`
            去改临时 config，那是错的路子。 */
    field = `<input data-adv="${esc(it.key)}" value="${esc(v)}" placeholder="${esc(it.placeholder)}">`;
  } else if (it.type === 'readonly') {
    /* 两类只读项，都不渲染 `data-cfg` ⇒ collectOpts 收不到 ⇒ 既不会被改也不会被写回：
         · 密钥键（readonly_key=true）：显示「已配置 / （空）」，值本身不回传前端；
         · 嵌套结构值（如 web_search.domain_tier_rules = [[".gov.cn",1],…]）：
           前端只有字符串，往返会把二维结构写坏，所以不给编辑。 */
    const tip = it.readonly_key
      ? '密钥类参数不在面板里编辑（避免明文落进配置文件 / 被空值覆盖）'
      : esc(v);
    const txt = it.readonly_key
      ? (it.has_value ? '已配置 · 不在面板改' : '未配置 · 不在面板改')
      : '只读 · 结构值';
    field = `<span class="ro${it.readonly_key ? ' ro-key' : ''}" title="${tip}">${txt}</span>`;
    plain = true;
  } else {
    let opts = (it.options && it.options.length) ? it.options.slice() : [];
    if (!opts.length) {
      if (it.type === 'bool') opts = ['true', 'false'];
      else if (dv === 'enabled' || dv === 'disabled') opts = ['enabled', 'disabled'];
      else if (dv === 'true' || dv === 'false') opts = ['true', 'false'];
      else if (dv === 'auto' || dv === 'on' || dv === 'off') opts = ['auto', 'on', 'off'];
      else opts = [];
    }
    opts = Array.from(new Set(opts.concat(dv ? [dv] : []).concat(v ? [v] : [])
      .filter(x => String(x) !== '')));
    const free = !(it.type === 'select' || it.type === 'bool');
    field = ddField(it.key, v, opts, free, dv);
    dropdown = true;
  }
  /* ★ 两件事一起修（用户报「标签文字大小格式不统一」）：
     ① 标签统一取 `it.label` —— 后端已给成「键（中文说明）」，CLI 项本来就是这个格式；
     ② 下拉 / 只读项走的是 `<div>`，**必须补上 `field` class** —— 否则 `.grid label,.grid .field`
        那条样式命中不到它，标签的字号 / 行距跟 `<label>` 那批**不一样**。 */
  const name = it.label || it.key;
  const pin = it.pinned ? ' pinned' : '';
  /* ★ 标签包一层 `.lb`：CSS 靠它给标签**定高两行**，同一行的控件才会竖直对齐。 */
  /* ★ R24：标签单行省略（CSS），完整文本挂 `title` 兜住 —— 长说明不再折行撑高整行。 */
  return (dropdown || plain)
    ? `<div class="field${pin}"><span class="lb" title="${esc(name)}">${esc(name)}</span>${field}</div>`
    : `<label class="${pin.trim()}"><span class="lb" title="${esc(name)}">${esc(name)}</span>${field}</label>`;
}

/* 高级参数页：**只列分组按钮**（点一个 → 进下一层新页看该组参数） */
const ADV_GROUP_CN = {
  api: '模型与接口', runtime: '运行与资源档位', web_search: '联网检索配置',
  external_anchor: '外部锚点配置', auto: '自适应调度策略', output: '输出与格式',
  memory: '记忆通道配置', spiral: '螺旋轮次与停止', probe: '探针与探测',
  actions: '动作开关配置', all_on: '全量动作开关', autotune: '自动参数调优',
  belief: '信念与把握阈值', claim_gap: '主张缺口检测', duty: '职责权限开关',
  external_input: '外部输入配置', max_tokens: 'Token 预算上限',
  playbook: '经验剧本库', scheduler: '调度器配置', sim: '仿真模式开关',
  stop: '停止与收尾条件',
};

const ADV_CATEGORIES = [
  { key: 'cat-cli', label: '任务指令参数', rawLabel: 'CLM 参数（随机任务传）', keys: ['_cli'] },
  { key: 'cat-model', label: '模型与接口', rawLabel: '模型与 API', keys: ['api'] },
  { key: 'cat-run', label: '运行与调度', rawLabel: '运行与调度', keys: ['runtime', 'auto', 'scheduler', 'max_tokens', 'sim'] },
  { key: 'cat-data', label: '联网与资料', rawLabel: '联网与资料', keys: ['web_search', 'external_anchor', 'external_input'] },
  { key: 'cat-layer', label: '四层与收尾', rawLabel: '四层与收尾', keys: ['spiral', 'stop', 'playbook'] },
  { key: 'cat-memory', label: '记忆与探针', rawLabel: '记忆与探针', keys: ['memory', 'probe', 'claim_gap'] },
  { key: 'cat-actions', label: '动作与职责', rawLabel: '动作与职责', keys: ['actions', 'all_on', 'autotune', 'belief', 'duty'] },
  { key: 'cat-output', label: '输出', rawLabel: '输出', keys: ['output'] },
];

function mergeAdvGroups(groups) {
  const by = Object.fromEntries((groups || []).map(g => [g.key, g]));
  const used = new Set();
  const out = [];
  ADV_CATEGORIES.forEach(cat => {
    const items = [];
    cat.keys.forEach(k => {
      const g = by[k];
      if (!g) return;
      used.add(k);
      (g.items || []).forEach(it => items.push(it));
    });
    if (items.length) {
      out.push({ key: cat.key, label: cat.label,
                 rawLabel: cat.rawLabel || cat.label, items });
    }
  });
  (groups || []).forEach(g => {
    if (!used.has(g.key)) out.push(g);
  });
  return out;
}

async function buildAdv() {
  /* 刷新失败时保留已有分组，避免“恢复出厂后只剩 CLM”这种整块消失 */
  let groups = advGroups.filter(g => g.key !== '_cli');
  try {
    const r = await api('/api/params');
    if (r && Array.isArray(r.groups) && r.groups.length) groups = r.groups;
    advCliSaved = (r.cli && typeof r.cli === 'object') ? r.cli : {};
  } catch (_) { /* 保留已有的非 CLM 分组 */ }
  const savedCli = advCliSaved || {};
  const cli = ADV.map(([k, label, ph]) =>
    ({ key: k, label, placeholder: ph,
       value: (k in advOverrides) ? advOverrides[k] : (savedCli[k] || '') }));
  groups = groups.map(g => ({
    ...g,
    rawLabel: g.label,
    label: ADV_GROUP_CN[g.key] || g.label,
  }));
  // 恢复Meta-DGTF 原有的细分按钮：一个配置组一个按钮，不合并；
  // 按钮标签做中文重命名，分组里的参数名/结构保持原样。
  advGroups = [{ key: '_cli', rawLabel: 'CLM 参数（随机任务传）',
                label: '任务指令参数', items: cli }, ...groups];
  renderAdvGroups();
}

/* ★ 分组列表单独抽出来渲染 —— 「保存」之后要回来刷新那个「已改 M 项」小标。
   （原来这段是 buildAdv 内联的，保存后不重渲染 ⇒ 用户看不出存住没有。） */
function renderAdvGroups() {
  const box = $('#adv-groups');
  if (!box) return;
  box.innerHTML = advGroups.map(g => {
    const dirty = advDirtyCount(g);
    return `
    <button class="nav-btn" data-advgroup="${esc(g.key)}">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path d="M4 7h10M18 7h2M4 17h4M12 17h8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>
        <circle cx="16" cy="7" r="2.3" stroke="currentColor" stroke-width="1.7"/>
        <circle cx="10" cy="17" r="2.3" stroke="currentColor" stroke-width="1.7"/>
      </svg>
      <span class="nb-name">${esc(g.label)}</span>
      <em class="${dirty ? 'dirty' : ''}">${g.items.length} 项</em>
      ${dirty ? `<i class="adv-dirty" title="有 ${dirty} 项改了但还没保存">${dirty} 项待保存</i>` : ''}
    </button>`;
  }).join('');
}

/* 当前正在看的分组（「保存」要知道该把哪一组交出去） */
let advCurGroup = null;

/* 点分组 → 渲染该组参数并铺满成新的一页 */
function openAdvGroup(key) {
  const g = advGroups.find(x => x.key === key);
  if (!g) return;
  advCurGroup = g;
  // 进页面先拍快照：关的时候「不保存」就照它回滚
  advBackup = {};
  g.items.forEach(it => {
    if (!it.key) return;
    advBackup[it.key] = { had: it.key in advOverrides, val: advOverrides[it.key] };
  });
  const t = $('#adv-group-title');
  if (t) t.textContent = g.rawLabel || g.label;
  const grid = $('#adv-grid');
  if (grid) grid.innerHTML = g.items.map(renderAdvItem).join('');
  /* 底部两个出口上的计数：让「有几项要保存 / 已经存了几项」一眼看得见 ——
     用户报「保存不了」的直接原因就是**完全看不到反馈**。 */
  updateAdvActions();
  openSheet('adv-group-page');   // 顶部标题 = 「高级参数」，分组名由页内小标题显示
}

/* ── 自绘下拉的开关 / 定位 ───────────────────────────────────────
   ★ 菜单展开时**挂到 <body> 上**，两个坑一起绕开：
     ① `.advanced{overflow:auto}` 会把菜单裁掉（面板贴页面底部时菜单直接看不见）；
     ② 页面里带 `animation: rise ... both` 的元素（`.welcome` / `.runlog` / 抽屉）会留下
        一个**单位矩阵**，而单位矩阵也算 transform ⇒ position:fixed 的包含块从视口被换成它，
        菜单整体被平移（实测左边界偏 163px、底边跑出屏幕）。
   收起时再 appendChild 归位，DOM 结构与初始一致。 */
function closeDDs() {
  document.querySelectorAll('.dd-menu.show').forEach(m => {
    m.classList.remove('show');
    if (m._owner) m._owner.appendChild(m);          // 归位
  });
  document.querySelectorAll('.dd.open').forEach(d => d.classList.remove('open'));
}

/* 触发控件所在的滚动链（.advanced 面板等）——滚动链滚了才收菜单 */
function _scrollChain(el) {
  const out = [];
  for (let p = el && el.parentElement; p; p = p.parentElement) {
    const cs = getComputedStyle(p);
    if (/(auto|scroll|overlay)/.test(cs.overflowY + ' ' + cs.overflowX)) out.push(p);
  }
  return out;
}

function openDD(dd) {
  const btn = dd.querySelector('.dd-btn');
  const menu = dd.querySelector('.dd-menu');
  if (!btn || !menu) return;
  closeDDs();
  dd.classList.add('open');
  menu._owner = dd;
  menu._scrollers = _scrollChain(btn);
  document.body.appendChild(menu);
  menu.classList.add('show');
  const r = btn.getBoundingClientRect();
  menu.style.width = Math.max(r.width, 170) + 'px';   // 向右展开（至少不比触发控件窄）
  menu.style.left = Math.max(8, Math.round(r.left)) + 'px';   // 左边界对齐触发控件左上角
  /* ★ 先按「下方」摆好，**量完再决定要不要上翻**。
     以前是一挂上 body 就读 `menu.offsetHeight` 来预判 —— 该元素 `display:none` 刚被
     加上 `.show`，这个值会偶发读到 0，于是「下方放不下」的判断失效，
     菜单直接溢出屏幕底部（矮视口下必现）。现在先给一个确定位置，再量真实高度。 */
  const below = r.bottom + 6;
  const fixTop = () => {
    const mh = menu.getBoundingClientRect().height;
    if (mh > 0 && below + mh > window.innerHeight - 8) {   // 下面放不下就上翻
      menu.style.top = Math.round(Math.max(8, r.top - 6 - mh)) + 'px';
    } else if (mh === 0) {
      menu.style.top = Math.round(below) + 'px';
    }
  };
  menu.style.top = Math.round(below) + 'px';
  fixTop();
  /* ★ 补一次：元素刚从 `display:none` 变 `block`，首帧量高度可能读到 0，
     于是「下方放不下」判断失效、菜单溢出屏幕底部（矮视口必现）。下一帧布局已定，再校一次。 */
  setTimeout(fixTop, 0);
}

function onDdClick(e) {
  const t = e.target;
  if (!t || typeof t.closest !== 'function') { closeDDs(); return; }
  const opt = t.closest('.dd-opt');
  if (opt) {
    const menu = opt.closest('.dd-menu');
    const dd = menu && menu._owner;              // 菜单在 body 上，靠 _owner 找回宿主
    if (!dd) { closeDDs(); return; }
    const inp = dd.querySelector('input[data-cfg]');
    if (inp) {
      inp.value = opt.dataset.v;
      // 派发 input ⇒ 外层的事件委托能把这次改动记进 advOverrides（否则切页就丢）
      inp.dispatchEvent(new Event('input', { bubbles: true }));
    }
    const cur = dd.querySelector('.dd-cur');
    if (cur) cur.textContent = opt.dataset.v;
    menu.querySelectorAll('.dd-opt').forEach(o => o.classList.toggle('on', o === opt));
    closeDDs();
    return;
  }
  const btn = t.closest('.dd-btn');
  if (btn) {
    e.preventDefault();
    const dd = btn.closest('.dd');
    if (!dd) return;
    /* ★ 判「开没开」要用 `dd.open`，**不能**去 `dd` 里找 `.dd-menu` ——
       菜单展开后已被 `openDD` 挂到 `<body>` 上，`dd.querySelector('.dd-menu')` 是 null，
       于是永远走进 `openDD` 分支 ⇒ 表现是「再点按钮收不回去、反而重开」。 */
    if (dd.classList.contains('open')) closeDDs();
    else openDD(dd);
    return;
  }
  if (!t.closest('.dd') && !t.closest('.dd-menu')) closeDDs();
}

function onDdScroll(e) {
  if (!document.querySelector('.dd-menu.show')) return;      // 没开菜单，不管
  const t = e.target;
  if (!t) return;
  if (t.nodeType === 9 || t === document.documentElement || t === document.body) {
    closeDDs();                                              // 整页滚动
    return;
  }
  if (typeof t.closest !== 'function') return;
  if (t.closest('.dd-menu')) return;                         // 菜单自己在滚
  /* ★ 只认**触发控件所在的滚动链**。否则四张层卡里的日志每 1.5s 自动贴底
     （renderTasks 里 `el.scrollTop = el.scrollHeight`）也算「滚动」，
     会把用户正开着的参数菜单收掉 —— 运行时几乎必现。 */
  const hit = [...document.querySelectorAll('.dd-menu.show')].some(m =>
    (m._scrollers || []).includes(t));
  if (hit) closeDDs();
}

function collectOpts() {
  const opts = {};
  const coerce = (v) => {
    if (v === 'true') return true;
    if (v === 'false') return false;
    if (/^-?\d+(\.\d+)?$/.test(String(v))) return Number(v);
    return v;
  };
  /* ★ R38：CLM（任务级）键**不能**混进 `opts.overrides` —— 那是 yaml 覆盖表，
     会被 `build_temp_config` 写进临时 config（而这些键压根不在 yaml 里）。
     它们要落到 `opts` **顶层**（`build_cmd` 按 `_ARG_SPEC` 转成命令行 flag）。
     判据：键名在 `ADV` 表里（那张表就是这 12 个 CLI 参数）。 */
  const cliKeys = new Set(ADV.map(([k]) => k));
  Object.keys(advOverrides).forEach(k => {
    const v = advOverrides[k];
    if (cliKeys.has(k)) {
      const s = String(v == null ? '' : v).trim();
      if (s) opts[k] = s; else delete opts[k];      // 清空 = 不传 = 引擎 auto
    }
  });
  /* ★ 先铺**累计改过的**（跨分组的都在 `advOverrides` 里），再用当前页 DOM 的值盖一层。
     只扫 DOM 是不行的：分组页按需渲染，同一时刻只有一个分组在 DOM 里，
     别的分组的改动会**整个丢掉**（用户报的「参数改了没保存」）。 */
  const ov = {};
  Object.keys(advOverrides).forEach(k => {
    if (!cliKeys.has(k)) ov[k] = coerce(advOverrides[k]);
  });
  document.querySelectorAll('[data-cfg]').forEach(el => {
    ov[el.dataset.cfg] = coerce(el.value);
  });
  /* ★ CLM 组当前页的输入框也扫一遍（`advOverrides` 已收，但 DOM 里可能有更晚的输入） */
  document.querySelectorAll('[data-adv]').forEach(el => {
    const s = String(el.value || '').trim();
    if (s) opts[el.dataset.adv] = s; else delete opts[el.dataset.adv];
  });
  if (Object.keys(ov).length) opts.overrides = ov;   // → 后端生成临时 config
  /* ★ 2026-11-18 用户要求「去除演练模式」：客户端不再有 mock 开关，
     提交的任务一律走真实链路（后端仍保留 opts.mock 给自检/验收脚本用）。 */
  /* M4 auto-fused 场景：默认 auto = 后端默认（真实任务启用、mock 关闭）。
     选具体场景时显式传参，后端按约束选 B/serial/fast/web。 */
  /* 深度思考/智能搜索不再放首屏：默认不传，引擎 auto 自决；
     需要强制开启用高级参数里的 thinking / web。 */
  return opts;
}

/* ── 任务轮询与渲染 ─────────────────────────────────────────────── */
const polls = {};      // id -> {offset, timer}
let taskData = {};     // id -> task

function badge(st) {
  const txt = { running: '运行中', queued: '排队中', done: '完成', error: '失败' }[st] || st;
  return `<span class="badge ${st}">${txt}</span>`;
}

function fmtTime(ts) {
  if (!ts) return '';
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString('zh-CN', { hour12: false });
}


/* ── 运行日志：四层日志合成**一条流**，默认隐藏，点「开始深究」后才出现 ──────
   层与层之间用一行分隔标记（保留层信息，但不再是四张并排的卡片）。
   ★ 增量更新：只改文本、不做整块 DOM 重建 —— 否则每 1.5s 轮询都会抖一下，
     并把用户正在往上翻的滚动位置强行拉到底。 */
const LANE_NAMES = ['修行', '研究', '对撞', '元'];
const lanes = { tid: null, text: {}, stats: {}, meta: {}, head: '' };
let activeLayer = '';

/* 读数台头部四灯：默认绿；当前执行层蓝；只在读数台页可见。 */
function syncLayerLightsVisibility() {
  const box = $('#layer-lights');
  if (!box) return;
  const sheet = $('#sheet');
  const dash = $('#dash-stats');
  box.hidden = !(sheet && !sheet.classList.contains('hidden')
                 && dash && dash.classList.contains('active'));
}
function setLayerLights(entry) {
  activeLayer = String(entry || '');
  const box = $('#layer-lights');
  if (!box) return;
  box.querySelectorAll('.ll').forEach(function (el) {
    el.classList.toggle('on', String(el.dataset.entry || '') === activeLayer);
  });
  syncLayerLightsVisibility();
}

/* ── 「历史对话」：当前在看哪一次会话 ────────────────────────────
   chatMode: 'live'   —— 内存里的任务，日志实时跟随；
             'archive' —— 归档里的那次跑，读它当时的 `.run.log` 原文（服务重启后仍在）。
   两个模式共用同一套渲染（renderTasks/renderMeta），只是数据源不同。 */
let chatMode = 'live';
let activeChat = null;        // 当前**正在看**的那一条会话 id
/* ★ R29：刷新页面**回到首屏**（原来 true 会把最新一条任务的日志直接铺出来）。
   没锁定任何会话时 currentTaskId() 返回 null ⇒ 首屏 = 欢迎语 + 输入框；
   发新任务 / 从「历史对话」点一条，都会把 followLatest 置 false 并锁定 activeChat。 */
let followLatest = false;     // true = 没锁定，跟随最新任务；false = 只看 activeChat（空则空态）
let archivedTask = null;      // archive 模式的那条会话，充当 renderTasks 的「任务」
let archiveLanes = { text: {}, stats: {}, meta: {} };
let _chats = [];              // 会话列表快照（列表项按索引回指）

/* 把文本里的数字（含千分位）包成 <b>：CSS 里 `.rl-lane-head b/.rl-lab b{color:#fff}`
   ⇒ **文字蓝、数字白** 的同一套配色。 */
function hlNums(t) {
  return esc(t).replace(/(\d[\d,]*)/g, '<b>$1</b>');
}

/* 当前会话对应的「任务」对象（live 用内存任务 / archive 用归档那条） */
function curTask() {
  if (chatMode === 'archive' && archivedTask) return archivedTask;
  const tid = currentTaskId();
  return (tid && taskData[tid]) || null;
}
/* 当前会话的日志数据源 */
function curLanes() { return chatMode === 'archive' ? archiveLanes : lanes; }

/* 把归档里的**原始** .run.log 过滤成「显示态」——和实时那条走同一套规则：
   丢掉 `[tok]` 读数行、折叠「圈全量留痕 / ing·view 全文」两类大块，
   免得几千行留痕把「当时的日志窗口」淹掉。 */
function filterArchiveLines(text) {
  const out = [];
  let skip = null;                       // 'hn'（留痕块）| 'box'（ing/view 全文框）
  for (const line of String(text || '').split('\n')) {
    const ls = line.replace(/^\s+/, '');
    const head = ls.slice(0, 1);
    if (skip) {
      const end = skip === 'box' ? head === '└'
                                 : (head === '└' || line.indexOf('全量留痕结束') >= 0);
      if (end || head === '━' || head === '╔' || head === '┌') {
        skip = head === '╔' ? 'hn' : (head === '┌' ? 'box' : null);
        if (head === '━') out.push(line);
      }
      continue;
    }
    if (head === '╔') { skip = 'hn'; continue; }
    if (head === '┌') { skip = 'box'; continue; }
    if (/^\[tok\]/.test(ls)) continue;
    out.push(line);
  }
  return out.join('\n');
}

/* 归档日志 → 和实时一样的「按层」结构（层名 / 圈数 / 每层 token 增量） */
function buildArchiveLanes(raw, task) {
  const text = {}, stats = {};
  LANE_NAMES.forEach(n => { text[n] = ''; stats[n] = { round: 1, rounds_cap: 0, tokens: 0 }; });
  const src = filterArchiveLines(raw);
  let cur = null;
  let head = '';                       // ★ R37：层界之前的那几行（载入调度配置…）
  src.split('\n').forEach(line => {
    /* ★ 层界有两代，**两代都要认**（与后端 layers.py 同一口径）：
       ① 老式进度条 `━━━ 修行 · 第 r/N 圈 · …`；② 现行（实测 V1.23.22）层横幅
       `【0】修行 DGTF（螺旋上限 4 圈）`。不认 ② ⇒ 真跑的归档日志四层全空、只显示占位。 */
    const m = /━{3,}\s*(修行|研究|对撞|元)\s*[·・]/.exec(line);
    const bn = /^\s*【\s*(?:0|1|both|all)\s*】\s*(修行|研究|对撞|元)\s*DGTF/.exec(line);
    const alt = /^\s*\[(修行|研究|对撞|元)层\]/.exec(line);
    const a = (m && m[1]) || (bn && bn[1]) || (alt && alt[1]);
    if (a) cur = a;
    if (cur) text[cur] += line + '\n';
    else head += line + '\n';          // ★ R37：还没进任何层 ⇒ 归「开头块」
  });
  let prev = 0;
  LANE_NAMES.forEach(n => {
    let r = 0, cap = 0, m;
    const re = /第\s*(\d+)\s*\/\s*(\d+)\s*圈/g;
    while ((m = re.exec(text[n]))) { r = +m[1]; cap = +m[2]; }
    let tok = 0;
    const tr = /tokens=(\d+)/g;
    while ((m = tr.exec(text[n]))) tok = +m[1];
    stats[n] = { round: r || 1, rounds_cap: cap,
                 tokens: tok ? Math.max(0, tok - prev) : 0 };
    if (tok) prev = tok;
  });
  let gTok = 0, gCalls = 0, m2;
  const gt = /tokens=(\d+)/g;
  while ((m2 = gt.exec(src))) gTok = +m2[1];
  const gc = /calls=(\d+)/g;
  while ((m2 = gc.exec(src))) gCalls = +m2[1];
  return { text, stats, head,
           meta: { started_at: (task && task.created_at) || null,
                   tok: { tokens: gTok, calls: gCalls }, balance: {} } };
}

/* 任务状态 → 中文（运行日志的头行与「最近跑过」共用这一份）
   ★ `interrupted` = 服务崩溃 / 被强杀 / 重启导致任务没能正常收尾 —— 由后端
     `recover_orphans()` 从落盘的「活痕迹」回填。用户要求「标注状态原因」，
     所以它在列表里除了状态标，还要把 `error` 里的原因显示出来。 */
const ST_TXT = { done: '完成', error: '失败', running: '运行中', queued: '排队中',
                 cancelled: '已终止', canceled: '已终止', interrupted: '已中断' };

/* queued 徽章文案：后端给了排队位置（queue_pos）就显示「排队 #N」，没有就只显示「排队」。
   运行日志头徽章与「最近跑过」列表共用这一份口径。 */
function queueBadgeText(st, t) {
  if (st !== 'queued') return ST_TXT[st] || st || '—';
  const raw = t ? t.queue_pos : null;
  const qp = (raw === null || raw === undefined || raw === '') ? NaN : Number(raw);
  return (isFinite(qp) && qp > 0) ? ('排队 #' + Math.floor(qp)) : '排队';
}

/* ── 日志语义排版（2026-10-11 用户 21 图要求）───────────────────────
   引擎日志是「半结构化」的：既有 `[INFO]` 噪声、又有层横幅/轮次/步骤/正文混在一起。
   老做法「在 40 字内找第一个 `：`，标签靠左 + 内容换行居中」把这些全搅乱了
   （`属性=0◈（来源：` 被拆成两截、`↻ 第 1/N 圈` 埋在正文里、`##` / `🔥 │` 原样露出）。
   现在按**语义**分类后再排版：
     · 噪声（`[INFO]…` 日志器行 / 纯分隔线 / 层横幅 `【N】层 DGTF…`）→ 直接丢
     · `↻ 第 r/N 圈 …` → 轮次小标题（蓝粗）
     · `<层> · 第 r/N 圈 · <角色> · view` → 「view 全文」折叠块（**默认展开**）
     · 步骤名 / 小标题（中文序号、markdown `#`（去 `#`）、`══ING-STRUCT══`、emoji 步骤名）→ 蓝粗
     · `名称：内容` → **同一行**（名称蓝粗 + 内容绿），不再拆到下一行居中
     · `[N] 内容` + 紧邻的 `属性=…`/`位置=…` → 合并成一行，属性**插在序号与内容之间**
     · `🔥 │ …` → 去掉「🔥 │」前缀；`✓ 确认…悬置：s_00N` → 附上**原悬置文本**
   ★ 与后端 `layers.py` 保持一致：那边只管「按层切开」，不碰行内容。 */
const RL_EMOJI = '🔥|🌕|📋|🧭|💧|🪞|🔮|🧵|🔄|🆕|🔍|🔬|⚑|⚖|⚔|🔁|❌|✅|⏸|⏹|⏳|🤝|🎯|📘|📗|📁|📝|📊|📈|📉|📎|🔵|🧳|🧺|🧹|🌀|🧩|🗳|🚫|⚠|↩|↳|🌱|🎛|⚙|✓|✗';
const RL_NOISE   = /^(?:\d{2}:\d{2}:\d{2}\s*\[(?:INFO|DEBUG|WARN|WARNING|ERROR|CRITICAL)\]|\[tok\])/;
const RL_DIV     = /^[━─—═=]{3,}$/;
const RL_BANNER  = /^【\s*(?:0|1|both|all)\s*】\s*(?:修行|研究|对撞|元)\s*DGTF/;
const RL_ROUND   = /^↻\s*第\s*\d+\s*\/\s*\d+\s*圈/;
const RL_VIEWBAR = /^━{3,}\s*(修行|研究|对撞|元)\s*·.*?·\s*view\s*━{3,}\s*$/;
const RL_SUMMARY = /^(?:完成|失败|已终止)\s*\|/;
/* ★ R33：收官/结论句（停止 / 产物已落盘 / 完成）—— 与「标志」同色（蓝、加深），不跟正文的绿。
   用户点名的三类：`[层] 停止：…`、`[x] 产物已落盘：…`、`[x] 完成`。 */
const RL_MARK = /^(?:停止|产物已落盘|完成)(?:[：:]|\s|$)/;
const RL_STRUCT  = /^={2,}\s*ING-STRUCT\s*={2,}$/;
const RL_CNHEAD  = /^[一二三四五六七八九十]+、/;
/* ★ R39：**`**标题**` 也要当标题**（用户图1：`**一、让两端各自把话说完**` 原样露出 `**` 且是绿字）。
   引擎的 ing/view 正文里 markdown 粗体标题很常见，之前既没剥 `**`、也没归到蓝标题类。 */
const RL_STAR    = /^\*\*.+\*\*$/;
/* ★ R39：`子问题[5]` 这类**带框序号小标题**（用户图10）—— 归蓝标题，不当正文。 */
const RL_SUBQ    = /^子问题\s*\[\d+\]\s*$/;
const RL_SEQ     = /^\[(\d+)\]\s*(.*)$/;
const RL_ATTR    = /^(?:属性|位置|来源|依据)\s*[=＝]/;
const RL_LABELONLY = /^\[[^\]]{1,14}\]$/;
/* ★ `[标志] 内容`：标志（`[修行层]` / `[mock]` / `[?→0]` / `[concept]`）统一**蓝**、其余绿 */
const RL_BRACKET   = /^(\[[^\]]{1,16}\])\s*(.*)$/;
const RL_BRACKETED = /^\[[^\]]{1,24}\][^：:\n]*[：:]\s*$/;
const RL_SUSP_SUM = /^⏸\s*悬置：\s*新增\d+/;
const RL_CONFIRM = /确认(?:元层)?悬置[：:]\s*(s_\d+)/;
/* 引擎内部诊断行（读者无用、但保留不删）→ 压暗显示 */
const RL_DIAG    = /^(?:\[fix-\d+\s*diag\]|🔬\s*rephrase)/;
const RL_CONFIRM_ANY = /^[✓✗]\s*(?:确认|撤回)(?:元层)?悬置[：:]/;
const RL_ING = /^(?:🔥\s*ing 输出|🌕\s*view 显形|📋\s*展开候选)/;
const RL_NAME = '[\\u4e00-\\u9fa5A-Za-z0-9·]{1,12}(?:\\s[\\u4e00-\\u9fa5]{1,6})?(?:（[^）]{0,12}）)?';
/* 「名称：内容」同行（名称必须是短、纯文字：不含 = [ 」 ` 等） */
const RL_INLINE = new RegExp('^((?:' + RL_EMOJI + ')?\\s*' + RL_NAME + ')\\s*[：:]\\s*(\\S.*)$', 'u');
/* 「名称：」独占一行（内容在下一行 ⇒ 并上来） */
const RL_LABELED = new RegExp('^((?:' + RL_EMOJI + ')?\\s*' + RL_NAME + '|[\\u4e00-\\u9fa5]{1,10})\\s*[：:]\\s*$', 'u');
const RL_STEPLINE = new RegExp('^(?:' + RL_EMOJI + '|↩|↳|✓|✗)\\s*\\S', 'u');

/* 一行 → 类型（先做「噪声/结构」判定，再做「名称：内容」判定，最后兜底正文） */
function rlClass(s) {
  if (!s) return 'blank';
  if (RL_NOISE.test(s) || RL_DIV.test(s) || RL_BANNER.test(s)) return 'noise';
  if (RL_DIAG.test(s)) return 'diag';
  if (RL_ROUND.test(s)) return 'round';
  if (RL_VIEWBAR.test(s)) return 'viewbar';
  if (RL_SUMMARY.test(s)) return 'summary';
  if (RL_STRUCT.test(s)) return 'title';
  if (RL_SEQ.test(s)) return 'seq';
  if (RL_CONFIRM_ANY.test(s)) return 'confirm';
  if (RL_ING.test(s)) return 'step';
  if (/^-/.test(s)) return 'content';                 // 列表项 ⇒ 正文
  if (RL_BRACKET.test(s)) return 'bracket';           // `[标志] …`
  if (/^#{1,6}\s*/.test(s)) return 'title';
  if (RL_CNHEAD.test(s)) return 'title';
  /* ★ R39：`**一、…**` / `**标题**`、`子问题[5]` ⇒ 蓝标题（用户图 1/10） */
  if (RL_STAR.test(s)) return 'title';
  if (RL_SUBQ.test(s)) return 'title';
  if (RL_LABELONLY.test(s)) return 'step';
  if (RL_INLINE.test(s)) return 'inline';
  if (RL_LABELED.test(s)) return 'labeled';
  if (RL_BRACKETED.test(s)) return 'bracketed';
  if (RL_STEPLINE.test(s)) return 'step';
  return 'content';
}

/* 悬置名单：按**出现顺序去重**（引擎的挂起 id 就是按创建顺序 `s_001…` 发的），
   用它把 `✓ 确认元层悬置：s_00N` 还原成「原悬置」。 */
function rlSuspNames(lines) {
  const names = [];
  layers0(lines).forEach(s => {
    if (!/^⏸/.test(s) || RL_SUSP_SUM.test(s)) return;
    const m = /^⏸\s*(?:决定不消解|悬置)[：:]\s*(.+)$/.exec(s);
    if (!m) return;
    const nm = m[1].split('（')[0].split('：')[0].trim();
    if (nm && names.indexOf(nm) < 0) names.push(nm);
  });
  return names;
}
function layers0(lines) { return lines.map(l => l.trim()).filter(Boolean); }

/* ★ R39：引擎行内的 markdown 粗体标记 `**…**` 会**原样露出**（用户图 1：`**一、让两端…**`）。
   只**去掉星号**、不加粗 —— 日志里的 `<b>` 被 `.runlog-body b` 统一压成「数字黑」，
   拿 `<b>` 当粗体用会把文字染黑。 */
function deStar(t) { return String(t == null ? '' : t).replace(/\*\*/g, ''); }
function rlInline(lab, txt) {
  return '<div class="rl-line"><span class="rl-lab">'
    + hlNums(esc(deStar(lab.replace(/[：:]\s*$/, '')) + '：')) + '</span>'
    + (txt ? '<span class="rl-txt">' + esc(deStar(txt)) + '</span>' : '') + '</div>';
}
function rlPlain(txt) {
  return '<div class="rl-line"><span class="rl-txt">' + esc(deStar(txt)) + '</span></div>';
}
/* ★ R39：正文行开头的**印记/标记**统一**蓝**（用户图 7~14：「印记显蓝色」「带框的前面头部
   部分也显示蓝色」）。此前只有「行首就是 `[xxx]`」才走 `bracket` ⇒ 带列表点（`- ` → `· `）
   或 `& ` 前缀的行整行绿。这里把「可选 `&` / 列表点 + `[xxx]`」拆出来单独上色。 */
/* ★ R39：前缀词表来自**真实日志/产物**（`子问题[5]` 见引擎正文），
   只在**行首**生效，避免把句中任意 `词[3]` 都染蓝。 */
const RL_MARK_PRE = '(?:子问题|问题|候选|条目|编号|序号)';
const RL_MARK_HEAD = new RegExp(
  '^(&\\s*)?([·•\\-*]\\s*)?(' + RL_MARK_PRE + '\\s*)?(\\[[^\\]]{1,16}\\])(.*)$');
function rlMarked(s) {
  const src = String(s || '').replace(/^-\s+/, '· ');
  const m = RL_MARK_HEAD.exec(src);
  if (!m) return rlPlain(src);
  const amp = (m[1] || '').trim(), dot = (m[2] || '').trim();
  const pre = (m[3] || '').trim(), rest = m[5] || '';
  return '<div class="rl-line">'
    + (amp ? '<span class="rl-mark">' + esc(amp) + '</span>' : '')
    + (dot ? '<span class="rl-txt">' + esc(dot) + '</span>' : '')
    + '<span class="rl-mark">' + esc(pre + m[4]) + '</span>'
    + (rest ? '<span class="rl-txt">' + esc(deStar(rest)) + '</span>' : '')
    + '</div>';
}

/* 一层的原始日志行 → 语义化 HTML */
function renderLogBody(lines, susp) {
  susp = susp || [];
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const s = lines[i].trim();
    i++;
    if (!s) continue;
    const t = rlClass(s);

    if (t === 'noise') continue;
    if (t === 'diag') {
      out.push('<div class="rl-line"><span class="rl-diag">' + esc(s) + '</span></div>');
      continue;
    }

    if (t === 'round') { out.push('<div class="rl-round">' + hlNums(esc(s)) + '</div>'); continue; }

    if (t === 'viewbar') {
      /* view 全文：**默认展开**的折叠块（用户要求「view 内容默认展开」） */
      const inner = [];
      while (i < lines.length) {
        const nt = rlClass(lines[i].trim());
        if (nt === 'viewbar' || nt === 'round' || nt === 'summary') break;
        /* ★ 分隔线/`[INFO]` 噪声要**跳过继续收**，不能 break ——
           引擎在 view 条**后面还跟一条 `━×60` 分隔线**，一 break 折叠体就是空的
           （真实踩过：折叠块在、内容全没了）。 */
        if (nt === 'blank' || nt === 'noise') { i++; continue; }
        inner.push(lines[i]); i++;
      }
      const title = s.replace(/━+/g, '').trim();
      out.push('<details class="rl-fold" open><summary>view 全文 · ' + esc(title) + '</summary>'
        + '<div class="rl-fold-body">' + renderLogBody(inner, susp) + '</div></details>');
      continue;
    }

    if (t === 'summary') { out.push('<div class="rl-summary">' + hlNums(esc(s)) + '</div>'); continue; }
    if (t === 'title') {
      /* ★ R39：剥掉 `**`（markdown 粗体）后当标题 —— 标题本身就是蓝粗，不用再叠粗体 */
      out.push('<div class="rl-title">'
        + esc(deStar(s.replace(/^#{1,6}\s*/, '').replace(/^=+|\s*=+$/g, '').trim()))
        + '</div>');
      continue;
    }

    if (t === 'seq') {
      const m = RL_SEQ.exec(s);
      const attrs = [];
      while (i < lines.length) {
        const a = lines[i].trim();
        if (RL_ATTR.test(a)) { attrs.push(a); i++; continue; }
        break;
      }
      /* ★ 用户要求：属性**合并后放在序号与内容之间** */
      out.push('<div class="rl-line rl-seq"><span class="rl-num">[' + m[1] + ']</span>'
        + attrs.map(a => '<span class="rl-attr">' + esc(a) + '</span>').join('')
        + (m[2] ? '<span class="rl-txt">' + esc(m[2]) + '</span>' : '') + '</div>');
      continue;
    }

    if (t === 'confirm') {
      const m = RL_CONFIRM.exec(s);
      const idx = m ? Number(m[1].slice(2)) - 1 : -1;
      const orig = (idx >= 0 && susp[idx]) ? susp[idx] : '';
      out.push('<div class="rl-line"><span class="rl-lab">' + esc(s) + '</span>'
        + (orig ? '<span class="rl-susp">原悬置 · ' + esc(orig) + '</span>' : '') + '</div>');
      continue;
    }

    if (RL_ING.test(s)) {
      /* `🔥 ing 输出 N 字` / `🌕 view 显形 N 字` → 步骤名（蓝粗）；
         紧跟的 `🔥 │ 正文` 去掉「🔥 │」前缀后按正文排。 */
      out.push('<div class="rl-step">' + hlNums(esc(s)) + '</div>');
      const ing = [];
      while (i < lines.length && /^\s*🔥\s*│/.test(lines[i])) {
        ing.push(lines[i].replace(/^\s*🔥\s*│\s?/, '').replace(/\s+$/, ''));
        i++;
      }
      /* ing 正文同样按语义排（`一、…` / `-##` 标题、`===ING-STRUCT===` 都变蓝） */
      out.push(renderLogBody(ing, susp));
      continue;
    }

    if (t === 'content') {
      /* ★ R39：正文行开头的 `[xxx]` 印记单独上蓝（见 rlMarked） */
      out.push(rlMarked(s));
      continue;
    }

    if (t === 'bracket') {
      /* `[标志] 内容` → 同一行：标志蓝、内容绿；标志独占一行时把下一行内容并上来 */
      const mb = RL_BRACKET.exec(s);
      let rest = mb[2].trim();
      /* 标志后面**没有内容**、或整行以「：」收尾（=只有小标题）⇒ 把下一行内容并到同一行 */
      if (i < lines.length && (!rest || /[：:]\s*$/.test(rest))) {
        const nxt = lines[i].trim();
        if (nxt && rlClass(nxt) === 'content') { rest = (rest ? rest + ' ' : '') + nxt; i++; }
      }
      /* ★ R33：收官/结论句的内容也走**蓝色**（原来跟正文绿） */
      const cls = RL_MARK.test(rest) ? 'rl-txt rl-mark' : 'rl-txt';
      out.push('<div class="rl-line"><span class="rl-lab">' + esc(mb[1]) + '</span>'
        + (rest ? '<span class="' + cls + '">' + esc(rest) + '</span>' : '') + '</div>');
      continue;
    }

    if (t === 'bracketed' || t === 'labeled') {
      /* 「名称：」独占一行 ⇒ 把下一行的内容**并到同一行** */
      const lab = s.replace(/[：:]\s*$/, '');
      const nxt = i < lines.length ? lines[i].trim() : '';
      if (nxt && rlClass(nxt) === 'content') { out.push(rlInline(lab, nxt)); i++; continue; }
      out.push('<div class="rl-step">' + esc(s) + '</div>');
      continue;
    }

    if (t === 'inline') {
      const m = RL_INLINE.exec(s);
      /* ★ 用户要求「内容不再从下一行开始，换到同行开始」——统一同行渲染 */
      out.push(rlInline(m[1].trim(), m[2].trim()));
      continue;
    }

    if (t === 'step') {
      out.push('<div class="rl-step">' + hlNums(esc(s)) + '</div>');
      continue;
    }

    out.push(rlPlain(s));
  }
  return out.join('');
}

/* ★ R33：运行日志的滚动指示 —— 原生滚动条被隐藏（见 CSS），这里画一个**短的椭圆点**：
   长度固定（短），位置跟着滚动比例走；内容不够高时不显示。
   ★★ R37：用户报「**用鼠标拖不动**」—— 原来是纯指示器（`pointer-events:none`）。
   现在改成**可拖动的圆点**（直径固定 12px，见 CSS）：
     · 位置 = 轨道上按滚动比例插值（`top` 落在 `[0, track]`，`track = clientHeight - 直径`）；
     · `bindRlBarDrag()` 挂 `pointerdown → document.move/up`，按住拖动按比例写回 `scrollTop`；
     · 拖动期间加 `.drag`（放大高亮），并用一个标志挡住「滚动事件回写位置」造成的抖动。 */
const RL_DOT = 12;                 // 圆点直径（与 CSS #rl-bar 一致）
let rlDragging = false;            // 拖动中：禁止滚动事件回写位置，避免抖动

/* ★ R39：轨迹的**唯一来源** —— 原来 `updateRlBar()` 把圆点放在
   「正文区相对 `#runlog` 的偏移 + 比例 × 轨道」上，而拖拽的 `onMove` 却钳在
   `[0, 轨道]`（**少了那个偏移**）⇒ 一按住圆点拖动，它先跳上去约等于头栏
   （`.runlog-head`）那么高 —— 表现就是「拖动不跟手 / 跑出范围」。
   现在两条路共用这一个口径：`top ∈ [lo, hi]`，`hi` 再按 `#runlog` 自身高度钳一次
   ⇒ 圆点**只在这一个日志窗口的正文范围内**滑动（用户要求「限定在指定页面上下范围内」）。 */
function rlTrack() {
  const box = $('#runlog'), bd = $('#runlog-body');
  if (!box || !bd) return null;
  const over = bd.scrollHeight - bd.clientHeight;
  const rb = bd.getBoundingClientRect(), rbox = box.getBoundingClientRect();
  /* ★ R40：圆点改成 `position:fixed`（贴页面最右缘，不再受日志框宽度约束）
     ⇒ 轨迹必须改用**视口坐标**：上端 = 正文区顶（头栏之下），
     下端 = min(正文区底, 日志框底) − 圆点直径。
     语义（只在这一个日志窗口的正文范围内滑动）与 R39 完全一致。 */
  const lo = Math.max(0, Math.round(rb.top));
  const hi = Math.max(lo, Math.round(Math.min(rb.bottom, rbox.bottom)) - RL_DOT);
  return { bd: bd, over: over, lo: lo, hi: hi };
}

function updateRlBar() {
  const t = rlTrack(), bar = $('#rl-bar');
  if (!t || !bar) return;
  if (rlDragging) return;          // 拖动中由 pointermove 主控，别被滚动事件抢
  const bd = t.bd;
  /* ★ R44：**日志窗口自己没显示时不画点** —— 首屏（`body.stage-empty`）里 `#runlog`
     是 `.hidden`（display:none），尺寸上也算得出来「不用显示」，但空态那条**早返回**路径
     压根不会走到这个函数 ⇒ 点会**留在上一次的位置**（用户报「首屏不该有滚动点」）。
     把「窗口是否可见」显式判掉，比依赖尺寸稳。
     ★★ R45：再加两条**状态**判据 —— 页面状态本身就说明「此刻不该有点」时，
     不管 `#runlog` 的类/尺寸如何，一律收掉（用户**第二次**报这条，光靠尺寸算不够）：
       · `body.stage-empty`：首屏没有日志区；
       · `body.panel-open` ：全屏面板铺开，日志区被盖住。 */
  const _box = $('#runlog');
  if (!_box || _box.classList.contains('hidden')
      || document.body.classList.contains('stage-empty')
      || document.body.classList.contains('panel-open')
      || t.over <= 8 || bd.clientHeight < 60) { bar.classList.remove('on'); return; }
  const r = t.hi > t.lo ? Math.min(1, Math.max(0, bd.scrollTop / t.over)) : 0;
  bar.style.top = Math.round(t.lo + r * (t.hi - t.lo)) + 'px';
  bar.classList.add('on');
}

/* 圆点拖拽：按住 → 移动 → 松开（一次绑定，用 document 上的 move/up 保证拖出圆点也能跟手） */
function bindRlBarDrag() {
  const box = $('#runlog'), bd = $('#runlog-body'), bar = $('#rl-bar');
  if (!box || !bd || !bar || bar.dataset.dragBound) return;
  bar.dataset.dragBound = '1';
  let startY = 0, startTop = 0;
  const onMove = (ev) => {
    const t = rlTrack();
    if (!t || t.hi <= t.lo) return;
    const dy = ev.clientY - startY;
    const top = Math.max(t.lo, Math.min(t.hi, startTop + dy));
    bar.style.top = Math.round(top) + 'px';
    t.bd.scrollTop = ((top - t.lo) / (t.hi - t.lo)) * t.over;
  };
  const onUp = () => {
    rlDragging = false;
    bar.classList.remove('drag');
    document.removeEventListener('pointermove', onMove);
    document.removeEventListener('pointerup', onUp);
    try { bar.releasePointerCapture(bar._pid); } catch (e) {}
    delete bar._pid;
  };
  bar.addEventListener('pointerdown', (ev) => {
    ev.preventDefault();
    rlDragging = true;
    bar.classList.add('drag');
    /* ★ R40：圆点是 `position:fixed` ⇒ 它的视口坐标就是 `top` 本身，不用再减去日志框顶。 */
    startTop = parseFloat(bar.style.top || '0') || bar.getBoundingClientRect().top;
    /* ★ R39：起点也钳进本窗口的轨迹区间 —— 否则首帧 `bar.style.top` 还没算过，
       就会从窗口外的位置开始跟手。 */
    const t0 = rlTrack();
    if (t0) startTop = Math.max(t0.lo, Math.min(t0.hi, startTop));
    startY = ev.clientY;
    try { bar._pid = ev.pointerId; bar.setPointerCapture(ev.pointerId); } catch (e) {}
    document.addEventListener('pointermove', onMove);
    document.addEventListener('pointerup', onUp);
  });
  /* 滚轮/触控板直接滚日志时，圆点也跟着走（回到常规更新） */
  bd.addEventListener('scroll', () => { if (!rlDragging) updateRlBar(); });
}

function renderTasks() {
  const box = $('#runlog');
  if (!box) return;
  if (dgtfAgentViewActive) return;  // Super Agent 结果占用展开页时，普通任务轮询不覆盖
  if (dshMode && dshViewActive) { renderDshView(); return; }  // 仅已打开 DSH 视图时隔离普通模式
  const ids = Object.keys(taskData);
  /* 看归档会话时，taskData 可能是空的 —— 这时仍有内容要渲染（那次会话的日志） */
  const arch = (chatMode === 'archive' && archivedTask) ? archivedTask : null;
  /* 两种状态靠 body 上的一个 class 切换（CSS 里定义各自的排版）：
       stage-empty → 欢迎语 + 输入框**居中**，日志区不出现（首屏干净）
       stage-run   → 欢迎语收走，运行日志占主位，输入框落到底部 */
  /* ★ 用 classList 增删，**不要整体赋 `body.className`** —— 那样会把别的状态类
     （如 `drawer-open`）一起抹掉：抽屉开着时轮到一次轮询，首屏就让位失效、又被抽屉压住。 */
  if (!ids.length && !arch) {
    box.classList.add('hidden');
    document.body.classList.remove('stage-run');
    document.body.classList.add('stage-empty');
    setRunBtn('send');
    stopWhisper();                       // ★ R23：空态 ⇒ 恢复默认占位
    updateRlBar();   // ★ R44：空态要**主动收掉**滚动点（见 updateRlBar 的注释）
    return;
  }
  /* ★ 发送动画还没落点：日志区**先不露**（用户要求「动画完后再显示日志页面」）。
     这一挡是必须的 —— 否则应用自己的 1.5s 轮询会抢在动画前面把它露出来。 */
  /* 动画没落点：保持 startRun 刚才给的状态（首次 = hidden；重发 = .fading 占位） */
  if (fxPending) return;
  box.classList.remove('hidden');
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');

  const tid = arch ? null : currentTaskId();
  const t = arch || taskData[tid] || {};
  /* 空白新会话（没锁定任何一条）⇒ 按空态收起日志，别去渲染别人的内容 */
  if (!arch && !tid) {
    box.classList.add('hidden');
    document.body.classList.remove('stage-run');
    document.body.classList.add('stage-empty');
    setRunBtn('send');
    stopWhisper();                       // ★ R23：空白新会话 ⇒ 恢复默认占位
    updateRlBar();   // ★ R45：这条早退**也要收点**（R44 只补了上面那条，这里漏了）
    return;
  }
  const running = !arch && (t.status === 'running' || t.status === 'queued');
  const paused = !arch && t.status === 'paused';
  /* ★ R23：运行中 ⇒ 输入框轮换「引擎已启动」寄语；跑完/中止 ⇒ 恢复默认占位 */
  if (running) { if (!whisperTimer) startWhisper(); } else stopWhisper();
  /* 运行中 ⇒ 发送键变终止键。**已经点过终止的那条**在真正停下来之前别再翻回终止。
     看历史会话时不该能「终止」，键回到发送态。 */
  if (!running) stopRequested = null;
  setRunBtn(paused ? 'pause' : ((running && stopRequested !== tid) ? 'stop' : 'send'));
  const stamp = (t.output_name && t.output_name.endsWith('.md'))
    ? t.output_name.slice(0, -3) : '';

  const bd = $('#rl-badge');
  if (bd) {
    const st = t.status || 'queued';
    bd.className = 'badge ' + st;
    bd.textContent = queueBadgeText(st, t);
  }
  /* ★ 失败 / 已终止（含旧拼写 canceled）的任务：头部给「重试」—— 原问题新开一次跑次。 */
  const retryBtn = $('#rl-retry');
  if (retryBtn) {
    const canRetry = !arch && !!tid &&
      (t.status === 'error' || t.status === 'cancelled' || t.status === 'canceled');
    retryBtn.classList.toggle('hidden', !canRetry);
    retryBtn.dataset.retry = canRetry ? tid : '';
    retryBtn.textContent = (retryPending === tid) ? '重试中…' : '重试';
    retryBtn.disabled = !!retryPending;
  }
  const earlierBtn = $('#rl-earlier');
  if (earlierBtn) earlierBtn.classList.add('hidden');   // 只有 DSH 实时视图用
  const q = $('#rl-question');
  if (q) q.textContent = t.question || '';
  const files = $('#rl-files');
  if (files) {
    /* ★ R34：**三个按钮始终在**（用户报「运行中看不见这三个按钮」）——
       还没有产物时给「待生成」态（.pend：降透明度、不可点、提示跑完才有）。
       ★ R38：三个胶囊的**颜色跟随任务状态**（用户要求「右边三个按钮和左边按钮运行状态
       一致，灯和字体颜色变化一致」）—— 原来写死绿色，运行中/失败/终止时与左徽章不同步。
       做法：把状态类 `st-<status>` 打在容器上，CSS 里按 `.rl-files.st-running a` 一档一档给色。 */
    const st = t.status || 'queued';
    files.className = 'rl-files st-' + st;
    const pend = stamp ? '' : ' pend';
    const tip = stamp ? '' : ' title="跑完才有"';
    files.innerHTML =
        `<a href="#" class="rl-file${pend}"${tip} ${stamp ? `data-open="${esc(t.output_name)}"` : 'aria-disabled="true"'}><span>产物</span></a>`
      + `<a href="#" class="rl-file${pend}"${tip} ${stamp ? `data-archive="${esc(stamp + '.run.log')}"` : 'aria-disabled="true"'}><span>运行日志</span></a>`
      + `<a href="#" class="rl-file${pend}"${tip} ${stamp ? `data-archive="${esc(stamp + '.packed.json')}"` : 'aria-disabled="true"'}><span>json</span></a>`;
  }

  /* 四层日志**按层分块**渲染；没跑到的层不出现。
     ★ 顺手滤掉引擎自己打的进度条分隔线（`━━━ 修行 · 第 1/3 圈 · 摊开 · view ━━━`）——
       又长又乱，而且圈数 / token 我们在层标题里已经给出来了。 */
  const src = curLanes();
  const parts = [];
  /* ★ R37：日志**开头**的启动信息（「载入调度配置：…」「调度模式：…」等）——
     引擎/ mock 在进层循环之前打的那几行，落在 `__head__` 桶里。
     以前这一段被整个丢掉（只渲染 LANE_NAMES 里的层）⇒ 用户看不到「载入了什么配置」。
     现在渲染成**无标题的开头块**，走同一套语义排版（`名称：内容` 同行、蓝标签 + 绿内容）。 */
  {
    const headRaw = (src.head || src['__head__'] || '')
      .split('\n')
      .filter(l => !/^\s*[━─—=]{3,}/.test(l))
      .map(l => l.replace(/\s+$/, ''))
      .filter(l => l.trim());
    if (headRaw.length) {
      parts.push('<div class="rl-lane rl-boot">'
        + renderLogBody(headRaw, []) + '</div>');
    }
  }
  LANE_NAMES.forEach(n => {
    const raw = (src.text && src.text[n]) || '';
    const lines = raw.split('\n')
      .filter(l => !/^\s*[━─—=]{3,}/.test(l))     // 引擎自己的进度条分隔线：滤掉
      .map(l => l.replace(/\s+$/, ''))
      .filter(l => l.trim());
    if (!lines.length) return;
    const st = (src.stats && src.stats[n]) || {};
    const round = running ? `第 ${st.round || 1}/${st.rounds_cap || '?'} 圈`
                          : `共 ${st.round || 1} 圈`;
    /* ★ 语义排版：轮次/步骤/小标题蓝粗、名称与内容**同行**、view 全文默认展开（见 renderLogBody）。 */
    const body = renderLogBody(lines, rlSuspNames(lines));
    parts.push('<div class="rl-lane">'
      + `<div class="rl-lane-head">${hlNums(`${n}层 · ${round} · ${(st.tokens || 0).toLocaleString()} tokens`)}</div>`
      + body + '</div>');
  });
  if (!arch && tid && taskDsh[tid]) {
    parts.push(renderDshAttachBlock(taskDsh[tid]));
  }
  const PLACEHOLDER = '<div class="muted empty">等待该层开始输出…</div>';
  const want = parts.length ? parts.join('') : PLACEHOLDER;
  const el = $('#runlog-body');
  if (el && el.dataset.html !== want) {
    /* 滚动位置的几个坑都要躲开：
       ① 首次渲染时面板刚取消隐藏，clientHeight/scrollHeight 还是 0，
          `0 >= -24` 会被误判成「已贴底」；
       ② 日志是从占位短文本**变长**的，那一次同样被判成「已贴底」，
          于是一路跟到末尾、用户看不到开头。占位文本不算「有内容」。
       ⇒ 规则：**运行中**跟到底（看最新进度），**已完成**的停在开头（看结论）；
          已经贴底时才继续跟随，用户往上翻就不再打断他。 */
    const had = !!el.dataset.html && el.dataset.html !== PLACEHOLDER;
    const fromBottom = el.scrollHeight - el.scrollTop;
    const stick = logFollow || !had;
    el.innerHTML = want;
    el.dataset.html = want;
    if (stick) el.scrollTop = el.scrollHeight;
    else el.scrollTop = Math.max(0, el.scrollHeight - fromBottom);
    updateRlBar();
  }
}

/* 运行状态条：起始时间 / 已跑时长 / 实时 token / 累计花费 */
function fmtDur(s) {
  if (s < 60) return s + ' 秒';
  const m = Math.floor(s / 60);
  if (m < 60) return m + ' 分 ' + (s % 60) + ' 秒';
  return Math.floor(m / 60) + ' 时 ' + (m % 60) + ' 分';
}

/* ★ R24：把**单位**（秒 / 分 / 时）留在 `<b>` **外面** —— 数字白、单位随元信息栏走蓝。
   （用户要求「『秒』这个字统一为蓝色」；之前整段 `4 秒` 都包在 `<b>` 里，单位被染成白色。） */
function fmtDurHtml(s) {
  const n = (x) => '<b>' + x + '</b>';
  if (s < 60) return n(s) + ' 秒';
  const m = Math.floor(s / 60);
  if (m < 60) return n(m) + ' 分 ' + n(s % 60) + ' 秒';
  return n(Math.floor(m / 60)) + ' 时 ' + n(m % 60) + ' 分';
}

/* 运行读数（起始 / 已跑 / token / 花费）—— 塞进运行日志面板的头行 */
function renderMeta() {
  const box = $('#rl-meta');
  if (!box) return;
  const t = curTask();
  if (!t) { box.innerHTML = ''; return; }
  const running = chatMode !== 'archive' && (t.status === 'running' || t.status === 'queued');
  const m = curLanes().meta || {};
  const bits = [];
  /* ★ T3「道生专属模式」：把后端回显的 mode/plan 渲染成**只读**小标签
     （保持「无多余按钮」原则：没有新开关、没有新面板，只有一行模式说明）。
     数据源：POST 201 的 created.mode → 轮询后 GET 单任务的 task.mode（resume 不丢）。 */
  const _mode = (t.mode && typeof t.mode === 'object' && t.mode.id) ? t.mode : null;
  if (_mode) {
    const _plan = (_mode.plan && typeof _mode.plan === 'object') ? _mode.plan : {};
    const _label = { daosheng: (_mode.fused ? '标准·道生' : '道生专属'),
                     daosheng_fast: '道生专属·省档',
                     standard: '标准模式' }[_mode.id] || _mode.id;
    const _eng = _mode.engine_mode || _plan.engine_mode || '';
    const _budget = (_mode.budget_guard || _plan.budget_guard || {}).decision || '';
    const _ac = _mode.answer_capability || _plan.answer_capability || {};
    let _hint = [(_mode.reason || _plan.reason || ''),
                   _ac && _ac.mode === 'process_only'
                     ? '答案能力 仅过程（无云 key，不保证自由答案）'
                     : (_ac && _ac.mode ? ('答案能力 ' + _ac.mode) : ''),
                   _plan.quality_policy ? ('质量策略 ' + _plan.quality_policy) : '',
                   (_mode.context_injected || _plan.context_injected || []).length
                     ? ('注入 ' + (_mode.context_injected || _plan.context_injected).join('+'))
                     : '',
                   _budget ? ('预算守卫 ' + _budget) : '',
                   _mode.preset ? ('预设 ' + _mode.preset) : '']
                  .filter(Boolean).join('；');
    /* ★ [V2.2.48] 创建前综合预期（quality_forecast）只读展示：
       预期验证率 / 续航（safe_runs）/ 缓存省（expected_saving_pct）。 */
    const _qf = (_mode.quality_forecast && typeof _mode.quality_forecast === "object")
      ? _mode.quality_forecast : null;
    if (_qf) {
      const _qparts = [];
      if (_qf.expected_verified_pct != null) {
        _qparts.push("预期验证率 "
          + Math.round(Number(_qf.expected_verified_pct) * 100) + "%");
      }
      const _bf = (_qf.budget_forecast && typeof _qf.budget_forecast === "object")
        ? _qf.budget_forecast : {};
      if (_bf.safe_runs != null) _qparts.push("续航 " + _bf.safe_runs + " 次");
      const _roi = (_qf.cache_roi && typeof _qf.cache_roi === "object")
        ? _qf.cache_roi : {};
      if (_roi.expected_saving_pct) {
        _qparts.push("缓存省 "
          + Math.round(Number(_roi.expected_saving_pct) * 100) + "%");
      }
      if (_qf.tier_advice === "fast") _qparts.push("建议 fast");
      const _qa = (t.quality_actual && typeof t.quality_actual === "object") ? t.quality_actual : null;
      if (_qa && _qa.answer_quality) {
        _qparts.push("实测 " + _qa.answer_quality);
      }
      if (_qparts.length) {
        const _qtext = _qparts.join(" · ");
        _hint = (_hint ? _hint + "；" : "") + _qtext;
        bits.push('<span class="rl-qf" data-qf="' + esc(_qtext) + '" title="' + esc(_qtext) + '" style="margin-left:6px;padding:1px 6px;border-radius:8px;background:rgba(80,140,200,.12);color:#356;font-size:11px">' + esc(_qtext) + '</span>');
      }
    }
    /* ★ [V2.2.57] 归档视图（无 mode）：也展示任务自身实测/预期质量 */
    const _qa0 = (!_mode && t.quality_actual && typeof t.quality_actual === "object")
      ? t.quality_actual : null;
    if (_qa0 && _qa0.answer_quality) {
      let _qt0 = "实测 " + _qa0.answer_quality;
      if (t.quality_expected != null) {
        _qt0 = "预期 " + Math.round(Number(t.quality_expected) * 100) + "% · " + _qt0;
      }
      _hint = (_hint ? _hint + "；" : "") + _qt0;
      bits.push('<span class="rl-qf" data-qf="' + esc(_qt0) + '" title="' + esc(_qt0) + '">' + esc(_qt0) + '</span>');
    }
    /* ★ [App 2.1.30] 自动质量重试状态（事实题 web-retry 守卫回写） */
    const _qrState = String(t.quality_retry_state || "");
    const _qrRaw = String(t.quality_retry || "");
    if (_qrState || _qrRaw) {
      const _qrMap = { watching: "重试监视中", checking: "重试检查中",
        not_needed: "无需重试", skipped: "重试已跳过",
        started: "已启动自动重试", error: "重试启动失败" };
      let _qrLabel = _qrMap[_qrState] || _qrRaw || "自动重试";
      if (_qrState.indexOf("retry_") === 0) {
        _qrLabel = "重试" + _qrState.slice(6);
      }
      if (t.quality_retry_verified) _qrLabel += " · 已 verified";
      else if (t.quality_retry_quality) _qrLabel += " · " + String(t.quality_retry_quality);
      bits.push('<span class="rl-qr" data-qr="' + esc(_qrState || _qrRaw)
        + '" title="' + esc(JSON.stringify({
          state: _qrState, retry: _qrRaw,
          task: t.retry_task_id || "",
          quality: t.quality_retry_quality || "",
          ready: t.quality_retry_ready,
          verified: t.quality_retry_verified
        })) + '">' + esc("质量重试 · " + _qrLabel) + '</span>');
    }
    bits.push(`<span class="rl-mode" data-mode="${esc(_mode.id)}" title="${esc(_hint)}">`
      + `模式 · ${esc(_label)}${_eng ? ' / ' + esc(_eng) : ''}</span>`);
  }
  /* ★ 起始用**任务自己的** started_at：与 ended_at 同源。
     之前写的是 「m.started_at || t.started_at」，而 lanes 是异步刷新的 ——
     刚换任务那一下会拿到**上一条的 started_at** 配新任务的 ended_at。 */
  const st = t.started_at;
  if (st) {
    const d = new Date(st * 1000);
    bits.push(`<span>起始 <b>${d.toLocaleTimeString('zh-CN', { hour12: false })}</b></span>`);
    // 已完成的任务用 ended_at 定格耗时；还在跑的才用「现在」持续走字
    const end = t.ended_at || Date.now() / 1000;
    const secs = Math.max(0, Math.floor((running ? Date.now() / 1000 : end) - st));
    bits.push(`<span>${running ? '已跑' : '耗时'} ${fmtDurHtml(secs)}</span>`);
  }
  const tok = m.tok || {};
  bits.push(`<span>消耗 <b>${(tok.tokens || 0).toLocaleString()}</b> tokens`
    + (tok.calls ? ` · <b>${tok.calls}</b> 次调用` : '') + `</span>`);
  /* ★「终止」= 结束时刻：**起始时间确定后就开始计时**（运行中一直往前走），跑完定格。
     有 ended_at 用 ended_at，没有就取「现在」⇒ 观感上就是实时倒计时/正计时。 */
  if (st) {
    const endT = t.ended_at || Date.now() / 1000;
    bits.push(`<span>终止 <b>${new Date(endT * 1000)
      .toLocaleTimeString('zh-CN', { hour12: false })}</b></span>`);
  }
  const bal = m.balance || {};
  if (bal.spent != null) bits.push(`<span>花费 <b>¥${Number(bal.spent).toFixed(4)}</b></span>`);
  else if (bal.now != null) bits.push(`<span>余额 <b>¥${Number(bal.now).toFixed(2)}</b></span>`);
  box.innerHTML = bits.join('<span class="rl-sep">·</span>');
}

async function pollLanes() {
  /* ★ 2026-11-18 效率：后台标签页不轮询日志层（只是视觉渲染，回到前台下一轮自动补上）。 */
  if (document.visibilityState === 'hidden') return;
  if (chatMode === 'archive') { setLayerLights(''); return; }      // 看归档会话：不跟实时
  const ids = Object.keys(taskData);
  if (!ids.length) {
    if (lanes.tid !== null) {
      lanes.tid = null; lanes.text = {}; lanes.meta = {};
      renderTasks(); renderMeta();
    }
    setLayerLights('');
    return;
  }
  const tid = currentTaskId();
  if (!tid) return;
  if (tid !== lanes.tid) { lanes.tid = tid; lanes.text = {}; }
  try {
    const r = await api('/api/tasks/' + tid + '/layers');
    lanes.text = r.layers || {};
    /* ★ R39：日志**开头块**（载入调度配置 / 调度模式 / 圈数上限…）——
       后端 `layers.split_log()` 的桶名是 `__head__`，而这里原来只读 `r.head`
       ⇒ 恒 `undefined` ⇒ `rl-boot` 块**从来没渲染过**（用户报「日志头部没显示载入信息」）。
       两头都接上：新字段 `head` 优先，老桶名兜底。 */
    lanes.head = r.head || (r.layers || {})['__head__'] || '';
    lanes.stats = r.stats || {};
    lanes.meta = { started_at: r.started_at, tok: r.tok, balance: r.balance };
    setLayerLights(r.active_layer || '');
    renderTasks();
    renderMeta();
  } catch (_) { /* 忽略 */ }
}

async function pollTask(id) {
  if (!polls[id]) polls[id] = { offset: 0, final: false };
  const p = polls[id];
  try {
    const st = await api('/api/tasks/' + id);
    taskData[id] = st;
    const running = st.status === 'running' || st.status === 'queued';

    if (running) {
      // 运行中：原始日志（不折叠），过程看得见
      const lg = await api(`/api/tasks/${id}/log?offset=${p.offset}&mode=raw`);
      if (lg && lg.text) {
        p.offset = lg.offset;
        const el = $('#log-' + id);
        if (el) { el.textContent += lg.text; el.scrollTop = el.scrollHeight; }
      }
    } else if (!p.final) {
      // 刚跑完：整段重拉为折叠版（干净）
      p.final = true;
      const lg = await api(`/api/tasks/${id}/log?offset=0&mode=filtered`);
      const el = $('#log-' + id);
      if (el) { el.textContent = (lg && lg.text) || ''; el.scrollTop = el.scrollHeight; }
      p.hidden = (lg && lg.hidden) || 0;
      p.offset = (lg && lg.offset) || 0;
      await refreshOutputsStat();
    }

    renderTasks();
    if (running) p.timer = setTimeout(() => pollTask(id), 1500);
    else {
      clearTimeout(p.timer);
      /* ★ 20261117：演练（mock）跑完**自动回首屏**，不停在展开的日志视图。
         真实任务保留展开视图，产物/运行日志按钮还在，可随时回溯。
         skipServer=true：演练不是 Super Agent 会话，不写 complete 状态机。 */
      if (st && st.mock && st.status === 'done') {
        setTimeout(function () { finishSaConversationHome(true); }, 600);
      }
    }
  } catch (e) {
    if (taskData[id]) { taskData[id].status = 'error'; taskData[id].error = e.message; renderTasks(); }
  }
}

/* ── 发送键 / 终止键：同一个按钮两种形态 ─────────────────────────────
   空闲 = ↑（开始深究）；有任务在跑 = ■（终止运行，再点一下就停）。
   终止后由后端把「已经跑到的部分」落成产物并标注状态（见 engine_runner）。 */
const _SVG_SEND = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
  + '<path d="M12 19V5M6 11l6-6 6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const _SVG_STOP = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
  + '<rect x="5" y="5" width="14" height="14" rx="2.5" fill="currentColor"/></svg>';
let runMode = 'send';
let stopRequested = null;          // 已点过终止的那个任务 id（等它真正停下来）
let retryPending = null;           // 正在重试的任务 id（按钮置灰防重入）
let fxPending = false;             // 发送星光动画还没落点 ⇒ 日志区**先不露**

function setRunBtn(mode) {
  const b = $('#run-btn');
  if (!b || runMode === mode) return;
  runMode = mode;
  const stop = mode === 'stop';
  const paused = mode === 'pause';
  b.classList.toggle('stop', stop);
  b.classList.toggle('pause', paused);
  b.title = paused ? '任务已暂停，点击恢复' : (stop ? '终止运行（已跑到的部分会存下来）' : '开始深究');
  b.setAttribute('aria-label', paused ? '恢复暂停任务' : (stop ? '终止运行' : '开始深究'));
  b.innerHTML = paused ? '⏸' : (stop ? _SVG_STOP : _SVG_SEND);
}

/* 当前运行日志面板展示的那条任务（最新一条）—— 按键形态跟着它走 */
function currentTaskId() {
  /* ★ 三种情况：锁定了某条会话 / 跟随最新 / 空白新会话（null）。
     会话之间**互相独立**：开新对话不动别的会话的任务与轮询，随时能回去看。 */
  if (!followLatest) return (activeChat && taskData[activeChat]) ? activeChat : null;
  const ids = Object.keys(taskData);
  if (!ids.length) return null;
  return ids.sort((a, b) => taskData[b].created_at - taskData[a].created_at)[0];
}

function dshIsRunning() {
  if (dshConversation && (dshConversation.turns || []).some(function (t) {
    return t.status === 'queued' || t.status === 'running';
  })) return true;
  if (dshCurrent && (dshCurrent.status === 'running' || dshCurrent.status === 'queued')) return true;
  return Object.keys(taskDsh).some(function (k) {
    return taskDsh[k] && taskDsh[k].status === 'running';
  });
}
async function stopDsh() {
  if ((dshCurrent && (dshCurrent.status === 'queued' || dshCurrent.status === 'running'))
      || (dshConversation && dshConversation.external === 'dsh-current')) {
    return cancelDshCurrent();
  }
  setRunBtn('send');
  if (dshConversationId && dshConversation) {
    try {
      const r = await api('/api/dsh/chat/' + encodeURIComponent(dshConversationId) + '/cancel',
        {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
      if (r && r.conversation) dshConversation = r.conversation;
      (dshConversation.turns || []).forEach(function (t) {
        if (t.status === 'queued') t.status = 'canceled';
        if (t.status === 'running') t.status = 'error';
      });
      stopDshConvPoll();
      renderDshView();
    } catch (e) {
      if (dshCurrent) dshCurrent.events.push({type:'text', text:'终止失败：' + e.message});
      renderDshView();
    }
    return;
  }
  try {
    const r = await api('/api/dsh/cancel', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if (dshCurrent) {
      dshCurrent.status = 'error';
      dshCurrent.events = dshCurrent.events || [];
      dshCurrent.events.push({type:'text', text:'已终止 DSH 对话（' + (r.cancelled || 0) + ' 个进程）'});
      renderDshView();
    }
    Object.keys(taskDsh).forEach(function (k) {
      if (taskDsh[k] && taskDsh[k].status === 'running') {
        taskDsh[k].status = 'error';
        taskDsh[k].events = taskDsh[k].events || [];
        taskDsh[k].events.push({type:'text', text:'已终止 DSH 对话'});
      }
    });
    persistTaskDsh(); renderTasks();
  } catch (e) {
    if (dshCurrent) {
      dshCurrent.events = dshCurrent.events || [];
      dshCurrent.events.push({type:'text', text:'终止失败：' + e.message});
      renderDshView();
    }
  }
}

function onRunBtn() {
  if (runMode === 'pause') { resumePausedTask(); return; }
  if (runMode === 'stop') {
    const text = ($('#question') && $('#question').value.trim()) || '';
    if (dshMode && text) { startRun(); return; }   // 运行中再次发送 = 插入对话
    if (dshIsRunning()) { stopDsh(); return; }
    stopRun(); return;
  }
  startRun();
}

/* ── Super Agent：输入框旁按钮触发，结果直接展开在 App 对话页内 ─────────
   后端：POST /api/agent/autonomous/stream（dry / v2）
   配置：Agent 面板「Super Agent 配置」→ GET/POST /api/agent/config
   不打开独立控制台；不接管 V1 主链。 */
async function loadDgtfAgentConfig(force) {
  if (dgtfAgentCfgLoaded && !force) return dgtfAgentCfg;
  try {
    const r = await api('/api/agent/config');
    if (r && r.ok && r.config) dgtfAgentCfg = Object.assign({}, dgtfAgentCfg, r.config);
    dgtfAgentCfgLoaded = true;
  } catch (_) { /* 配置读不到时用本地默认值 */ }
  return dgtfAgentCfg;
}

let saProfilesCache = null;
async function loadSaProfiles() {
  if (saProfilesCache) return saProfilesCache;
  try {
    const r = await api('/api/super_agent/profiles');
    saProfilesCache = (r && r.profiles) || [];
  } catch (_) { saProfilesCache = []; }
  return saProfilesCache;
}

let saPermissionsCache = null;
async function loadSaPermissions() {
  if (saPermissionsCache) return saPermissionsCache;
  try {
    const r = await api('/api/super_agent/permissions');
    saPermissionsCache = (r && r.presets) || [];
  } catch (_) { saPermissionsCache = []; }
  return saPermissionsCache;
}

function renderSaPermissionHint(name) {
  const el = $('#dgtf-agent-permission-hint');
  if (!el) return;
  loadSaPermissions().then(function (rows) {
    const p = (rows || []).find(function (x) { return x.name === name; });
    if (!p) {
      el.textContent = 'DSH 权限预设：sandbox + approval 一体；SA 无人值守写任务仍需显式确认 allow_write。';
      return;
    }
    el.textContent = 'DSH：sandbox=' + (p.sandbox || p.dsh_sandbox || '—')
      + ' · approval=' + (p.approval || p.dsh_approval || '—')
      + '；SA：permission=' + (p.sa_permission || name)
      + (p.description ? ' · ' + p.description : '');
  });
}

function applySaProfile(name) {
  const _set = function (sel, v) {
    const el = $(sel);
    if (!el) return;
    if (el.type === 'checkbox') el.checked = !!v;
    else el.value = String(v == null ? '' : v);
  };
  return loadSaProfiles().then(function (rows) {
    const p = (rows || []).find(function (x) { return x.id === name; });
    if (!p) return;
    const rec = p.recommended || {};
    if (rec.max_steps != null) _set('#dgtf-agent-max-steps', rec.max_steps);
    if (rec.max_tool_steps != null) _set('#dgtf-agent-tool-steps', rec.max_tool_steps);
    if (rec.permission) _set('#dgtf-agent-permission', rec.permission);
    if (rec.self_review != null) _set('#dgtf-agent-self-review', rec.self_review);
    if (rec.rounds != null) _set('#dgtf-agent-rounds', rec.rounds);
    if (rec.outer_rounds != null) _set('#dgtf-agent-outer-rounds', rec.outer_rounds);
    if (rec.max_tokens != null) _set('#dgtf-agent-max-tokens', rec.max_tokens);
    if (rec.max_wall_seconds != null) _set('#dgtf-agent-max-wall', rec.max_wall_seconds);
    if (rec.model) _set('#dgtf-agent-model', rec.model);
    if (rec.thinking) _set('#dgtf-agent-thinking', rec.thinking);
    const msg = $('#dgtf-agent-config-msg');
    if (msg) msg.textContent = '已套用档位「' + (p.label || name) + '」：' + (p.description || '');
    if (typeof window.__saRefreshConfigSummary === 'function') window.__saRefreshConfigSummary();
  });
}

function fillDgtfAgentConfig() {
  const set = function (sel, v) { const el = $(sel); if (el) el.value = String(v == null ? '' : v); };
  set('#dgtf-agent-profile', dgtfAgentCfg.profile || 'standard');
  set('#dgtf-agent-backend', dgtfAgentCfg.backend || 'dgtf_super_agent');
  set('#dgtf-agent-model', dgtfAgentCfg.model || 'deepseek-flash');
  set('#dgtf-agent-thinking', dgtfAgentCfg.thinking || 'off');
  set('#dgtf-agent-mcp', dgtfAgentCfg.mcp_config || '');
  set('#dgtf-agent-instructions', dgtfAgentCfg.instructions || '');
  set('#dgtf-agent-tool-steps', dgtfAgentCfg.max_tool_steps || 6);
  const _rv = $('#dgtf-agent-self-review'); if (_rv) _rv.checked = dgtfAgentCfg.self_review !== false;
  const _lt = $('#dgtf-agent-long-term-memory'); if (_lt) _lt.checked = dgtfAgentCfg.long_term_memory !== false;
  set('#dgtf-agent-llm-base', dgtfAgentCfg.llm_base_url || 'http://127.0.0.1:8773/v1');
  set('#dgtf-agent-llm-model', dgtfAgentCfg.llm_model || 'local');
  const _au = $('#dgtf-agent-autonomy'); if (_au) _au.checked = dgtfAgentCfg.autonomy_enabled !== false;
  const _al = $('#dgtf-agent-answer-llm'); if (_al) _al.checked = dgtfAgentCfg.answer_llm !== false;
  const _sf = $('#dgtf-agent-self-feedback'); if (_sf) _sf.checked = dgtfAgentCfg.self_feedback !== false;
  const _rlx = $('#dgtf-agent-feedback-rl-explore'); if (_rlx) _rlx.checked = dgtfAgentCfg.feedback_rl_explore === true;
  const _saex = $('#dgtf-agent-sa-execute-commands'); if (_saex) _saex.checked = dgtfAgentCfg.sa_execute_commands === true;
  set('#dgtf-agent-sa-command-mode', dgtfAgentCfg.sa_command_mode || 'auto');
  set('#dgtf-agent-sa-max-tool-rounds', dgtfAgentCfg.sa_max_tool_rounds || 2);
  const _pe = $('#dgtf-agent-production-engine'); if (_pe) _pe.checked = dgtfAgentCfg.production_engine_enabled !== false;
  const _ao = $('#dgtf-agent-all-on'); if (_ao) _ao.checked = dgtfAgentCfg.all_on_profile !== false;
  const _de = $('#dgtf-agent-dgtf-engine'); if (_de) _de.checked = dgtfAgentCfg.dgtf_engine_bridge !== false;
  const _ap = $('#dgtf-agent-advanced-params'); if (_ap) _ap.checked = dgtfAgentCfg.advanced_params_bridge !== false;
  const _aa = $('#dgtf-agent-advanced-auto'); if (_aa) _aa.checked = dgtfAgentCfg.advanced_auto !== false;
  const _re = $('#dgtf-agent-remote-enabled'); if (_re) _re.checked = !!dgtfAgentCfg.remote_api_enabled;
  /* ★ 20261129：与分流处保持一致（app.js:4958 用 === true）。
     原来这里写 !== false，配置缺键时勾选框显示「已勾选」但实际走本地，显示与行为相反。 */
  const _dst = $('#dgtf-agent-dsh-take-super'); if (_dst) _dst.checked = dgtfAgentCfg.dsh_super_agent_takeover === true;
  /* ★ 2026-11-18 效率：接管开关直接用主配置回填，省掉一次 GET /api/agent/config。 */
  const _dtk = $('#dgtf-agent-dsh-takeover-toggle'); if (_dtk) _dtk.checked = dgtfAgentCfg.dsh_takeover === true;
  set('#dgtf-agent-quality-threshold', dgtfAgentCfg.quality_threshold || 50);
  set('#dgtf-agent-permission', dgtfAgentCfg.permission || 'workspace-write');
  renderSaPermissionHint(dgtfAgentCfg.permission || 'workspace-write');
  set('#dgtf-agent-max-steps', dgtfAgentCfg.max_steps || 8);
  set('#dgtf-agent-rounds', dgtfAgentCfg.rounds || 1);
  set('#dgtf-agent-outer-rounds', dgtfAgentCfg.outer_rounds == null ? 0 : dgtfAgentCfg.outer_rounds);
  set('#dgtf-agent-layer-spiral-rounds', dgtfAgentCfg.layer_spiral_rounds == null ? 0 : dgtfAgentCfg.layer_spiral_rounds);
  set('#dgtf-agent-layer-retrieval', dgtfAgentCfg.layer_retrieval || 'auto');
  set('#dgtf-agent-max-tokens', dgtfAgentCfg.max_tokens || 0);
  set('#dgtf-agent-max-wall', dgtfAgentCfg.max_wall_seconds || 0);
  set('#dgtf-agent-price', dgtfAgentCfg.price_cny_per_m || 0);
  /* ★ 2026-11-18：摘要条按「页面当前填写的值」渲染，回填后必须刷一次 ——
     否则它停在上次初始化时的旧值（实测权限/远程/步数全与字段对不上）。 */
  if (typeof window.__saRefreshConfigSummary === 'function') window.__saRefreshConfigSummary();
}

async function saveDgtfAgentConfig() {
  const val = function (sel) { const el = $(sel); return el ? el.value : ''; };
  const msg = $('#dgtf-agent-config-msg');
  const btn = $('#dgtf-agent-config-save');
  if (btn) btn.disabled = true;
  try {
    const r = await api('/api/agent/config', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        profile: val('#dgtf-agent-profile') || 'standard',
        backend: val('#dgtf-agent-backend'),
        model: val('#dgtf-agent-model') || 'deepseek-flash',
        thinking: val('#dgtf-agent-thinking') || 'off',
        mcp_config: val('#dgtf-agent-mcp'),
        instructions: val('#dgtf-agent-instructions'),
        max_tool_steps: Number(val('#dgtf-agent-tool-steps') || 6),
        self_review: !!(($('#dgtf-agent-self-review') || {}).checked),
        remote_api_enabled: !!(($('#dgtf-agent-remote-enabled') || {}).checked),
        quality_threshold: Number(val('#dgtf-agent-quality-threshold') || 50),
        permission: val('#dgtf-agent-permission') || 'workspace-write',
        max_steps: Number(val('#dgtf-agent-max-steps') || 8),
        rounds: Number(val('#dgtf-agent-rounds') || 1),
        outer_rounds: Number(val('#dgtf-agent-outer-rounds') || 0),
        layer_spiral_rounds: Number(val('#dgtf-agent-layer-spiral-rounds') || 0),
        layer_retrieval: val('#dgtf-agent-layer-retrieval') || 'auto',
        advanced_auto: !!(($('#dgtf-agent-advanced-auto') || {}).checked),
        advanced_params_bridge: !!(($('#dgtf-agent-advanced-params') || {}).checked),
        dgtf_engine_bridge: !!(($('#dgtf-agent-dgtf-engine') || {}).checked),
        all_on_profile: !!(($('#dgtf-agent-all-on') || {}).checked),
        production_engine_enabled: !!(($('#dgtf-agent-production-engine') || {}).checked),
        long_term_memory: !!(($('#dgtf-agent-long-term-memory') || {}).checked),
        self_feedback: !!(($('#dgtf-agent-self-feedback') || {}).checked),
        feedback_rl_explore: !!(($('#dgtf-agent-feedback-rl-explore') || {}).checked),
        sa_execute_commands: !!(($('#dgtf-agent-sa-execute-commands') || {}).checked),
        sa_command_mode: val('#dgtf-agent-sa-command-mode') || 'auto',
        sa_max_tool_rounds: Number(val('#dgtf-agent-sa-max-tool-rounds') || 2),
        answer_llm: !!(($('#dgtf-agent-answer-llm') || {}).checked),
        autonomy_enabled: !!(($('#dgtf-agent-autonomy') || {}).checked),
        llm_base_url: val('#dgtf-agent-llm-base') || 'http://127.0.0.1:8773/v1',
        llm_model: val('#dgtf-agent-llm-model') || 'local',
        max_tokens: Number(val('#dgtf-agent-max-tokens') || 0),
        max_wall_seconds: Number(val('#dgtf-agent-max-wall') || 0),
        price_cny_per_m: Number(val('#dgtf-agent-price') || 0)
      })
    });
    if (!r || !r.ok) throw new Error((r && r.error) || '保存失败');
    dgtfAgentCfg = Object.assign({}, dgtfAgentCfg, r.config || {});
    dgtfAgentCfgLoaded = true;
    fillDgtfAgentConfig();
    if (msg) msg.textContent = '已保存：' + dgtfAgentCfg.mode + ' / ' + dgtfAgentCfg.backend + ' / ' + dgtfAgentCfg.permission;
    if (typeof agentLogAction === 'function') agentLogAction('Super Agent配置', dgtfAgentCfg.mode + ' / ' + dgtfAgentCfg.backend + ' / ' + dgtfAgentCfg.permission, true);
  } catch (e) {
    if (msg) msg.textContent = '保存失败：' + e.message;
  } finally {
    if (btn) btn.disabled = false;
  }
}


let saHistoryRows = null;

function _saHistPick(v) {
  v = String(v || '');
  if (!v) return;
  if (v === '__live__') { returnToLiveSa(); return; }
  if (v === '__main_live__') {
    switchSaSessionLive(window.__mainSaSession, 'main', '主会话（实时）');
    return;
  }
  if (v === '__child_live__') {
    switchSaSessionLive(window.__childSaSession, 'child',
    saSessionHeaderLabel('child', window.__childSaSession));
    return;
  }
  if (v.indexOf('__child_live__:') === 0) {
    const _csid = v.slice('__child_live__:'.length);
    switchSaSessionLive(_csid, 'child', saSessionHeaderLabel('child', _csid));
    return;
  }
  const kind = v.indexOf('dsh:') === 0 ? 'dsh' : 'sa';
  const id = v.slice(kind === 'dsh' ? 4 : 3);
  if (kind === 'dsh') { resumeDshChat(id).catch(function () {}); }
  else {
    /* 选中历史后立即给出可见反馈，避免停在首屏像“没反应” */
    try {
      const rl = document.querySelector('#runlog');
      const b = document.querySelector('#runlog-body');
      if (rl) rl.classList.remove('hidden', 'fading');
      if (b) b.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">正在载入历史会话…</div><div class="rl-line"><span class="rl-txt">' + esc(id) + '</span></div></div>';
      document.body.classList.remove('stage-empty');
      document.body.classList.add('stage-run');
      const badge = document.querySelector('#rl-badge');
      if (badge) { badge.className = 'badge running'; badge.textContent = '载入中'; }
      const q = document.querySelector('#rl-question');
      if (q) q.textContent = id;
    } catch (_) {}
    loadSaHistory(id);
  }
}

function renderSaHistoryOptions() {
  const sel = $('#sa-history-select');
  if (!sel) return;
  const rows = saHistoryRows;
  const _childOpts = Object.keys(window.__saChildNames || {})
    .sort(function (a, b) {
      const na = Number(String(window.__saChildNames[a] || "").replace(/\D/g, "")) || 0;
      const nb = Number(String(window.__saChildNames[b] || "").replace(/\D/g, "")) || 0;
      return na - nb;
    })
    .map(function (sid) {
      return '<option value="__child_live__:' + esc(sid) + '">'
        + esc(saChildName(sid)) + '（实时）</option>';
    }).join('');
  sel.innerHTML = '<option value="">载入历史会话</option>'
    + (window.__mainSaSession ? '<option value="__main_live__">主会话（实时）</option>' : '')
    + _childOpts
    + '<option value="__live__">当前会话（实时）</option>';
  (rows || []).forEach(function (x) {
    const opt = document.createElement('option');
    const kind = x.kind === 'dsh' ? 'dsh' : 'sa';
    opt.value = kind + ':' + x.id;
    opt.textContent = (kind === 'dsh' ? '[DSH] ' : '[SA] ')
      + ((x.title || x.last_task || x.id) + '').slice(0, 36)
      + ' · ' + (x.n || x.turns || 0) + ' 轮'
      + (x.run_id ? (' · RUN ' + String(x.run_id).slice(0, 40)) : '');
    sel.appendChild(opt);
  });
  sel.onchange = function () { _saHistPick(String(sel.value || '')); };  sel.onmousedown = function () {
    if (!saHistoryRows) loadSaHistoryOptionsSync();
  };
  try { _saHistRenderList(); } catch (_) {}
  sel.onfocus = function () {
    if (!saHistoryRows) loadSaHistoryOptions();
  };
}

/* 顶部独立预热：不依赖 init 是否提前退出；失败自动重试。 */
[1200, 3500, 8000].forEach(function (ms) {
  setTimeout(function () {
    if (!saHistoryRows || !saHistoryRows.length) {
      try { loadSaHistoryOptions(); } catch (_) {}
    }
  }, ms);
});

async function loadSaHistoryOptions() {
  const sel = $('#sa-history-select');
  if (!sel) return;
  try {
    const d = await api('/api/super_agent/sessions?include_dsh=0&limit=80');
    saHistoryRows = (d && d.sessions) || [];
    renderSaHistoryOptions();
    try { _saHistRenderList(); } catch (_) {}
    try { loadSaDshHistoryOptions(); } catch (_) {}
  } catch (_) {
    if (saHistoryRows === null) saHistoryRows = [];
    try { _saHistRenderList(); } catch (_) {}
  }
}

let saHistoryDshLoading = false;
let saHistoryDshLoaded = false;
async function loadSaDshHistoryOptions() {
  if (saHistoryDshLoading || saHistoryDshLoaded) return;
  saHistoryDshLoading = true;
  try {
    const d = await api('/api/dsh/sessions?limit=50');
    const seen = {};
    (saHistoryRows || []).forEach(function (x) {
      seen[String(x.kind || '') + ':' + String(x.id || '')] = 1;
    });
    const extra = ((d && d.sessions) || []).map(function (x) {
      const ts = Number(x.updated_at || x.created_at || 0);
      return {
        kind: 'dsh', id: String(x.id || ''),
        title: String(x.title || x.task || x.id || 'DSH 会话'),
        n: Number(x.turns || x.n || 0),
        updated_at: ts > 1e12 ? ts / 1000 : ts,
        running: !!x.running,
      };
    }).filter(function (x) {
      return x.id && !seen['dsh:' + x.id];
    });
    if (extra.length) {
      saHistoryRows = (saHistoryRows || []).concat(extra);
      saHistoryRows.sort(function (a, b) {
        return Number(b.updated_at || 0) - Number(a.updated_at || 0);
      });
      renderSaHistoryOptions();
      _saHistRenderList();
    }
    saHistoryDshLoaded = true;
  } catch (_) {
    saHistoryDshLoaded = false;
  } finally {
    saHistoryDshLoading = false;
  }
}




/* 点击下拉的第一次 mousedown 同步拉齐选项，避免原生下拉先打开、列表还是空。 */
function loadSaHistoryOptionsSync() {
  if (saHistoryRows && saHistoryRows.length) { renderSaHistoryOptions(); return; }
  try {
    const d = dgtfShellFetch('/api/super_agent/sessions?include_dsh=0&limit=80');
    saHistoryRows = (d && d.sessions) || [];
    renderSaHistoryOptions();
  } catch (_) {}
}

function showSaHistoryOptions() {
  renderSaHistoryOptions();
}


function loadSaHistory(sid) {
  sid = String(sid || '').trim();
  if (!sid) return;
  historyView.sa = true;
  try { if (typeof showHistoryBack === 'function') showHistoryBack('sa', true); } catch (_) {}
  dgtfAgentSession = sid;
  try { localStorage.setItem('dgtf_agent_session', sid); } catch (_) {}
  const cs = $('#dgtf-agent-session');
  if (cs) {
    if (!Array.from(cs.options || []).some(function (o) { return o.value === sid; })) {
      const o = document.createElement('option');
      o.value = sid; o.textContent = sid;
      cs.appendChild(o);
    }
    cs.value = sid;
  }
  loadDgtfAgentTrace(sid);
}


async function loadDgtfAgentModels() {
  const sel = $('#dgtf-agent-llm-model');
  if (!sel) return;
  const cur = sel.value || (dgtfAgentCfg && dgtfAgentCfg.llm_model) || 'local';
  try {
    const r = await api('/api/agent/models');
    const rows = (r && r.models) || [];
    sel.innerHTML = rows.map(m => '<option value="' + esc(m.id) + '">'
      + esc(m.label || m.id) + '</option>').join('');
    if (!rows.some(m => m.id === cur)) {
      const op = document.createElement('option');
      op.value = cur; op.textContent = cur;
      sel.appendChild(op);
    }
    sel.value = cur;
  } catch (_) {
    if (sel.options.length <= 1) {
      [['local','local（当前服务）'],['Qwen2.5-0.5B-Instruct','Qwen2.5-0.5B-Instruct'],
       ['Qwen2.5-1.5B-Instruct','Qwen2.5-1.5B-Instruct'],
       ['DeepSeek-R1-Distill-Qwen-1.5B','DeepSeek-R1-Distill-Qwen-1.5B']].forEach(pair => {
        const op = document.createElement('option'); op.value = pair[0]; op.textContent = pair[1];
        sel.appendChild(op);
      });
      sel.value = cur;
    }
  }
}

async function loadDgtfAgentEml() {
  const box = $('#dgtf-agent-eml-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/eml');
    if (!r || !r.ok) { box.textContent = 'EML 不可用'; return; }
    const kinds = r.kinds || {};
    const kindTxt = Object.keys(kinds).map(k => k + ':' + kinds[k]).join(' / ');
    const acts = (r.active_actions || []).slice(0, 5).map(a =>
      '<div style="color:var(--t3)">' + esc(String(a.id || '')) + ' · '
      + esc(String(a.kind || '')) + ' · ' + esc(String(a.why || '').slice(0, 90))
      + '</div>').join('');
    box.innerHTML = '总数：' + r.total + ' / active：' + r.active
      + ' / shadow：' + r.shadow + '<br>' + esc(kindTxt)
      + (acts || '');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}


async function _saWaitBox(sel, tries, ms) {
  // 配置面板动态渲染时，列表节点可能稍后才出现；等待节点再加载，避免空列表。
  let box = document.querySelector(sel);
  for (let i = 0; i < (tries || 15) && !box; i++) {
    await new Promise(function (r) { setTimeout(r, ms || 120); });
    box = document.querySelector(sel);
  }
  return box;
}
async function loadDgtfAgentProposals() {
  const box = await _saWaitBox('#dgtf-agent-proposals-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/proposals');
    if (!r || !r.ok) { box.textContent = '提案不可用'; return; }
    const rows = (r.proposals || []).slice().reverse().slice(0, 5).map(x =>
      '<div style="padding:3px 0;border-bottom:1px solid rgba(255,255,255,.06)">'
      + '<b>' + esc(x.id || '') + '</b> · ' + esc(x.status || '')
      + '<div style="color:var(--t3)">'
      + esc(String(x.content || '').slice(0, 160)) + '</div></div>');
    box.innerHTML = '提案数：' + (r.n || 0) + (rows.join('') || '');
    loadDgtfAgentActions();
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

let goalExecAutoShown = false;

async function maybeAutoShowGoalExecution() {
  if (Date.now() < (window.__suppressAutoConversationUntil || 0)) return;
  if (goalExecTimer) return;
  if (Date.now() < (window.__goalStoppedUntil || 0)) return;
  if (typeof dshMode !== 'undefined' && dshMode) return;
  if (typeof dgtfAgentBusy !== 'undefined' && dgtfAgentBusy) return;
  if (typeof agentTaskMode !== 'undefined' && agentTaskMode) return;
  /* 只在首屏空闲、且当前真的有会话在运行时才自动进入；
     用户正在输入或已经不在首屏时，绝不硬切。 */
  if (document.visibilityState === 'hidden') return;
  if (!document.body.classList.contains('stage-empty')) return;
  const ae = document.activeElement;
  if (ae && (ae.id === 'question' || ae.tagName === 'INPUT'
      || ae.tagName === 'TEXTAREA' || ae.isContentEditable)) return;
  try {
    const [r, st] = await Promise.all([
      api('/api/agent/goal/execution').catch(function () { return null; }),
      api('/api/dsh/current/status').catch(function () { return null; })
    ]);
    const m = (r && r.mission) || null;
    const sessionRunning = !!(st && st.running);
    const missionRunning = !!(m && m.status === 'running');
    if (!sessionRunning && !missionRunning) return;
    goalExecAutoShown = true;
    await openGoalExecutionConversation();
  } catch (e) {}
}

async function loadAppLiveStatus() {
  const box = document.querySelector('#app-live-status');
  if (!box) return;
  /* ★ 2026-11-18 效率：状态条在面板/抽屉打开时本来就被 CSS 隐藏，且页面不可见时
     也没人看 —— 这两种情况直接不发请求（这条一次要打 6 个接口）。 */
  if (document.visibilityState === 'hidden') return;
  /* ★ position:fixed 元素的 offsetParent 恒为 null；旧判断会把状态条自己
     永远当成“不可见”，导致一直停在首屏的「载入中…」。改用实际盒尺寸判断。 */
  if (!box.getClientRects().length) return;
  try {
    const [s, k, w, sc, dh, q] = await Promise.all([
      api('/api/agent/sa_eml', {timeout_ms: 4000}).catch(() => null),
      api('/api/agent/sa_skills', {timeout_ms: 3000}).catch(() => null),
      api('/api/agent/workers', {timeout_ms: 3000}).catch(() => null),
      api('/api/agent/self_check', {timeout_ms: 4000}).catch(() => null),
      /* ★ 20261129：DSH 可用性。以前这行状态只报「守护 OK/异常」，
         而那个判据只是 TCP 端口通不通；DSH 会话建不起来时照样显示 OK。 */
      api('/api/dsh/health', {timeout_ms: 3000}).catch(() => null),
      /* closed_loop 后端偶发卡住会拖死整条状态条；给它单独短超时，
         其余状态先展示，不能一直停在「载入中…」。 */
      api('/api/agent/closed_loop/state?lite=1', {timeout_ms: 2500}).catch(() => null)]);
    const mode = (s && s.mode) || '?';
    const agree = (s && s.agreement) || {};
    const skills = (k && k.n != null) ? k.n : '?';
    const cap = (k && k.capacity) || 50;
    const alive = w && w.workers ? w.workers.filter(x => x && x.alive).length : '?';
    const qrows = (q && q.queue) || [];
    const qlast = qrows.length ? (qrows[qrows.length - 1] || {}) : {};
    const qfailed = String(qlast.status || '') === 'failed';
    const qrunning = !!(q && (q.pending || q.state === 'running'));
    const qlabel = qrunning ? '运行中' : (qfailed ? '需重试'
      : ((q && q.state === 'done') ? '已完成' : '待命'));
    try {
      box.classList.toggle('sa-running', qrunning);
      box.classList.toggle('sa-failed', qfailed);
    } catch (_) {}
    box.textContent = (String(window.__saCurrentRunId || window.__saCurrentSid || '').trim()
      || 'Super Agent')
      + ' [' + qlabel + ']：' + mode
      + ' · active ' + (agree.hit || 0) + '/' + (agree.n || 0)
      + '（近 ' + (agree.recent_hit || 0) + '/' + (agree.recent_n || 0) + '）'
      + ' · 技能 ' + skills + '/' + cap
      + ' · 执行器 ' + alive
      + (sc && sc.ok ? (' · 待办 ' + (sc.queued || 0)
          + ' / 提案 ' + (sc.open_proposals || 0)
          + ' / 动作 ' + (sc.open_actions || 0)
          + ' · v' + (sc.version || '')
          + (sc.guard ? (' · 守护 '
              + ((sc.guard.app_ok && sc.guard.dsh_ok) ? 'OK' : '异常')) : '')
          + (sc.guard && sc.guard.delegation_learned
              ? (' · 委派学习 ' + sc.guard.delegation_learned) : '')
          + (sc.dsh_takeover_super ? ' · DSH接管' : '')
          + (sc.code_patches ? (' · 补丁 ' + sc.code_patches) : '')) : '')
      + (dh ? (' · DSH ' + (dh.state === 'ok' ? '正常'
          : (dh.state === 'unknown' || dh.state === 'busy' ? '…'
            : ('不可用（' + String(dh.state || '?') + '）')))) : '');
    /* DSH 明确不可用时给状态条加红 -- 以前这种情况在界面上完全没有痕迹。 */
    try {
      box.classList.toggle('dsh-bad', !!(
        dh && dh.state && dh.state !== 'ok' &&
        dh.state !== 'unknown' && dh.state !== 'busy'));
    } catch (_) {}
    const _sig = [qlabel, mode, agree.hit || 0, agree.n || 0,
      agree.recent_hit || 0, agree.recent_n || 0, skills, alive,
      (sc && sc.queued) || 0, (sc && sc.open_proposals) || 0,
      (sc && sc.open_actions) || 0, (sc && sc.version) || '',
      (dh && dh.state) || '',                       /* DSH 状态变化也要触发一次脉冲 */
      (sc && sc.guard && sc.guard.app_ok) ? 1 : 0].join('|');
    if (window.__lastAppLiveSig && window.__lastAppLiveSig !== _sig) {
      pulseAppActivity(4000);
    }
    window.__lastAppLiveSig = _sig;
  } catch (e) { box.textContent = 'Super Agent 状态：不可用'; }
  try { if (typeof loadGoalBar === 'function') loadGoalBar(); } catch (e) {}
  maybeAutoShowGoalExecution();
}
/* ★ 20261129：dshHealthBusy 必须声明在下面的立即调用之前。
   原先它和 refreshDshHealth 定义写在一起（即调用点之后），
   而 let 不提升 ⇒ 首屏 refreshDshHealth(false) 抛
   "Cannot access 'dshHealthBusy' before initialization"，
   整段 try 被 catch 吞掉：30s 轮询、重新发现/重启两个按钮全没绑上。 */
let dshHealthBusy = false;
try {
  loadAppLiveStatus();
  loadGoalBar();
  setInterval(loadAppLiveStatus, 30000);
  /* ★ 20261129：DSH 健康。只在「Super Agent 配置」面板可见时轮询，
     面板收起就完全不打请求（offsetParent 为 null 表示不可见）。 */
  refreshDshHealth(false);
  setInterval(function () {
    try {
      if (document.visibilityState === 'hidden') return;
      const _bn = document.getElementById('dsh-health-banner');
      if (_bn && _bn.offsetParent === null) return;
      refreshDshHealth(false);
    } catch (_) {}
  }, 30000);
  const _rhBtn = document.getElementById('dsh-health-rediscover');
  if (_rhBtn) _rhBtn.addEventListener('click', async function () {
    _rhBtn.disabled = true;
    try {
      /* 注意：/api/dsh/rediscover 是 POST 路由（不在 do_GET 里），用 GET 会 404。 */
      await api('/api/dsh/rediscover', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: '{}', timeout_ms: 45000 });
    } catch (_) {}
    _rhBtn.disabled = false;
    refreshDshHealth(true);
  });
  const _rsBtn = document.getElementById('dsh-health-restart');
  if (_rsBtn) _rsBtn.addEventListener('click', async function () {
    _rsBtn.disabled = true;
    const _t2 = document.getElementById('dsh-health-text');
    try {
      const r = await api('/api/dsh/restart', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      if (_t2) {
        _t2.textContent = (r && r.ok)
          ? ('DSH 状态：正在启动（约 ' + (r.eta_s || 15) + ' 秒）…')
          : ('DSH 状态：无法启动（' + ((r && (r.error || r.code)) || '未知') + '）');
      }
    } catch (e) {
      if (_t2) _t2.textContent = 'DSH 状态：启动请求失败（' + ((e && e.message) || '') + '）';
    }
    _rsBtn.disabled = false;
    setTimeout(function () { refreshDshHealth(true); }, 15000);
  });
} catch (e) {}
/* ★ 20261129：DSH 健康面板。
   deep=0 只读后端缓存（毫秒级，后端未命中会自己去后台刷）；deep=1 才同步真探（给 45s）。
   以前系统里没有「DSH 不可用」这个状态，用户只能看到转圈。 */
async function refreshDshHealth(deep) {
  const txt = document.getElementById('dsh-health-text');
  const bn = document.getElementById('dsh-health-banner');
  if (!txt) return;
  if (dshHealthBusy) return;
  dshHealthBusy = true;
  try {
    const d = await api('/api/dsh/health' + (deep ? '?deep=1' : ''),
                        deep ? { timeout_ms: 45000 } : undefined)
      .catch(function (e) {
        return { ok: false, state: 'unknown', error: (e && e.message) || '读取失败' };
      });
    const st = String((d && d.state) || 'unknown');
    const base = String((d && d.base) || '');
    const rpc = (d && d.rpc) || {};
    let line;
    if (st === 'ok') {
      line = '正常' + (base ? '（' + base + '，rpc ' + (rpc.ms || 0) + 'ms）' : '');
    } else if (st === 'unknown' || st === 'busy') {
      line = '读取中…';
    } else if (st === 'disabled') {
      line = '探测已关闭（DGTF_DSH_HEALTH=0）';
    } else {
      const why = rpc.error || (d && d.error) || '';
      line = '不可用：' + st + (why ? '（' + String(why).slice(0, 90) + '）' : '');
    }
    txt.textContent = 'DSH 状态：' + line;
    if (bn) {
      bn.classList.toggle('dsh-bad', !!(
        st && st !== 'ok' && st !== 'unknown' && st !== 'busy' && st !== 'disabled'));
    }
    ['dsh-health-rediscover', 'dsh-health-restart'].forEach(function (id) {
      const b = document.getElementById(id);
      if (b) b.disabled = (st === 'ok');   // 状态好就锁住，避免误点重启
    });
  } finally {
    dshHealthBusy = false;
  }
}

/* 会话标题：优先「当前会话的标题」（重命名过的就是那个名字），
   其次本次 run 的问题原文，最后才回退到固定串。
   用户要求：头部不该永远写「Super Agent」。 */
function _saViewTitle(run) {
  let sid = "";
  try {
    sid = String((run && run.session_id) || window.__saCurrentSid || "");
    const rows = window.agentSaSessions || [];
    const hit = sid ? rows.find(function (x) {
      return String(x.id || x.sid || "") === sid;
    }) : null;
    const t1 = hit && (hit.title || hit.last_task);
    if (t1) return String(t1).slice(0, 60);
    const t2 = run && run.task;
    if (t2) return String(t2).slice(0, 60);
  } catch (_) {}
  /* 兜底不再显示固定「Super Agent」，优先当前 run id，其次会话 id。 */
  if (run && run.id) return String(run.id);
  if (sid) return sid;
  return "会话";
}

async function openRunningUnifiedConversation(run) {
  if (!run || !run.id) return false;
  const rid = String(run.id);
  try { window.__saCurrentRunId = rid; } catch (_) {}
  if (window.__saAutoOpenRunId === rid && document.querySelector(".sa-home-turn")) return true;
  window.__saAutoOpenRunId = rid;
  window.__saUnifiedActive = true;
  try { if (typeof stopSaDshEmbed === "function") stopSaDshEmbed(); } catch (_) {}
  try { if (typeof stopDshViewPoll === "function") stopDshViewPoll(); } catch (_) {}
  try { setDgtfAgentMode(true); } catch (_) {}
  const body = document.getElementById("runlog-body");
  if (!body) return false;
  // 保留已有对话轮次：统一视图只追加，不再每次清空历史。
  if (!body.querySelector(".sa-home-turn")) body.innerHTML = "";
  // ★ 2026-11-18：演练模式已从 App 移除，统一会话一律切到运行视图。
  document.body.classList.remove("stage-empty");
  document.body.classList.add("stage-run");
  const rl = document.getElementById("runlog");
  if (rl) rl.classList.remove("hidden");
  try {
    if (run.task) {
      var _lastB = window.__saLastInsertedBubble;
      var _same = _lastB && _lastB.isConnected && _lastB.dataset
        && _lastB.dataset.text === String(run.task);
      if (!_same) insertSaUserBubble(String(run.task));
      window.__saLastInsertedBubble = null;
    }
  } catch (_) {}
  const turn = "sa" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const procId = "sa-home-process-" + turn;
  const finalId = "sa-home-final-" + turn;
  const lane = document.createElement("div");
  lane.className = "rl-lane rl-boot rl-dsh-live sa-home-turn";
  lane.dataset.turn = turn;
  lane.innerHTML = '<div class="sa-dsh-process" id="' + procId + '"></div>'
    + '<div id="' + finalId + '"></div>';
  body.appendChild(lane);
  // 单入口视图：新轮次出现时自动收起旧轮次的执行过程，只保留历史答案。
  try {
    body.querySelectorAll(".sa-home-turn").forEach(function (prev) {
      if (prev === lane) return;
      var _pp = prev.querySelector(".sa-dsh-process");
      if (_pp) _pp.style.display = "none";
      var _pb = prev.querySelector(".sa-toggle-process");
      if (_pb) _pb.textContent = "查看执行过程";
    });
  } catch (_) {}
  const finalEl = document.getElementById(finalId);
  const _q = document.getElementById("rl-question");
  const _meta = document.getElementById("rl-meta");
  const badge = document.getElementById("rl-badge");
  if (_q) _q.textContent = _saViewTitle(run);
  if (_meta) _meta.textContent = "Super Agent";
  if (badge) { badge.className = "badge"; badge.textContent = "运行中"; }
  _saBindRetryBadge(badge);
  const startedAt = Number(run.created || (Date.now() / 1000));
  const types = {thinking: 1, tool: 1, command: 1, result: 1};
  const srcs = {dsh: 1, dsh_child: 1, local: 1, unified: 1};
  const poll = async function () {
    try {
      const t = await api("/api/super_agent/unified/timeline?live=1&refresh=1");
      const evs = (t && Array.isArray(t.events) ? t.events : []).filter(function (e) {
        if (Number(e.ts || 0) < startedAt - 2) return false;
        if (!types[String(e.type || "")]) return false;
        if (!srcs[String(e.source || "")]) return false;
        if (e.source === "unified" && e.type === "output") return false;
        return true;
      });
      _saRenderDshStyleTimeline(evs, procId);
      const sr = await api("/api/super_agent/unified/status?run_id=" + encodeURIComponent(rid));
      const cur = (sr && sr.latest) || {};
      if (String(cur.id || "") === rid) {
        // ★ dispatch 链：本次过程在 cur.timeline，优先渲染（全局 timeline 抓不到）。
        var _ownTl = Array.isArray(cur.timeline) ? cur.timeline : [];
        if (_ownTl.length) {
          _saRenderDshStyleTimeline(_ownTl.map(function (x, i) {
            return {type: String((x && x.type) || "step"),
                    title: String((x && x.text) || ""), ok: x && x.ok,
                    source: "unified", ts: i};
          }), procId);
        }
        if (_meta) _meta.textContent = "Super Agent";
        if (finalEl && cur.final) {
          var _src = Array.isArray(cur.sources) ? cur.sources : [];
          var _srcTxt = _src.map(function (s) {
            return String((s && (s.session_name || s.name || s.session_id)) || "");
          }).filter(Boolean).slice(0, 6).join(" / ");
          var _srcHtml = _src.slice(0, 6).map(function (s, i) {
            var nm = String((s && (s.session_name || s.name || s.session_id)) || "子会话");
            return '<button class="pill sa-source-chip" data-i="' + i + '">'
              + esc(nm) + "</button>";
          }).join("");
          var _metaBits = [];
          if (String(cur.status || "") === "done") _metaBits.push("完成");
          if (_src.length) _metaBits.push(_src.length + " 个子会话");
          if (cur.elapsed_s != null) _metaBits.push(String(cur.elapsed_s) + "s");
          if (cur.id) _metaBits.push("任务 " + String(cur.id));
          var _mt = saTimeText(cur.finished_at || cur.created || 0);
          if (_mt) _metaBits.push(_mt);
          var _metaLine = _metaBits.length
            ? '<div class="sa-main-meta">' + esc(_metaBits.join(" · ")) + "</div>" : "";
          var _nearBottom = (body.scrollHeight - body.scrollTop
                             - body.clientHeight) < 180;
          finalEl.innerHTML = '<div class="sa-main-reply"><div class="sa-main-body">'
            + saRenderAnswer(String(cur.final)) + "</div>"
            + _metaLine
            + (_srcTxt ? '<div class="sa-main-sources">汇总来源：'
               + _srcHtml
               + '<div class="sa-source-detail" style="display:none"></div>'
               + "</div>" : "")
            + '<div class="sa-main-actions">'
            + '<button class="pill sa-copy">复制回复</button>'
            + '<button class="pill sa-edit-question">编辑问题</button>'
            + '<button class="pill sa-regenerate">重新生成</button>'
            + (String(cur.status || "") !== "done"
               ? '<button class="pill sa-retry">重试本次</button>' : "")
            + '<button class="pill sa-toggle-process">查看执行过程</button>'
            + "</div></div>";
          var _copy = finalEl.querySelector(".sa-copy");
          if (_copy) _copy.onclick = function () {
            try {
              var _ok = window.__saCopySync
                ? window.__saCopySync(String(cur.final)) : false;
              if (!_ok) navigator.clipboard.writeText(String(cur.final));
              _copy.textContent = "已复制";
            } catch (_) {}
          };
          var _editQ = finalEl.querySelector(".sa-edit-question");
          if (_editQ) _editQ.onclick = function () {
            var q = document.querySelector("#question");
            var t = String(cur.task || cur.question || "");
            if (q && t) {
              q.value = t;
              q.dispatchEvent(new Event("input", {bubbles: true}));
              q.focus();
              try { q.setSelectionRange(t.length, t.length); } catch (_) {}
            }
          };
          var _regen = finalEl.querySelector(".sa-regenerate");
          if (_regen) _regen.onclick = function () {
            var rb = document.querySelector("#rl-retry");
            if (rb) rb.click();
            else if (window.__saToast) window.__saToast("当前没有可重试的问题");
          };
          finalEl.querySelectorAll(".sa-source-chip").forEach(function (btn) {
            btn.onclick = function () {
              var idx = Number(btn.getAttribute("data-i") || 0);
              var item = _src[idx] || {};
              var det = finalEl.querySelector(".sa-source-detail");
              if (!det) return;
              var nm = String(item.session_name || item.session_id || "子会话");
              var txt = String(item.answer_preview || item.answer
                               || item.session_id || "暂无子会话摘要");
              det.textContent = nm + "：" + txt;
              det.style.display = (det.style.display === "none") ? "block" : "none";
            };
          });
          var _retryBtn = finalEl.querySelector(".sa-retry");
          if (_retryBtn) _retryBtn.onclick = function () {
            if (window.__saSendingTask) return;
            try { startUnifiedSaHome(String(run.task || "")); } catch (_) {}
          };
          if (_nearBottom) {
            try { body.scrollTop = body.scrollHeight; } catch (_) {}
          }
          var _procBtn = finalEl.querySelector(".sa-toggle-process");
          if (_procBtn) _procBtn.onclick = function () {
            var _p = document.getElementById(procId);
            if (!_p) return;
            _p.style.display = (_p.style.display === "none") ? "" : "none";
            _procBtn.textContent = (_p.style.display === "none")
              ? "查看执行过程" : "收起执行过程";
          };
        }
        if (["done", "error", "timeout", "interrupted", "canceled"].indexOf(String(cur.status || "")) >= 0) {
          if (badge) {
            const ok = String(cur.status || "") === "done";
            badge.className = "badge " + (ok ? "done" : "bad");
            badge.textContent = ok ? "完成" : "失败";
      try { _saBindRetryBadge(badge); } catch (_) {}
            try { _saBindRetryBadge(badge); } catch (_) {}
          }
          clearInterval(timer);
        }
      }
    } catch (_) {}
  };
  poll();
  var timer = setInterval(poll, 1500);
  body.scrollTop = body.scrollHeight;
  return true;
}

async function runningDshConversationId() {
  try {
    const sr = await api('/api/super_agent/sessions');
    const running = ((sr && sr.sessions) || []).filter(function (x) {
      return x && String(x.kind || '') === 'dsh' && x.running;
    });
    if (!running.length) return '';
    let cid = String((running[0] && running[0].id) || '');
    if (cid.indexOf('dsh-current-') === 0) return cid;
    const cc = await api('/api/dsh/chats').catch(function () { return null; });
    const chats = (cc && (cc.chats || cc.items)) || [];
    const chat = chats.find(function (c) {
      return c && (String(c.session_id || '') === String(running[0].id || '')
                   || String(c.id || '') === cid);
    });
    return chat ? String(chat.id || '') : '';
  } catch (_) {
    return '';
  }
}
async function autoEnterRunningConversation() {
  try {
    if (window.__saAutoRunningBusy) return false;
    if (document.visibilityState === 'hidden') return false;
    if (!document.body.classList.contains('stage-empty')) return false;
    const ae = document.activeElement;
    if (ae && (ae.id === 'question' || ae.tagName === 'INPUT'
        || ae.tagName === 'TEXTAREA' || ae.isContentEditable)) return false;
    const q = document.querySelector('#question');
    if (q && String(q.value || '').trim()) return false;
    window.__saAutoRunningBusy = true;
    try {
      const us = await api('/api/super_agent/unified/status').catch(function () { return null; });
      const latest = (us && us.latest) || null;
      if (latest && ["running", "queued"].indexOf(String(latest.status || "")) >= 0) {
        if (await openRunningUnifiedConversation(latest)) return true;
      }
      const sr = await api('/api/super_agent/sessions');
      const running = ((sr && sr.sessions) || []).filter(function (x) {
        return x && String(x.kind || '') === 'dsh' && x.running;
      });
      if (!running.length) return false;
      let cid = String((running[0] && running[0].id) || '');
      if (cid.indexOf('dsh-current-') !== 0) {
        const cc = await api('/api/dsh/chats').catch(function () { return null; });
        const chats = (cc && (cc.chats || cc.items)) || [];
        const chat = chats.find(function (c) {
          return c && (String(c.session_id || '') === String(running[0].id || '')
                       || String(c.id || '') === cid);
        });
        cid = chat ? String(chat.id || '') : '';
      }
      if (!cid) return false;
      await resumeDshChat(cid);
      return true;
    } finally {
      window.__saAutoRunningBusy = false;
    }
  } catch (_) {
    window.__saAutoRunningBusy = false;
    return false;
  }
}
let __dgtfIdleAt = Date.now();
function __dgtfTouch() { __dgtfIdleAt = Date.now(); }
['click', 'keydown', 'input', 'scroll'].forEach(function (ev) {
  document.addEventListener(ev, __dgtfTouch, true);
});
setInterval(async function () {
  try {
    if (Date.now() - __dgtfIdleAt < 30000) return;
    if (typeof dshMode !== 'undefined' && dshMode) return;
    if (goalExecTimer) return;
    // 首屏保持空白，不再因空闲自动切到运行中的会话。
    if (document.body.classList.contains('stage-empty')) return;
    const ok = await autoEnterRunningConversation();
    if (ok) __dgtfIdleAt = Date.now();
  } catch (e) { /* ignore */ }
}, 10000);

async function loadDgtfAgentWorkers() {
  const box = $('#dgtf-agent-workers-status');
  if (!box) return;
  try {
    const r = await api('/api/agent/workers');
    const ws = r.workers || [];
    const alive = ws.filter(w => w && w.alive).length;
    box.textContent = '任务执行器：' + alive + ' 个运行中 / '
      + ws.length + ' 个槽位';
  } catch (e) { box.textContent = '任务执行器：状态不可用'; }
}

let goalBarState = null;

async function loadGoalBar() {
  const bar = $('#goal-bar');
  if (!bar) return;
  try {
    const [r, ex] = await Promise.all([
      api('/api/agent/goal'),
      api('/api/agent/goal/execution').catch(() => null)]);
    const g = (r && r.goal) || {};
    goalBarState = g.objective ? g : null;
    const _mBar = (ex && ex.mission) || {};
    const _runningBar = _mBar.status === 'queued' || _mBar.status === 'running';
    const _startingBar = Date.now() < (window.__goalStartingUntil || 0);
    const _showBar = !!g.objective && (_runningBar
      || (_startingBar && !_mBar.status));
    if (!_showBar) { bar.classList.add('hidden'); bar.style.display = 'none'; return; }
    bar.classList.remove('hidden');
    bar.style.display = 'flex';
    const active = g.phase === 'active';
    const toggle = $('#goal-bar-toggle');
    if (toggle) { toggle.textContent = active ? '⏸' : '▶'; toggle.title = active ? '暂停目标' : '继续目标'; }
    const txt = $('#goal-bar-text');
    if (txt) {
      const m = (ex && ex.mission) || {};
      const rn = (m.config && m.config.round) ? String(m.config.round) : '';
      const st = {queued: '排队', running: '执行中', done: '完成',
                  failed: '失败', paused: '暂停'}[String(m.status || '')] || '';
      const extra = rn ? (' · 第' + rn + '轮' + (st ? ' ' + st : '')) : '';
      txt.textContent = (active ? '进行中的目标' : '已暂停的目标')
        + extra + ' · ' + String(g.objective || '');
      txt.title = String(g.objective || '');
      bar.title = String(g.objective || '');
    }
  } catch (e) {}
}

async function runGoalNextRound() {
  const btn = $('#dgtf-agent-goal-run');
  try {
    const _gi = $('#dgtf-agent-goal-input');
    const _text = _gi ? String(_gi.value || '').trim() : '';
    if (_text) {
      const saved = await api('/api/agent/goal', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({objective: _text, phase: 'active'})});
      if (!saved || !saved.ok) throw new Error((saved && saved.error) || '目标保存失败');
      _gi.value = '';
      try { if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal(); } catch (_) {}
      try { if (typeof loadGoalBar === 'function') loadGoalBar(); } catch (_) {}
    }
    const g = ((await api('/api/agent/goal')) || {}).goal || {};
    if (!g.objective) {
      alert('请输入目标后再点开始执行。');
      if (_gi) _gi.focus();
      return;
    }
    if (g.phase !== 'active') {
      await api('/api/agent/goal', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({phase:'active'})});
    }
    if (btn) { btn.disabled = true; btn.textContent = '执行中…'; }
    const r = await api('/api/agent/goal/execute', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    if (!r || !r.ok) throw new Error((r && r.error) || '目标执行启动失败');
    if (typeof closeDrawer === 'function') closeDrawer();
    if (typeof closeSheet === 'function') closeSheet();
    if (typeof openGoalExecutionConversation === 'function') {
      await openGoalExecutionConversation();
    }
  } catch (e) {
    alert('开始执行目标失败：' + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '开始执行目标'; }
  }
}

async function loadCodeGate() {
  const box = $('#dgtf-agent-code-gate');
  if (!box) return;
  try {
    const r = await api('/api/agent/code_gate');
    const all = ((r && r.proposals) || []);
    const pend = all.filter(function (p) {
      return p && p.status === 'pending';
    });
    const applied = all.filter(function (p) {
      return p && p.status === 'applied';
    });
    box.textContent = '代码门：' + pend.length + ' pending · '
      + applied.length + ' applied';
    const btn = $('#dgtf-agent-code-apply');
    if (btn) btn.disabled = !pend.length;
  } catch (e) { box.textContent = '代码门：不可用'; }
}

async function applyCodeGate() {
  try {
    const r = await api('/api/agent/code_gate');
    const pend = ((r && r.proposals) || []).filter(function (p) {
      return p && p.status === 'pending';
    });
    if (!pend.length) return;
    const res = await api('/api/agent/code_gate/apply', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id: pend[0].id, run_tests: true})});
    if (!res || !res.ok) throw new Error((res && res.error) || '应用失败');
    await loadCodeGate();
    if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
  } catch (e) { alert('应用代码补丁失败：' + e.message); }
}

async function saveGoalBudget() {
  const cd = Number(($('#dgtf-agent-goal-cd') || {}).value || 30);
  const mx = Number(($('#dgtf-agent-goal-max') || {}).value || 100);
  try {
    await api('/api/agent/goal/budget', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({cooldown_minutes: cd, max_rounds_per_day: mx})});
    if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
  } catch (e) { alert('保存目标预算失败：' + e.message); }
}

async function saveGoalBar(payload) {
  await api('/api/agent/goal', {method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify(payload)});
  await loadGoalBar();
  if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
}

async function controlGoalBar(action) {
  const act = String(action || '').toLowerCase();
  try {
    const r = await api('/api/agent/goal/control', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({action: act}), timeout_ms: 60000});
    if (!r || !r.ok) throw new Error((r && r.error) || '目标控制失败');
    if (act === 'pause' && typeof stopGoalExecPoll === 'function') stopGoalExecPoll();
    await loadGoalBar();
    if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
    return r;
  } catch (e) {
    alert('目标' + (act === 'pause' ? '暂停' : '恢复') + '失败：' + (e.message || e));
    return null;
  }
}
async function toggleGoalBar() {
  const g = goalBarState || {};
  return controlGoalBar(g.phase === 'active' ? 'pause' : 'resume');
}
async function ensureGoalActiveForMessage(task) {
  if (/暂停目标|暂停 DSH 目标|暂停DSH目标/.test(String(task || ''))) return;
  try {
    await api('/api/agent/goal/control', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({action: 'resume'}), timeout_ms: 60000});
  } catch (_) {}
}

async function editGoalBar() {
  const g = goalBarState || {};
  const v = prompt('编辑当前目标：', String(g.objective || ''));
  if (v == null) return;
  const text = String(v).trim();
  if (!text) return;
  await saveGoalBar({objective: text, phase: 'active'});
}

async function deleteGoalBar() {
  if (!confirm('删除当前目标？')) return;
  if (typeof stopGoalExecPoll === 'function') stopGoalExecPoll();
  await saveGoalBar({delete: true});
}

let saWfNotified = null;

let saVizTimer = null;
let saVizTm = null;
let saVizLastHash = '';
let saVizAutoRefresh = true;
let saVizJobsFilter = '';
let saVizSearch = '';
let saVizSearchTimer = null;
let saVizPlansCache = {};
let saVizWfCache = {};
let saVizTeamCache = {};
let saVizApprovalCache = {};
let saVizDetailTrigger = null;
let saVizReuseCache = {};
let saVizMatrixAt = 0;
let saVizRuntimeAt = 0;
let saVizRuntimeData = {};
let saVizRuntimeBusy = false;
let saVizAnalyticsAt = 0;
let saVizAnalyticsBusy = false;
let saVizAnalyticsData = null;
let saVizCoreData = {};
let saVizSessionsTotal = 0;
let saVizGovernanceData = {};
let saVizDeliveryData = {};
let saVizRadarScoresData = [];
function saVizCurrentTab() {
  const b = document.querySelector('#sa-viz .sa-viz-tabs .pill.on');
  return b ? b.getAttribute('data-sa-viz-tab') : 'overview';
}
function saVizDeepLink() {
  const u = new URL(location.pathname, location.origin);
  u.searchParams.set('sa_viz', '1');
  u.searchParams.set('viz_tab', saVizCurrentTab());
  return u.toString();
}
async function copySaVizLink() {
  const link = saVizDeepLink();
  let ok = false;
  try {
    if (window.__saCopySync && window.__saCopySync(link)) {
      ok = true;
    } else {
      await navigator.clipboard.writeText(link);
      ok = true;
    }
  } catch (_) {
    try {
      const ta = document.createElement('textarea');
      ta.value = link;
      ta.style.position = 'fixed';
      ta.style.left = '-9999px';
      document.body.appendChild(ta);
      ta.select();
      ok = document.execCommand('copy');
      ta.remove();
    } catch (_) { ok = false; }
  }
  if (window.__saToast) {
    window.__saToast(ok ? 'SA可视化深链已复制' : '复制失败');
  }
  return ok;
}
function setSaVizStatus(text) {
  const el = $('#sa-viz-toolbar-status');
  if (el) el.textContent = String(text || '');
}
function updateSaVizAutoButton() {
  const b = $('#sa-viz-auto');
  if (!b) return;
  b.textContent = saVizAutoRefresh ? '实时 5s · 开' : '实时 · 已暂停';
  b.setAttribute('aria-pressed', saVizAutoRefresh ? 'true' : 'false');
  b.classList.toggle('primary', saVizAutoRefresh);
  setSaVizStatus(saVizAutoRefresh ? '实时 · 等待刷新' : '已暂停');
}
function scheduleSaVizRefresh() {
  clearTimeout(saVizTimer);
  if (!saVizAutoRefresh) return;
  if (document.hidden) { setSaVizStatus('后台暂停'); return; }
  saVizTimer = setTimeout(loadSaViz, 5000);
}
function exportSaVizSnapshot() {
  const data = {
    exported_at: new Date().toISOString(),
    page: 'SA可视化',
    core: saVizCoreData || {},
    runtime: saVizRuntimeData || {},
    analytics: saVizAnalyticsData || {},
    global: saVizGlobalData || {},
    governance: saVizGovernanceData || {},
    delivery: saVizDeliveryData || {},
  };
  try {
    const blob = new Blob([JSON.stringify(data, null, 2)],
      {type: 'application/json;charset=utf-8'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'sa-viz-snapshot-'
      + new Date().toISOString().replace(/[:.]/g, '-') + '.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
    if (window.__saToast) window.__saToast('SA 可视化快照已导出');
  } catch (_) {
    if (window.__saToast) window.__saToast('导出失败');
  }
}
function _saVizCacheKey() { return 'meta_dgtf_sa_viz_cache_v1'; }
function _vizMatch(text) {
  if (!saVizSearch) return true;
  return String(text || '').toLowerCase().indexOf(saVizSearch) >= 0;
}
function _vizFilterText(parts) {
  return parts.map(function (x) { return String(x == null ? '' : x); }).join(' ');
}
function saveSaVizCache() {
  try {
    sessionStorage.setItem(_saVizCacheKey(), JSON.stringify({
      at: Date.now(),
      core: saVizCoreData || {},
      runtime: saVizRuntimeData || {},
      analytics: saVizAnalyticsData || {},
    }));
  } catch (_) {}
}
function loadSaVizCache() {
  try {
    const obj = JSON.parse(sessionStorage.getItem(_saVizCacheKey()) || 'null');
    if (!obj || Date.now() - Number(obj.at || 0) > 60000) return null;
    return obj;
  } catch (_) {
    return null;
  }
}
function hydrateSaVizCache() {
  const c = loadSaVizCache();
  if (!c) return false;
  try {
    saVizCoreData = c.core || {};
    saVizRuntimeData = c.runtime || {};
    saVizAnalyticsData = c.analytics || {};
    renderSaVizSaKpis();
    renderSaVizRadar();
    if (saVizRuntimeData.mi) {
      renderSaVizTopology(saVizRuntimeData.sc, saVizRuntimeData.mi,
                          saVizRuntimeData.dh);
      renderSaVizMission(saVizRuntimeData.mi);
      renderSaVizRuntime(saVizRuntimeData.sc, saVizRuntimeData.q,
                         saVizRuntimeData.dh);
    }
    if (saVizAnalyticsData.runs !== undefined) {
      renderSaVizHealth(saVizAnalyticsData);
      renderSaVizHistory(saVizRuntimeData.mi);
    }
    setSaVizStatus('缓存 · 后台刷新中…');
    return true;
  } catch (_) {
    return false;
  }
}
let saVizGlobalAt = 0;
let saVizGlobalBusy = false;
let saVizGlobalData = null;
let saVizGlobalTimer = null;
let saVizGovernanceAt = 0;
let saVizGovernanceBusy = false;
let saVizLearningAt = 0;
let saVizLearningBusy = false;
let saVizDeliveryAt = 0;
let saVizDeliveryBusy = false;
let saVizApprovalFilter = '';
function clearSaVizDetail() {
  const el = $('#sa-viz-job-detail');
  if (el) el.innerHTML = '';
  try {
    if (saVizDetailTrigger && saVizDetailTrigger.isConnected) {
      saVizDetailTrigger.focus({preventScroll: true});
    }
  } catch (_) {}
  saVizDetailTrigger = null;
}
function showSaVizDetail(text, title) {
  const el = $('#sa-viz-job-detail');
  if (!el) return;
  el.innerHTML = '';
  const close = document.createElement('button');
  close.className = 'sa-viz-detail-close';
  close.type = 'button';
  close.setAttribute('aria-label', '关闭详情');
  close.textContent = '×';
  close.onclick = clearSaVizDetail;
  const body = document.createElement('div');
  body.className = 'sa-viz-detail-body';
  body.textContent = String(text || '');
  const copy = document.createElement('button');
  copy.className = 'sa-viz-detail-close sa-viz-detail-copy';
  copy.type = 'button';
  copy.textContent = '复制';
  copy.setAttribute('aria-label', '复制详情');
  copy.onclick = async function () {
    const txt = body.textContent || '';
    let ok = false;
    try {
      if (window.__saCopySync && window.__saCopySync(txt)) {
        ok = true;
      } else {
        await navigator.clipboard.writeText(txt);
        ok = true;
      }
    } catch (_) {
      try {
        const ta = document.createElement('textarea');
        ta.value = txt;
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand('copy');
        ta.remove();
      } catch (_) {
        ok = false;
      }
    }
    copy.textContent = ok ? '已复制' : '复制失败';
    if (ok && window.__saToast) window.__saToast('详情已复制');
    setTimeout(function () { copy.textContent = '复制'; }, 1200);
  };
  el.appendChild(copy);
  el.appendChild(close);
  if (title) {
    const h = document.createElement('div');
    h.className = 'sa-viz-detail-title';
    h.textContent = String(title);
    el.appendChild(h);
  }
  el.appendChild(body);
  try {
    el.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  } catch (_) {}
}
async function loadSaVizToken() {
  try {
    let sid = (typeof dgtfAgentSession !== 'undefined' && dgtfAgentSession) || '';
    if (!sid) {
      const q = await api('/api/super_agent/sessions/query?limit=1');
      sid = String((((q || {}).items || [])[0] || {}).sid || '');
    }
    if (!sid) return null;
    return await api('/api/super_agent/token_meter?session_id='
      + encodeURIComponent(sid));
  } catch (_) {
    return null;
  }
}
function applySaVizToken(tm) {
  if (!tm) return;
  saVizTm = tm;
  renderSaVizSpark(tm);
}
function renderSaVizSpark(tm) {
  const tokensEl = $('#sa-viz-tokens');
  if (!tokensEl) return;
  const points = (tm && tm.history && tm.history.points) || [];
  const mx = Math.max.apply(null, points.concat([1]));
  tokensEl.className = 'sa-viz-spark'
    + (points.length && points.length < 12 ? ' sa-viz-spark-few' : '');
  tokensEl.innerHTML = points.length ? points.map(function (v) {
    const h = Math.max(4, Math.round(Number(v || 0) / mx * 100));
    return '<i style="height:' + h + '%" title="' + _vEsc(v) + ' tokens"></i>';
  }).join('') : '<div class="sa-viz-empty">当前会话暂无 token 记录</div>';
}
async function loadSaVizMatrix() {
  const el = $('#sa-viz-matrix');
  if (!el) return;
  if (Date.now() - saVizMatrixAt < 30000) return;
  try {
    const d = await api('/api/super_agent/dsh/matrix');
    const rows = (d && d.reuse_matrix) || [];
    saVizReuseCache = {};
    el.innerHTML = rows.length ? rows.map(function (x) {
      const id = String(x.id || '');
      saVizReuseCache[id] = x;
      const st = String(x.status || 'planned');
      return '<span class="sa-chip ' + (st === 'implemented' ? 'done'
        : (st === 'partial' ? 'paused' : 'idle')) + '" data-cap-id="'
        + _vEsc(id) + '" data-tip="' + _vEsc(x.title || id)
        + '" tabindex="0" role="button" aria-label="查看能力详情 '
        + _vEsc(x.title || id) + '">' + _vEsc(x.title || id) + '</span>';
    }).join('') : '<div class="sa-viz-empty">暂无复用矩阵</div>';
    saVizMatrixAt = Date.now();
  } catch (_) {
    el.innerHTML = '<div class="sa-viz-empty">复用矩阵读取失败</div>';
  }
}
function _vizTimeout(p, ms) {
  return Promise.race([
    Promise.resolve(p).catch(function () { return null; }),
    new Promise(function (r) { setTimeout(function () { r(null); }, ms); }),
  ]);
}
function _vizRows(rows) {
  return (rows || []).map(function (x) {
    return '<div class="sa-viz-kvrow"><span>' + _vEsc(x[0])
      + '</span><span title="' + _vEsc(x[1]) + '">' + _vEsc(x[1]) + '</span></div>';
  }).join('');
}
function renderSaVizTopology(sc, mi, dh) {
  const el = $('#sa-viz-topology');
  if (!el) return;
  sc = sc || {}; dh = dh || {};
  const st = (mi && mi.state) || {};
  const guard = sc.guard || {};
  const nodes = [
    ['目标', (sc.goal_phase || '-'), (sc.mode || '-') + ' · ' + (sc.dsh_takeover_super ? 'DSH 接管' : '本地执行')],
    ['执行器', (sc.dsh_takeover_super ? 'DSH 接管' : '本地 SA'),
      'DSH ' + ((dh.state || '-') === 'ok' ? 'OK' : (dh.state || '异常'))
      + ' · App ' + (guard.app_ok ? 'OK' : '异常')],
    ['Agent', (sc.workers_alive || 0) + '/' + (sc.workers_slots || 0) + ' workers', '队列 ' + (sc.queued || 0)],
    ['能力面', (sc.skills || 0) + ' 技能', 'EML ' + (sc.eml_n || 0) + ' · 补丁 ' + (sc.code_patches || 0)],
    ['输出', st.status || 'idle', (st.steps_done || 0) + ' 步'],
  ];
  el.innerHTML = nodes.map(function (x, i) {
    return (i ? '<span class="sa-viz-arrow" aria-hidden="true">→</span>' : '')
      + '<div class="sa-viz-node"><b>' + _vEsc(x[0]) + '</b>'
      + '<span>' + _vEsc(x[1]) + '</span><span>' + _vEsc(x[2]) + '</span></div>';
  }).join('');
}
function renderSaVizMission(mi) {
  const el = $('#sa-viz-mission');
  if (!el) return;
  const st = (mi && mi.state) || {};
  if (!st.mission_id) {
    el.innerHTML = '<div class="sa-viz-empty">暂无运行中/最近使命</div>';
    return;
  }
  const gr = st.goal_rounds || {};
  const budget = Math.max(1, Number(st.budget_steps || gr.max_goal_rounds || 1));
  const used = Number(st.step || gr.rounds_started || 0);
  const pct = Math.min(100, Math.max(0, used / budget * 100));
  const kv = _vizRows([
    ['使命 ID', st.mission_id],
    ['目标', st.goal || '-'],
    ['状态', (st.status || '-') + (st.plan_only ? ' · Plan Only' : '')],
    ['步数', used + ' / ' + budget],
    ['计划状态', st.plan_status || '-'],
    ['Goal Round', (gr.rounds_started || 0) + ' / ' + (gr.max_goal_rounds || '-')
      + ' · ' + (gr.phase || '-')],
    ['停止原因', st.stop_reason || '-'],
    ['最后动作', st.last_action || st.last_note || '-'],
    ['阻断', gr.blocker ? ((gr.blocker.code || '') + ' ' + (gr.blocker.message || '')) : '-'],
  ]);
  const hist = (mi.history || []).slice(-5).reverse();
  const histHtml = hist.length ? hist.map(function (x, i) {
    const txt = (x && (x.action || x.note || x.summary || x.tool || x.event
      || JSON.stringify(x)));
    return '<div class="sa-viz-row"><span class="sa-chip idle">'
      + _vEsc(i + 1) + '</span><span class="grow">' + _vEsc(txt) + '</span></div>';
  }).join('') : '<div class="sa-viz-empty">暂无步骤历史</div>';
  el.innerHTML = '<div class="sa-viz-kv">' + kv + '</div>'
    + '<div class="sa-viz-progress"><i style="width:' + pct.toFixed(1) + '%"></i></div>'
    + '<div class="sa-viz-sub">最近步骤</div>' + histHtml;
}
function renderSaVizRuntime(sc, q, dh) {
  const el = $('#sa-viz-runtime');
  if (!el) return;
  sc = sc || {}; q = q || {}; dh = dh || {};
  const stats = q.stats || {};
  const worker = q.worker || {};
  const rpc = dh.rpc || {};
  const circuit = dh.circuit || {};
  const kv = _vizRows([
    ['执行模式', (sc.mode || '-') + ' · ' + (sc.dsh_takeover_super ? 'DSH 接管' : '本地 SA')],
    ['Goal Phase', sc.goal_phase || '-'],
    ['Workers', (sc.workers_alive || 0) + ' / ' + (sc.workers_slots || 0)],
    ['队列', 'queued ' + (sc.queued || 0) + ' · ' + Object.keys(stats).slice(0, 4)
      .map(function (k) { return k + ' ' + stats[k]; }).join(' · ')],
    ['DSH', (dh.state || '-') + ' · rpc ' + (rpc.ok ? 'OK ' + (rpc.ms || 0) + 'ms' : '异常')],
    ['DSH 熔断', circuit.open ? 'OPEN' : '关闭'],
    ['DSH 会话', ((dh.session || {}).id || '-').slice(0, 24)],
    ['Worker 状态', worker.status || worker.state || '-'],
    ['版本', sc.version || '-'],
  ]);
  const tasks = (q.tasks || []).slice(-5).reverse();
  const taskHtml = tasks.length ? tasks.map(function (x) {
    const s = String(x.status || '');
    return '<div class="sa-viz-row"><span class="sa-chip '
      + (s === 'done' ? 'done' : (s === 'failed' ? 'failed' : 'running'))
      + '">' + _vEsc(s) + '</span><span class="grow">'
      + _vEsc((x.task || x.id || '').slice(0, 90)) + '</span>'
      + '<span class="muted">' + _vEsc(x.id || '') + '</span></div>';
  }).join('') : '<div class="sa-viz-empty">暂无队列任务</div>';
  el.innerHTML = '<div class="sa-viz-kv">' + kv + '</div>'
    + '<div class="sa-viz-sub">最近队列任务</div>' + taskHtml;
}
async function loadSaVizRuntime(force) {
  const el = $('#sa-viz-runtime');
  if (!el) return;
  if (!force && Date.now() - saVizRuntimeAt < 4000) return;
  if (saVizRuntimeBusy) return;
  saVizRuntimeBusy = true;
  try {
    const [sc, mi, q, dh] = await Promise.all([
      _vizTimeout(api('/api/agent/self_check'), 8000),
      _vizTimeout(api('/api/agent/mission'), 6000),
      _vizTimeout(api('/api/agent/queue?limit=8'), 5000),
      _vizTimeout(api('/api/dsh/health'), 3000),
    ]);
    const prev = saVizRuntimeData || {};
    saVizRuntimeData = {
      sc: sc || prev.sc, mi: mi || prev.mi,
      q: q || prev.q, dh: dh || prev.dh,
    };
    renderSaVizSaKpis();
    renderSaVizTopology(saVizRuntimeData.sc, saVizRuntimeData.mi,
                        saVizRuntimeData.dh);
    renderSaVizRadar();
    renderSaVizMission(saVizRuntimeData.mi);
    renderSaVizRuntime(saVizRuntimeData.sc, saVizRuntimeData.q,
                       saVizRuntimeData.dh);
    saVizRuntimeAt = Date.now();
    saveSaVizCache();
    loadSaVizAnalytics(false);
  } finally {
    saVizRuntimeBusy = false;
  }
}
function _vizTrend(rows, field, label) {
  const data = (rows || []).slice(-14);
  if (!data.length) return '<div class="sa-viz-empty">暂无趋势</div>';
  const mx = Math.max.apply(null, data.map(function (x) {
    return Math.abs(Number(x[field] || 0));
  }).concat([1]));
  return '<div class="sa-viz-trend"><div class="sa-viz-trend-head"><span>'
    + _vEsc(label) + '</span><span>' + _vEsc(data[data.length - 1][field] || 0)
    + '</span></div><div class="sa-viz-trend-bars">'
    + data.map(function (x) {
      const v = Math.abs(Number(x[field] || 0));
      const h = Math.max(3, Math.round(v / mx * 100));
      return '<i style="height:' + h + '%" title="' + _vEsc(x.day || '')
        + '：' + _vEsc(v) + '"></i>';
    }).join('') + '</div></div>';
}
function renderSaVizHealth(st) {
  const el = $('#sa-viz-health');
  if (!el) return;
  st = st || {};
  if (!st.ok && !st.runs && st.runs !== 0) {
    el.innerHTML = '<div class="sa-viz-empty">运行统计数据暂不可用</div>';
    return;
  }
  const score = Number(st.health_score || 0);
  const label = String(st.health_label || 'unknown');
  const cls = label === 'ok' ? 'ok' : (label === 'watch' ? 'watch' : 'risk');
  const pct = function (v) { return (Math.max(0, Math.min(1, Number(v || 0))) * 100).toFixed(1); };
  el.innerHTML = '<div class="sa-viz-health-top">'
    + '<div class="sa-viz-score ' + cls + '">' + _vEsc(score)
    + '<small>健康分 · ' + _vEsc(label) + '</small></div>'
    + '<div class="sa-viz-kv" style="flex:1;min-width:260px">'
    + _vizRows([
      ['运行次数', st.runs || 0],
      ['完成率', pct(st.done_rate) + '%'],
      ['阻塞率', pct(st.blocked_rate) + '%'],
      ['错误率', pct(st.error_rate) + '%'],
      ['缓存命中', pct(st.cache_rate) + '%'],
      ['修复成功率', pct(st.repair_success_rate) + '%'],
      ['Token / 调用', (st.avg_tokens || 0) + ' / ' + (st.avg_calls || 0)],
      ['成本', '¥ ' + (st.cost_cny || 0)],
    ]) + '</div></div>'
    + '<div class="sa-viz-bar-label"><span>完成 / 阻塞 / 错误</span><span class="muted">'
    + _vEsc(pct(st.done_rate)) + '% / ' + _vEsc(pct(st.blocked_rate))
    + '% / ' + _vEsc(pct(st.error_rate)) + '%</span></div>'
    + '<div class="sa-viz-bar">' + _vBar([
      ['完成', Number(st.done || 0), 'ok'],
      ['阻塞', Number(st.blocked || 0), 'part'],
      ['错误', Math.max(0, Number(st.runs || 0) - Number(st.done || 0)
        - Number(st.blocked || 0)), 'warn'],
    ], '运行质量') + '</div>'
    + '<div class="sa-viz-trends">'
    + _vizTrend(st.cost_trend, 'cost_cny', '成本趋势')
    + _vizTrend(st.cache_trend, 'rate', '缓存趋势')
    + _vizTrend(st.review_trend, 'review_repairs', '修复趋势')
    + '</div>';
}
function renderSaVizHistory(mi) {
  const el = $('#sa-viz-history');
  if (!el) return;
  const rows = (mi && mi.missions) || [];
  if (!rows.length) {
    el.innerHTML = '<div class="sa-viz-empty">暂无使命历史</div>';
    return;
  }
  el.innerHTML = rows.slice(0, 8).map(function (x) {
    const s = String(x.status || '-');
    const gr = x.goal_rounds || {};
    const cls = s === 'done' ? 'done' : (s === 'blocked' ? 'failed'
      : (s === 'running' ? 'running' : 'paused'));
    return '<div class="sa-viz-row"><span class="sa-chip ' + cls + '">'
      + _vEsc(s) + '</span><span class="grow">' + _vEsc(x.goal || x.mission_id || '')
      + '</span><span class="muted">' + _vEsc((x.step || 0) + '/'
        + (x.budget_steps || '-')) + '</span><span class="muted">R '
      + _vEsc((gr.rounds_started || 0) + '/' + (gr.max_goal_rounds || '-'))
      + '</span></div>';
  }).join('');
}
function saVizKpiCard(label, value, unit, cls, jump) {
  const jumpAttr = jump ? (' data-jump="' + _vEsc(jump)
    + '" tabindex="0" role="button" title="查看 '
    + _vEsc(label) + ' 相关视图"') : '';
  return '<div class="sa-viz-kpi ' + (cls || '') + '"' + jumpAttr
    + '><b>' + _vEsc(value) + '</b><span>' + _vEsc(label)
    + (unit ? ' · ' + _vEsc(unit) : '') + '</span></div>';
}
function renderSaVizSaKpis() {
  const el = $('#sa-viz-kpis');
  if (!el) return;
  const core = saVizCoreData || {};
  const st = saVizAnalyticsData || {};
  const gm = saVizGlobalData || {};
  const dash = gm.dash || {};
  const cost = gm.cost || {};
  const sc = (saVizRuntimeData || {}).sc || {};
  const jobs = core.jobs || [];
  const running = jobs.filter(function (x) {
    return x.status === 'running' || x.status === 'pending';
  }).length;
  const pct = function (v) { return (Number(v || 0) * 100).toFixed(0) + '%'; };
  const counts = dash.counts || {};
  const cards = [
    ['运行次数', st.runs || 0, '', ''],
    ['完成率', st.done_rate !== undefined ? pct(st.done_rate) : '—', '', ''],
    ['健康分', st.health_score !== undefined ? st.health_score : '—',
      st.health_label || '', ''],
    ['今日调用', cost.calls || 0, '', 'quality'],
    ['今日 Tokens', cost.total_tokens || 0, '', 'quality'],
    ['今日成本', '¥ ' + ((cost.current || {}).estimated_cost || 0), '', 'quality'],
    ['产物文件', counts.total_files || 0, '', 'resources'],
    ['存储', (counts.total_mb || 0) + ' MB', '', 'resources'],
    ['会话总数', saVizSessionsTotal || 0, '', 'resources'],
    ['后台任务', (core.jobsBox || {}).total || jobs.length, '', 'exec'],
    ['运行中', running, '', 'exec'],
    ['待批审批', (core.approval || {}).pending || 0, '', 'quality'],
    ['技能', sc.skills || 0, '', 'resources'],
  ];
  el.innerHTML = cards.map(function (x) {
    return saVizKpiCard(x[0], x[1], x[2], '', x[3]);
  }).join('');
}
function saVizRadarScores() {
  const core = saVizCoreData || {};
  const st = saVizAnalyticsData || {};
  const gm = saVizGlobalData || {};
  const rt = saVizRuntimeData || {};
  const gov = saVizGovernanceData || {};
  const del = saVizDeliveryData || {};
  const dash = gm.dash || {};
  const cost = gm.cost || {};
  const counts = dash.counts || {};
  const feats = core.features || {};
  const mi = (rt.mi && rt.mi.state) || {};
  const status = String(mi.status || '');
  const mission = status === 'done' ? 100
    : (status === 'blocked' ? 40 : (status === 'running' ? 85 : 60));
  const resources = Math.min(100,
    (Number(counts.total_files || 0) / 20)
    + Number((rt.sc || {}).skills || 0) * 2
    + Number(saVizSessionsTotal || 0) / 300);
  const costScore = Math.max(0, Math.min(100,
    100 - Number((cost.current || {}).estimated_cost || 0) * 5));
  const outRows = (gov.outbox && gov.outbox.outbox) || [];
  const delivered = outRows.filter(function (x) {
    return x.status === 'delivered' || x.status === 'done';
  }).length;
  const delivery = outRows.length ? (delivered / outRows.length * 100) : 70;
  const sch = gov.schedule || {};
  const schedule = sch.n ? Math.min(100,
    Number(sch.unique_outcomes || 0) / Number(sch.n || 1) * 100) : 50;
  const totalFeat = Number(feats.implemented || 0) + Number(feats.partial || 0)
    + Number(feats.planned || 0);
  const capability = totalFeat ? Number(feats.implemented || 0) / totalFeat * 100 : 50;
  const exec = Math.min(100, Number(st.done_rate || 0) * 100);
  const quality = Math.min(100, Number(st.health_score || 0));
  return [
    ['执行', exec], ['质量', quality], ['使命', mission],
    ['资源', resources], ['成本', costScore], ['交付', delivery],
    ['调度', schedule], ['能力', capability],
  ];
}
function renderSaVizRadar() {
  const el = $('#sa-viz-radar');
  if (!el) return;
  const scores = saVizRadarScores();
  saVizRadarScoresData = scores;
  const n = scores.length;
  const cx = 120, cy = 120, R = 80;
  const pt = function (i, r) {
    const a = -Math.PI / 2 + i * 2 * Math.PI / n;
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
  };
  const poly = function (r) {
    return scores.map(function (_, i) { return pt(i, r).map(function (v) {
      return v.toFixed(1); }).join(','); }).join(' ');
  };
  const scorePoly = scores.map(function (x, i) {
    return pt(i, R * Math.max(0, Math.min(100, x[1])) / 100).map(function (v) {
      return v.toFixed(1); }).join(',');
  }).join(' ');
  const grid = [25, 50, 75, 100].map(function (level) {
    return '<polygon points="' + poly(R * level / 100) + '" fill="none" stroke="rgba(140,170,200,.20)" stroke-width="1"/>';
  }).join('');
  const axes = scores.map(function (x, i) {
    const p = pt(i, R);
    const l = pt(i, R + 16);
    const jumpMap = {执行: 'exec', 质量: 'quality', 使命: 'exec',
      资源: 'resources', 成本: 'quality', 交付: 'resources',
      调度: 'quality', 能力: 'resources'};
    const jump = jumpMap[x[0]] || '';
    return '<line x1="' + cx + '" y1="' + cy + '" x2="' + p[0].toFixed(1)
      + '" y2="' + p[1].toFixed(1) + '" stroke="rgba(140,170,200,.16)"/>'
      + '<g data-jump="' + _vEsc(jump) + '" class="sa-viz-radar-jump" '
      + 'tabindex="0" role="button"><text x="' + l[0].toFixed(1) + '" y="'
      + l[1].toFixed(1) + '" fill="#9fb2c8" font-size="10" text-anchor="middle" '
      + 'dominant-baseline="middle">' + _vEsc(x[0]) + '</text></g>';
  }).join('');
  const dots = scores.map(function (x, i) {
    const p = pt(i, R * Math.max(0, Math.min(100, x[1])) / 100);
    return '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1)
      + '" r="2.4" fill="#7CD9A0"><title>' + _vEsc(x[0]) + '：'
      + _vEsc(Math.round(x[1])) + '</title></circle>';
  }).join('');
  const legend = scores.map(function (x) {
    return '<div class="row"><span>' + _vEsc(x[0]) + '</span><span>'
      + _vEsc(Math.round(x[1])) + '</span></div>';
  }).join('');
  el.innerHTML = '<svg viewBox="0 0 240 240" role="img" aria-label="SA 全局健康雷达">'
    + grid + axes
    + '<polygon points="' + scorePoly
    + '" fill="rgba(124,217,160,.18)" stroke="#7CD9A0" stroke-width="1.6"/>'
    + dots + '</svg><div class="sa-viz-radar-legend">' + legend + '</div>';
}
function switchSaVizTab(name) {
  const page = $('#sa-viz');
  if (!page) return;
  const tab = String(name || 'overview');
  try { localStorage.setItem('sa_viz_tab', tab); } catch (_) {}
  page.querySelectorAll('.sa-viz-tabs .pill').forEach(function (b) {
    const on = b.dataset.saVizTab === tab;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.setAttribute('tabindex', on ? '0' : '-1');
  });
  page.querySelectorAll('.sa-sec[data-viz-group]').forEach(function (s) {
    const hidden = s.dataset.vizGroup !== tab;
    s.classList.toggle('sa-viz-group-hidden', hidden);
    s.setAttribute('aria-hidden', hidden ? 'true' : 'false');
  });
  if (tab === 'overview') scheduleSaVizGlobal(false);
  if (tab === 'quality') {
    loadSaVizGovernance(false); loadSaVizLearning(false);
    if (!(saVizGlobalData || {}).dash
        || !((saVizGlobalData || {}).dash || {}).real_evidence) {
      loadSaVizGlobal(true);
    } else renderSaVizEvidence(saVizGlobalData.dash);
  }
  if (tab === 'resources') loadSaVizDelivery(false);
}
function renderSaVizEvidence(dash) {
  const el = $('#sa-viz-evidence');
  if (!el) return;
  dash = dash || {};
  const re = (dash.real_evidence || {}).arms || {};
  const fid = dash.fidelity || {};
  const intent = fid.intent || {};
  const trace = fid.trace || {};
  const claims = fid.claims || {};
  const gate = fid.gate || {};
  const par = ((dash.capability_pareto || {}).points) || {};
  const arms = Object.keys(re);
  const parms = Object.keys(par);
  if (!arms.length && !parms.length && !intent.n && !gate.pass) {
    el.innerHTML = '<div class="sa-viz-empty">证据/保真度数据暂不可用</div>';
    return;
  }
  const cards = [
    ['真实证据臂', arms.length, ''],
    ['意图保真', (intent.pass || 0) + '/' + (intent.n || 0), ''],
    ['轨迹样本', trace.n || 0, ''],
    ['硬失败', trace.hard_failures || 0, ''],
    ['证据门', (gate.ok ? 'OK' : 'FAIL') + ' ' + (gate.pass || 0)
      + '/' + ((gate.pass || 0) + (gate.fail || 0)), ''],
    ['声明机制', claims.mechanism || 0, ''],
    ['推测声明', claims.speculative || 0, ''],
    ['Pareto 臂', parms.length, ''],
  ];
  const armRows = arms.map(function (k) {
    const a = re[k] || {};
    const q = Math.max(0, Math.min(100, Number(a.median || a.mean || 0) * 100));
    return '<div class="sa-viz-row"><span class="sa-chip idle">' + _vEsc(k)
      + '</span><span class="grow">质量 ' + _vEsc((Number(a.mean || 0)).toFixed(3))
      + ' · ready ' + _vEsc(((Number(a.ready_rate || 0)) * 100).toFixed(0))
      + '% · ' + _vEsc(a.n || 0) + ' 次</span>'
      + '<span class="sa-viz-mini"><i style="width:' + q.toFixed(1)
      + '%"></i></span></div>';
  }).join('');
  const parRows = parms.map(function (k) {
    const p = par[k] || {};
    return '<div class="sa-viz-row"><span class="sa-chip running">' + _vEsc(k)
      + '</span><span class="grow">quality '
      + _vEsc(Number(p.quality_mean || 0).toFixed(3)) + ' · tokens '
      + _vEsc(Math.round(Number(p.tokens_mean || 0))) + ' · wall '
      + _vEsc(Math.round(Number(p.wall_mean_s || 0))) + 's</span></div>';
  }).join('');
  el.innerHTML = '<div class="sa-viz-kpis">'
    + cards.map(function (x) { return saVizKpiCard(x[0], x[1], x[2]); }).join('')
    + '</div><div class="sa-viz-sub">真实 App 证据（median / ready / n）</div>'
    + (armRows || '<div class="sa-viz-empty">暂无真实证据臂</div>')
    + '<div class="sa-viz-sub">能力 Pareto（云 / 混合 / 本地）</div>'
    + (parRows || '<div class="sa-viz-empty">暂无 Pareto 数据</div>');
}
function scheduleSaVizGlobal(force) {
  const page = $('#sa-viz');
  if (!page) return;
  const active = page.querySelector('.sa-viz-tabs .pill.on');
  if (!active || active.getAttribute('data-sa-viz-tab') !== 'overview') return;
  clearTimeout(saVizGlobalTimer);
  saVizGlobalTimer = setTimeout(function () {
    try { loadSaVizGlobal(force); } catch (_) {}
  }, 2600);
}
async function loadSaVizGlobal(force) {
  const el = $('#sa-viz-global');
  if (!el) return;
  if (!force && Date.now() - saVizGlobalAt < 8000) return;
  if (saVizGlobalBusy) return;
  saVizGlobalBusy = true;
  try {
    const [dash, cost, sess] = await Promise.all([
      _vizTimeout(api('/api/dashboard'), 10000),
      _vizTimeout(api('/api/llm/cost_dashboard'), 6000),
      _vizTimeout(api('/api/super_agent/sessions/query?limit=1'), 4000),
    ]);
    if (!dash) {
      saVizGlobalAt = 0;
      return;
    }
    saVizGlobalData = {dash: dash || {}, cost: cost || {}};
    saVizSessionsTotal = Number((sess && sess.total) || 0);
    renderSaVizSaKpis();
    renderSaVizRadar();
    renderSaVizEvidence(saVizGlobalData.dash);
    const c = (dash && dash.counts) || {};
    const p = (dash && dash.packed) || {};
    const stop = (dash && dash.stop) || {};
    const cu = (cost && cost.current) || {};
    const cards = [
      ['产物文件', (c.total_files || 0), ''],
      ['占用空间', (c.total_mb || 0), 'MB'],
      ['今日 / 7日 / 30日', (c.d7 || 0) + ' / ' + (c.d30 || 0), ''],
      ['打包调用', (p.calls || 0), ''],
      ['打包 Tokens', (p.tokens || 0), ''],
      ['覆盖产物', (p.covered || 0), ''],
      ['停止分布', (stop.known || 0) + ' / ' + (stop.shallow || 0)
        + ' / ' + (stop.natural || 0), ''],
      ['DSH 会话', ((dash || {}).dsh_sessions || []).length, ''],
      ['今日调用', (cost.calls || 0), ''],
      ['今日 Tokens', (cost.total_tokens || 0), ''],
      ['缓存命中', ((Number(cu.cache_hit_rate || 0)) * 100).toFixed(1), '%'],
      ['今日成本', '¥ ' + (cu.estimated_cost || 0), ''],
    ];
    const recent = ((dash || {}).history || []).slice(0, 5);
    el.innerHTML = '<div class="sa-viz-kpis">'
      + cards.map(function (x) { return saVizKpiCard(x[0], x[1], x[2]); }).join('')
      + '</div><div class="sa-viz-kv">'
      + _vizRows([
        ['模型调用', (cost.models ? Object.keys(cost.models).map(function (k) {
          return k + ' ' + cost.models[k]; }).join(' · ') : '-')],
        ['预算', JSON.stringify(cost.budget || {})],
        ['余额', JSON.stringify(cost.balance || {})],
        ['最近停止', recent.map(function (x) {
          return (x.status || '') + ' ' + String(x.id || '').slice(0, 12);
        }).join(' · ') || '-'],
      ]) + '</div>'
      + recent.slice(0, 5).map(function (x) {
        const st = String(x.status || '');
        return '<div class="sa-viz-row"><span class="sa-chip '
          + (st === 'done' ? 'done' : (st === 'interrupted' ? 'paused' : 'failed'))
          + '">' + _vEsc(st) + '</span><span class="grow">'
          + _vEsc(String(x.question || '').slice(0, 90)) + '</span>'
          + '<span class="muted">' + _vEsc((x.duration_sec || 0) + 's')
          + '</span></div>';
      }).join('');
    saVizGlobalAt = Date.now();
  } catch (_) {
    el.innerHTML = '<div class="sa-viz-empty">SA 全局指标读取失败</div>';
  } finally {
    saVizGlobalBusy = false;
  }
}
async function loadSaVizGovernance(force) {
  const el = $('#sa-viz-governance');
  if (!el) return;
  if (!force && Date.now() - saVizGovernanceAt < 10000) return;
  if (saVizGovernanceBusy) return;
  saVizGovernanceBusy = true;
  try {
    const [sch, ext, sig, outbox, props] = await Promise.all([
      _vizTimeout(api('/api/schedule/v2'), 6000),
      _vizTimeout(api('/api/external/validation'), 6000),
      _vizTimeout(api('/api/signoff/pending'), 4000),
      _vizTimeout(api('/api/super_agent/outbox?limit=20'), 5000),
      _vizTimeout(api('/api/agent/proposals'), 4000),
    ]);
    const val = (ext && ext.validation) || {};
    const rows = val.rows || [];
    saVizGovernanceData = {schedule: sch || {}, external: ext || {},
                           signoff: sig || {}, outbox: outbox || {},
                           proposals: props || {}};
    renderSaVizRadar();
    const pass = rows.filter(function (x) { return x.status === 'pass'; }).length;
    const partial = rows.filter(function (x) { return x.status === 'partial'; }).length;
    const out = ((outbox && outbox.outbox) || []);
    const outPending = out.filter(function (x) { return x.status === 'pending'; }).length;
    const outDone = out.filter(function (x) {
      return x.status === 'delivered' || x.status === 'done'; }).length;
    const propRows = (props && props.proposals) || [];
    const cards = [
      ['调度记录', (sch && sch.n) || 0, ''],
      ['唯一结果', (sch && sch.unique_outcomes) || 0, ''],
      ['外部验证', val.n || rows.length, ''],
      ['验证通过 / 部分', pass + ' / ' + partial, ''],
      ['签署待处理', ((sig || {}).pending || []).length, ''],
      ['签署完成', ((sig || {}).signed || []).length, ''],
      ['投递待处理', outPending, ''],
      ['投递完成', outDone, ''],
      ['修复提案', (props && props.n) || propRows.length, ''],
    ];
    el.innerHTML = '<div class="sa-viz-kpis">'
      + cards.map(function (x) { return saVizKpiCard(x[0], x[1], x[2]); }).join('')
      + '</div><div class="sa-viz-kv">'
      + _vizRows([
        ['调度类型', Object.keys((sch || {}).by_kind || {}).slice(0, 5)
          .map(function (k) { return k + ' ' + sch.by_kind[k]; }).join(' · ') || '-'],
        ['调度层', Object.keys((sch || {}).by_layer || {}).slice(0, 5).join(' · ') || '-'],
        ['验证权威', (val.authority_order || []).join(' > ') || '-'],
        ['提案状态', propRows.slice(0, 5).map(function (x) {
          return x.status || ''; }).join(' · ') || '-'],
      ]) + '</div>';
    saVizGovernanceAt = Date.now();
  } catch (_) {
    el.innerHTML = '<div class="sa-viz-empty">治理数据读取失败</div>';
  } finally {
    saVizGovernanceBusy = false;
  }
}
async function loadSaVizLearning(force) {
  const el = $('#sa-viz-learning');
  if (!el) return;
  if (!force && Date.now() - saVizLearningAt < 10000) return;
  if (saVizLearningBusy) return;
  saVizLearningBusy = true;
  try {
    const [fb, skills, kn] = await Promise.all([
      _vizTimeout(api('/api/sa/feedback?limit=20'), 5000),
      _vizTimeout(api('/api/agent/skills'), 4000),
      _vizTimeout(api('/api/agent/knowledge?limit=200'), 6000),
    ]);
    const stats = (fb && fb.stats) || {};
    const cats = stats.categories || {};
    const items = (fb && fb.items) || [];
    const cards = [
      ['反馈回合', stats.episodes || 0, ''],
      ['状态', stats.states || 0, ''],
      ['语义模式', stats.semantic_patterns || 0, ''],
      ['人工反馈', stats.human_feedback || 0, ''],
      ['后端', stats.backends || 0, ''],
      ['技能', ((skills && skills.skills) || []).length, ''],
      ['知识条目', ((kn && kn.items) || []).length, '最近200'],
      ['分类合计', Object.keys(cats).reduce(function (a, k) {
        return a + Number(cats[k] || 0); }, 0), ''],
    ];
    el.innerHTML = '<div class="sa-viz-kpis">'
      + cards.map(function (x) { return saVizKpiCard(x[0], x[1], x[2]); }).join('')
      + '</div><div class="sa-viz-kv">'
      + _vizRows([
        ['EML', stats.eml_enabled ? '启用' : '关闭'],
        ['方法', stats.method || '-'],
        ['分类', Object.keys(cats).map(function (k) {
          return k + ' ' + cats[k]; }).join(' · ') || '-'],
        ['知识样本', items.length ? '有反馈记录' : '无'],
      ]) + '</div>'
      + (items.length ? '<div class="sa-viz-sub">最近反馈</div>'
        + items.slice(0, 6).map(function (x) {
          const q = Number(x.quality || 0);
          const ok = x.ok !== false;
          return '<div class="sa-viz-row"><span class="sa-chip '
            + (ok ? 'done' : 'failed') + '">'
            + _vEsc((x.mode || x.task_class || 'run')) + '</span>'
            + '<span class="grow">' + _vEsc(String(x.summary || x.task || '').slice(0, 90))
            + '</span><span class="muted">q ' + _vEsc(q.toFixed(2))
            + ' · ' + _vEsc((x.backend || '')) + '</span></div>';
        }).join('') : '<div class="sa-viz-empty">暂无 SA 反馈记录</div>');
    saVizLearningAt = Date.now();
  } catch (_) {
    el.innerHTML = '<div class="sa-viz-empty">SA 反馈数据读取失败</div>';
  } finally {
    saVizLearningBusy = false;
  }
}
async function loadSaVizDelivery(force) {
  const el = $('#sa-viz-delivery');
  if (!el) return;
  if (!force && Date.now() - saVizDeliveryAt < 10000) return;
  if (saVizDeliveryBusy) return;
  saVizDeliveryBusy = true;
  try {
    const [outbox, dash] = await Promise.all([
      _vizTimeout(api('/api/super_agent/outbox?limit=20'), 5000),
      _vizTimeout(api('/api/dashboard'), 5000),
    ]);
    const rows = ((outbox && outbox.outbox) || []);
    saVizDeliveryData = {outbox: outbox || {}};
    renderSaVizRadar();
    const by = {};
    rows.forEach(function (x) { by[x.status || 'unknown'] = (by[x.status || 'unknown'] || 0) + 1; });
    const counts = (dash && dash.counts) || {};
    el.innerHTML = '<div class="sa-viz-kpis">'
      + [['投递记录', rows.length, ''], ['待处理', by.pending || 0, ''],
         ['已完成', by.delivered || by.done || 0, ''],
         ['主产物', counts.main || 0, ''], ['分层产物', counts.layer || 0, '']]
        .map(function (x) { return saVizKpiCard(x[0], x[1], x[2]); }).join('')
      + '</div>'
      + (rows.length ? rows.slice(0, 8).map(function (x) {
        const s = String(x.status || '');
        return '<div class="sa-viz-row"><span class="sa-chip '
          + (s === 'delivered' || s === 'done' ? 'done'
            : (s === 'pending' ? 'paused' : 'failed')) + '">' + _vEsc(s)
          + '</span><span class="grow">' + _vEsc((x.channel || 'app') + ' · '
            + (x.kind || '')) + '</span><span class="muted">'
          + _vEsc(x.ticket_id || '') + '</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无外部投递记录</div>');
    saVizDeliveryAt = Date.now();
  } catch (_) {
    el.innerHTML = '<div class="sa-viz-empty">交付数据读取失败</div>';
  } finally {
    saVizDeliveryBusy = false;
  }
}
async function loadSaVizAnalytics(force) {
  const el = $('#sa-viz-health');
  if (!el) return;
  if (!force && Date.now() - saVizAnalyticsAt < 5000) return;
  if (saVizAnalyticsBusy) return;
  saVizAnalyticsBusy = true;
  try {
    const [st, mi] = await Promise.all([
      _vizTimeout(api('/api/agent/stats'), 8000),
      (saVizRuntimeData.mi ? Promise.resolve(saVizRuntimeData.mi)
        : _vizTimeout(api('/api/agent/mission'), 5000)),
    ]);
    if (st) {
      saVizAnalyticsData = st;
      renderSaVizHealth(saVizAnalyticsData);
      renderSaVizHistory((mi && mi.missions) ? mi : saVizRuntimeData.mi);
      renderSaVizSaKpis();
      renderSaVizRadar();
      saVizAnalyticsAt = Date.now();
      saveSaVizCache();
    } else {
      saVizAnalyticsAt = 0;
    }
  } catch (_) {
    saVizAnalyticsAt = 0;
  } finally {
    saVizAnalyticsBusy = false;
  }
}
function loadSaVizCapDetail(id) {
  const x = saVizReuseCache[String(id)] || {};
  if (!x.id) {
    showSaVizDetail('能力不存在：' + id, '复用能力详情');
    return;
  }
  const lines = [
    '能力：' + (x.title || x.id),
    'ID：' + x.id,
    '阶段/状态：' + (x.phase || '-') + ' · ' + (x.status || '-'),
    'DSH 包：' + ((x.dsh_packages || []).join(', ') || '-'),
    'SA 落点：' + ((x.sa_target || []).join(', ') || '-'),
    '已落地：' + ((x.landed || []).join('\n  ') || '-'),
    '复用点：' + (x.reuse || '-'),
    '风险/边界：' + (x.risk || '-'),
  ];
  showSaVizDetail(lines.join('\n'), '复用能力详情');
}
function _vEsc(v) {
  return String(v == null ? '' : v).replace(/[&<>"]/g, function (c) {
    return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
  });
}
function _vBar(parts, label) {
  const total = parts.reduce(function (a, x) { return a + Math.max(0, Number(x[1]) || 0); }, 0);
  if (!total) return '<div class="sa-viz-empty" role="status">暂无数据</div>';
  return parts.map(function (x) {
    const w = Math.max(0, Number(x[1]) || 0) / total * 100;
    return w > 0 ? '<span class="sa-viz-seg ' + x[2] + '" style="width:'
      + w.toFixed(2) + '%" title="' + _vEsc(label + ' ' + x[0] + '：' + x[1])
      + '" aria-label="' + _vEsc(label + ' ' + x[0] + '：' + x[1]) + '"></span>' : '';
  }).join('');
}
async function loadSaVizJobDetail(jid) {
  showSaVizDetail('读取任务详情…', '任务详情');
  try {
    const d = await api('/api/super_agent/jobs?job_id='
      + encodeURIComponent(jid));
    const j = (d && d.job) || {};
    if (!j.id) {
      showSaVizDetail('任务不存在：' + jid, '任务详情');
      return;
    }
    const fmt = function (v) {
      const n = Number(v || 0);
      return n > 0 ? new Date(n * 1000).toLocaleString() : '-';
    };
    const meta = j.meta && typeof j.meta === 'object'
      ? JSON.stringify(j.meta, null, 1) : String(j.meta || '');
    const lines = [
      'ID：' + j.id,
      '类型：' + (j.kind || 'job') + ' · 状态：' + (j.status || ''),
      'Owner：' + (j.owner || '-'),
      '标题：' + (j.title || '-'),
      '创建：' + fmt(j.created_at) + ' · 更新：' + fmt(j.updated_at),
      '结束：' + fmt(j.finished_at),
      meta ? ('Meta：' + meta) : '',
      j.result ? ('结果：' + String(j.result)) : '',
      j.error ? ('错误：' + String(j.error)) : '',
    ].filter(Boolean);
    showSaVizDetail(lines.join('\n'), '任务详情');
  } catch (e) {
    showSaVizDetail('任务详情读取失败：' + (e.message || e), '任务详情');
  }
}
function loadSaVizPlanDetail(mid) {
  const x = saVizPlansCache[String(mid)] || {};
  if (!x.mission_id) {
    showSaVizDetail('计划不存在：' + mid, '计划详情');
    return;
  }
  const g = x.goal_rounds || {};
  const lines = [
    '使命：' + (x.mission_id || '-'),
    '目标：' + (x.goal || '-'),
    '计划状态：' + (x.plan_status || 'pending'),
    '执行状态：' + (x.status || '-'),
    '子任务：' + (x.plan_child || '-'),
    g.max_goal_rounds ? ('轮次：' + (g.rounds_started || 0) + '/'
      + g.max_goal_rounds + ' · phase=' + (g.phase || '-')) : '',
    '计划内容：', String(x.plan_output || '（空）').slice(0, 3000),
  ].filter(Boolean);
  showSaVizDetail(lines.join('\n'), '计划详情');
}
function loadSaVizWorkflowDetail(jid) {
  const x = saVizWfCache[String(jid)] || {};
  if (!x.job_id) {
    showSaVizDetail('工作流记录不存在：' + jid, '工作流详情');
    return;
  }
  const lines = [
    'Job：' + x.job_id,
    '状态：' + (x.status || '-'),
    '完成项：' + (x.count || 0),
    '错误：' + (x.error || '-'),
  ];
  showSaVizDetail(lines.join('\n'), '工作流详情');
}
function loadSaVizTeamDetail(tid) {
  const x = saVizTeamCache[String(tid)] || {};
  if (!x.title && !x.id) {
    showSaVizDetail('任务不存在：' + tid, '团队任务详情');
    return;
  }
  const lines = [
    '任务：' + (x.id || '-'),
    '标题：' + (x.title || '-'),
    '状态：' + (x.status || '-'),
    'Owner：' + (x.owner || '-'),
    '依赖：' + ((x.blocked_by || []).join(', ') || '无'),
    '结果：' + (x.result || '-'),
    '错误：' + (x.error || '-'),
  ];
  showSaVizDetail(lines.join('\n'), '团队任务详情');
}
function loadSaVizApprovalDetail(key) {
  const x = saVizApprovalCache[String(key)] || {};
  if (!x.status && !x.command && !x.goal_title) {
    showSaVizDetail('审批记录不存在：' + key, '审批详情');
    return;
  }
  const fmt = function (v) {
    const n = Number(v || 0);
    return n > 0 ? new Date(n * 1000).toLocaleString() : '-';
  };
  const lines = [
    '目标：' + (x.goal_id || '-') + ' · ' + (x.goal_title || '-'),
    '状态：' + (x.status || '-'),
    '风险：' + (x.risk || '-'),
    '工具/匹配：' + ((x.matches || []).join(', ') || '-'),
    '命令：' + (x.command || '-'),
    '创建：' + fmt(x.created),
    '决定：' + (x.decided_by || '-') + ' · ' + fmt(x.decided_at),
    '理由：' + (x.reason || x.decision_reason || '-'),
  ];
  showSaVizDetail(lines.join('\n'), '审批详情');
}
function toggleSaViz(show) {
  try { openSheet('sa-viz'); } catch (_) {}
}
async function loadSaViz(force) {
  const page = document.querySelector('#sa-viz');
  if (!page || !page.classList.contains('active')) return;
  if (document.hidden) { setSaVizStatus('后台暂停'); return; }
  if (!window.__saVizTabBound) {
    window.__saVizTabBound = true;
    const tabs = Array.prototype.slice.call(
      page.querySelectorAll('[data-sa-viz-tab]'));
    tabs.forEach(function (b, idx) {
      b.addEventListener('click', function () {
        switchSaVizTab(b.getAttribute('data-sa-viz-tab'));
      });
      b.addEventListener('keydown', function (e) {
        let target = null;
        if (e.key === 'ArrowRight') target = tabs[(idx + 1) % tabs.length];
        else if (e.key === 'ArrowLeft') target = tabs[(idx - 1 + tabs.length) % tabs.length];
        else if (e.key === 'Home') target = tabs[0];
        else if (e.key === 'End') target = tabs[tabs.length - 1];
        else if (e.key === 'Enter' || e.key === ' ') target = b;
        if (!target) return;
        e.preventDefault();
        target.focus();
        target.click();
      });
    });
    let _savedTab = 'overview';
    try { _savedTab = localStorage.getItem('sa_viz_tab') || 'overview'; } catch (_) {}
    if (['overview', 'exec', 'quality', 'resources'].indexOf(_savedTab) < 0) {
      _savedTab = 'overview';
    }
    switchSaVizTab(_savedTab);
  }
  if (!window.__saVizKpiJumpBound) {
    window.__saVizKpiJumpBound = true;
    const kpiBox = $('#sa-viz-kpis');
    if (kpiBox) {
      const goKpi = function (target) {
        const card = target && target.closest && target.closest('[data-jump]');
        if (!card || !kpiBox.contains(card)) return false;
        switchSaVizTab(card.getAttribute('data-jump'));
        return true;
      };
      kpiBox.addEventListener('click', function (e) { goKpi(e.target); });
      kpiBox.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        if (goKpi(e.target)) e.preventDefault();
      });
    }
    const radarBox = $('#sa-viz-radar');
    if (radarBox) {
      const goRadar = function (target) {
        const g = target && target.closest && target.closest('[data-jump]');
        if (!g || !String(g.getAttribute('data-jump'))) return false;
        switchSaVizTab(g.getAttribute('data-jump'));
        return true;
      };
      radarBox.addEventListener('click', function (e) { goRadar(e.target); });
      radarBox.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        if (goRadar(e.target)) e.preventDefault();
      });
    }
  }
  const _vizTab = page.querySelector('.sa-viz-tabs .pill.on');
  const _vizGroup = _vizTab ? _vizTab.getAttribute('data-sa-viz-tab') : 'overview';
  if (!window.__saVizHydrated) {
    window.__saVizHydrated = true;
    try { hydrateSaVizCache(); } catch (_) {}
  }
  if (!window.__saVizPrefs) {
    window.__saVizPrefs = true;
    try {
      saVizAutoRefresh = localStorage.getItem('sa_viz_auto') !== '0';
      saVizJobsFilter = localStorage.getItem('sa_viz_jobs_filter') || '';
    } catch (_) {}
    const _jf = $('#sa-viz-jobs-filter');
    if (_jf) _jf.value = saVizJobsFilter;
    updateSaVizAutoButton();
  }
  if (_vizGroup === 'overview') scheduleSaVizGlobal(force);
  else if (_vizGroup === 'quality') {
    loadSaVizGovernance(force); loadSaVizLearning(force);
    if (!(saVizGlobalData || {}).dash
        || !((saVizGlobalData || {}).dash || {}).real_evidence) {
      loadSaVizGlobal(true);
    } else renderSaVizEvidence(saVizGlobalData.dash);
  } else if (_vizGroup === 'resources') loadSaVizDelivery(force);
  if (!window.__saVizJobBound) {
    window.__saVizJobBound = true;
    const openRow = function (target) {
      if (!target || !target.closest) return false;
      const job = target.closest('[data-job-id]');
      if (job) { saVizDetailTrigger = job; loadSaVizJobDetail(job.getAttribute('data-job-id')); return true; }
      const plan = target.closest('[data-plan-id]');
      if (plan) { saVizDetailTrigger = plan; loadSaVizPlanDetail(plan.getAttribute('data-plan-id')); return true; }
      const wf = target.closest('[data-wf-id]');
      if (wf) { saVizDetailTrigger = wf; loadSaVizWorkflowDetail(wf.getAttribute('data-wf-id')); return true; }
      const team = target.closest('[data-team-id]');
      if (team) { saVizDetailTrigger = team; loadSaVizTeamDetail(team.getAttribute('data-team-id')); return true; }
      const ap = target.closest('[data-approval-id]');
      if (ap) { saVizDetailTrigger = ap; loadSaVizApprovalDetail(ap.getAttribute('data-approval-id')); return true; }
      const cap = target.closest('[data-cap-id]');
      if (cap) { saVizDetailTrigger = cap; loadSaVizCapDetail(cap.getAttribute('data-cap-id')); return true; }
      return false;
    };
    page.addEventListener('click', function (e) { openRow(e.target); });
    page.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { clearSaVizDetail(); return; }
      if (e.key !== 'Enter' && e.key !== ' ') return;
      if (openRow(e.target)) e.preventDefault();
    });
  }
  clearTimeout(saVizTimer);
  try {
    const r = await api('/api/super_agent/acceptance');
    if (!r || !r.ok) throw new Error((r && r.error) || 'acceptance_failed');
    window.__saVizLoads = (window.__saVizLoads || 0) + 1;
    let ah = {items: []};
    try { ah = await api('/api/super_agent/approvals/history?limit=6'); } catch (_) {}
    const tm = saVizTm;
    const d = r.dsh || {}, f = r.features || {}, jobsBox = r.jobs || {};
    const jobs = jobsBox.jobs || [];
    const plans = r.plans || [];
    const team = r.team_tasks || {};
    const wf = (r.workflow_jobs || {}).recent || [];
    const approval = r.approval || {};
    const running = jobs.filter(function (x) { return x.status === 'running' || x.status === 'pending'; }).length;
    const done = jobs.filter(function (x) { return x.status === 'done'; }).length;
    const failed = jobs.filter(function (x) { return x.status === 'failed' || x.status === 'stale'; }).length;
    const cancelled = jobs.filter(function (x) { return x.status === 'cancelled'; }).length;
    const plansPending = plans.filter(function (x) { return (x.plan_status || 'pending') === 'pending'; }).length;
    const ready = (team.ready || []).length;
    const vizHash = JSON.stringify({
      f: f, jobs: jobs.slice(0, 8), plans: plans.slice(0, 6),
      approval: approval, wf: wf.slice(0, 8), ready: team.ready || [],
      af: saVizApprovalFilter, jf: saVizJobsFilter,
      q: saVizSearch,
    });
    if (vizHash === saVizLastHash && !force) {
      const foot0 = $('#sa-viz-foot');
      if (foot0) {
        foot0.textContent = 'DSH ' + (d.dsh_version || '?')
          + ' · 配置 ' + ((r.config || {}).profile || 'standard')
          + ' / ' + ((r.config || {}).permission || '-')
          + ' · 更新 ' + new Date().toLocaleTimeString();
      }
      loadSaVizToken().then(applySaVizToken);
      loadSaVizMatrix();
      loadSaVizRuntime(force);
    loadSaVizAnalytics(force);
      loadSaVizAnalytics(force);
      setSaVizStatus('实时 · 更新 ' + new Date().toLocaleTimeString());
      scheduleSaVizRefresh();
      return;
    }
    saVizLastHash = vizHash;
    window.__saVizRenders = (window.__saVizRenders || 0) + 1;
    saVizCoreData = {
      features: f, jobsBox: jobsBox, jobs: jobs, plans: plans,
      team: team, approval: approval, retention: r.retention || {},
      dsh: d, config: r.config || {},
    };
    saveSaVizCache();
    renderSaVizSaKpis();
    renderSaVizRadar();
    const reuseEl = $('#sa-viz-reuse');
    if (reuseEl) {
      reuseEl.innerHTML = _vBar([
        ['implemented', f.implemented || 0, 'ok'],
        ['partial', f.partial || 0, 'part'],
        ['planned', f.planned || 0, 'warn'],
      ], 'DSH 复用');
      reuseEl.setAttribute('role', 'img');
      reuseEl.setAttribute('aria-label', 'DSH 复用：已落地 ' + (f.implemented || 0)
        + '，部分 ' + (f.partial || 0) + '，计划 ' + (f.planned || 0));
    }
    const reuseLegend = $('#sa-viz-reuse-legend');
    if (reuseLegend) reuseLegend.textContent = '已落地 ' + (f.implemented || 0)
      + ' · 部分 ' + (f.partial || 0) + ' · 计划 ' + (f.planned || 0);
    const jobsBar = $('#sa-viz-jobs-bar');
    if (jobsBar) {
      jobsBar.innerHTML = _vBar([
        ['running', running, 'run'], ['done', done, 'ok'],
        ['failed', failed, 'warn'], ['cancelled', cancelled, 'part'],
      ], '后台任务');
      jobsBar.setAttribute('role', 'img');
      jobsBar.setAttribute('aria-label', '后台任务：运行 ' + running
        + '，完成 ' + done + '，失败 ' + failed + '，取消 ' + cancelled);
    }
    const jobsLegend = $('#sa-viz-jobs-legend');
    if (jobsLegend) jobsLegend.textContent = '运行 ' + running + ' · 完成 ' + done
      + ' · 失败/僵尸 ' + failed + ' · 取消 ' + cancelled;
    const jobsEl = $('#sa-viz-jobs');
    if (jobsEl) {
      const visibleJobs = jobs.filter(function (x) {
        if (saVizJobsFilter) {
          if (saVizJobsFilter === 'running') {
            if (x.status !== 'running' && x.status !== 'pending') return false;
          } else if (String(x.status || '') !== saVizJobsFilter) return false;
        }
        return _vizMatch(_vizFilterText([x.id, x.kind, x.title, x.owner,
          x.status, x.error]));
      });
      jobsEl.innerHTML = visibleJobs.length ? visibleJobs.slice(0, 8).map(function (x) {
        const st = String(x.status || '');
        const cls = st === 'done' ? 'done' : (st === 'failed' || st === 'stale'
          ? 'failed' : (st === 'running' ? 'running' : 'paused'));
        return '<div class="sa-viz-row" data-job-id="' + _vEsc(x.id || '')
          + '" data-tip="查看任务详情 · ' + _vEsc(x.id || '')
          + '" tabindex="0" role="button" aria-label="查看任务详情 '
          + _vEsc(x.id || '') + '"><span class="sa-chip ' + cls + '">'
          + _vEsc(st) + '</span><span class="grow">'
          + _vEsc((x.kind || 'job') + ' · ' + (x.title || x.id || ''))
          + '</span><span class="muted sa-viz-mono">'
          + _vEsc(x.owner || '') + '</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无后台任务</div>';
    }
    const plansEl = $('#sa-viz-plans');
    if (plansEl) {
      const ps = plans.filter(function (x) {
        return _vizMatch(_vizFilterText([x.mission_id, x.goal,
          x.plan_status, x.status, x.plan_output, x.plan_child]));
      }).slice(0, 6);
      plansEl.innerHTML = ps.length ? ps.map(function (x) {
        const s = x.plan_status || 'pending';
        const g = x.goal_rounds || {};
        const mid = String(x.mission_id || '');
        saVizPlansCache[mid] = x;
        const roundTxt = g.max_goal_rounds
          ? ('R ' + (g.rounds_started || 0) + '/' + g.max_goal_rounds
            + '<span class="sa-viz-mini"><i style="width:'
            + Math.min(100, (Number(g.rounds_started || 0)
              / Math.max(1, Number(g.max_goal_rounds || 1)) * 100)).toFixed(1)
            + '%"></i></span>')
          : '';
        return '<div class="sa-viz-row" data-plan-id="' + _vEsc(mid)
          + '" data-tip="查看计划详情 · ' + _vEsc(x.goal || mid)
          + '" tabindex="0" role="button" aria-label="查看计划详情"><span class="sa-chip '
          + (s === 'approved' ? 'done' : (s === 'rejected' ? 'failed' : 'paused'))
          + '">' + _vEsc(s) + '</span><span class="grow">'
          + _vEsc(x.goal || x.mission_id || '') + '</span>'
          + '<span class="muted">' + roundTxt + '</span>'
          + '<span class="muted">' + _vEsc((x.plan_output || '').slice(0, 36)) + '</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无计划</div>';
    }
    const approvalsEl = $('#sa-viz-approvals');
    if (approvalsEl) {
      const ar = ((ah && ah.items) || []).filter(function (x) {
      if (saVizApprovalFilter
          && String(x.status || '') !== saVizApprovalFilter) return false;
      return _vizMatch(_vizFilterText([x.goal_id, x.goal_title, x.status,
        x.risk, (x.matches || []).join(' '), x.command, x.decided_by]));
    });
      approvalsEl.innerHTML = ar.length ? ar.map(function (x, i) {
        const s = String(x.status || '');
        const key = 'ap-' + i;
        saVizApprovalCache[key] = x;
        return '<div class="sa-viz-row" data-approval-id="' + _vEsc(key)
          + '" data-tip="查看审批详情 · ' + _vEsc(x.goal_title || key)
          + '" tabindex="0" role="button" aria-label="查看审批详情"><span class="sa-chip '
          + (s === 'approved' ? 'done' : (s === 'rejected' ? 'failed' : 'paused'))
          + '">' + _vEsc(s) + '</span><span class="grow">'
          + _vEsc(x.goal_title || x.matches && x.matches.join(',') || '')
          + '</span><span class="muted">'
          + _vEsc(x.decided_by || '') + '</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无审批记录</div>';
    }
    const tokensEl = $('#sa-viz-tokens');
    if (tokensEl) renderSaVizSpark(tm);
    const wfEl = $('#sa-viz-workflow');
    if (wfEl) {
      const seen = {}, rows = [];
      wf.forEach(function (x) {
        const id = String((x && x.job_id) || '');
        if (!id || seen[id]) return;
        seen[id] = 1; rows.push(x);
      });
      const visibleRows = rows.filter(function (x) {
        return _vizMatch(_vizFilterText([x.job_id, x.status, x.error,
          x.count, x.owner]));
      });
      wfEl.innerHTML = visibleRows.length ? visibleRows.slice(0, 8).map(function (x) {
        const st = String(x.status || '');
        const jid = String(x.job_id || '');
        saVizWfCache[jid] = x;
        return '<div class="sa-viz-row" data-wf-id="' + _vEsc(jid)
          + '" data-tip="查看工作流详情 · ' + _vEsc(jid)
          + '" tabindex="0" role="button" aria-label="查看工作流详情"><span class="sa-chip '
          + (st === 'done' ? 'done' : (st === 'failed' || st === 'stale' ? 'failed' : 'running'))
          + '">' + _vEsc(st) + '</span><span class="grow sa-viz-mono">'
          + _vEsc(jid) + '</span><span class="muted">'
          + _vEsc(x.count || 0) + ' 项</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无工作流记录</div>';
    }
    const teamEl = $('#sa-viz-team');
    if (teamEl) {
      const readyRows = (team.ready || []).filter(function (x) {
        return _vizMatch(_vizFilterText([x.id, x.title, x.owner, x.status,
          (x.blocked_by || []).join(' ')]));
      });
      teamEl.innerHTML = readyRows.length ? readyRows.slice(0, 8).map(function (x) {
        const tid = String(x.id || x.title || '');
        saVizTeamCache[tid] = x;
        return '<div class="sa-viz-row" data-team-id="' + _vEsc(tid)
          + '" data-tip="查看团队任务详情 · ' + _vEsc(x.title || tid)
          + '" tabindex="0" role="button" aria-label="查看团队任务详情"><span class="sa-chip running">ready</span>'
          + '<span class="grow">' + _vEsc(x.title || tid) + '</span>'
          + '<span class="muted sa-viz-mono">' + _vEsc((x.blocked_by || []).length) + ' deps</span></div>';
      }).join('') : '<div class="sa-viz-empty">暂无就绪任务</div>';
    }
    const foot = $('#sa-viz-foot');
    if (foot) {
      foot.textContent = 'DSH ' + (d.dsh_version || '?')
        + ' · 配置 ' + ((r.config || {}).profile || 'standard')
        + ' / ' + ((r.config || {}).permission || '-')
        + ' · 更新 ' + new Date().toLocaleTimeString();
    }
    loadSaVizToken().then(applySaVizToken);
    loadSaVizMatrix();
    loadSaVizRuntime(force);
    loadSaVizAnalytics(force);
    setSaVizStatus('实时 · 更新 ' + new Date().toLocaleTimeString());
    scheduleSaVizRefresh();
  } catch (e) {
    const k = $('#sa-viz-kpis');
    if (k) k.innerHTML = '<div class="sa-viz-empty">可视化数据读取失败：'
      + _vEsc(e.message || e) + '</div>';
  }
  scheduleSaVizRefresh();
}

async function loadJobRegistryStatus() {
  const el = $('#sa-jobs-status');
  if (!el) return;
  try {
    const r = await api('/api/super_agent/jobs?limit=6');
    const rows = (r && r.jobs) || [];
    if (!rows.length) {
      el.textContent = '统一后台任务：无';
      return;
    }
    el.textContent = '统一后台任务：' + rows.map(function (x) {
      return (x.kind || 'job') + ' ' + (x.status || '')
        + (x.title ? (' · ' + String(x.title).slice(0, 24)) : '');
    }).join('；');
  } catch (_) {
    el.textContent = '统一后台任务：读取失败';
  }
}

async function loadDshReuseStatus() {
  const el = $('#sa-dsh-reuse-status');
  if (!el) return;
  try {
    const r = await api('/api/super_agent/acceptance');
    if (!r || !r.ok) {
      el.textContent = 'DSH 复用状态：读取失败';
      return;
    }
    const d = r.dsh || {}, f = r.features || {};
    const plans = (r.plans || []).length;
    const approval = (r.approval || {}).pending || 0;
    const ready = ((r.team_tasks || {}).ready || []).length;
    el.textContent = 'DSH ' + (d.dsh_version || '?')
      + ' · ' + (d.package_count || 0) + ' 包'
      + ' · 已落地 ' + (f.implemented || 0)
      + ' / 部分 ' + (f.partial || 0)
      + ' · 计划 ' + plans
      + ' · 待批 ' + approval
      + ' · 就绪任务 ' + ready;
  } catch (_) {
    el.textContent = 'DSH 复用状态：读取失败';
  }
}

async function loadWorkflowJobs() {
  const el = $('#sa-wf-jobs');
  if (!el) return;
  try {
    const r = await api('/api/super_agent/workflow_jobs?limit=8');
    const rows = (r && r.jobs) || [];
    const latest = {};
    rows.forEach(function (x) {
      const j = String((x && x.job_id) || '');
      if (j) latest[j] = x;
    });
    const vals = Object.keys(latest).map(function (k) { return latest[k]; })
      .sort(function (a, b) { return Number(b.at || 0) - Number(a.at || 0); }).slice(0, 3);
    /* 后台 job 完成通知：只有页面打开后发生的状态变化才提示，首次载入不轰炸。 */
    const _final = {done: 1, failed: 1, stale: 1, cancelled: 1};
    const _first = saWfNotified === null;
    if (_first) saWfNotified = {};
    Object.keys(latest).forEach(function (jid) {
      const x = latest[jid] || {};
      const sig = String(x.status || '') + '|' + String(x.at || '');
      const prev = saWfNotified[jid];
      if (!_first && prev !== sig && _final[String(x.status || '')]) {
        notifyDgtfAgent('后台工作流' + (x.status === 'done' ? '完成' : ('：' + x.status)),
          (jid || '') + ' · ' + (x.count || 0) + ' 任务');
      }
      saWfNotified[jid] = sig;
    });
    if (!vals.length) {
      el.textContent = '最近后台工作流：无';
      return;
    }
    el.textContent = '最近后台工作流：' + vals.map(function (x) {
      return (x.job_id || '') + ' ' + (x.status || '')
        + (x.count ? (' ×' + x.count) : '');
    }).join(' · ');
  } catch (_) {
    el.textContent = '最近后台工作流：读取失败';
  }
}

async function loadSaArchitecture() {
  const box = $('#dgtf-agent-architecture');
  if (!box) return;
  /* ★ 2026-11-18：旧实现把 DSH 用量/事件和目标绑定**串行**等完才渲染，而
     `/api/dsh/current/events?full=1&limit=60` 实测要 ~12s ⇒ 执行器状态一直停在
     「载入中」。现在先渲染主内容（self_check 0.4s），可选项带 2.5s 超时并行补齐。 */
  const timeout = function (p, ms) {
    return Promise.race([p, new Promise(function (r) { setTimeout(function () { r(null); }, ms); })]);
  };
  try {
    const sc = await timeout(api('/api/agent/self_check'), 4000);
    if (!sc) { box.textContent = 'Super Agent 架构：读取超时（可点刷新重试）'; return; }
    const g = (sc && sc.guard) || {};
    const exec = sc && sc.dsh_takeover_super ? 'DSH（接管）' : '本地 Super Agent';
    const render = function (dshLine, bindLine) {
      box.textContent =
        'Super Agent 架构（控制面）\n'
        + '├ 目标：' + (sc.goal_phase || '-') + ' · 执行器 deterministic\n'
        + '├ 执行器：' + exec + '\n'
        + '├ 守护：App ' + (g.app_ok ? 'OK' : '异常')
        + ' / DSH ' + (g.dsh_ok ? 'OK' : '异常') + '\n'
        + (dshLine || '')
        + (bindLine || '')
        + '├ 代码门：' + (sc.code_patches || 0) + ' pending\n'
        + '└ 记忆：EML n=' + (sc.eml_n || 0) + ' · 技能 ' + (sc.skills || 0) + '/50'
        + ' · 自改进 ' + (sc.self_improve_advisories || 0) + ' 条';
    };
    render('', '');   // 主内容先出，不再被可选项拖住
    let dshLine = '';
    let bindLine = '';
    const [du, dm, gj] = await Promise.all([
      timeout(api('/api/dsh/current/usage').catch(function () { return null; }), 2500),
      timeout(api('/api/dsh/current/events?full=1&limit=20').catch(function () { return null; }), 2500),
      timeout(api('/api/agent/goal').catch(function () { return null; }), 2500)
    ]);
    try {
      if (du && du.ok) {
        const t = du.totals || {};
        const f = function (n) { return Number(n || 0).toLocaleString('zh-CN'); };
        dshLine = '├ DSH用量（真实）：输入 ' + f(t.uncachedInputTokens)
          + ' · 输出 ' + f(t.outputTokens)
          + ' · 缓存读 ' + f(t.cacheReadTokens) + '\n';
      } else if (dm) {
        const evs = (dm && dm.events) || [];
        let chars = 0;
        evs.forEach(function (ev) {
          chars += String((ev && ev.text) || '').length;
          chars += String((ev && ev.result) || '').length;
          try { chars += JSON.stringify((ev && ev.input) || {}).length; } catch (e) {}
        });
        const est = Math.max(0, Math.round(chars / 4));
        dshLine = '├ DSH会话：' + (dm.running ? '运行中' : '空闲')
          + ' · ' + evs.length + ' 事件 · ≈' + est + ' tokens\n';
      }
    } catch (e) {}
    try {
      const b = ((gj && gj.goal) || {}).binding_status || {};
      if (b.id) {
        bindLine = '├ 目标绑定：' + (b.status || '-')
          + ' · DSH ' + (b.phase || '-')
          + ' · rev ' + (b.revision == null ? '-' : b.revision)
          + (b.source === 'dsh_projection_auto_sync' ? ' · 自动同步' : '') + '\n';
      }
    } catch (e) {}
    render(dshLine, bindLine);
    loadWorkflowJobs();
    loadDshReuseStatus();
    loadJobRegistryStatus();
  } catch (e) { box.textContent = 'Super Agent 架构：读取失败'; }
}

async function loadSaDshConfig() {
  try {
    const r = await api('/api/dsh/config');
    const c = (r && r.config) || {};
    const set = function (sel, v) { const el = $(sel); if (el && v != null) el.value = String(v); };
    const gui = (r && r.gui) || {};
    set('#dgtf-agent-sa-dsh-model', gui.ok && gui.model ? gui.model : c.model);
    set('#dgtf-agent-sa-dsh-effort', gui.ok && gui.effort ? gui.effort : c.effort);
    set('#dgtf-agent-sa-dsh-perm', c.permission);
    set('#dgtf-agent-sa-dsh-network', c.network === 'public' ? '1' : '0');
    try {
      const g = await api('/api/dsh/guard');
      const iv = $('#dgtf-agent-sa-dsh-interval');
      if (iv) iv.value = String(Math.max(1, Math.round(Number(g.interval || 600) / 60)));
      const msg = $('#dgtf-agent-sa-dsh-msg');
      if (msg) msg.textContent = gui.ok
        ? ('已连接 GUI：' + (gui.model || '?') + ' / ' + (gui.effort || '?'))
        : '已载入（未读到 GUI 配置）';
    } catch (e) {}
  } catch (e) {}
}

async function saveSaDshConfig() {
  const val = function (sel) { const el = $(sel); return el ? el.value : ''; };
  const msg = $('#dgtf-agent-sa-dsh-msg');
  try {
    const r = await api('/api/dsh/config', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({model: val('#dgtf-agent-sa-dsh-model'),
        effort: val('#dgtf-agent-sa-dsh-effort'),
        permission: val('#dgtf-agent-sa-dsh-perm'),
        network: val('#dgtf-agent-sa-dsh-network') === '1' ? 'public' : 'off'})});
    if (!r || !r.ok) throw new Error((r && r.error) || '保存失败');
    let iv = parseInt(val('#dgtf-agent-sa-dsh-interval') || '10', 10);
    if (!isFinite(iv) || iv < 1) iv = 10;
    if (iv > 1440) iv = 1440;
    await api('/api/dsh/guard', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({interval: iv * 60})});
    const gui = (r && r.gui) || {};
    if (msg) msg.textContent = gui.ok
      ? ('已保存并同步 GUI：' + (gui.model || '?') + ' / ' + (gui.effort || '?') + '（新会话生效）')
      : '已保存（GUI 同步失败）';
    if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
  } catch (e) {
    if (msg) msg.textContent = '保存失败：' + e.message;
  }
}

async function loadDgtfAgentGoal() {
  const box = $('#dgtf-agent-current-goal');
  if (!box) return;
  try {
    const r = await api('/api/agent/goal');
    const g = (r && r.goal) || {};
    goalBarState = g.objective ? g : null;
    const phase = g.phase === 'paused' ? '已暂停' : (g.phase || '未设置');
    const bd = g.dsh_goal || {};
    const bs = g.binding_status || {};
    const btag = bs.status === 'ok' ? '已同步'
      : (bs.status === 'drift' ? '漂移' : (bs.status === 'stale' ? '过期' : ''));
    box.textContent = '当前目标（' + phase + '）：\n'
      + (g.objective || '暂无目标')
      + (bd.id ? ('\nDSH目标绑定：' + (bd.phase || '-')
        + (btag ? '（' + btag + '）' : '')
        + ' · ' + bd.id) : '');
    const tb = $('#dgtf-agent-goal-toggle');
    if (tb) tb.textContent = g.phase === 'paused' ? '继续目标' : '暂停目标';
    const _gphase = g.phase || bd.phase || '';
    const _pb = $('#dgtf-agent-goal-pause');
    const _rb = $('#dgtf-agent-goal-resume');
    if (_pb) _pb.style.display = _gphase === 'paused' ? 'none' : '';
    if (_rb) _rb.style.display = _gphase === 'paused' ? '' : 'none';
    const acts = $('#dgtf-agent-goal-actions');
    if (acts) acts.style.display = g.objective ? 'flex' : 'none';
    const bud = $('#dgtf-agent-goal-budget');
    if (bud) {
      try {
        const b = (await api('/api/agent/goal/budget')).budget || {};
        bud.textContent = '目标预算：今日 ' + (b.day_rounds || 0) + '/'
          + (b.max_rounds_per_day || 100) + ' 轮 · 间隔 '
          + (b.cooldown_minutes || 30) + ' 分钟 · 估算 ¥'
          + Number(b.est_cost_cny || 0).toFixed(2)
          + '（' + (b.calls || 0) + ' 次调用）';
        const cd = $('#dgtf-agent-goal-cd');
        const mx = $('#dgtf-agent-goal-max');
        if (cd) cd.value = String(b.cooldown_minutes || 30);
        if (mx) mx.value = String(b.max_rounds_per_day || 100);
        if (typeof loadCodeGate === 'function') loadCodeGate();
      } catch (e) { bud.textContent = ''; }
    }
  } catch (e) { box.textContent = '当前目标：读取失败'; }
}

async function loadDgtfAgentModelHealth() {
  const box = $('#dgtf-agent-model-health');
  if (!box) return;
  try {
    const r = await api('/api/agent/model_health');
    if (!r || !r.ok) { box.textContent = '本地模型状态：不可用'; return; }
    box.textContent = '本地模型状态：'
      + (r.local_available ? '接口可达' : '不可达')
      + ' / 完成探测：' + (r.local_usable ? '通过' : '失败')
      + ' · ' + (r.base_url || '');
  } catch (e) { box.textContent = '本地模型状态：检查失败'; }
}

async function loadDgtfAgentActions() {
  const box = $('#dgtf-agent-actions-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/improvement_actions');
    if (!r || !r.ok) { box.textContent = '改进动作不可用'; return; }
    const rows = (r.actions || []).slice(-8).map(x =>
      '<div style="padding:2px 0">· ' + esc(String(x.status || 'open')) + ' · '
      + esc(String(x.action || '').slice(0, 220))
      + (x.status === 'open' ? ' <button class="ghost" onclick="resolveDgtfAction(\''
          + esc(x.id) + '\')">完成</button>' : '')
      + '</div>');
    box.innerHTML = '改进动作：' + (r.n || 0) + (rows.join('') || '');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function resolveDgtfAction(id) {
  try {
    const r = await api('/api/agent/improvement_actions/' + encodeURIComponent(id)
      + '/resolve', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    if (!r || !r.ok) { alert('更新失败：' + ((r && r.error) || 'unknown')); return; }
    await loadDgtfAgentActions();
  } catch (e) { alert('更新失败：' + e.message); }
}

async function runDgtfAgentSelfImprove() {
  try {
    const r = await api('/api/agent/self_improve', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    if (!r || !r.ok) { alert('生成失败：' + ((r && r.error) || 'unknown')); return; }
    await loadDgtfAgentMissions();
    await loadDgtfAgentCritiques();
    const box = $('#dgtf-agent-critique-list');
    if (box) box.textContent = '已生成改进任务：' + ((r.mission || {}).id || '');
  } catch (e) { alert('生成失败：' + e.message); }
}

async function resolveLatestProposal() {
  try {
    const r = await api('/api/agent/proposals');
    const opens = (r.proposals || []).filter(x => x.status === 'open');
    if (!opens.length) { alert('没有 open 提案'); return; }
    const pid = opens[opens.length - 1].id;
    await api('/api/agent/proposals/' + encodeURIComponent(pid) + '/resolve',
      {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    await loadDgtfAgentProposals();
  } catch (e) { alert('解析失败：' + e.message); }
}

async function loadDgtfAgentCritiques() {
  const box = await _saWaitBox('#dgtf-agent-critique-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/critiques');
    if (!r || !r.ok) { box.textContent = 'Critique 不可用'; return; }
    const ass = r.assessments || {};
    const aTxt = Object.keys(ass).map(k => k + ':' + ass[k]).join(' / ');
    const lessons = (r.lessons || []).map(x => '<div style="color:var(--t3)">'
      + esc(x.action) + ' ×' + x.n + '</div>').join('');
    box.innerHTML = '总数：' + (r.n || 0) + '<br>' + esc(aTxt) + lessons;
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function loadDgtfAgentSaSkills() {
  const box = await _saWaitBox('#dgtf-agent-sa-skills-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/sa_skills');
    if (!r || !r.ok) { box.textContent = '技能库不可用'; return; }
    const rows = (r.skills || []).slice().reverse().slice(0, 6).map(x => {
      return '<div style="color:var(--t3)">' + esc(x.category || '')
        + ' ×' + (x.n || 1) + '：'
        + esc(String((x.steps || []).join(' / ')).slice(0, 100)) + '</div>';
    });
    box.innerHTML = '技能数：' + (r.n || 0) + '/' + (r.capacity || 50) + (rows.join('') || '');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function loadSaEmlPolicy() {
  try {
    const r = await api('/api/agent/sa_eml/policy');
    const pol = (r && r.policy) || {};
    const c = $('#dgtf-agent-saeml-categories');
    const rt = $('#dgtf-agent-saeml-routes');
    if (c) c.value = (pol.categories || []).join(',');
    if (rt) rt.value = (pol.routes || []).join(',');
  } catch (e) { /* ignore */ }
}

async function saveSaEmlPolicy() {
  const c = ($('#dgtf-agent-saeml-categories') || {}).value || '';
  const rt = ($('#dgtf-agent-saeml-routes') || {}).value || '';
  const split = s => s.split(',').map(x => x.trim()).filter(Boolean);
  try {
    const r = await api('/api/agent/sa_eml/policy', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({categories: split(c), routes: split(rt)})});
    if (r && r.ok) await loadSaEmlPolicy();
  } catch (e) { alert('保存失败：' + e.message); }
}

async function loadDgtfAgentSaEml() {
  const box = $('#dgtf-agent-saeml-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/sa_eml');
    if (!r || !r.ok) { box.textContent = 'SA EML 不可用'; return; }
    const cats = r.categories || {};
    const rows = Object.keys(cats).map(k => {
      const c = cats[k];
      return '<div>' + esc(k) + '：' + c.done + '/' + c.n
        + '，平均尝试 ' + c.avg_attempts + '</div>';
    });
    const recs = (r.shadow_recommendations || []).map(x =>
      '<div style="color:var(--t3)">shadow：' + esc(x.suggestion)
      + '（' + (x.n || 0) + '）</div>');
    const pro = (r.promotion_candidates || []).map(x =>
      '<div style="color:var(--warn,#d99)">晋升候选：' + esc(x.category)
      + ' → ' + esc(x.route) + '（' + (x.n || 0) + '）</div>');
    const dg = (r.dgtf_experience && r.dgtf_experience.hints) || [];
    const dgt = dg.map(x => '<div style="color:var(--t3)">DGTF经验：'
      + esc(x.key) + ' · ' + esc(String(x.why || '').slice(0, 70)) + '</div>');
    const ag = r.agreement || {};
    box.innerHTML = '<div>样本：' + (r.n || 0) + '（真实 ' + (r.real_n || 0)
      + '，合成 ' + (r.synthetic_n || 0) + '），模式：'
      + esc(r.mode || 'shadow') + '，active 一致：'
      + (ag.hit || 0) + '/' + (ag.n || 0)
      + '，shadow 观察：' + (ag.shadow_observations || 0) + '</div>'
      + (rows.join('') || '') + (recs.join('') || '') + (pro.join('') || '')
      + (dgt.join('') || '');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function setSaEmlMode(mode) {
  try {
    const r = await api('/api/agent/sa_eml/mode', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({mode: mode})});
    if (r && r.ok) await loadDgtfAgentSaEml();
    else alert('切换失败：' + ((r && r.error) || 'unknown'));
  } catch (e) { alert('切换失败：' + e.message); }
}

async function loadDgtfAgentLearning() {
  const box = $('#dgtf-agent-learning-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/learning');
    if (!r || !r.ok) { box.textContent = '学习状态不可用'; return; }
    const cats = r.categories || {};
    const lines = Object.keys(cats).map(k => {
      const c = cats[k];
      return '<div>' + esc(k) + '：' + c.done + '/' + c.n
        + ' 成功，平均尝试 ' + c.avg_attempts + '</div>';
    });
    const hints = (r.hints || []).map(h => '<div style="color:var(--t3)">'
      + esc(h) + '</div>');
    const props = (r.proposals || []).map(h => '<div style="color:var(--warn,#d99)">'
      + esc(h) + '</div>');
    box.innerHTML = (lines.join('') || '暂无学习数据')
      + (hints.length ? '<hr style="border-color:rgba(255,255,255,.08)">'
          + hints.join('') : '')
      + (props.length ? '<hr style="border-color:rgba(255,255,255,.08)">'
          + props.join('') : '');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

let dgtfAgentMissionTimer = 0;

async function loadDgtfAgentMissions() {
  const box = $('#dgtf-agent-mission-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/missions');
    const rows = (r && r.missions) || [];
    if (!rows.length) { box.textContent = '暂无自主任务'; return; }
    box.innerHTML = rows.slice(0, 8).map((x, idx) => {
      const showSteps = idx === 0 || x.status === 'queued' || x.status === 'running';
      const steps = (x.steps || []).map(function (s) {
        const st = String(s.status || '');
        const color = st === 'done' ? 'var(--ok,#5c9)' : (st === 'error' ? 'var(--bad,#d77)' : 'var(--t3)');
        return '<div style="padding-left:8px;color:' + color + '">'
          + '· ' + esc(String(s.title || '').slice(0, 100))
          + ' [' + esc(st) + ']'
          + (s.detail ? ' <span style="color:var(--t3)">'
              + esc(String(s.detail).slice(0, 140)) + '</span>' : '')
          + '</div>';
      }).join('');
      return '<div style="padding:6px 0;border-bottom:1px solid rgba(255,255,255,.08)">'
        + '<b>' + esc(String(x.id || '').slice(0, 16)) + '</b> · '
        + esc(x.status || '') + ' · steps=' + (x.steps || []).length
        + '<div style="color:var(--t2)">' + esc(String(x.goal || '').slice(0, 80)) + '</div>'
        + (showSteps && steps ? '<div style="max-height:220px;overflow:auto;margin-top:3px;font-size:10.5px;line-height:1.5">' + steps + '</div>' : '')
        + (x.result ? '<div style="color:var(--t3);margin-top:2px">' + esc(String(x.result).slice(0, 160)) + '</div>' : '')
        + (x.status === 'failed' ? '<button class="ghost" onclick="retryDgtfAgentMission(\'' + esc(x.id) + '\')">重跑</button>' : '')
        + '</div>';
    }).join('');
    const active = rows.some(x => x.status === 'queued' || x.status === 'running');
    if (dgtfAgentMissionTimer) { clearTimeout(dgtfAgentMissionTimer); dgtfAgentMissionTimer = 0; }
    if (active) {
      dgtfAgentMissionTimer = setTimeout(function () {
        dgtfAgentMissionTimer = 0;
        loadDgtfAgentMissions();
      }, 2000);
    }
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function retryDgtfAgentMission(id) {
  try {
    const r = await api('/api/agent/missions/' + encodeURIComponent(id) + '/retry',
      {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
    if (!r || !r.ok) { alert('重跑失败：' + ((r && r.error) || 'unknown')); return; }
    await loadDgtfAgentMissions();
  } catch (e) { alert('重跑失败：' + e.message); }
}

async function submitDgtfAgentMission() {
  const goal = ($('#dgtf-agent-mission-goal') || {}).value || '';
  if (!goal.trim()) return;
  try {
    const r = await api('/api/agent/missions', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({goal, permission:'workspace-write', max_attempts:3})});
    if (!r || !r.ok) { alert('提交失败：' + ((r && r.error) || 'unknown')); return; }
    if ($('#dgtf-agent-mission-goal')) $('#dgtf-agent-mission-goal').value = '';
    await loadDgtfAgentMissions();
  } catch (e) { alert('提交失败：' + e.message); }
}

async function saveDshTakeoverToggle() {
  const cb = $('#dgtf-agent-dsh-takeover-toggle');
  const out = $('#dgtf-agent-dsh-takeover-out');
  if (!cb) return;
  try {
    const r = await api('/api/agent/config', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({dsh_takeover: !!cb.checked})});
    /* 本地配置对象同步，避免下次回填又用旧值。 */
    if (r && r.config) dgtfAgentCfg = Object.assign({}, dgtfAgentCfg, r.config);
    else dgtfAgentCfg.dsh_takeover = !!cb.checked;
    if (out) out.textContent = '接管开关：' + (cb.checked ? '已开启' : '已关闭')
      + (r && r.ok ? '' : '（保存失败）');
  } catch (e) { if (out) out.textContent = '保存失败：' + e.message; }
}

async function runDgtfAgentDshTakeover() {
  const inp = $('#dgtf-agent-dsh-takeover-task');
  const out = $('#dgtf-agent-dsh-takeover-out');
  const task = (inp && inp.value || '').trim();
  if (!task) return;
  if (out) out.textContent = 'Super Agent 接管执行中…';
  try {
    const r = await api('/api/agent/dsh/takeover', {method:'POST',
      headers:{'Content-Type':'application/json'}, body: JSON.stringify({task})});
    if (out) {
      out.textContent = (r && r.ok ? '[route] ' + (r.route || '') + '\n' : '失败：')
        + ((r && (r.answer || r.error)) || 'unknown');
    }
    if (inp) inp.value = '';
  } catch (e) { if (out) out.textContent = '失败：' + e.message; }
}

async function loadDgtfAgentDshIso() {
  const box = $('#dgtf-agent-dsh-iso-list');
  if (!box) return;
  try {
    const r = await api('/api/dsh/isolated/sessions');
    const rows = (r && r.sessions) || [];
    if (!rows.length) { box.textContent = '暂无隔离会话'; return; }
    box.innerHTML = rows.slice(0, 8).map(x => {
      return '<div style="padding:3px 0;border-bottom:1px solid rgba(255,255,255,.06)">'
        + '<b>' + esc(String(x.session_id || '').slice(0, 24)) + '</b> · '
        + esc(x.status || '') + '<div style="color:var(--t3)">'
        + esc(String(x.task || '').slice(0, 70)) + '</div></div>';
    }).join('');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function loadDgtfAgentDgtf() {
  const box = $('#dgtf-agent-dgtf-status');
  if (!box) return;
  try {
    const r = await api('/api/agent/dgtf/status');
    if (!r || !r.ok) { box.textContent = 'DGTF 引擎不可用'; return; }
    box.innerHTML = '引擎版本：' + esc(r.version || '-')
      + '<br>状态：可用'
      + '<br>最近产物：' + esc((r.recent_artifacts || []).slice(0, 2).join(' / ') || '无');
    const jr = await api('/api/agent/dgtf/jobs');
    const jbox = $('#dgtf-agent-dgtf-jobs');
    if (jbox && jr && jr.jobs) {
      jbox.innerHTML = (jr.jobs || []).slice(0, 4).map(j => {
        return '<div>' + esc(String(j.id || '').slice(0, 18)) + ' · '
          + esc(j.status || '') + ' · ' + esc(String(j.artifact || '').slice(0, 60)) + '</div>';
      }).join('') || '暂无后台任务';
    }
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function submitDgtfAgentEngineJob() {
  const task = ($('#dgtf-agent-dgtf-task') || {}).value || '';
  if (!task.trim()) return;
  try {
    const r = await api('/api/agent/dgtf/jobs', {method:'POST',
      headers:{'Content-Type':'application/json'}, body: JSON.stringify({task})});
    if (!r || !r.ok) { alert('提交失败：' + ((r && r.error) || 'unknown')); return; }
    if ($('#dgtf-agent-dgtf-task')) $('#dgtf-agent-dgtf-task').value = '';
    await loadDgtfAgentDgtf();
  } catch (e) { alert('提交失败：' + e.message); }
}

async function loadDgtfAgentAutonomy() {
  const box = $('#dgtf-agent-autonomy-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/autonomy');
    const rows = (r && r.items) || [];
    const stats = (r && r.stats) || {};
    const statTxt = Object.keys(stats).slice(0, 6).map(k => {
      const v = stats[k] || {};
      return k + ' ' + (v.n || 0) + '次/' + Math.round((v.success_rate != null ? v.success_rate : (v.mean_reward || 0)) * 100) + '%';
    }).join(' · ');
    if (!rows.length) { box.textContent = statTxt || '暂无自主调度记录'; return; }
    box.innerHTML = '<div class="muted" style="padding:2px 0 4px">' + esc(statTxt) + '</div>' + rows.slice(-10).reverse().map(x => {
      const ex = String(x.executor || '');
      const why = (x.reasons || []).join('；');
      const task = String(x.task || '').slice(0, 60);
      return '<div style="padding:3px 0;border-bottom:1px solid rgba(255,255,255,.06)">'
        + '<b style="color:#93C5FD">' + esc(ex) + '</b> · ' + esc(why)
        + '<div style="color:var(--t3)">' + esc(task) + '</div></div>';
    }).join('');
  } catch (e) { box.textContent = '读取失败：' + e.message; }
}

async function loadDgtfAgentQueue() {
  const box = $('#dgtf-agent-queue-list');
  if (!box) return;
  try {
    const r = await api('/api/agent/queue');
    const rows = (r && r.tasks) || [];
    if (!rows.length) { box.textContent = '队列为空'; return; }
    const cn = {queued:'排队', running:'执行中', done:'完成', error:'失败', cancelled:'已取消'};
    box.innerHTML = rows.map(t => {
      const id = String(t.id || '');
      const canCancel = t.status === 'queued' || t.status === 'running';
      const canRetry = t.status === 'error' || t.status === 'cancelled';
      const head = '<div class="sa-queue-row" style="display:flex;gap:6px;align-items:center;padding:3px 0;border-bottom:1px solid rgba(255,255,255,.06)">';
      return head +
        '<span class="muted" style="font-size:10px">' + esc(id.slice(0,10)) + '</span>' +
        '<span class="pill" style="font-size:10px">' + (cn[t.status] || esc(t.status)) + '</span>' +
        '<span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(t.task || '') + '</span>' +
        '<span class="muted" style="font-size:10px">P' + (Number(t.priority)||0) + '</span>' +
        (canCancel ? '<button class="ghost" data-qcancel="' + esc(id) + '" style="font-size:10px">取消</button>' : '') +
        (canRetry ? '<button class="ghost" data-qretry="' + esc(id) + '" style="font-size:10px">重试</button>' : '') +
        '</div>';
    }).join('');
  } catch (e) { box.textContent = '队列读取失败：' + e.message; }
}

async function addDgtfAgentQueueTask() {
  const task = ($('#dgtf-agent-queue-task') || {}).value || '';
  if (!task.trim()) return;
  const pr = Number((($('#dgtf-agent-queue-priority') || {}).value || 1));
  try {
    await api('/api/agent/queue', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({task, priority: pr, max_attempts: 2,
        config: {permission: 'read-only', outer_rounds: 0,
                 layer_retrieval: 'auto', advanced_auto: true,
                 dgtf_engine_bridge: true, long_term_memory: true,
                 self_feedback: true}})});
    if ($('#dgtf-agent-queue-task')) $('#dgtf-agent-queue-task').value = '';
    await loadDgtfAgentQueue();
  } catch (e) { alert('入队失败：' + e.message); }
}

async function loadDgtfAgentSessions() {
  const sel = $('#dgtf-agent-session');
  if (!sel) return;
  try {
    const d = await api('/api/super_agent/sessions?include_dsh=0&limit=80');
    const rows = (d && d.sessions) || [];
    const current = dgtfAgentSession || (function () {
      try { return localStorage.getItem('dgtf_agent_session') || ''; } catch (_) { return ''; }
    })();
    sel.innerHTML = '<option value="">新会话</option>';
    rows.forEach(function (x) {
      const opt = document.createElement('option');
      opt.value = x.id;
      opt.dataset.kind = x.kind === 'dsh' ? 'dsh' : 'sa';
      const label = (x.title || x.last_task || x.id || '').slice(0, 54);
      const _b = x.binding && x.binding.dsh_session_id
        ? (' · DSH ' + String(x.binding.dsh_session_id).slice(0, 12)
           + (x.binding.mode === 'main' ? ' · 主会话执行'
              : (x.binding.mode === 'existing' ? ' · 已有会话执行' : ' · 独立执行')))
        : '';
      opt.textContent = (opt.dataset.kind === 'dsh' ? '[DSH] ' : '[SA] ')
        + label + ' · ' + (x.n || 0) + ' 轮' + _b;
      if (x.id === current) opt.selected = true;
      sel.appendChild(opt);
    });
    sel.onchange = function () {
      const opt = sel.selectedOptions && sel.selectedOptions[0];
      if (!opt) return;
      const kind = opt.dataset.kind || 'sa';
      const id = sel.value;
      if (kind === 'dsh') {
        resumeDshChat(id).catch(function () {});
        setTimeout(function () {
          sel.value = dgtfAgentSession || '';
        }, 0);
        return;
      }
      if (id) {
        dgtfAgentSession = id;
        try { localStorage.setItem('dgtf_agent_session', id); } catch (_) {}
        loadDgtfAgentTrace(id);
      }
    };
    if (current) {
      dgtfAgentSession = current;
      if (!Array.from(sel.options).some(function (o) { return o.value === current; })) {
        const o = document.createElement('option');
        o.value = current; o.textContent = current; o.dataset.kind = 'sa';
        sel.appendChild(o);
      }
      sel.value = current;
    }
  } catch (_) {}
}


async function loadDgtfAgentTrace(sidArg) {
  const sel = $('#dgtf-agent-session');
  const sid = String(sidArg || (sel && sel.value) || dgtfAgentSession || '');
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  dgtfAgentSession = sid;
  try { localStorage.setItem('dgtf_agent_session', sid); } catch (_) {}
  try { window.__saCurrentSid = sid; } catch (_) {}
  /* 视图标题优先显示 run id（取该会话最近一次运行），没有则回退会话 id。 */
  const _sidTitle = document.getElementById('rl-question');
  if (_sidTitle) _sidTitle.textContent = sid;
  try {
    let _hist = [];
    try {
      const _dh = await api('/api/agent/sessions/' + encodeURIComponent(sid));
      _hist = (_dh && _dh.history) || [];
    } catch (_) {}
    const d = await api('/api/agent/sessions/' + encodeURIComponent(sid) + '/trace');
    const events = (d && d.events) || [];
    const _ridHist = _hist.length
      ? String((_hist[_hist.length - 1] || {}).run_id || '') : '';
    const _ridEvt = (events.map(function (e) { return (e && e.run_id) || ''; })
      .filter(Boolean).slice(-1)[0]) || '';
    const _viewId = _ridHist || _ridEvt || sid;
    window.__saCurrentRunId = _ridHist || _ridEvt || '';
    if (_sidTitle) _sidTitle.textContent = _viewId;
    if (!events.length && !_hist.length) {
      const _box0 = $('#runlog'), _body0 = $('#runlog-body');
      if (_box0) _box0.classList.remove('hidden', 'fading');
      if (_body0) {
        _body0.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">RUN '
          + esc(_viewId) + '</div><div class="rl-summary">该会话暂无运行过程。</div></div>';
      }
      document.body.classList.remove('stage-empty');
      document.body.classList.add('stage-run');
      const _bd0 = $('#rl-badge');
      if (_bd0) { _bd0.className = 'badge done'; _bd0.textContent = '历史'; }
      if (msg) msg.textContent = '该会话暂无运行过程';
      const mm = $('#rl-meta'); if (mm) mm.textContent = '历史会话 · 暂无运行过程';
      return;
    }
    if (modeView.active === 'dsh') saveModeView();
    if (modeView.active === 'sa' && !historyView.sa) {
      const _cur = snapshotRlView();
      if (_cur) { historyReturn.sa = _cur; historyView.sa = true; showHistoryBack('sa', true); }
    }
    modeView.active = 'sa';
    dgtfAgentViewActive = true;
    dgtfAgentHasUI = true;
    const box = $('#runlog'), body = $('#runlog-body');
    if (!box || !body) return;
    box.classList.remove('hidden', 'fading');
    document.body.classList.remove('stage-empty');
    document.body.classList.add('stage-run');
    const _srow = (saHistoryRows || []).find(function (x) { return x.id === sid; });
    const _stitle = (_srow && (_srow.last_task || _srow.title)) || ('历史会话 · ' + sid);
    const q = $('#rl-question'); if (q) q.textContent = _viewId;
    const meta = $('#rl-meta');
    if (meta) meta.textContent = (_stitle.indexOf('历史会话 · ') === 0
      ? _stitle : ('历史会话 · ' + _stitle));
    const bd = $('#rl-badge'); if (bd) { bd.className = 'badge done'; bd.textContent = '历史'; }
    if (_hist.length) {
      const _rows = _hist.slice(-12);
      body.innerHTML = _rows.map(function (h) {
        const _task = String((h && h.task) || '');
        const _final = String((h && h.final) || '');
        const _steps = (h && Array.isArray(h.steps)) ? h.steps : [];
        let _stepsHtml = '';
        if (_steps.length) {
          _stepsHtml = '<details class="rl-fold"><summary>执行步骤 · '
            + _steps.length + '</summary><div class="rl-fold-body">'
            + _steps.map(function (s) {
                return '<div class="rl-line"><span class="rl-txt">'
                  + esc(s.type === 'tool' ? ('工具：' + (s.name || '?'))
                      : ('结果：' + (s.ok ? '成功' : '失败'))) + '</span></div>';
              }).join('') + '</div></details>';
        }
        const _st = String((h && h.status) || '');
        const _retry = (_st === 'interrupted' || _st === 'error' || _st === 'timeout')
          ? ('<div class="rl-line"><button class="ghost sa-hist-retry" data-task="'
             + esc(encodeURIComponent(_task)) + '">重试</button> '
             + '<button class="ghost sa-hist-retry-fresh" data-task="'
             + esc(encodeURIComponent(_task)) + '">新会话重试</button></div>') : '';
        return '<div class="rl-lane rl-boot"><div class="rl-lane-head">RUN ' + esc(_viewId) + ' · 历史会话</div>'
          + '<div class="rl-line"><span class="rl-lab">用户</span><span class="rl-txt">' + esc(_task) + '</span></div>'
          + (_final ? ('<div class="sa-main-reply"><div class="sa-main-body">' + esc(_final) + '</div></div>') : '')
          + _stepsHtml + _retry + '</div>';
      }).join('');
      document.querySelectorAll('.sa-hist-retry').forEach(function (b) {
        b.addEventListener('click', function () {
          try { startUnifiedSaChat(decodeURIComponent(b.dataset.task || '')); } catch (_) {}
        });
      });
      document.querySelectorAll('.sa-hist-retry-fresh').forEach(function (b) {
        b.addEventListener('click', async function () {
          const _task = decodeURIComponent(b.dataset.task || '');
          b.disabled = true;
          try {
            await api('/api/agent/local/switch', {
              method: 'POST', headers: {'Content-Type': 'application/json'},
              body: JSON.stringify({local_session_id: dgtfAgentSession}),
              timeout_ms: 60000});
          } catch (_) {}
          b.disabled = false;
          try { startUnifiedSaChat(_task); } catch (_) {}
        });
      });
      if (msg) msg.textContent = '已载入本地会话历史：' + _rows.length + ' 条';
      return;
    }
    body.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">RUN ' + esc(_viewId) + ' · 历史运行</div><div id="auto-events"></div></div>';
    const evbox = document.getElementById('auto-events');
    const st = {tools: 0, tokens: 0, calls: 0, final: '', status: 'done', done: true, error: '', sessionId: sid, runId: ''};
    events.forEach(function (ev) { autoEvent(ev, evbox, st); });
    if (msg) msg.textContent = '已载入历史过程：' + events.length + ' 条事件';
  } catch (e) {
    if (msg) msg.textContent = '载入失败：' + e.message;
  }
}





let dgtfShellId = null;
let dgtfShellOffset = 0;
let dgtfShellTimer = null;

function dgtfShellFetch(path, opts) {
  opts = opts || {};
  const method = String(opts.method || 'GET').toUpperCase();
  const xhr = new XMLHttpRequest();
  xhr.open(method, path, false);
  const headers = Object.assign({}, opts.headers || {});
  let csrf = (typeof _csrfFromCookie === 'function') ? _csrfFromCookie() : '';
  if (!csrf && typeof _csrfCache !== 'undefined' && _csrfCache) csrf = _csrfCache;
  if (csrf) headers['X-CSRF-Token'] = csrf;
  Object.keys(headers).forEach(function (k) { xhr.setRequestHeader(k, headers[k]); });
  xhr.send(opts.body || null);
  try { return JSON.parse(xhr.responseText || '{}'); } catch (e) { return {}; }
}

async function dgtfShellPoll() {
  if (!dgtfShellId) return;
  try {
    const r = await api('/api/agent/shell/read?id=' + encodeURIComponent(dgtfShellId) + '&offset=' + dgtfShellOffset);
    if (r && r.ok) {
      if (r.output) {
        const out = $('#dgtf-shell-out');
        if (out) { out.textContent += r.output; out.scrollTop = out.scrollHeight; }
      }
      dgtfShellOffset = r.offset || dgtfShellOffset;
    }
  } catch (e) { /* keep polling */ }
}

async function dgtfShellOpen() {
  const panel = $('#dgtf-shell-panel');
  const out = $('#dgtf-shell-out');
  if (panel) panel.classList.remove('hidden');
  try {
    const r = await dgtfShellFetch('/api/agent/shell/open', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if (!r || !r.ok) { if (out) out.textContent = '打开失败：' + JSON.stringify(r && r.error || r); return; }
    dgtfShellId = r.id; dgtfShellOffset = 0;
    if (out) out.textContent = '$ PowerShell ' + dgtfShellId + '\n';
    if (dgtfShellTimer) clearInterval(dgtfShellTimer);
    dgtfShellTimer = setInterval(dgtfShellPoll, 800);
    const st = $('#dgtf-shell-status'); if (st) st.textContent = '已连接';
  } catch (e) { if (out) out.textContent = '打开失败：' + e.message; }
}

async function dgtfShellSend() {
  if (!dgtfShellId) { await dgtfShellOpen(); }
  const inp = $('#dgtf-shell-input');
  const cmd = inp ? inp.value : '';
  if (!cmd || !dgtfShellId) return;
  if (inp) inp.value = '';
  try {
    await dgtfShellFetch('/api/agent/shell/send', {method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id: dgtfShellId, command: cmd})});
    await dgtfShellPoll();
  } catch (e) { /* ignore */ }
}

async function dgtfShellClose() {
  if (dgtfShellTimer) { clearInterval(dgtfShellTimer); dgtfShellTimer = null; }
  try {
    await dgtfShellFetch('/api/agent/shell/close', {method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({id: dgtfShellId})});
  } catch (e) { /* ignore */ }
  dgtfShellId = null;
  const st = $('#dgtf-shell-status'); if (st) st.textContent = '已关闭';
}

async function runDgtfAgentShell() {
  const msg = $('#dgtf-agent-config-msg');
  const cmd = prompt('PowerShell 命令（单次执行，工作区根目录）：', 'Get-Location');
  if (!cmd) return;
  if (msg) msg.textContent = '执行中…';
  try {
    const r = await api('/api/agent/shell-exec', {method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({command: cmd, timeout: 15})});
    if (!r || !r.ok) { if (msg) msg.textContent = '终端失败：' + JSON.stringify(r && r.error || r); return; }
    if (msg) msg.textContent = 'exit=' + r.exit + '\n' + (r.stdout || '') + (r.stderr ? ('\n[stderr]\n' + r.stderr) : '');
  } catch (e) {
    if (msg) msg.textContent = '终端失败：' + e.message;
  }
}


async function refreshDgtfScheduleBadge() {
  const btn = $('#dgtf-agent-schedules');
  if (!btn) return;
  try {
    const d = await api('/api/agent/schedules');
    if (!d || !d.ok) return;
    const bad = (d.schedules || []).filter(function (s) {
      return s.last_error || (s.last_status && s.last_status !== 'done');
    });
    btn.textContent = bad.length ? ('定时⚠' + bad.length) : '定时';
    btn.title = bad.length ? (bad.length + ' 个定时任务异常') : 'Super Agent 定时任务';
    if (bad.length && typeof Notification !== 'undefined' && Notification.permission === 'granted'
        && window.__lastScheduleNotify !== bad.length) {
      window.__lastScheduleNotify = bad.length;
      try { new Notification('Super Agent 定时任务异常', {body: bad.length + ' 个任务异常，请查看定时列表'}); } catch (_) {}
    }
    try {
      document.title = (bad.length ? ('⚠' + bad.length + ' · ') : '') + 'Meta-DGTF · 个人工作台';
    } catch (_) {}
  } catch (e) { /* ignore */ }
}

async function loadDgtfAgentSchedules() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    let d = await api('/api/agent/schedules');
    if (!d || !d.ok) { if (msg) msg.textContent = '定时任务读取失败：' + JSON.stringify(d && d.error || d); return; }
    let rows = d.schedules || [];
    const bad = rows.filter(function (s) { return s.last_error || (s.last_status && s.last_status !== 'done'); });
    const warn = bad.length ? ('⚠ ' + bad.length + ' 个定时任务异常\n') : '';
    let text = warn + '定时任务（' + rows.length + '）：\n' + rows.map(function (s) {
      return (s.id || '') + ' | ' + (s.interval_seconds || 0) + 's | ' + (s.enabled ? 'on' : 'off')
        + ' | ' + (s.last_status || '-')
        + (s.last_error ? (' | err=' + String(s.last_error).replace(/\s+/g, ' ').slice(0, 80)) : '')
        + ' | ' + String(s.task || '').slice(0, 60);
    }).join('\n');
    const task = prompt(text + '\n\n新增任务（留空只查看/删除）：');
    if (task) {
      const unsafeEl = $('#dgtf-agent-schedule-unsafe');
      const unsafe = !!(unsafeEl && unsafeEl.checked);
      if (unsafe && !window.confirm('危险：将创建 v2/workspace-write 的无人值守定时任务，确认继续？')) return;
      const sec = prompt('间隔秒数 / 每N分钟 / 每天 HH:MM / daily HH:MM / cron ...', '3600');
      if (sec) {
        let mode = 'interval', atTime = '', cronExpr = '', interval = Number(sec) || 3600;
        const raw = String(sec).trim();
        let dm = raw.match(/^daily\s+(\d{1,2}:\d{2})$/i) || raw.match(/^每天\s*(\d{1,2}:\d{2})$/);
        const cm = raw.match(/^cron\s+(.+)$/i);
        const nm = raw.match(/^每\s*(\d+)\s*分钟$/);
        const hh = raw.match(/^每\s*小时$/);
        if (nm) { interval = Math.max(60, Number(nm[1]) * 60); }
        if (hh) { interval = 3600; }
        if (dm) { mode = 'daily'; atTime = dm[1]; interval = 86400; }
        if (cm) { mode = 'cron'; cronExpr = cm[1].trim(); interval = 60; }
        d = await api('/api/agent/schedules', {method:'POST',headers:{'Content-Type':'application/json'},
          body: JSON.stringify({task: task, interval_seconds: interval, mode: mode, at_time: atTime, cron: cronExpr,
            backend: unsafe ? 'v2' : 'dry', permission: unsafe ? 'workspace-write' : 'read-only', allow_unsafe: unsafe})});
        if (!d || !d.ok) { if (msg) msg.textContent = '定时任务新增失败：' + JSON.stringify(d && d.error || d); return; }
        rows = (d.schedule ? rows.concat([d.schedule]) : rows);
      }
    }
    const del = prompt((rows.length ? rows.map(function (s) { return s.id; }).join('\n') : '无') + '\n\n输入要删除的任务 ID（留空跳过）：');
    if (del) {
      await api('/api/agent/schedules/delete', {method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({id: del})});
    }
    if (msg) msg.textContent = '定时任务已更新；后台每 5s 检查一次，dry 默认只读执行。';
  } catch (e) {
    if (msg) msg.textContent = '定时任务操作失败：' + e.message;
  }
}

async function loadDgtfAgentGit() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = await api('/api/agent/git');
    if (!d || !d.ok) { if (msg) msg.textContent = 'Git 读取失败：' + JSON.stringify(d && d.error || d); return; }
    const st = (d.status || []).slice(0, 12).join('\n');
    const lg = (d.log || []).slice(0, 5).join('\n');
    if (msg) msg.textContent = 'Git 状态（' + (d.status || []).length + ' 项）\n' + st
      + '\n最近提交：\n' + lg;
  } catch (e) {
    if (msg) msg.textContent = 'Git 读取失败：' + e.message;
  }
}

async function loadDgtfAgentCapabilities() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = await api('/api/agent/capabilities');
    if (!d || !d.ok) { if (msg) msg.textContent = '能力读取失败'; return; }
    if (msg) msg.textContent = 'Super Agent · 四子 Agent ' + (d.subagents || []).join('/')
      + '\n功能 ' + (d.features || []).length + ' 项：' + (d.features || []).join('、')
      + '\n工具 ' + (d.tools || []).length + ' 个：' + (d.tools || []).slice(0, 40).join('、');
  } catch (e) {
    if (msg) msg.textContent = '能力读取失败：' + e.message;
  }
}

async function loadDgtfAgentActive() {
  const msg = $('#dgtf-agent-config-msg');
  const btn = $('#dgtf-agent-active');
  try {
    const d = await api('/api/agent/active');
    if (btn) btn.textContent = '运行中：' + (d && d.active || 0);
    if (msg) {
      const runs = (d && d.runs || []).filter(function (x) { return x.running; })
        .map(function (x) { return x.key + ' pid=' + x.pid; });
      msg.textContent = '后台运行：' + (d && d.active || 0)
        + (runs.length ? ('\n' + runs.join('\n')) : '');
    }
  } catch (e) {
    if (msg) msg.textContent = '后台状态读取失败：' + e.message;
  }
}

async function loadDgtfAgentStats() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = await api('/api/agent/stats');
    if (!d || !d.ok) { if (msg) msg.textContent = '统计失败：' + JSON.stringify(d && d.error || d); return; }
    const recent = (d.recent || []).slice(0, 5).map(function (r, i) {
      return (i + 1) + '. ' + (r.status || '?') + ' · tokens=' + (r.tokens || 0)
        + ' · ￥' + (r.cost_cny || 0) + ' · cache=' + (r.cache_hits || 0)
        + ' · repair=' + (r.review_repairs || 0)
        + ' · ' + String(r.task || '').slice(0, 60);
    }).join('\n');
    const cbt = Object.keys(d.cache_by_tool || {}).map(function (k) { return [k, d.cache_by_tool[k]]; })
      .sort(function (a, b) { return b[1] - a[1]; }).slice(0, 6)
      .map(function (x) { return x[0] + '=' + x[1]; }).join(' · ');
    if (msg) msg.textContent = '最近 ' + d.runs + ' 次：done=' + d.done
      + ' blocked=' + d.blocked + ' tokens=' + d.tokens + ' calls=' + d.calls
      + ' cache=' + d.cache_hits + '（' + d.cache_rate + '）'
      + ' done率=' + (d.done_rate || 0) + ' 平均tokens=' + (d.avg_tokens || 0)
      + ' 复核修复=' + (d.review_repairs || 0) + '/' + (d.runs_with_repair || 0) + '次运行'
      + ' 修复字数=' + ((d.repair_delta_sum || 0) >= 0 ? '+' : '') + (d.repair_delta_sum || 0)
      + '(提升' + (d.repair_improved || 0) + '/变差' + (d.repair_worsened || 0) + ')'
      + ' 修复成功率=' + Math.round((d.repair_success_rate || 0) * 100) + '%'
      + (d.repair_success_rate != null && d.repair_success_rate < 0.5 ? ' ⚠' : '')
      + ((d.review_trend || []).length ? ('\n复核修复趋势：' + (function () {
        const tr = d.review_trend || [];
        const mx = Math.max.apply(null, tr.map(function (x) { return Number(x.review_repairs) || 0; }).concat([1]));
        return tr.map(function (x) {
          const n = Math.max(1, Math.round((Number(x.review_repairs) || 0) / mx * 10));
          return x.day + ' ' + x.review_repairs + ' ' + '█'.repeat(n);
        }).join(' · ');
      })()) : '')
      + ' 活跃天=' + (d.active_days || 0) + ' 最佳日=' + (d.best_day || '-')
      + ' 阻断率=' + (d.blocked_rate || 0) + ' 错误率=' + (d.error_rate || 0)
      + ' 健康=' + (d.health_score || 0) + '/' + (d.health_label || '-')
      + ((d.cache_trend || []).length ? ('\n缓存趋势：' + (function () {
        const tr = d.cache_trend || [];
        const mx = Math.max.apply(null, tr.map(function (x) { return Number(x.rate) || 0; }).concat([0.0001]));
        return tr.map(function (x) {
          const n = Math.max(1, Math.round((Number(x.rate) || 0) / mx * 10));
          return x.day + ' ' + x.hits + '/' + x.calls + ' (' + x.rate + ') ' + '█'.repeat(n);
        }).join(' · ');
      })()) : '')
      + ' cost≈￥' + (d.cost_cny || 0) + '（单价 ' + (d.price_cny_per_m || 0) + '/M）'
      + ((d.cost_trend || []).length ? ('\n成本趋势：' + (function () {
        const tr = d.cost_trend || [];
        const mx = Math.max.apply(null, tr.map(function (x) { return Number(x.cost_cny) || 0; }).concat([0.0001]));
        return tr.map(function (x) {
          const n = Math.max(1, Math.round((Number(x.cost_cny) || 0) / mx * 10));
          return x.day + ' ￥' + x.cost_cny + ' ' + '█'.repeat(n);
        }).join(' · ');
      })()) : '')
      + (cbt ? ('\n缓存工具：' + cbt) : '')
      + '\n' + recent;
  } catch (e) {
    if (msg) msg.textContent = '统计失败：' + e.message;
  }
}

async function exportDgtfAgentStats() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const a = document.createElement('a');
    a.href = '/api/agent/stats.csv';
    a.download = 'super-agent-stats.csv';
    document.body.appendChild(a); a.click(); a.remove();
    if (msg) msg.textContent = '统计 CSV 已开始下载';
  } catch (e) {
    if (msg) msg.textContent = '导出失败：' + e.message;
  }
}

async function testDgtfAgentMcp() {
  const msg = $('#dgtf-agent-config-msg');
  const path = val('#dgtf-agent-mcp');
  if (!path) { if (msg) msg.textContent = '请先填写 MCP 配置路径'; return; }
  try {
    const r = await api('/api/agent/mcp/test', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({path: path})
    });
    if (r && r.ok) {
      let extra = '';
      try {
        const inv = await api('/api/super_agent/mcp/inventory?path='
          + encodeURIComponent(path));
        if (inv && inv.ok && (inv.servers || []).length) {
          extra = ' · ' + inv.servers.map(function (s) {
            return (s.name || '') + '：工具' + (s.tools || []).length
              + ' / 资源' + (s.resources || []).length
              + ' / 提示' + (s.prompts || []).length
              + (s.ok ? '' : ('（' + (s.error || '失败') + '）'));
          }).join('；');
        }
      } catch (_) {}
      if (msg) msg.textContent = 'MCP 可用：' + (r.servers || []).join(',')
        + ' · ' + (r.count || 0) + ' 个工具 · ' + (r.tools || []).join(', ')
        + extra;
    } else {
      if (msg) msg.textContent = 'MCP 测试失败：' + JSON.stringify(r && r.error || r).slice(0, 600);
    }
  } catch (e) {
    if (msg) msg.textContent = 'MCP 测试失败：' + e.message;
  }
}

async function loadDgtfAgentSkills() {
  const info = $('#dgtf-agent-skills-info');
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = await api('/api/agent/skills');
    const names = ((d && d.skills) || []).map(function (x) {
      return x.name + (x.title ? '（' + x.title + '）' : '');
    });
    if (info) info.textContent = names.length ? '技能：' + names.join('、') : '技能：无';
    if (msg) msg.textContent = names.length ? ('可用技能：' + names.join('、')) : '暂无技能';
    const sel = $('#dgtf-agent-skill-select');
    if (sel) {
      sel.innerHTML = '<option value="">选择技能查看</option>';
      ((d && d.skills) || []).forEach(function (x) {
        const o = document.createElement('option');
        o.value = x.name; o.textContent = x.name;
        sel.appendChild(o);
      });
    }
  } catch (e) {
    if (info) info.textContent = '技能加载失败';
  }
}

async function exportDgtfAgentTrace() {
  const sel = $('#dgtf-agent-session');
  const sid = (sel && sel.value) || dgtfAgentSession || '';
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  try {
    const d = await api('/api/agent/sessions/' + encodeURIComponent(sid) + '/trace');
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'super-agent-trace-' + sid + '.json';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    if (msg) msg.textContent = '已导出轨迹：' + ((d.events || []).length) + ' 条事件';
  } catch (e) {
    if (msg) msg.textContent = '导出失败：' + e.message;
  }
}


async function deleteDgtfAgentSession() {
  const sel = $('#dgtf-agent-session');
  const sid = (sel && sel.value) || dgtfAgentSession || '';
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  if (!window.confirm('删除会话 ' + sid + '？该操作删除 trace/session/checkpoint 文件。')) return;
  try {
    const d = dgtfShellFetch('/api/agent/sessions/delete', {method:'POST',headers:{'Content-Type':'application/json'},
      body: JSON.stringify({session_id: sid})});
    if (!d || !d.ok) { if (msg) msg.textContent = '删除失败：' + JSON.stringify(d && d.error || d); return; }
    dgtfAgentSession = '';
    if (sel) sel.value = '';
    try { localStorage.removeItem('dgtf_agent_session'); } catch (_) {}
    if (msg) msg.textContent = '已删除会话：' + sid + '（' + (d.removed || []).length + ' 个文件）';
    loadDgtfAgentSessions();
  } catch (e) {
    if (msg) msg.textContent = '删除失败：' + e.message;
  }
}


async function showDgtfAgentReviews() {
  const sel = $('#dgtf-agent-session');
  const sid = (sel && sel.value) || dgtfAgentSession || '';
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  try {
    const d = dgtfShellFetch('/api/agent/sessions/reviews?id=' + encodeURIComponent(sid));
    if (!d || !d.ok) { if (msg) msg.textContent = '复核记录读取失败：' + JSON.stringify(d && d.error || d); return; }
    const rows = d.events || [];
    if (msg) msg.textContent = '复核记录（' + sid + '，' + rows.length + ' 条）\n'
      + rows.map(function (e) {
          return e.type + (e.phase ? ('[' + e.phase + ']') : '') + (e.review_repairs ? (' repairs=' + e.review_repairs) : '')
            + '：' + String(e.text || '').slice(0, 220);
        }).join('\n');
  } catch (e) {
    if (msg) msg.textContent = '复核记录读取失败：' + e.message;
  }
}


async function showDgtfAgentFullchain() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/fullchain');
    if (!d || !d.ok) {
      if (msg) msg.textContent = '全链路状态失败：' + JSON.stringify((d && d.error) || d);
      return;
    }
    const c = d.components || {};
    const lines = ['V2 全链路：' + ((d.chain || []).join(' → '))];
    lines.push('App：' + (((c.app || {}).version) || '-'));
    lines.push('Agent：' + (((c.agent || {}).version) || '-'));
    lines.push('V2 引擎：' + (((c.v2_engine || {}).version) || '-')
      + ' · final_review=' + !!(c.v2_engine || {}).final_review
      + ' · state_machine_review=' + !!(c.v2_engine || {}).state_machine_review
      + ' · review_gray=' + !!(c.v2_engine || {}).review_gray);
    const r = c.review || {};
    lines.push('复核：repairs=' + (r.review_repairs || 0)
      + ' · success=' + (r.repair_success_runs || 0)
      + ' · failed=' + (r.repair_failed_runs || 0)
      + ' · rate=' + Math.round((r.repair_success_rate || 0) * 100) + '%');
    const h = d.health || {};
    lines.push('健康：' + (h.score || 0) + ' ' + (h.grade || '-')
      + ((h.alerts || []).length ? (' · 告警=' + h.alerts.join(',')) : ''));
    if (msg) msg.textContent = lines.join('\n');
    if ((h.alerts || []).length && typeof Notification !== 'undefined'
        && Notification.permission === 'granted') {
      const key = h.score + ':' + h.alerts.join(',');
      if (window.__lastFullchainAlert !== key) {
        window.__lastFullchainAlert = key;
        try { new Notification('V2 全链路健康告警', {body: (h.score || 0) + ' ' + (h.grade || '') + ' · ' + h.alerts.join(',')}); } catch (_) {}
      }
    }
  } catch (e) {
    if (msg) msg.textContent = '全链路状态失败：' + e.message;
  }
}


function exportDgtfAgentReviews() {
  const sel = $('#dgtf-agent-session');
  const sid = (sel && sel.value) || dgtfAgentSession || '';
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  try {
    const d = dgtfShellFetch('/api/agent/sessions/reviews?id=' + encodeURIComponent(sid));
    if (!d || !d.ok) { if (msg) msg.textContent = '导出失败：' + JSON.stringify((d && d.error) || d); return; }
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'agent-reviews-' + sid + '.json';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    if (msg) msg.textContent = '已导出复核记录：' + sid + '（' + ((d.events || []).length) + ' 条）';
  } catch (e) {
    if (msg) msg.textContent = '导出失败：' + e.message;
  }
}


async function showDgtfAgentExecution() {
  const sel = $('#dgtf-agent-session');
  const sid = (sel && sel.value) || dgtfAgentSession || '';
  const msg = $('#dgtf-agent-config-msg');
  if (!sid) { if (msg) msg.textContent = '请先选择一个历史会话'; return; }
  try {
    const d = dgtfShellFetch('/api/agent/fullchain/unified?id=' + encodeURIComponent(sid));
    if (!d || !d.ok) { if (msg) msg.textContent = '统一状态机失败：' + JSON.stringify((d && d.error) || d); return; }
    const u = d.unified || {};
    const ex = u.execution || {};
    const a = ex.agent || {};
    const m = ex.mainchain || {};
    const rv = a.review || {};
    const lines = ['统一状态机：' + (u.schema || '-'),
      'single_state_machine：' + !!(u.single_state_machine),
      'run_id：' + (u.run_id || sid) + ' · final=' + (u.final_status || '-'),
      'Agent 阶段：' + ((a.phases || []).length) + ' · 事件：' + ((a.events || []).length),
      '主链层：' + ((m.layers || []).join(' → ') || '-'),
      '复核：repairs=' + (rv.review_repairs || 0),
      '统一 trace：' + ((ex.trace || []).length) + ' 条',
      '落盘：' + ((d.stored || '-').split('\\').pop() || '-')
      + ' · 模式：' + (d.playback ? '回放' : '实时')];
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = '统一状态机失败：' + e.message;
  }
}


async function runDgtfAgentMainchain() {
  const msg = $('#dgtf-agent-config-msg');
  const q = window.prompt('V2 主链测试问题', '检查工作区并给出结论');
  if (!q) return;
  try {
    const d = dgtfShellFetch('/api/agent/fullchain/mainchain?q=' + encodeURIComponent(q));
    if (!d || !d.ok) { if (msg) msg.textContent = '主链运行失败：' + JSON.stringify((d && d.error) || d); return; }
    const u = d.unified || {};
    const ex = u.execution || {};
    const lines = ['主链运行：' + q,
      'schema：' + (u.schema || '-') + ' · single=' + !!(u.single_state_machine),
      'final：' + (u.final_status || '-') + ' · quality=' + (d.quality || 0),
      '主链层：' + (((ex.mainchain || {}).layers || []).join(' → ') || '-'),
      'stop：' + (d.stop_reason || '-'),
      '落盘：' + ((d.stored || '-').split('\\').pop() || '-')];
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = '主链运行失败：' + e.message;
  }
}


async function showDgtfAgentUnifiedHistory() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/fullchain/history');
    if (!d || !d.ok) { if (msg) msg.textContent = '统一历史失败：' + JSON.stringify((d && d.error) || d); return; }
    const rows = d.rows || [];
    if (!rows.length) { if (msg) msg.textContent = '暂无统一状态历史'; return; }
    const lines = ['统一状态历史：' + rows.length + ' 条'];
    rows.slice(0, 20).forEach(function (r) {
      lines.push(r.session_id + ' · ' + (r.final_status || '-')
        + ' · phases=' + (r.phases || 0)
        + ' · layers=' + ((r.layers || []).join('/') || '-')
        + ' · repairs=' + (r.review_repairs || 0));
    });
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = '统一历史失败：' + e.message;
  }
}


async function showDgtfAgentProduction() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/fullchain/production/latest');
    if (!d || !d.ok) { if (msg) msg.textContent = '生产适配失败：' + JSON.stringify((d && d.error) || d); return; }
    const lines = ['生产适配：' + (d.source || '-'),
      'schema：' + (d.schema || '-'),
      '问题：' + String(d.question || '').slice(0, 120),
      '层：' + ((d.layers || []).join(' → ') || '-'),
      '落盘：' + ((d.stored || '-').split('\\\\').pop() || '-'),
      '自动复核：' + (((d.review || {}).negative) ? '负向' : '正向')
        + ' · ' + String((d.review || {}).review || '').slice(0, 160)
        + ((((d.review || {}).repair_hints) || []).length
          ? ('\n修复建议：' + d.review.repair_hints.join('；')) : ''),
      '答案预览：' + String(d.answer || '').slice(0, 160)];
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = '生产适配失败：' + e.message;
  }
}


async function runDgtfAgentV2Main(mode) {
  const msg = $('#dgtf-agent-config-msg');
  const mm = mode === 'llm' ? 'llm' : (mode === 'workspace' ? 'workspace' : 'auto');
  const q = window.prompt(mm === 'llm' ? '独立 V2 主链（LLM）任务' : '独立 V2 主链任务', '检查工作区');
  if (!q) return;
  try {
    const d = dgtfShellFetch('/api/agent/v2main/run', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task: q, mode: mm})
    });
    if (!d || !d.ok) {
      if (msg) msg.textContent = 'V2 主链失败：' + String((d && (d.error || d.status)) || JSON.stringify(d));
      return;
    }
    const lines = ['独立 V2 主链：' + (d.run_id || '-'),
      'schema：' + (d.schema || '-') + ' · status=' + (d.status || '-') + ' · mode=' + mm + ((d.fallback_reason) ? (' · fallback=' + d.fallback_reason) : ''),
      '层：' + ((d.lanes || []).join(' → ') || '-'),
      '复核：repairs=' + (((d.review || {}).review_repairs) || 0),
      '落盘：' + ((d.saved || '-').split('\\').pop() || '-'),
      '答案预览：' + String(d.answer || '').slice(0, 300)];
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = 'V2 主链失败：' + e.message;
  }
}


async function showDgtfAgentV2MainHistory() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/history');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 历史失败：' + JSON.stringify((d && d.error) || d); return; }
    const rows = d.rows || [];
    const lines = ['独立 V2 主链历史：' + rows.length + ' 条'];
    rows.slice(0, 20).forEach(function (r) {
      lines.push((r.run_id || '-') + ' · ' + (r.status || '-')
        + ' · ' + (r.mode || '-') + ' · chars=' + (r.answer_chars || 0)
        + ' · repairs=' + (r.review_repairs || 0));
    });
    if (msg) msg.textContent = lines.join('\n');
  } catch (e) {
    if (msg) msg.textContent = 'V2 历史失败：' + e.message;
  }
}


async function showDgtfAgentV2MainStats() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/stats');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 统计失败：' + JSON.stringify((d && d.error) || d); return; }
    if (msg) msg.textContent = [
      '独立 V2 主链统计',
      '运行：' + (d.total || 0) + ' · done=' + (d.done || 0) + ' · error=' + (d.error || 0),
      '平均答案字数：' + (d.avg_chars || 0),
      '复核修复：' + (d.review_repairs || 0) + ' · 回退运行：' + (d.fallbacks || 0),
      '模式：' + JSON.stringify(d.modes || {})
    ].join('\n');
  } catch (e) {
    if (msg) msg.textContent = 'V2 统计失败：' + e.message;
  }
}


async function showDgtfAgentV2MainDetail() {
  const msg = $('#dgtf-agent-config-msg');
  const rid = window.prompt('V2 主链 run_id', '');
  if (!rid) return;
  try {
    const d = dgtfShellFetch('/api/agent/v2main/detail?id=' + encodeURIComponent(rid));
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 详情失败：' + JSON.stringify((d && d.error) || d); return; }
    const s = d.snapshot || {};
    if (msg) msg.textContent = [
      'V2 主链详情：' + (d.run_id || rid),
      '状态：' + (s.status || '-') + ' · state=' + (s.state || '-'),
      '层：' + ((s.lanes || []).map(function (x) { return x.lane + ':' + x.status; }).join(' → ') || '-'),
      '复核修复：' + (((s.review || {}).review_repairs) || 0),
      'trace：' + (d.trace || 0) + ' 条 · 答案 ' + (d.answer_chars || 0) + ' 字',
      '时间线：',
      ((s.trace || []).slice(-12).map(function (ev) {
        return '  ' + String(ev.phase || '-') + ' / ' + String(ev.type || '-');
      }).join('\n') || '  -'),
      '答案预览：' + String(s.answer || '').slice(0, 250)
    ].join('\n');
  } catch (e) {
    if (msg) msg.textContent = 'V2 详情失败：' + e.message;
  }
}


async function showDgtfAgentV2MainHealth() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/health');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 健康失败：' + JSON.stringify((d && d.error) || d); return; }
    if (msg) msg.textContent = [
      '独立 V2 主链健康：' + (d.score || 0) + ' ' + (d.grade || '-'),
      '运行：' + (d.total || 0) + ' · done=' + (d.done || 0) + ' · error=' + (d.error || 0),
      'done率：' + Math.round((d.done_rate || 0) * 100) + '% · 平均字数：' + (d.avg_chars || 0),
      '告警：' + (((d.alerts || []).length) ? d.alerts.join(',') : '无')
    ].join('\n');
    const _alerts = (d.alerts || []).filter(function (x) { return x !== 'remote_disabled'; });
    if (_alerts.length && typeof Notification !== 'undefined'
        && Notification.permission === 'granted') {
      const _key = _alerts.join(',');
      if (window.__lastV2CostAlert !== _key) {
        window.__lastV2CostAlert = _key;
        try { new Notification('Super Agent 远程成本告警', {body: _alerts.join(',')}); } catch (_) {}
      }
    }
    if ((d.alerts || []).length && typeof Notification !== 'undefined'
        && Notification.permission === 'granted') {
      const key = String(d.score) + ':' + d.alerts.join(',');
      if (window.__lastV2HealthAlert !== key) {
        window.__lastV2HealthAlert = key;
        try { new Notification('V2 主链健康告警',
          {body: String(d.score) + ' ' + String(d.grade || '') + ' · ' + d.alerts.join(',')}); } catch (_) {}
      }
    }
  } catch (e) {
    if (msg) msg.textContent = 'V2 健康失败：' + e.message;
  }
}


async function exportDgtfAgentV2Main() {
  const msg = $('#dgtf-agent-config-msg');
  const rid = window.__lastV2RunId || window.prompt('V2 主链 run_id', '');
  if (!rid) { if (msg) msg.textContent = '没有可导出的 V2 主链运行'; return; }
  try {
    const d = dgtfShellFetch('/api/agent/v2main/detail?id=' + encodeURIComponent(rid));
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 导出失败：' + JSON.stringify((d && d.error) || d); return; }
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'v2main-' + rid + '.json';
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    if (msg) msg.textContent = '已导出 V2 主链：' + rid;
  } catch (e) {
    if (msg) msg.textContent = 'V2 导出失败：' + e.message;
  }
}

async function showDgtfAgentV2MainCost() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/cost');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 成本失败：' + JSON.stringify(d); return; }
    if (msg) msg.textContent = [
      'V2 成本缓存：' + (d.cache_entries || 0) + ' 条 / ' + (d.cache_bytes || 0) + ' B',
      '整运行缓存：' + (d.run_cache_entries || 0) + ' 条 / ' + (d.run_cache_bytes || 0) + ' B',
      '调用：' + (d.calls || 0) + ' · 命中：' + (d.hits || 0) + ' · 命中率：' + Math.round((d.hit_rate || 0) * 100) + '%',
      '估算节省 tokens：' + (d.estimated_saved_tokens || 0),
      '本地优先：' + (d.local_first ? '是' : '否') + ' · 本地可用：' + (d.local_available ? '是' : '否'),
      '远程 API：1h ' + (d.remote_runs_1h || 0) + '/' + (d.remote_hourly_cap || 0) + ' · 24h ' + (d.remote_runs_24h || 0) + '/' + (d.remote_daily_cap || 0) + ' · 剩余 ' + (d.remote_remaining < 0 ? '不限' : d.remote_remaining),
      '远程 tokens：' + (d.remote_tokens_24h || 0) + '/' + (d.remote_token_budget || 0),
      '按来源：' + Object.keys(d.by_source || {}).map(function(k){var v=d.by_source[k]; return k+'='+(v.runs||0)+'次/'+(v.saved_tokens||0)+'tok';}).join(' · '),
      '告警：' + (((d.alerts || []).length) ? d.alerts.join(',') : '无')
    ].join('\n');
  } catch (e) { if (msg) msg.textContent = 'V2 成本失败：' + e.message; }
}

async function showDgtfAgentOverview() {
  const box = $('#dgtf-agent-overview');
  if (!box) return;
  try {
    const h = dgtfShellFetch('/api/agent/v2main/health');
    const c = dgtfShellFetch('/api/agent/v2main/cost');
    const s = dgtfShellFetch('/api/agent/v2main/stats');
    const hist = dgtfShellFetch('/api/agent/v2main/history?limit=1');
    const app = dgtfShellFetch('/api/health');
    const last = (hist && ((hist.rows && hist.rows[0]) || (hist.runs && hist.runs[0]))) || {};
    box.textContent = [
      'Super Agent · Mate-DGTF 灵魂 v1 · App ' + ((app && app.app && app.app.version) || '-') + ' · 健康 ' + ((h && h.score) || 0) + ' ' + ((h && h.grade) || '') + ' · 模式 ' + ((s && s.modes && Object.keys(s.modes).join('/')) || '-'),
      '后端：dgtf_super_agent / dry · 本地优先：' + ((c && c.local_available) ? '可用' : '不可用') + ' · 缓存命中率：' + Math.round(((c && c.hit_rate) || 0) * 100) + '%',
      '节省 tokens：' + ((c && c.estimated_saved_tokens) || 0) + ' · 整运行缓存：' + ((c && c.run_cache_entries) || 0) + ' 条 · 来源：' + Object.keys((c && c.by_source) || {}).join('/'),
      '降级：' + ((c && c.fallback_count) || 0) + ' 次 · 本地重试：' + ((c && c.retry_count) || 0) + ' 次 · 远程24h：' + ((c && c.remote_runs_24h) || 0) + '/' + ((c && c.remote_daily_cap) || 0),
      '零模型任务：' + ((c && c.zero_model_runs) || 0) + ' 次 · 占比：' + Math.round(((c && c.zero_model_rate) || 0) * 100) + '% · 缓存复用：' + ((c && c.cached_runs) || 0) + ' 次',
      '平均质量：' + ((c && c.avg_quality) || 0) + ' · 阈值：' + ((c && c.quality_threshold) || 50) + ' · 告警台账：' + ((c && c.alert_log_count) || 0) + ' 条',
      '质量分布：<60 ' + (((c && c.quality_distribution) || {}).low || 0) + ' · 60-79 ' + (((c && c.quality_distribution) || {}).mid || 0) + ' · 80+ ' + (((c && c.quality_distribution) || {}).high || 0),
      '最近告警：' + (((c && c.last_alert && c.last_alert.alerts) || []).join(',') || '无'),
      '最近运行：' + (last.run_id || '-') + ' · ' + (last.status || '-') + ' · ' + (last.answer_chars || 0) + ' 字'
    ].join('\n');
  } catch (e) { box.textContent = 'Super Agent 概览失败：' + e.message; }
}

async function showDgtfAgentV2MainTrend() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/cost');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 趋势失败：' + JSON.stringify(d); return; }
    const recent = d.recent || [];
    const vals = recent.map(function (x) { return Number(x.saved_tokens || 0); });
    const max = Math.max(1, Math.max.apply(null, vals));
    const chars = '▁▂▃▄▅▆▇█';
    const spark = vals.map(function (v) { return chars[Math.min(7, Math.floor(v / max * 7))]; }).join('');
    const rows = recent.map(function (x, i) {
      return (i + 1) + '. ' + (x.source || '-') + (x.cached ? ' [缓存]' : '') + ' · ' + (x.saved_tokens || 0) + ' tok';
    });
    const srcRows = Object.keys(d.by_source || {}).map(function (k) {
      const v = d.by_source[k];
      return k + '：' + (v.runs || 0) + ' 次 / ' + (v.saved_tokens || 0) + ' tok';
    });
    const qv = (d.quality_recent || []);
    const qchars = '▁▂▃▄▅▆▇█';
    const qspark = qv.map(function (v) { return qchars[Math.min(7, Math.max(0, Math.floor(Number(v) / 100 * 7)))]; }).join('');
    if (msg) msg.textContent = ['成本趋势：' + (spark || '-'), '质量趋势：' + (qspark || '-')].concat(rows).concat([
      '24h 远程：' + (d.remote_runs_24h || 0) + '/' + (d.remote_daily_cap || 0),
      '按来源：'
    ]).concat(srcRows).join('\n');
  } catch (e) { if (msg) msg.textContent = 'V2 趋势失败：' + e.message; }
}

async function exportDgtfAgentV2Cost() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/cost/report');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 成本导出失败：' + JSON.stringify(d); return; }
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'super-agent-cost-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    if (msg) msg.textContent = '已导出 Super Agent 成本报告';
  } catch (e) { if (msg) msg.textContent = 'V2 成本导出失败：' + e.message; }
}

async function exportDgtfAgentAll() {
  const msg = $('#dgtf-agent-config-msg');
  try {
    const d = dgtfShellFetch('/api/agent/v2main/export');
    if (!d || !d.ok) { if (msg) msg.textContent = 'V2 全导出失败：' + JSON.stringify(d); return; }
    const blob = new Blob([JSON.stringify(d, null, 2)], {type: 'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'super-agent-export-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    if (msg) msg.textContent = '已导出 Super Agent 完整记录';
  } catch (e) { if (msg) msg.textContent = 'V2 全导出失败：' + e.message; }
}

function bindDgtfAgentSessions() {
  const sel = $('#dgtf-agent-session');
  if (sel) sel.addEventListener('change', function () {
    const sid = sel.value || '';
    dgtfAgentSession = sid;
    try {
      if (sid) localStorage.setItem('dgtf_agent_session', sid);
      else localStorage.removeItem('dgtf_agent_session');
    } catch (_) {}
    const m = $('#dgtf-agent-config-msg');
    if (m) m.textContent = sid ? ('会话：' + sid) : '新会话';
  });
  const lt = $('#dgtf-agent-load-trace');
  if (lt) lt.addEventListener('click', loadDgtfAgentTrace);
  const et = $('#dgtf-agent-export-trace');
  if (et) et.addEventListener('click', exportDgtfAgentTrace);
  const rs = $('#dgtf-agent-resume');
  if (rs) rs.addEventListener('click', resumeSuperAgent);
  const nt = $('#dgtf-agent-notify');
  if (nt) nt.addEventListener('click', toggleDgtfNotify);
  const stbtn = $('#dgtf-agent-stats');
  if (stbtn) stbtn.addEventListener('click', loadDgtfAgentStats);
  const sexbtn = $('#dgtf-agent-stats-export');
  if (sexbtn) sexbtn.addEventListener('click', exportDgtfAgentStats);
  const actbtn = $('#dgtf-agent-active');
  if (actbtn) actbtn.addEventListener('click', loadDgtfAgentActive);
  const capsbtn = $('#dgtf-agent-caps');
  if (capsbtn) capsbtn.addEventListener('click', loadDgtfAgentCapabilities);
  const gitbtn = $('#dgtf-agent-git');
  if (gitbtn) gitbtn.addEventListener('click', loadDgtfAgentGit);
  const schedbtn = $('#dgtf-agent-schedules');
  if (schedbtn) schedbtn.addEventListener('click', loadDgtfAgentSchedules);
  refreshDgtfScheduleBadge();
  setInterval(refreshDgtfScheduleBadge, 30000);
  const notifyBtn = $('#dgtf-agent-notify');
  if (notifyBtn) notifyBtn.addEventListener('click', function () {
    if (typeof Notification === 'undefined') { alert('当前浏览器不支持通知'); return; }
    Notification.requestPermission().then(function (p) {
      const msg = $('#dgtf-agent-config-msg');
      if (msg) msg.textContent = p === 'granted' ? '通知已开启' : ('通知权限：' + p);
    });
  });
  const shellbtn = $('#dgtf-agent-shell');
  if (shellbtn) shellbtn.addEventListener('click', runDgtfAgentShell);
  const shelllive = $('#dgtf-agent-shell-live');
  if (shelllive) shelllive.addEventListener('click', dgtfShellOpen);
  const shellopen = $('#dgtf-shell-open');
  if (shellopen) shellopen.addEventListener('click', dgtfShellOpen);
  const shellclose = $('#dgtf-shell-close');
  if (shellclose) shellclose.addEventListener('click', dgtfShellClose);
  const shellsend = $('#dgtf-shell-send');
  if (shellsend) shellsend.addEventListener('click', dgtfShellSend);
  const shellinput = $('#dgtf-shell-input');
  if (shellinput) shellinput.addEventListener('keydown', function (e) { if (e.key === 'Enter') dgtfShellSend(); });
  updateDgtfNotifyButton();
  const sk = $('#dgtf-agent-skills');
  if (sk) sk.addEventListener('click', loadDgtfAgentSkills);
  const mcpTest = $('#dgtf-agent-mcp-test');
  if (mcpTest) mcpTest.addEventListener('click', testDgtfAgentMcp);
  const sksel = $('#dgtf-agent-skill-select');
  if (sksel) sksel.addEventListener('change', async function () {
    const name = sksel.value;
    const msg = $('#dgtf-agent-config-msg');
    if (!name) return;
    try {
      const d = await api('/api/agent/skills/' + encodeURIComponent(name));
      if (d && d.ok && msg) msg.textContent = (d.title || name) + '\n' + String(d.content || '').slice(0, 1200);
    } catch (e) {
      if (msg) msg.textContent = '技能读取失败：' + e.message;
    }
  });
  const db = $('#dgtf-agent-delete-session');
  if (db) db.addEventListener('click', deleteDgtfAgentSession);
  const rv = $('#dgtf-agent-reviews');
  if (rv) rv.addEventListener('click', showDgtfAgentReviews);
  const ex = $('#dgtf-agent-export-reviews');
  if (ex) ex.addEventListener('click', exportDgtfAgentReviews);
  const fc = $('#dgtf-agent-fullchain');
  if (fc) fc.addEventListener('click', showDgtfAgentFullchain);
  const ux = $('#dgtf-agent-execution');
  if (ux) ux.addEventListener('click', showDgtfAgentExecution);
  const mc = $('#dgtf-agent-mainchain');
  if (mc) mc.addEventListener('click', runDgtfAgentMainchain);
  const uh = $('#dgtf-agent-unified-history');
  if (uh) uh.addEventListener('click', showDgtfAgentUnifiedHistory);
  const pr = $('#dgtf-agent-production');
  if (pr) pr.addEventListener('click', showDgtfAgentProduction);
  const v2 = $('#dgtf-agent-v2main');
  if (v2) v2.addEventListener('click', function () { runDgtfAgentV2Main('auto'); });
  const v2l = $('#dgtf-agent-v2main-llm');
  if (v2l) v2l.addEventListener('click', function () { runDgtfAgentV2Main('llm'); });
  const v2h = $('#dgtf-agent-v2main-history');
  if (v2h) v2h.addEventListener('click', showDgtfAgentV2MainHistory);
  const v2s = $('#dgtf-agent-v2main-stats');
  if (v2s) v2s.addEventListener('click', showDgtfAgentV2MainStats);
  const v2d = $('#dgtf-agent-v2main-detail');
  if (v2d) v2d.addEventListener('click', showDgtfAgentV2MainDetail);
  const v2hh = $('#dgtf-agent-v2main-health');
  if (v2hh) v2hh.addEventListener('click', showDgtfAgentV2MainHealth);
  const v2ex = $('#dgtf-agent-v2main-export');
  if (v2ex) v2ex.addEventListener('click', exportDgtfAgentV2Main);
  const v2ct = $('#dgtf-agent-v2main-cost');
  if (v2ct) v2ct.addEventListener('click', showDgtfAgentV2MainCost);
  const v2ov = $('#dgtf-agent-v2main-overview');
  if (v2ov) v2ov.addEventListener('click', showDgtfAgentOverview);
  const v2tr = $('#dgtf-agent-v2main-trend');
  if (v2tr) v2tr.addEventListener('click', showDgtfAgentV2MainTrend);
  const v2ce = $('#dgtf-agent-v2main-cost-export');
  if (v2ce) v2ce.addEventListener('click', exportDgtfAgentV2Cost);
  const v2ae = $('#dgtf-agent-v2main-export-all');
  if (v2ae) v2ae.addEventListener('click', exportDgtfAgentAll);
  const ub = $('#dgtf-agent-unbind-dsh');
  if (ub) ub.addEventListener('click', async function () {
    const _sid = dgtfAgentSession || (sel && sel.value) || '';
    const m = $('#dgtf-agent-config-msg');
    if (!_sid) { if (m) m.textContent = '请先选择本地会话'; return; }
    try {
      const r = await api('/api/agent/local/unbind', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({local_session_id: _sid}), timeout_ms: 30000});
      if (m) m.textContent = r && r.ok ? '已解绑 DSH 执行会话' : '解绑失败';
      loadDgtfAgentSessions();
    } catch (e) { if (m) m.textContent = '解绑失败：' + e.message; }
  });
  const sw = $('#dgtf-agent-switch-dsh');
  if (sw) sw.addEventListener('click', async function () {
    const _sid = dgtfAgentSession || (sel && sel.value) || '';
    const m = $('#dgtf-agent-config-msg');
    if (!_sid) { if (m) m.textContent = '请先选择本地会话'; return; }
    try {
      const r = await api('/api/agent/local/switch', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({local_session_id: _sid}), timeout_ms: 60000});
      if (m) m.textContent = r && r.ok
        ? ('已切换执行会话：' + String(r.dsh_session_id || '').slice(0, 18))
        : '切换失败';
      loadDgtfAgentSessions();
    } catch (e) { if (m) m.textContent = '切换失败：' + e.message; }
  });
  const be = $('#dgtf-agent-bind-existing');
  if (be) be.addEventListener('click', async function () {
    const _sid = dgtfAgentSession || (sel && sel.value) || '';
    const m = $('#dgtf-agent-config-msg');
    if (!_sid) { if (m) m.textContent = '请先选择本地会话'; return; }
    const _target = String(prompt('输入已有 DSH 会话 ID：') || '').trim();
    if (!_target) return;
    try {
      const r = await api('/api/agent/local/switch', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({local_session_id: _sid, dsh_session_id: _target}),
        timeout_ms: 30000});
      if (m) m.textContent = r && r.ok
        ? ('已绑定现有会话：' + _target.slice(0, 18))
        : '绑定失败';
      loadDgtfAgentSessions();
    } catch (e) { if (m) m.textContent = '绑定失败：' + e.message; }
  });
  const am = $('#dgtf-agent-apply-mode');
  if (am) am.addEventListener('click', async function () {
    const _sid = dgtfAgentSession || (sel && sel.value) || '';
    const m = $('#dgtf-agent-config-msg');
    if (!_sid) { if (m) m.textContent = '请先选择本地会话'; return; }
    const _modeEl = $('#dgtf-agent-exec-mode');
    const _mode = _modeEl ? String(_modeEl.value || 'main') : 'main';
    try {
      const _payload = {local_session_id: _sid};
      if (_mode === 'main') _payload.mode = 'main';
      const r = await api('/api/agent/local/switch', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(_payload), timeout_ms: 60000});
      if (m) m.textContent = r && r.ok
        ? ('执行模式：' + (_mode === 'main' ? '主会话执行' : '独立执行')
           + ' · ' + String(r.dsh_session_id || '').slice(0, 18))
        : '执行模式切换失败';
      loadDgtfAgentSessions();
    } catch (e) { if (m) m.textContent = '执行模式切换失败：' + e.message; }
  });
  const cl = $('#dgtf-agent-cleanup');
  if (cl) cl.addEventListener('click', async function () {
    const m = $('#dgtf-agent-config-msg');
    cl.disabled = true;
    try {
      const r = await api('/api/agent/local/cleanup', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({max_age_s: 0}), timeout_ms: 60000});
      if (m) m.textContent = r && r.ok
        ? ('已清理 ' + String(r.count || 0) + ' 个已完成绑定')
        : '清理失败';
      loadDgtfAgentSessions();
      if (typeof loadLocalJobs === 'function') loadLocalJobs();
    } catch (e) { if (m) m.textContent = '清理失败：' + e.message; }
    cl.disabled = false;
  });
  const nb = $('#dgtf-agent-new-session');
  if (nb) nb.addEventListener('click', function () {
    dgtfAgentSession = '';
    try { localStorage.removeItem('dgtf_agent_session'); } catch (_) {}
    if (sel) sel.value = '';
    const m = $('#dgtf-agent-config-msg');
    if (m) m.textContent = '新会话';
  });
  loadDgtfAgentSessions();
}

/* ═════════════════════════════════════════════════════════════════════
   ★★ 2026-11-18 二次收敛（用户要求：撤「SA 运行」页，配置并回配置页）：
   · DSH 配置（原本配置页已有）/ DSH 接管开关 / 本地并发——这些**真配置**
     全部收进 SA 配置页；
   · 其余运行 / 观测 / 操作区块不再露在界面里，收进一个 display:none 的
     隐藏容器（DOM、事件、轮询、接口全部保留，只是没有入口；以后要恢复，
     把这个容器的 display 去掉即可）。
   配置页最终只剩：
     预设摘要 / 后端与模型 / 任务执行（含复核与远程）/ 本地执行 /
     自定义指令 / DSH 配置（含两个接管开关）/ 记忆（EML）灰度策略
   ═════════════════════════════════════════════════════════════════════ */
const SA_CONFIG_SECTION_IDS = [
  'sa-backend-model-sec', 'sa-exec-sec', 'sa-local-config-sec',
  'sa-instructions-sec', 'sa-dsh-config-sec', 'sa-memory-policy-sec'
];

function _saMakeSection(id, title, hint) {
  const sec = document.createElement('section');
  sec.className = 'sa-sec';
  sec.id = id;
  sec.innerHTML = '<div class="sa-sec-h">' + title + '</div>'
    + (hint ? '<div class="muted" style="font-size:10.5px;margin:0 0 6px;line-height:1.5">' + hint + '</div>' : '');
  return sec;
}

function layoutSaConfigPage() {
  const cfgBox = $('#dgtf-agent-config-box');
  if (!cfgBox || cfgBox.dataset.layouted === '1') return;
  const host = cfgBox.parentElement || cfgBox;
  let hidden = $('#sa-ops-hidden');
  if (!hidden) {
    hidden = document.createElement('div');
    hidden.id = 'sa-ops-hidden';
    hidden.style.display = 'none';
    host.appendChild(hidden);
  }

  /* ① DSH 接管开关（真配置：/api/agent/config 的 dsh_takeover）。
        从「DSH 动作」区搬进「DSH 配置」区，紧跟「由 DSH 接管 Super Agent」；
        它沿用原来的「切换即保存」行为，所以把回显行 #dgtf-agent-dsh-takeover-out 也搬过来。 */
  const take = $('#dgtf-agent-dsh-takeover-toggle');
  const dshSec = $('#sa-dsh-config-sec');
  if (take && dshSec) {
    const label = take.closest('label') || take;
    const superTake = $('#dgtf-agent-dsh-take-super');
    const row = superTake && superTake.closest('label');
    /* 两个接管开关用同一套行样式，避免一个 34px、一个 26px 的参差。 */
    const rowStyle = 'display:flex;align-items:center;gap:6px;font-size:11.5px;'
      + 'color:var(--t2);margin:0 0 4px;min-height:26px';
    if (row) row.style.cssText = rowStyle;
    label.style.cssText = rowStyle;
    if (row && row.parentElement === dshSec) row.insertAdjacentElement('afterend', label);
    else dshSec.appendChild(label);
    const out = $('#dgtf-agent-dsh-takeover-out');
    if (out) {
      out.style.cssText = 'font-size:10.5px;color:var(--t3);margin:0 0 8px';
      if (label.parentElement) label.insertAdjacentElement('afterend', out);
      else dshSec.appendChild(out);
    }
  }

  /* ② 记忆（EML）：分类 / 路由白名单策略留配置页；
        刷新 / 启用灰度 / 回滚 / 两个清单收进隐藏区。 */
  const mem = $('#sa-memory-sec');
  if (mem) {
    const policySec = _saMakeSection('sa-memory-policy-sec', '记忆（EML）灰度策略',
      '分类 / 路由白名单，逗号分隔；留空 = 全部。保存后立即作为 SA EML 的灰度策略。');
    const policyRow = mem.querySelector('.sa-row');
    if (policyRow) policySec.appendChild(policyRow);
    cfgBox.appendChild(policySec);

    const obsSec = document.createElement('section');
    obsSec.className = 'sa-sec';
    obsSec.id = 'sa-memory-observe-sec';
    const memHd = mem.querySelector('.sa-sec-h');
    if (memHd) {
      if (memHd.firstChild && memHd.firstChild.nodeType === 3) {
        memHd.firstChild.nodeValue = '记忆（EML）观测 ';
      }
      obsSec.appendChild(memHd);
    }
    ['dgtf-agent-eml-list', 'dgtf-agent-saeml-list'].forEach(function (id) {
      const el = document.getElementById(id);
      if (el) obsSec.appendChild(el);
    });
    hidden.appendChild(obsSec);
    mem.remove();
  }

  /* ③ 本地并发（真配置：/api/agent/local/config）：并进配置页。 */
  const conc = $('#sa-concurrency-input');
  const cApply = $('#sa-concurrency-apply');
  const cLimit = $('#sa-jobs-limit');
  if (conc || cApply) {
    const sec = _saMakeSection('sa-local-config-sec', '本地执行',
      '本地并发上限 1–8；点「应用并发」立即生效（独立于「保存配置」）。');
    const grid = document.createElement('div');
    grid.className = 'sa-grid';
    const f1 = document.createElement('label');
    f1.className = 'sa-field';
    const s1 = document.createElement('span');
    s1.textContent = '并发上限';
    f1.appendChild(s1);
    if (conc) { conc.className = 'pill'; conc.removeAttribute('style'); f1.appendChild(conc); }
    const f2 = document.createElement('div');
    f2.className = 'sa-field';
    const s2 = document.createElement('span');
    s2.textContent = '当前生效';
    const inline = document.createElement('div');
    inline.className = 'sa-inline';
    if (cLimit) inline.appendChild(cLimit);
    if (cApply) { cApply.className = 'ghost'; cApply.removeAttribute('style'); cApply.textContent = '应用并发'; inline.appendChild(cApply); }
    f2.appendChild(s2);
    f2.appendChild(inline);
    grid.appendChild(f1);
    grid.appendChild(f2);
    sec.appendChild(grid);
    cfgBox.appendChild(sec);
  }

  /* ④ 「复核与远程」只有 3 个字段，并入「任务执行」，少一个碎区块。 */
  const rev = $('#sa-review-sec');
  const execGrid = document.querySelector('#sa-exec-sec .sa-grid');
  if (rev && execGrid) {
    const sep = document.createElement('div');
    sep.className = 'sa-field sa-span2';
    sep.style.cssText = 'font-size:10.5px;color:var(--t3);border-top:1px solid var(--hair);'
      + 'padding-top:8px;margin-top:2px;letter-spacing:.02em';
    sep.textContent = '复核与远程';
    execGrid.appendChild(sep);
    Array.prototype.slice.call(rev.querySelectorAll('.sa-check, .sa-field')).forEach(function (el) {
      execGrid.appendChild(el);
    });
    rev.remove();
  }
  const execH = document.querySelector('#sa-exec-sec .sa-sec-h');
  if (execH) execH.textContent = '任务执行 · 复核与远程';

  /* ⑤ 非配置区块统一收进隐藏区（含自主任务块、后端状态、DSH 健康横幅）。 */
  Array.prototype.slice.call(cfgBox.querySelectorAll(':scope > .sa-sec')).forEach(function (sec) {
    if (SA_CONFIG_SECTION_IDS.indexOf(sec.id) === -1) hidden.appendChild(sec);
  });
  const mission = $('#sa-mission-sec');
  if (mission) hidden.appendChild(mission);
  const bstat = $('#sa-backend-status');
  if (bstat) hidden.appendChild(bstat);
  const health = $('#dsh-health-banner');
  if (health) hidden.appendChild(health);

  /* ⑥ 配置组按「连接 → 执行 → 本地 → 指令 → DSH → 记忆」排序。 */
  SA_CONFIG_SECTION_IDS.forEach(function (id) {
    const el = document.getElementById(id);
    if (el) cfgBox.appendChild(el);
  });
  cfgBox.dataset.layouted = '1';
}

/* 配置页：只载入配置值 + DSH / 记忆策略 / 本地并发三个独立配置。 */
function loadSaConfigPage() {
  const msg = document.getElementById('dgtf-agent-config-msg');
  if (msg) msg.textContent = '配置载入中…';
  const done = function () {
    if (typeof loadSaDshConfig === 'function') loadSaDshConfig();
    if (typeof loadSaEmlPolicy === 'function') loadSaEmlPolicy();
    if (typeof loadLocalJobs === 'function') loadLocalJobs();
    if (msg) msg.textContent = '配置已载入';
  };
  loadDgtfAgentConfig(true).then(function (c) {
    fillDgtfAgentConfig(c);
    setTimeout(done, 60);
  }).catch(function () {
    fillDgtfAgentConfig();
    setTimeout(done, 60);
  });
}

function initDgtfAgentConfig() {
  const _saBack = $('#sa-history-back');
  if (_saBack) _saBack.addEventListener('click', function () { returnFromHistory('sa'); });
  const _dshBack = $('#dsh-history-back');
  if (_dshBack) _dshBack.addEventListener('click', function () { returnFromHistory('dsh'); });
  setTimeout(function () { try { loadDshChats(); } catch (_) {} }, 1800);
  const _dshHistSel = $('#dsh-history-select');
  if (_dshHistSel) _dshHistSel.onfocus = function () {
    if (_dshHistSel.options.length <= 1) loadDshChatsSync();
  };
  const aref = $('#dgtf-agent-autonomy-refresh');
  if (aref) aref.addEventListener('click', loadDgtfAgentAutonomy);
  const dref = $('#dgtf-agent-dgtf-refresh');
  if (dref) dref.addEventListener('click', loadDgtfAgentDgtf);
  const iref = $('#dgtf-agent-dsh-iso-refresh');
  if (iref) iref.addEventListener('click', loadDgtfAgentDshIso);
  const tk = $('#dgtf-agent-dsh-takeover-run');
  if (tk) tk.addEventListener('click', runDgtfAgentDshTakeover);
  const tt = $('#dgtf-agent-dsh-takeover-toggle');
  if (tt) tt.addEventListener('change', saveDshTakeoverToggle);
  const dcur = $('#dgtf-agent-dsh-current-btn');
  if (dcur) dcur.addEventListener('click', function () {
    if (typeof toggleDshMode === 'function') toggleDshMode(true);
    if (typeof openDshCurrentLiveView === 'function') openDshCurrentLiveView();
  });
  const pref = $('#dgtf-agent-proposals-refresh');
  if (pref) pref.addEventListener('click', loadDgtfAgentProposals);
  const cref = $('#dgtf-agent-critique-refresh');
  if (cref) cref.addEventListener('click', loadDgtfAgentCritiques);
  const sir = $('#dgtf-agent-self-improve-run');
  if (sir) sir.addEventListener('click', runDgtfAgentSelfImprove);
  const pres = $('#dgtf-agent-proposal-resolve');
  if (pres) pres.addEventListener('click', resolveLatestProposal);
  const kref = $('#dgtf-agent-sa-skills-refresh');
  if (kref) kref.addEventListener('click', loadDgtfAgentSaSkills);
  const sref = $('#dgtf-agent-saeml-refresh');
  if (sref) sref.addEventListener('click', loadDgtfAgentSaEml);
  const spol = $('#dgtf-agent-saeml-save-policy');
  if (spol) spol.addEventListener('click', saveSaEmlPolicy);
  const sact = $('#dgtf-agent-saeml-active');
  if (sact) sact.addEventListener('click', function () { setSaEmlMode('active'); });
  const ssha = $('#dgtf-agent-saeml-shadow');
  if (ssha) ssha.addEventListener('click', function () { setSaEmlMode('shadow'); });
  const eref = $('#dgtf-agent-eml-refresh');
  if (eref) eref.addEventListener('click', loadDgtfAgentEml);
  const lref = $('#dgtf-agent-learning-refresh');
  if (lref) lref.addEventListener('click', loadDgtfAgentLearning);
  const mrun = $('#dgtf-agent-mission-run');
  if (mrun) mrun.addEventListener('click', submitDgtfAgentMission);
  const mref = $('#dgtf-agent-mission-refresh');
  if (mref) mref.addEventListener('click', function () {
    loadDgtfAgentMissions();
    loadDgtfAgentWorkers();
  });
  const dsub = $('#dgtf-agent-dgtf-submit');
  if (dsub) dsub.addEventListener('click', submitDgtfAgentEngineJob);
  const qadd = $('#dgtf-agent-queue-add');
  if (qadd) qadd.addEventListener('click', addDgtfAgentQueueTask);
  const qref = $('#dgtf-agent-queue-refresh');
  if (qref) qref.addEventListener('click', loadDgtfAgentQueue);
  const qrec = $('#dgtf-agent-queue-recover');
  if (qrec) qrec.addEventListener('click', async function () {
    try {
      await api('/api/agent/queue/recover', {method:'POST',
        headers:{'Content-Type':'application/json'}, body:'{}'});
      await loadDgtfAgentQueue();
    } catch (e) { alert('恢复失败：' + e.message); }
  });
  const qbox = $('#dgtf-agent-queue-list');
  if (qbox) qbox.addEventListener('click', async function (e) {
    const b = e.target.closest && e.target.closest('button[data-qcancel],button[data-qretry]');
    if (!b) return;
    const id = b.getAttribute('data-qcancel') || b.getAttribute('data-qretry');
    const action = b.hasAttribute('data-qcancel') ? 'cancel' : 'retry';
    try {
      await api('/api/agent/queue/' + action, {method:'POST',
        headers:{'Content-Type':'application/json'}, body: JSON.stringify({task_id: id})});
      await loadDgtfAgentQueue();
    } catch (err) { alert('队列操作失败：' + err.message); }
  });

  const btn = $('#dgtf-agent-config-btn');
  if (btn) btn.addEventListener('click', function () {
    btn.classList.add('on');
    openSheet('view-agent-config');
  });
  const back = $('#dgtf-agent-config-back');
  if (back) back.addEventListener('click', function () { openSheet('view-agent'); });
  const safbFormBack = $('#agent-safb-form-back');
  if (safbFormBack) safbFormBack.addEventListener('click', agentSafbReturnToList);
  const save = $('#dgtf-agent-config-save');
  if (save) save.addEventListener('click', saveDgtfAgentConfig);
  const vizOpen = $('#sa-viz-toggle');
  if (vizOpen) vizOpen.addEventListener('click', function () {
    try { toggleSaViz(); } catch (_) {}
  });
  const vizRefresh = $('#sa-viz-refresh');
  if (vizRefresh) vizRefresh.addEventListener('click', function () {
    try { loadSaViz(true); } catch (_) {}
  });
  const vizAuto = $('#sa-viz-auto');
  if (vizAuto) vizAuto.addEventListener('click', function () {
    saVizAutoRefresh = !saVizAutoRefresh;
    try { localStorage.setItem('sa_viz_auto', saVizAutoRefresh ? '1' : '0'); } catch (_) {}
    updateSaVizAutoButton();
    if (saVizAutoRefresh) { try { loadSaViz(); } catch (_) {} }
    else clearTimeout(saVizTimer);
  });
  const vizExport = $('#sa-viz-export');
  if (vizExport) vizExport.addEventListener('click', exportSaVizSnapshot);
  const vizLink = $('#sa-viz-link');
  if (vizLink) vizLink.addEventListener('click', function () {
    copySaVizLink();
  });
  const radarExport = $('#sa-viz-radar-export');
  if (radarExport) radarExport.addEventListener('click', function () {
    const svg = document.querySelector('#sa-viz-radar svg');
    if (!svg) { if (window.__saToast) window.__saToast('雷达尚未加载'); return; }
    try {
      const xml = new XMLSerializer().serializeToString(svg);
      const blob = new Blob([xml], {type: 'image/svg+xml;charset=utf-8'});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'sa-viz-radar.svg';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
      if (window.__saToast) window.__saToast('雷达 SVG 已导出');
    } catch (_) {
      if (window.__saToast) window.__saToast('导出失败');
    }
  });
  const vizSearch = $('#sa-viz-search');
  if (vizSearch) {
    vizSearch.addEventListener('input', function () {
      clearTimeout(saVizSearchTimer);
      saVizSearchTimer = setTimeout(function () {
        saVizSearch = String(vizSearch.value || '').trim().toLowerCase();
        try { loadSaViz(true); } catch (_) {}
      }, 260);
    });
    vizSearch.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      vizSearch.value = '';
      saVizSearch = '';
      try { loadSaViz(true); } catch (_) {}
    });
  }
  document.addEventListener('visibilitychange', function () {
    const _p = $('#sa-viz');
    if (document.hidden) {
      clearTimeout(saVizTimer);
      if (_p && _p.classList.contains('active')) setSaVizStatus('后台暂停');
    } else if (_p && _p.classList.contains('active') && saVizAutoRefresh) {
      try { loadSaViz(); } catch (_) {}
    }
  });
  const vizJobsFilter = $('#sa-viz-jobs-filter');
  if (vizJobsFilter) vizJobsFilter.addEventListener('change', function () {
    saVizJobsFilter = String(vizJobsFilter.value || '');
    try { localStorage.setItem('sa_viz_jobs_filter', saVizJobsFilter); } catch (_) {}
    try { loadSaViz(true); } catch (_) {}
  });
  const vizApFilter = $('#sa-viz-approval-filter');
  if (vizApFilter) {
    vizApFilter.addEventListener('change', function () {
      saVizApprovalFilter = String(vizApFilter.value || '');
      try { loadSaViz(true); } catch (_) {}
    });
  }
  const profSel = $('#dgtf-agent-profile');
  if (profSel) {
    profSel.addEventListener('change', function () {
      try { applySaProfile(profSel.value); } catch (_) {}
    });
  }
  const permSel = $('#dgtf-agent-permission');
  if (permSel) {
    permSel.addEventListener('change', function () {
      renderSaPermissionHint(permSel.value);
    });
  }
  const th = $('#dgtf-agent-thinking');
  const md = $('#dgtf-agent-model');
  if (th && md) {
    th.addEventListener('change', function () {
      if (th.value === 'on' && md.value !== 'deepseek-reasoner') md.value = 'deepseek-reasoner';
    });
    md.addEventListener('change', function () {
      if (md.value !== 'deepseek-reasoner' && th.value === 'on') th.value = 'off';
    });
  }
  bindDgtfAgentSessions();
  /* 配置值仍需在启动时读一次（其它链路也会用到 dgtfAgentCfg）；
     会话列表已移到「SA 运行」页，不再在启动时预拉。 */
  loadDgtfAgentConfig(true).then(fillDgtfAgentConfig).catch(function () { fillDgtfAgentConfig(); });
  loadWorkflowJobs();
  setInterval(loadWorkflowJobs, 30000);
}

function showDgtfAgentShell(question) {
  dgtfAgentViewActive = true;
  const box = $('#runlog');
  const body = $('#runlog-body');
  if (!box || !body) return null;
  box.classList.remove('hidden');
  box.classList.remove('fading');
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');
  const q = $('#rl-question'); if (q) q.textContent = question;
  const meta = $('#rl-meta');
  if (meta) meta.textContent = 'Super Agent';
  const bd = $('#rl-badge');
  if (bd) { bd.className = 'badge running'; bd.textContent = '运行中'; }
  const retry = $('#rl-retry'); if (retry) retry.classList.add('hidden');
  const earlier = $('#rl-earlier'); if (earlier) earlier.classList.add('hidden');
  const files = $('#rl-files'); if (files) files.innerHTML = '';
  body.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">Super Agent · 运行中</div>'
    + '<div class="rl-line"><span class="rl-txt">运行中…（dry 秒级；v2 真实 LLM 可能需要数十秒）</span></div></div>';
  body.dataset.html = body.innerHTML;
  body.scrollTop = 0;
  updateRlBar();
  return body;
}

function renderDgtfAgentResult(question, d) {
  const team = (d && d.team) || {};
  const total = team.total || {};
  const syn = team.synthesis || {};
  const sm = team.state_machine || {};
  const steps = total.steps || [];
  const executed = syn.executed || sm.executed || [];
  const skipped = syn.skipped || [];
  const usage = (d && d.usage) || {};
  const body = $('#runlog-body');
  if (!body) return;
  const ok = total.status === 'done';
  const bd = $('#rl-badge');
  if (bd) { bd.className = 'badge ' + (ok ? 'done' : 'running'); bd.textContent = ok ? '完成' : (total.status || '运行结束'); }
  const meta = $('#rl-meta');
  if (meta) meta.textContent = 'Super Agent';
    + (team.rounds || 1) + ' 轮 · ' + (usage.calls ? ('calls ' + usage.calls + ' / tokens ' + usage.tokens) : 'dry');
  let html = '<div class="rl-lane rl-boot">'
    + '<div class="rl-lane-head">Super Agent · 四子 Agent + 总 Agent</div>'
    + '<div class="rl-round">状态机结果</div>'
    + '<div class="rl-line"><span class="rl-lab">状态：</span><span class="rl-txt">' + esc(total.status || '-') + '</span></div>'
    + '<div class="rl-line"><span class="rl-lab">停止：</span><span class="rl-txt">' + esc(total.stop_reason || '-') + '</span></div>'
    + '<div class="rl-line"><span class="rl-lab">执行：</span><span class="rl-txt">' + esc(executed.join(' / ') || '-') + '</span></div>'
    + '<div class="rl-line"><span class="rl-lab">跳过：</span><span class="rl-txt">' + esc(skipped.join(' / ') || '-') + '</span></div>'
    + '<div class="rl-line"><span class="rl-lab">问题：</span><span class="rl-txt">' + esc(question) + '</span></div>';
  const answer = String(syn.answer || total.answer || '').trim();
  if (answer) html += '<div class="rl-summary">' + esc(answer) + '</div>';
  if (steps.length) {
    html += '<div class="rl-round">层摘要</div>';
    steps.forEach(function (s) {
      html += '<div class="rl-line"><span class="rl-label">[' + esc(s.step_id || '') + ']</span>'
        + '<span class="rl-txt">' + (s.ok ? '' : 'FAIL ') + esc(s.summary || '') + '</span></div>';
    });
  }
  html += '<details class="rl-fold"><summary>完整 Agent JSON</summary>'
    + '<pre style="white-space:pre-wrap;word-break:break-word;font-size:12px">'
    + esc(JSON.stringify(team, null, 2)) + '</pre></details></div>';
  body.innerHTML = html;
  body.dataset.html = html;
  body.scrollTop = 0;
  updateRlBar();
}


function saGroupsHtml() {
  return '<details class="sa-group sa-g-stage" open><summary>阶段</summary><div class="sa-group-body"></div></details>'
    + '<details class="sa-group sa-g-tool" open><summary>工具</summary><div class="sa-group-body"></div></details>'
    + '<details class="sa-group sa-g-cmd" open><summary>命令</summary><div class="sa-group-body"></div></details>'
    + '<details class="sa-group sa-g-system" open><summary>系统</summary><div class="sa-group-body"></div></details>';
}

function autoAdd(box, cls, text, cat) {
  const el = document.createElement('div');
  el.className = cls || 'rl-line';
  el.textContent = String(text == null ? '' : text);
  let host = box;
  if (cat && box && box.classList && box.classList.contains('sa-grouped')) {
    const g = box.querySelector('.sa-g-' + cat + ' .sa-group-body');
    if (g) host = g;
  }
  host.appendChild(el);
  const sc = $('#runlog-body');
  if (sc) sc.scrollTop = sc.scrollHeight;
  return el;
}

function autoEvent(ev, box, st) {
  if (!ev || !ev.type) return;
  if (ev.type === 'session') {
    st.sessionId = ev.session_id || st.sessionId || '';
    st.runId = ev.run_id || st.runId || '';
  } else if (ev.type === 'start') {
    autoAdd(box, 'rl-round', 'Super Agent 启动 · ' + (ev.backend || '')
      + (ev.model ? ' · 模型 ' + ev.model : '')
      + (ev.profile ? ' · 档位 ' + ev.profile : '')
      + (ev.permission ? ' · 权限 ' + ev.permission : '')
      + ((ev.instruction_files && ev.instruction_files.length)
        ? (' · 项目指令 ' + ev.instruction_files.join(',')) : '')
      + ' · 工作区 ' + (ev.root || ''));
  } else if (ev.type === 'phase') {
    if (ev.status === 'start') {
      autoAdd(box, 'rl-round', '阶段 ' + ev.phase + ' · ' + (ev.title || '') + ' …', 'stage');
    } else if (ev.status === 'done') {
      autoAdd(box, 'rl-line', '阶段 ' + ev.phase + ' 完成 · ' + (ev.summary || '').slice(0, 500), 'stage');
    }
  } else if (ev.type === 'context_pruned') {
    /* SA 的 DSH 式工具结果剪枝：把“省了多少上下文”显示出来，便于判断长任务是否健康。 */
    const _before = Number(ev.before_chars || 0), _after = Number(ev.after_chars || 0);
    autoAdd(box, 'rl-line',
      '🧹 上下文裁剪 · 工具结果 ' + _before + '→' + _after + ' 字符'
      + (ev.pruned ? (' · 剪枝 ' + ev.pruned) : '')
      + (ev.deduped ? (' · 去重 ' + ev.deduped) : ''), 'system');
  } else if (ev.type === 'context_pressure') {
    autoAdd(box, 'rl-line',
      '📉 Token 压力 ' + Math.round(Number(ev.pressure || 0) * 100) + '%'
      + ' · ' + Number(ev.prompt_tokens || 0) + '/' + Number(ev.token_limit || 0)
      + '，已自动收紧工具结果预算', 'system');
  } else if (ev.type === 'text') {
    autoAdd(box, 'rl-line', ev.text || '', 'system');
  } else if (ev.type === 'tool_call') {
    st.tools += 1;
    st.toolLog.push({type: 'call', phase: ev.phase || '', tool: ev.tool || '',
                     args: ev.args || {}, ts: Date.now()});
    const args = JSON.stringify(ev.args || {});
    autoAdd(box, 'rl-line', '🔧 ' + ev.tool + ' ' + (args.length > 500 ? args.slice(0, 500) + '…' : args), (/(shell|command|bash|powershell|python|terminal)/i.test(String(ev.tool||'')) ? 'cmd' : 'tool'));
  } else if (ev.type === 'delegate') {
    autoAdd(box, 'rl-round', '委派子 Agent：' + (ev.task || '').slice(0, 300)
      + (ev.subagent_id ? (' · ' + ev.subagent_id) : '')
      + (ev.resumed ? '（继续）' : ''), 'stage');
  } else if (ev.type === 'plan') {
    const rows = (ev.steps || []).map(function (x, i) {
      return (i + 1) + '. ' + (x.step || '') + ' [' + (x.status || 'pending') + ']';
    });
    autoAdd(box, 'rl-round', '任务计划', 'stage');
    rows.forEach(function (r) { autoAdd(box, 'rl-line', r); });
  } else if (ev.type === 'workflow') {
    if (ev.status === 'start') {
      autoAdd(box, 'rl-round', '🧩 工作流启动 · ' + (ev.tasks || 0) + ' 任务 / '
        + ((ev.stages || []).join(' → ') || '单阶段'), 'stage');
    } else {
      autoAdd(box, 'rl-line', '🧩 工作流' + (ev.status === 'done' ? '完成' : '失败')
        + ' · ' + (ev.ok_count || 0) + '/' + (ev.count || 0), 'stage');
    }
  } else if (ev.type === 'workflow_phase') {
    autoAdd(box, 'rl-line', '  ↳ 阶段：' + (ev.name || ''), 'stage');
  } else if (ev.type === 'workflow_log') {
    const _wl = String(ev.text || '');
    if (_wl) autoAdd(box, 'rl-line', '  · ' + (_wl.length > 500 ? _wl.slice(0, 500) + '…' : _wl), 'tool');
  } else if (ev.type === 'workflow_job') {
    autoAdd(box, 'rl-line', '🧩 后台工作流 ' + (ev.status || '')
      + ' · ' + (ev.job_id || '') + ' · ' + (ev.count || 0) + ' 任务', 'stage');
  } else if (ev.type === 'tool_result') {
    st.toolLog.push({type: 'result', phase: ev.phase || '', tool: ev.tool || '',
                     ok: !!ev.ok, cached: !!ev.cached,
                     output: String(ev.output || '').slice(0, 4000),
                     error: ev.error || '', ts: Date.now()});
    const out = typeof ev.output === 'string' ? ev.output : JSON.stringify(ev.output || '');
    const line = (ev.ok ? '✓ ' : '✗ ') + (ev.tool || '') + ' · '
      + (out.length > 1200 ? out.slice(0, 1200) + '…' : out)
      + (ev.error ? (' · ' + ev.error) : '');
    autoAdd(box, 'rl-line', line, (/(shell|command|bash|powershell|python|terminal)/i.test(String(ev.tool||'')) ? 'cmd' : 'tool'));
    if (ev.diff) autoAdd(box, 'rl-line', 'diff:\n' + String(ev.diff).slice(0, 3000));
    if (ev.spill_path) autoAdd(box, 'rl-line', '↳ 大输出已落盘：'
      + String(ev.spill_path) + (ev.spill_bytes ? (' · ' + ev.spill_bytes + ' bytes') : ''), 'system');
    if (ev.image) {
      const img = document.createElement('img');
      img.src = String(ev.image);
      img.alt = 'browser screenshot';
      img.style.maxWidth = '100%';
      img.style.marginTop = '6px';
      img.style.borderRadius = '8px';
      img.style.border = '1px solid rgba(128,128,128,.35)';
      box.appendChild(img);
    }
  } else if (ev.type === 'question_requested') {
    notifyDgtfAgent('Super Agent 提问', String(ev.question || '').slice(0, 200));
    const row = document.createElement('div');
    row.className = 'rl-line';
    row.textContent = '❓ ' + (ev.question || '') + (ev.context ? ('（' + ev.context + '）') : '');
    const inp = document.createElement('input');
    inp.className = 'pill';
    inp.placeholder = '回答后发送';
    inp.style.marginLeft = '6px';
    const ok = document.createElement('button');
    ok.className = 'ghost';
    ok.textContent = '回答';
    ok.onclick = async function () {
      const ans = String(inp.value || '').trim();
      if (!ans) return;
      try {
        await api('/api/autonomy/', {method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'answer_question',
                                qid: ev.qid || '', answer: ans})});
        row.textContent = '❓ ' + (ev.question || '') + ' → ' + ans;
      } catch (e) {
        row.textContent = '回答发送失败：' + String(e.message || e).slice(0, 160);
      }
    };
    row.appendChild(inp);
    row.appendChild(ok);
    box.appendChild(row);
    const scq = $('#runlog-body'); if (scq) scq.scrollTop = scq.scrollHeight;
  } else if (ev.type === 'question_answered') {
    autoAdd(box, 'rl-line', '❓ 用户答复：' + String(ev.answer || '').slice(0, 500), 'system');
  } else if (ev.type === 'approval_requested') {
    notifyDgtfAgent('Super Agent 需要批准', (ev.tool || '') + ' ' + JSON.stringify(ev.args || {}).slice(0, 200));
    const row = document.createElement('div');
    row.className = 'rl-line';
    row.textContent = '⚠ 需要人工批准：' + (ev.tool || '') + ' ' + JSON.stringify(ev.args || {}).slice(0, 500);
    const ok = document.createElement('button');
    ok.className = 'ghost';
    ok.textContent = '批准';
    const no = document.createElement('button');
    no.className = 'ghost';
    no.textContent = '拒绝';
    const decide = async function (approve) {
      try {
        await api('/api/autonomy/', {method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'decide_approval',
                                approval_id: ev.approval_id || '',
                                approve: !!approve})});
        row.textContent = (approve ? '✓ 已批准：' : '✗ 已拒绝：') + (ev.tool || '');
      } catch (e) {
        row.textContent = '审批发送失败：' + String(e.message || e).slice(0, 160);
      }
    };
    ok.onclick = function () { decide(true); };
    no.onclick = function () { decide(false); };
    row.appendChild(ok);
    row.appendChild(no);
    box.appendChild(row);
    const sca = $('#runlog-body'); if (sca) sca.scrollTop = sca.scrollHeight;
  } else if (ev.type === 'approval_answered') {
    autoAdd(box, 'rl-line', '⚠ 人工批准结果：' + (ev.approved ? '已批准' : '已拒绝')
      + (ev.timeout ? '（超时）' : '') + ' · ' + (ev.tool || ''), 'system');
  } else if (ev.type === 'approval_required') {
    notifyDgtfAgent('Super Agent 需要审批', (ev.tool || '') + ' ' + JSON.stringify(ev.args || {}).slice(0, 200));
    const row = document.createElement('div');
    row.className = 'rl-line';
    row.textContent = '⚠ 需要审批：' + (ev.tool || '') + ' ' + JSON.stringify(ev.args || {});
    const ok = document.createElement('button');
    ok.className = 'ghost';
    ok.textContent = '批准';
    const no = document.createElement('button');
    no.className = 'ghost';
    no.textContent = '拒绝';
    ok.onclick = function () { approveDgtfAgent(st, ev.approval_id, true, row); };
    no.onclick = function () { approveDgtfAgent(st, ev.approval_id, false, row); };
    row.appendChild(ok);
    row.appendChild(no);
    box.appendChild(row);
    const sc0 = $('#runlog-body'); if (sc0) sc0.scrollTop = sc0.scrollHeight;
  } else if (ev.type === 'error') {
    const _em = String(ev.error || ev.text || '');
    if (st.retryFn && (st.autoRetry || 0) < 2
        && /MALFORMED_RESPONSE|invalid JSON|tool input/i.test(_em)) {
      st.autoRetry = (st.autoRetry || 0) + 1;
      autoAdd(box, 'rl-line', '检测到 ' + _em.slice(0, 120)
        + '，自动重试 ' + st.autoRetry + '/2');
      setTimeout(function () { try { st.retryFn(); } catch (_) {} }, 1200);
      return;
    }
    autoAdd(box, 'rl-line', '错误：' + _em);
    st.error = ev.error || 'error';
  } else if (ev.type === 'elicitation') {
    notifyDgtfAgent('MCP 请求输入', String(ev.message || '').slice(0, 200));
    autoAdd(box, 'rl-line', 'MCP 请求输入：' + String(ev.message || '') + '（已自动拒绝）');
  } else if (ev.type === 'elicitation_required') {
    notifyDgtfAgent('MCP 需要输入', String(ev.message || '').slice(0, 200));
    const row = document.createElement('div');
    row.className = 'rl-line';
    row.textContent = 'MCP 请求输入：' + (ev.message || '');
    const input = document.createElement('input');
    input.type = 'text';
    input.placeholder = '输入内容';
    input.style.marginLeft = '6px';
    const ok = document.createElement('button');
    ok.className = 'ghost';
    ok.textContent = '提交';
    const no = document.createElement('button');
    no.className = 'ghost';
    no.textContent = '拒绝';
    ok.onclick = function () {
      elicitateDgtfAgent(st, ev.elicit_id, 'accept', {value: input.value || ''}, row);
    };
    no.onclick = function () {
      elicitateDgtfAgent(st, ev.elicit_id, 'decline', {}, row);
    };
    row.appendChild(input);
    row.appendChild(ok);
    row.appendChild(no);
    box.appendChild(row);
    const sc1 = $('#runlog-body'); if (sc1) sc1.scrollTop = sc1.scrollHeight;
  } else if (ev.type === 'review') {
    autoAdd(box, 'rl-round', '最终复核' + (ev.negative === true ? ' · 负向' : (ev.negative === false ? ' · 正向' : '')), 'stage');
    autoAdd(box, 'rl-line', ev.text || '', 'stage');
  } else if (ev.type === 'repair') {
    autoAdd(box, 'rl-round', '自动修复'
      + (ev.attempt ? (' · 第' + ev.attempt + '次') : '')
      + (ev.chars ? (' · ' + ev.chars + '字' + (typeof ev.delta === 'number' ? (' (' + (ev.delta >= 0 ? '+' : '') + ev.delta + ')') : '')) : ''));
    autoAdd(box, 'rl-line', ev.text || '');
  } else if (ev.type === 'process_done') {
    const _pdRun = box.closest && box.closest('.sa-run');
    if (_pdRun) {
      const _pd = _pdRun.querySelector('.sa-process-details');
      if (_pd) {
        _pd.open = false;
        const _sm = _pd.querySelector('summary');
        if (_sm) _sm.textContent = '处理过程（已完成，点击展开）';
      }
    }
  } else if (ev.type === 'delta') {
    st.final = String(st.final || '') + String(ev.text || '');
    const _run = box.closest && box.closest('.sa-run');
    const _host = (_run && _run.querySelector('.sa-final')) || box;
    let ssum = _host.querySelector('.rl-summary.sa-streaming');
    if (!ssum) {
      ssum = document.createElement('div');
      ssum.className = 'rl-summary rl-md sa-streaming';
      const shead = document.createElement('div');
      shead.className = 'rl-md-head';
      shead.textContent = '生成中…';
      const sbody = document.createElement('div');
      sbody.className = 'sa-stream-body';
      ssum.appendChild(shead);
      ssum.appendChild(sbody);
      _host.appendChild(ssum);
    }
    const sb = ssum.querySelector('.sa-stream-body');
    if (sb) sb.innerHTML = renderAgentMarkdown(st.final);
    ssum.dataset.len = String(st.final.length);
    const _sc = box.closest && box.closest('.runlog-body');
    if (_sc && _sc.scrollHeight - _sc.scrollTop - _sc.clientHeight < 100) {
      _sc.scrollTop = _sc.scrollHeight;
    }
  } else if (ev.type === 'final') {
    const _runFinal = box.closest && box.closest('.sa-run');
    const _finalHost = (_runFinal && _runFinal.querySelector('.sa-final')) || box;
    if (_runFinal) {
      const _pd = _runFinal.querySelector('.sa-process-details');
      if (_pd) {
        _pd.open = false;
        const _sm = _pd.querySelector('summary');
        if (_sm) _sm.textContent = '处理过程（已完成，点击展开）';
      }
    }
    const _oldStream = _finalHost.querySelector('.rl-summary.sa-streaming');
    if (_oldStream) _oldStream.remove();
    notifyDgtfAgent('Super Agent 完成', (ev.status || 'done') + ' · tokens=' + (st.tokens || 0));
    st.final = String(ev.text || '');
    st.status = ev.status || st.status;
    const sum = document.createElement('div');
    sum.className = 'rl-summary rl-md';
    const copy = document.createElement('button');
    copy.className = 'ghost';
    copy.textContent = '复制答案';
    copy.style.float = 'right';
    copy.onclick = function () {
      try {
        if (window.__saCopySync && window.__saCopySync(st.final)) {
          copy.textContent = '已复制';
          return;
        }
        navigator.clipboard.writeText(st.final).then(function () {
          copy.textContent = '已复制';
        });
      } catch (e) { copy.textContent = '复制失败'; }
    };
    sum.appendChild(copy);
    if (st.status && st.status !== 'done') {
      const retry = document.createElement('button');
      retry.className = 'ghost';
      retry.textContent = '重试本次任务';
      retry.style.float = 'right';
      retry.style.marginRight = '6px';
      retry.onclick = function () {
        if (dgtfAgentBusy) return;
        startDgtfAgentRun(dgtfAgentLastTask);
      };
      sum.appendChild(retry);
    }
    const head = document.createElement('div');
    head.className = 'rl-md-head';
    head.textContent = '最终答案';
    sum.appendChild(head);
    const body = document.createElement('div');
    body.innerHTML = renderAgentMarkdown(st.final);
    sum.appendChild(body);
    _finalHost.appendChild(sum);
  } else if (ev.type === 'done') {
    st.done = true;
    st.status = ev.status || st.status;
    st.calls = ev.calls || st.calls;
    st.tokens = ev.tokens || st.tokens;
    if ((ev.changed || []).length) {
      const wrap = document.createElement('div');
      wrap.className = 'rl-line';
      wrap.appendChild(document.createTextNode('变更文件：'));
      (ev.changed || []).forEach(function (x, i) {
        if (i) wrap.appendChild(document.createTextNode('; '));
        const a = document.createElement('a');
        a.href = '/api/agent/file?path=' + encodeURIComponent(x.path || '');
        var _icon = '📄';
        if (x.op === 'download') {
          var _m = String(x.mime || '');
          _icon = _m.indexOf('image/') === 0 ? '🖼️' : _m.indexOf('video/') === 0 ? '🎬'
            : _m.indexOf('audio/') === 0 ? '🎵' : _m === 'application/pdf' ? '📕'
            : _m.indexOf('text/') === 0 || /json|csv|yaml/.test(_m) ? '📄' : '📦';
        }
        var _label = _icon + ' ' + (x.op || 'write') + ' ' + (x.path || '');
        if (x.op === 'download' && Number(x.size || 0) > 0) {
          _label += ' (' + (Number(x.size) / 1024).toFixed(1) + ' KB)';
        }
        if (x.op === 'download' && x.mime) {
          _label += ' [' + x.mime + ']';
        }
        a.textContent = _label;
        a.style.marginRight = '2px';
        const cp = document.createElement('button');
        cp.className = 'ghost';
        cp.textContent = '复制路径';
        cp.style.marginLeft = '4px';
        cp.onclick = async function () {
          try {
            if (window.__saCopySync && window.__saCopySync(String(x.path || ''))) {
              cp.textContent = '已复制';
            } else {
              await navigator.clipboard.writeText(String(x.path || ''));
              cp.textContent = '已复制';
            }
          } catch (e) { cp.textContent = '复制失败'; }
        };
        wrap.appendChild(cp);
        if (x.op === 'download' && !/\.(txt|md|json|csv|log|ya?ml|png|jpe?g|webp|gif|mp4|webm|ogg)$/i.test(String(x.path || ''))) {
          const tip = document.createElement('span');
          tip.textContent = ' 二进制文件，点击打开';
          tip.style.opacity = '0.75';
          wrap.appendChild(tip);
        }
        wrap.appendChild(a);
        if (/\.(mp4|webm|ogg)$/i.test(String(x.path || ''))) {
          const vid = document.createElement('video');
          vid.src = '/api/agent/file?path=' + encodeURIComponent(x.path || '');
          vid.controls = true;
          vid.style.maxWidth = '100%';
          vid.style.marginTop = '6px';
          vid.style.borderRadius = '8px';
          const vwrap = document.createElement('div');
          vwrap.appendChild(vid);
          box.appendChild(vwrap);
        }
        if (x.op === 'download' && /\.(txt|md|json|csv|log|ya?ml)$/i.test(String(x.path || ''))) {
          const btn = document.createElement('button');
          btn.className = 'ghost';
          btn.textContent = '查看内容';
          btn.style.marginLeft = '4px';
          const pre = document.createElement('pre');
          pre.style.display = 'none';
          pre.style.whiteSpace = 'pre-wrap';
          pre.style.maxHeight = '220px';
          pre.style.overflow = 'auto';
          pre.style.marginTop = '6px';
          btn.onclick = async function () {
            if (pre.style.display !== 'none') { pre.style.display = 'none'; btn.textContent = '查看内容'; return; }
            try {
              const r = await fetch('/api/agent/file?path=' + encodeURIComponent(x.path || ''));
              const txt = await r.text();
              pre.textContent = txt.slice(0, 4000);
              pre.style.display = 'block';
              btn.textContent = '收起内容';
            } catch (e) { pre.textContent = '读取失败：' + e.message; pre.style.display = 'block'; }
          };
          wrap.appendChild(btn);
          wrap.appendChild(pre);
        }
        if (/\.(png|jpe?g|webp|gif)$/i.test(String(x.path || ''))) {
          const img = document.createElement('img');
          img.src = '/api/agent/file?path=' + encodeURIComponent(x.path || '');
          img.alt = x.path || 'image';
          img.style.maxWidth = '100%';
          img.style.marginTop = '6px';
          img.style.borderRadius = '8px';
          img.style.border = '1px solid rgba(128,128,128,.35)';
          const imwrap = document.createElement('div');
          imwrap.style.marginTop = '6px';
          imwrap.appendChild(img);
          box.appendChild(imwrap);
        }
      });
      box.appendChild(wrap);
      const backups = (ev.changed || []).map(function (x) { return x.backup; }).filter(Boolean);
      if (backups.length) {
        const undo = document.createElement('button');
        undo.className = 'ghost';
        undo.textContent = '撤销文件变更';
        undo.onclick = function () { rollbackSuperAgent(backups, box); };
        box.appendChild(undo);
      }
    }
    try {
      const tl = document.createElement('button');
      tl.className = 'ghost';
      tl.textContent = '导出工具明细';
      tl.onclick = function () {
        const blob = new Blob([JSON.stringify({session_id: st.sessionId, run_id: st.runId,
          status: st.status, tokens: st.tokens, calls: st.calls, tools: st.toolLog}, null, 2)],
          {type: 'application/json'});
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'super-agent-tools-' + Date.now() + '.json';
        document.body.appendChild(a); a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      };
      box.appendChild(tl);
    } catch (_) {}
    if (ev.run_id) window.__lastV2RunId = String(ev.run_id);
    if (!ev.ok && Number(ev.review_repairs || 0) >= 2) {
      autoAdd(box, 'rl-line', '⚠ 自动修复达到上限，复核仍未通过，已阻断。');
      notifyDgtfAgent('自动修复达到上限', '复核仍未通过，已阻断');
    }
    if (!ev.ok && dgtfAgentLastTask) {
      const retry = document.createElement('button');
      retry.className = 'ghost';
      retry.textContent = '重试 Super Agent';
      retry.onclick = function () { startDgtfAgentRun(dgtfAgentLastTask); };
      box.appendChild(retry);
    }
  } else if (ev.type === 'log') {
    autoAdd(box, 'rl-line', ev.text || '');
  }
}

async function rollbackSuperAgent(backups, box) {
  try {
    const r = await api('/api/agent/rollback', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({backups: backups})
    });
    if (r && r.ok) {
      autoAdd(box, 'rl-line', '已撤销变更：' + (r.restored || []).join('; '));
    } else {
      autoAdd(box, 'rl-line', '撤销失败：' + JSON.stringify((r && r.failed) || r || {}).slice(0, 600));
    }
  } catch (e) {
    autoAdd(box, 'rl-line', '撤销失败：' + e.message);
  }
}

async function approveDgtfAgent(st, approvalId, approve, row) {
  const key = (st && (st.runId || st.sessionId)) || dgtfAgentRunId || dgtfAgentSession;
  try {
    const csrf = await ensureCsrf();
    const r = await fetch('/api/agent/autonomous/approve', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
      body: JSON.stringify({session_id: key, run_id: (st && st.runId) || '',
                            approval_id: approvalId, approve: !!approve})
    });
    const d = await r.json();
    if (row) {
      row.textContent = (approve ? '✓ 已批准：' : '✗ 已拒绝：') + (approvalId || '');
    }
    if (typeof agentLogAction === 'function') {
      agentLogAction('Super Agent审批', (approve ? '批准 ' : '拒绝 ') + (approvalId || '') + (d && d.ok ? '' : '（未找到运行）'), !!(d && d.ok));
    }
  } catch (e) {
    if (row) row.textContent = '审批发送失败：' + e.message;
  }
}

async function elicitateDgtfAgent(st, elicitId, action, content, row) {
  const key = (st && (st.runId || st.sessionId)) || dgtfAgentRunId || dgtfAgentSession;
  try {
    const csrf = await ensureCsrf();
    const r = await fetch('/api/agent/autonomous/elicitate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
      body: JSON.stringify({session_id: key, run_id: (st && st.runId) || '',
                            elicit_id: elicitId, action: action, content: content || {}})
    });
    const d = await r.json();
    if (row) row.textContent = (action === 'accept' ? '✓ 已提交：' : '✗ 已拒绝：') + (elicitId || '') + (d && d.ok ? '' : '（未找到运行）');
  } catch (e) {
    if (row) row.textContent = '提交失败：' + e.message;
  }
}

async function startAutonomousRun(question, cfg, resume) {
  dgtfAgentLastTask = String(question || '');
  const body = $('#runlog-body');
  if (!body) return;
  if (modeView.active === 'dsh') saveModeView();
  const rl = $('#runlog');
  const _continue = !!(dgtfAgentMode && dgtfAgentHasUI && rl && !rl.classList.contains('hidden')
                      && body.children.length && !resume);
  let box = null;
  if (_continue) {
    const lane = document.createElement('div');
    lane.className = 'rl-lane sa-run';
    const qline = document.createElement('div');
    qline.className = 'sa-user-line';
    qline.textContent = String(question || '');
    lane.appendChild(qline);
    const details = document.createElement('details');
    details.className = 'sa-process-details';
    details.open = true;
    const summary = document.createElement('summary');
    summary.textContent = '处理过程';
    details.appendChild(summary);
    const ev = document.createElement('div');
    ev.id = 'auto-events-' + Date.now().toString(36);
    ev.className = 'sa-grouped';
    ev.innerHTML = saGroupsHtml();
    details.appendChild(ev);
    lane.appendChild(details);
    const finalHost = document.createElement('div');
    finalHost.className = 'sa-final';
    lane.appendChild(finalHost);
    body.appendChild(lane);
    box = ev;
    body.scrollTop = body.scrollHeight;
    dgtfAgentViewActive = true;
  } else {
    showDgtfAgentShell(question);
    body.innerHTML = '<div class="rl-lane rl-boot sa-run">'
      + '<div class="rl-lane-head">Super Agent</div>'
      + '<details class="sa-process-details" open><summary>处理过程</summary>'
      + '<div id="auto-events" class="sa-grouped">' + saGroupsHtml() + '</div></details>'
      + '<div class="sa-final"></div></div>';
    box = document.getElementById('auto-events');
  }
  dgtfAgentHasUI = true;
  modeView.active = 'sa';
  const st = {tools: 0, tokens: 0, calls: 0, final: '', status: 'running',
              done: false, error: '', sessionId: '', runId: '', toolLog: [],
              autoRetry: 0};
  st.retryFn = function () {
    if (st.retrying) return;
    st.retrying = true;
    startAutonomousRun(question, cfg, false).catch(function (_) {});
  };
  const meta = $('#rl-meta');
  dgtfAgentStreaming = true;
  dgtfAgentRunId = '';
  dgtfAgentSession = '';
  try { dgtfAgentSession = localStorage.getItem('dgtf_agent_session') || ''; } catch (_) {}
  const stopBtn = $('#dgtf-agent-stop');
  if (stopBtn) {
    stopBtn.classList.remove('hidden');
    stopBtn.onclick = function () { cancelDgtfAgent(st); };
  }
  try {
    const csrf = await ensureCsrf();
    const resp = await fetch('/api/agent/autonomous/stream', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
      body: JSON.stringify({
        task: question,
        backend: cfg.backend || 'dry',
        permission: cfg.permission || 'workspace-write',
        max_steps: Number(cfg.max_steps || 8),
        max_tokens: Number(cfg.max_tokens || 0),
        max_wall_seconds: Number(cfg.max_wall_seconds || 0),
        session_id: dgtfAgentSession || '',
        resume: !!resume
      })
    });
    if (!resp.ok || !resp.body) {
      let txt = '';
      try { txt = await resp.text(); } catch (_) {}
      throw new Error('HTTP ' + resp.status + (txt ? (' ' + txt.slice(0, 300)) : ''));
    }
    const reader = resp.body.getReader();
    const dec = new TextDecoder('utf-8');
    let buf = '';
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buf += dec.decode(chunk.value, {stream: true});
      while (buf.indexOf('\n') >= 0) {
        const idx = buf.indexOf('\n');
        const line = buf.slice(0, idx).trim();
        buf = buf.slice(idx + 1);
        if (!line) continue;
        let ev = null;
        try { ev = JSON.parse(line); } catch (_) { continue; }
        autoEvent(ev, box, st);
        if (st.sessionId) {
          dgtfAgentSession = st.sessionId;
          try { localStorage.setItem('dgtf_agent_session', dgtfAgentSession); } catch (_) {}
          const ss = $('#dgtf-agent-session');
          if (ss) ss.value = dgtfAgentSession;
        }
        if (st.runId) dgtfAgentRunId = st.runId;
        if (meta) meta.textContent = 'Super Agent';
      }
    }
    if (buf.trim()) {
      try { autoEvent(JSON.parse(buf.trim()), box, st); } catch (_) {}
    }
    if (!st.done && !st.error) st.status = 'done';
    const bd = $('#rl-badge');
    if (bd) { bd.className = 'badge ' + (st.error ? 'done' : 'done'); bd.textContent = st.error ? '失败' : '完成'; }
    if (meta) meta.textContent = 'Super Agent';
    if (typeof agentLogAction === 'function') {
      agentLogAction('Super Agent', (st.error ? '失败：' + st.error : '完成'), !st.error);
    }
  } catch (e) {
    autoAdd(box, 'rl-line', 'Super Agent 失败：' + (e.message || String(e)));
    if (dgtfAgentLastTask) {
      const retry2 = document.createElement('button');
      retry2.className = 'ghost';
      retry2.textContent = '重试 Super Agent';
      retry2.onclick = function () { startDgtfAgentRun(dgtfAgentLastTask); };
      box.appendChild(retry2);
    }
    const bd = $('#rl-badge'); if (bd) { bd.className = 'badge done'; bd.textContent = '失败'; }
  } finally {
    dgtfAgentStreaming = false;
    dgtfAgentRunId = '';
    const stopBtn2 = $('#dgtf-agent-stop');
    if (stopBtn2) { stopBtn2.classList.add('hidden'); stopBtn2.onclick = null; }
  }
}

async function cancelDgtfAgent(st) {
  const key = (st && (st.runId || st.sessionId)) || dgtfAgentRunId || dgtfAgentSession;
  if (!key) return;
  try {
    const csrf = await ensureCsrf();
    const r = await fetch('/api/agent/autonomous/cancel', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
      body: JSON.stringify({session_id: key, run_id: dgtfAgentRunId || key})
    });
    const d = await r.json();
    if (typeof agentLogAction === 'function') agentLogAction('Super Agent停止', d && d.ok ? '已取消' : '未找到运行中任务', !!(d && d.ok));
  } catch (e) {
    if (typeof agentLogAction === 'function') agentLogAction('Super Agent停止', '失败：' + e.message, false);
  }
}

function dgtfNotifyOn() {
  try { return localStorage.getItem('dgtf_agent_notify') === '1'; } catch (_) { return false; }
}

function updateDgtfNotifyButton() {
  const b = $('#dgtf-agent-notify');
  if (b) b.textContent = '通知：' + (dgtfNotifyOn() ? '开' : '关');
}

async function toggleDgtfNotify() {
  if (!('Notification' in window)) { alert('当前浏览器不支持通知'); return; }
  if (!dgtfNotifyOn()) {
    const p = await Notification.requestPermission();
    if (p !== 'granted') { alert('通知权限未开启'); return; }
    try { localStorage.setItem('dgtf_agent_notify', '1'); } catch (_) {}
  } else {
    try { localStorage.setItem('dgtf_agent_notify', '0'); } catch (_) {}
  }
  updateDgtfNotifyButton();
}

function notifyDgtfAgent(title, body) {
  try {
    pulseAppActivity(6000);
    if (!dgtfNotifyOn() || !('Notification' in window) || Notification.permission !== 'granted') return;
    new Notification(title, {body: String(body || '').slice(0, 240)});
  } catch (_) {}
}

async function resumeSuperAgent() {
  const sel = $('#dgtf-agent-session');
  let sid = (sel && sel.value) || dgtfAgentSession || '';
  if (!sid) {
    try { sid = localStorage.getItem('dgtf_agent_session') || ''; } catch (_) {}
  }
  if (!sid) { alert('请先选择/创建会话'); return; }
  try { localStorage.setItem('dgtf_agent_session', sid); } catch (_) {}
  const d = await api('/api/agent/sessions/' + encodeURIComponent(sid));
  const hist = (d && d.history) || [];
  if (!hist.length) { alert('该会话没有可继续的任务'); return; }
  const last = hist[hist.length - 1];
  const task = String(last.task || '').trim();
  if (!task) { alert('上次任务为空，无法继续'); return; }
  await loadDgtfAgentConfig(false);
  await startAutonomousRun(task, dgtfAgentCfg, true);
}

async function runGoalAuto() {
  const btn = $('#goal-autorun-btn');
  if (btn) { btn.disabled = true; btn.textContent = '目标执行中…'; }
  try {
    const r = await api('/api/agent/goal');
    const g = (r && r.goal) || {};
    if (!g.objective) throw new Error('当前没有目标，请先在 App 目标区设置');
    await api('/api/agent/goal', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({phase:'active'})});
    const task = '按当前目标自动执行：\n' + g.objective;
    if (dshMode) {
      const d = await api('/api/dsh/direct', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({task: task, mode:'queue'})});
      if (!d || !d.ok) throw new Error((d && d.error) || 'DSH 目标执行提交失败');
      if (typeof agentLogAction === 'function') {
        agentLogAction('目标→DSH Agent', '已交给 DSH 按目标自动执行', true);
      }
      if (typeof openDshCurrentLiveView === 'function') openDshCurrentLiveView();
    } else {
      if (!dgtfAgentMode && typeof setDgtfAgentMode === 'function') {
        setDgtfAgentMode(true);
      }
      await startDgtfAgentRun(task);
    }
  } catch (e) {
    if (typeof agentLogAction === 'function') {
      agentLogAction('目标自动执行', '失败：' + e.message, false);
    }
    alert('目标自动执行失败：' + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '🎯 按目标自动执行'; }
  }
}

let goalExecTimer = null;

function stopGoalExecPoll() {
  if (goalExecTimer) { clearTimeout(goalExecTimer); goalExecTimer = null; }
}

function renderGoalExecMission(m) {
  const body = $('#runlog-body');
  if (!body) return;
  const st = String((m && m.status) || 'queued');
  const steps = (m && m.steps) || [];
  let html = '<div class="rl-lane rl-boot"><div class="rl-lane-head">Super Agent · 目标执行</div>'
    + '<div class="rl-line"><span class="rl-txt"><b>目标</b>：' + esc(String((m && m.goal) || '')) + '</span></div>'
    + '<div class="rl-line"><span class="rl-txt">mission=' + esc(String((m && m.id) || '')) + ' · ' + esc(st) + '</span></div></div>';
  html += '<div class="rl-lane"><div class="rl-lane-head">执行过程</div>';
  steps.forEach(function (s) {
    html += '<div class="rl-line"><span class="rl-txt">· ' + esc(String(s.title || ''))
      + ' [' + esc(String(s.status || '')) + '] '
      + esc(String(s.detail || '').slice(0, 400)) + '</span></div>';
  });
  if (!steps.length) html += '<div class="rl-line"><span class="rl-txt">等待执行…</span></div>';
  html += '</div>';
  if (st === 'done') {
    html += '<div class="rl-lane"><div class="rl-lane-head">最终结果</div>'
      + '<div class="rl-line"><span class="rl-txt">' + esc(String((m && m.result) || '').slice(0, 8000)) + '</span></div></div>';
  } else if (st === 'failed') {
    html += '<div class="rl-lane"><div class="rl-lane-head">执行失败</div>'
      + '<div class="rl-line"><span class="rl-txt">' + esc(String((m && m.error) || '')) + '</span></div></div>';
  }
  body.innerHTML = html;
  body.dataset.html = body.innerHTML;
  const bd = $('#rl-badge');
  if (bd) {
    bd.className = 'badge ' + (st === 'done' ? 'ok' : (st === 'failed' ? 'error' : 'running'));
    bd.textContent = st === 'done' ? '完成' : (st === 'failed' ? '失败' : '目标执行中');
  }
  body.scrollTop = body.scrollHeight;
}

function renderOldDshAgentView(d, evs) {
  const _mode = dshMode;
  const _view = dshViewActive;
  const _conv = dshConversation;
  const _cur = dshCurrent;
  const _active = modeView && modeView.active;
  try {
    dshConversation = null;
    dshCurrent = {
      live: true,
      status: (d && d.running) ? 'running' : 'done',
      running: !!(d && d.running),
      queued: !!(d && d.queued),
      events: evs || [],
      sessionId: (d && d.session_id) || ''
    };
    dshMode = true;
    renderDshView();
  } finally {
    dshMode = _mode;
    dshViewActive = _view;
    dshConversation = _conv;
    dshCurrent = _cur;
    if (modeView) modeView.active = _active;
  }
}


let _saRenderedSeq = 0;
let _saRenderedIdx = -1;

let _saAutoBottomTimer = null;
function _saScheduleAutoBottom() {
  if (_saAutoBottomTimer) clearTimeout(_saAutoBottomTimer);
  _saAutoBottomTimer = setTimeout(function () {
    if (document.visibilityState === "hidden") return;
    if (!logFollow) return;                 // 用户点了「已暂停」：不再自动跳末尾
    if (dshCurrent && dshCurrent.live) return; // 实时会话由跟随按钮控制
    const body = document.getElementById("runlog-body");
    if (!body) return;
    if (saAtBottom(body)) return;
    body.scrollTop = body.scrollHeight;
    logFollow = true;
  }, 10000);
}
function _saTouchActivityForBottom() { _saScheduleAutoBottom(); }
function saAtBottom(el) {
  if (!el) return true;
  return (el.scrollHeight - el.scrollTop - el.clientHeight) <= 48;
}

let _saOptimisticText = "";
function _saEvSeq(ev) {
  const n = Number(ev && (ev.seq || ev.seqId || ev.sequenceNumber));
  return isFinite(n) ? n : 0;
}
function appendSaDshEvents(evs) {
  const body = document.getElementById("runlog-body");
  if (!body) return;
  const followBottom = saAtBottom(body);
  let appended = 0;
  (evs || []).forEach(function (ev) {
    const q = _saEvSeq(ev);
    const qi = Number(ev && ev.idx) || 0;
    if (_saRenderedSeq && q && (q < _saRenderedSeq
        || (q === _saRenderedSeq && qi <= _saRenderedIdx))) return;
    if (ev && ev.type === "user") {
      const txt = cleanSaUserText(ev.text);
      if (_saOptimisticText && txt === _saOptimisticText) {
        _saOptimisticText = "";
        _saRenderedSeq = Math.max(_saRenderedSeq, q);
        return;
      }
      if (_saOptimisticText) _saOptimisticText = "";
    }
    const html = dshEventHtml(ev, qi);
    if (html) { body.insertAdjacentHTML("beforeend", html); appended++; }
    if (q) {
      if (q > _saRenderedSeq) { _saRenderedSeq = q; _saRenderedIdx = qi; }
      else if (q === _saRenderedSeq && qi > _saRenderedIdx) _saRenderedIdx = qi;
    }
  });
  if (appended && followBottom) body.scrollTop = body.scrollHeight;
}
async function loadSaDshTranscript(historyLimit) {
  if (window.__saUnifiedActive) return;
  const _limit = Math.max(1, Math.min(400, Number(historyLimit) || 80));
  const _gen = window.__saViewGen || 0;
  const _panel = document.getElementById('sa-embedded-dsh');
  if (_panel) _panel.classList.add('hidden');
  if (!dgtfAgentMode) return;
  if (window.__saFirstScreenHold) return;
  if (historyView.sa) return;

  const body = document.getElementById('runlog-body');
  if (!body) return;
  if (goalExecTimer) return;
  try {
    const d = await api('/api/dsh/current/events?full=1&limit=' + _limit);
    if ((window.__saViewGen || 0) !== _gen) return;
    const evs = (d && d.events) || [];
    const _ek = evs.length + ':' + (evs.length ? (evs[evs.length - 1] || {}).seq || '' : '');
    if (window.__lastDshEvKey && window.__lastDshEvKey !== _ek) {
      pulseAppActivity(3000);
    }
    window.__lastDshEvKey = _ek;
    if (d && d.session_id) window.__saCurrentSid = d.session_id;
    try {
      const _bd = document.querySelector('#rl-badge');
      if (_bd) {
        _bd.className = 'badge ' + (d.running ? 'running' : 'done');
        _bd.textContent = d.running ? '运行中' : '完成';
      }
    } catch (_) {}
    const last = evs.slice(-24);
    /* 增量追加：不重绘已有消息，发送后的气泡和特效不被刷新掉。 */
    if (!_saRenderedSeq) {
      if (body.querySelector('.sa-msg.sa-user') || _saOptimisticText) {
        appendSaDshEvents(evs);
      } else {
        renderOldDshAgentView(d, evs);
        _saRenderedSeq = evs.reduce(function (mx, ev) {
          return Math.max(mx, _saEvSeq(ev));
        }, 0);
        _saRenderedIdx = evs.reduce(function (mx, ev) {
          return _saEvSeq(ev) === _saRenderedSeq
            ? Math.max(mx, Number(ev.idx) || 0) : mx;
        }, 0);
      }
    } else {
      appendSaDshEvents(evs);
    }
    if (!d.running) { openFinalAssistantFolds(); ensureFinalAssistantVisible(evs); }
    // 切换主/子会话后，标题与状态必须跟当前 pin 会话一致，不能沿用上一会话的头部。
    try {
      const _kind = String(window.__saSelectedKind || "");
      const _sidNow = String(window.__saCurrentSid || d.session_id || '');
      const _q = document.getElementById('rl-question');
      if (_q) _q.textContent = saSessionHeaderLabel(_kind, _sidNow);
      const _m = document.getElementById('rl-meta');
      if (_m) {
        const _st = d.running ? '运行中' : '已结束';
        _m.textContent = _st + (d.turn ? (' · turn ' + d.turn) : '')
          + (d.step ? (' · step ' + d.step) : '');
      }
    } catch (_) {}
    document.body.classList.remove('stage-empty');
    document.body.classList.add('stage-run');
    // 会话结束：触发一次自学习（服务端去重，重复轮询不会重复写记忆）。
    try {
      if (!d.running) {
        const _lk = String(d.session_id || '') + ':' + String(d.last_seq || '');
        if (_lk !== window.__autolearnKey) {
          window.__autolearnKey = _lk;
          setTimeout(function () {
            api('/api/dsh/autolearn', {method:'POST',
              headers:{'Content-Type':'application/json'},
              body: JSON.stringify({session_id: d.session_id || ''})})
              .catch(function () {});
          }, 800);
        }
      }
    } catch (_) {}
    setTimeout(function () { loadGovernanceLast(); }, 250);
    return;
    let html = '';
    last.forEach(function (ev) { html += saDshEventHtml(ev); });
    if (!last.length) html += '<div style="color:var(--t3)">暂无过程</div>';
    const _st = (d && d.running) ? '运行中' : '已结束';
    const _meta = 'DSH 会话 · ' + _st
      + (d && d.turn ? (' · turn ' + d.turn) : '')
      + (d && d.step ? (' · step ' + d.step) : '');
    body.innerHTML = '<div class="rl-lane rl-boot rl-dsh-live">'
      + '<div class="rl-lane-head">' + esc(_meta) + '</div>'
      + '<div class="dsh-log" style="border:0;border-radius:0;background:transparent;padding:0">'
      + html + '</div></div>';
    body.scrollTop = body.scrollHeight;
  } catch (e) {}
}


async function pollGoalExec() {
  stopGoalExecPoll();
  try {
    const r = await api('/api/agent/goal/execution');
    const m = (r && r.mission) || null;
    loadSaDshTranscript(300);
    if (m && (m.status === 'queued' || m.status === 'running')) {
      goalExecTimer = setTimeout(pollGoalExec, 2500);
    }
  } catch (e) {
    goalExecTimer = setTimeout(pollGoalExec, 4000);
  }
}

async function openGoalExecutionConversation() {
  window.__saFirstScreenHold = false;
  if (typeof closeSheet === 'function') closeSheet();
  if (typeof closeDrawer === 'function') closeDrawer();
  // 统一输出：目标执行不再单独开“目标执行”内联页，
  // 一律回到 Super Agent 的 DSH 会话视图。
  if (typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
  if (typeof startSaDshEmbed === 'function') startSaDshEmbed();
  try { await loadSaDshTranscript(300); } catch (e) {}
}

async function stopGoal() {
  try {
    const r = await api('/api/agent/goal/stop', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    if (typeof stopGoalExecPoll === 'function') stopGoalExecPoll();
    window.__goalStartingUntil = 0;
    window.__goalStoppedUntil = Date.now() + 30000;
    await loadGoalBar();
    if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
    if (typeof agentLogAction === 'function') {
      agentLogAction('停止目标', '已暂停目标，停止目标执行任务', true);
    }
    return r;
  } catch (e) {
    alert('停止目标失败：' + e.message);
  }
}

async function startGoalInput(raw) {
  const _rawGoal = String(raw || '').trim();
  if (/^\/(停止目标|目标停止)$/.test(_rawGoal)
      || /^\/目标\s*(停止|stop)$/i.test(_rawGoal)) {
    await stopGoal();
    const _qStop = $('#question');
    if (_qStop) { _qStop.value = ''; _qStop.style.height = ''; }
    const _body = $('#runlog-body');
    if (_body) {
      _body.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">目标已停止</div>'
        + '<div class="rl-line"><span class="rl-txt">目标已暂停，排队/执行中的目标任务已停止。</span></div></div>';
      _body.dataset.html = _body.innerHTML;
    }
    const _lg = $('#runlog');
    if (_lg) { _lg.classList.remove('hidden'); _lg.classList.remove('fading'); }
    document.body.classList.remove('stage-empty');
    document.body.classList.add('stage-run');
    const _bd = $('#rl-badge');
    if (_bd) { _bd.className = 'badge'; _bd.textContent = '已停止'; }
    stopGoalExecPoll();
    return;
  }
  const rest = String(raw || '').replace(/^\/目标\s*/, '').trim();
  window.__goalStartingUntil = Date.now() + 15000;
  if (typeof loadGoalBar === 'function') loadGoalBar();
  try {
    const r = await api('/api/agent/goal');
    const g = (r && r.goal) || {};
    const objective = String(g.objective || '').trim();
    if (!objective) throw new Error('当前没有目标');
    await api('/api/agent/goal', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({phase:'active'})});
    const task = rest || objective;
    const q = $('#question');
    if (q) { q.value = ''; q.style.height = ''; }
    if (!rest) {
      try {
        await api('/api/agent/goal/execute', {method:'POST',
          headers:{'Content-Type':'application/json'}, body:'{}'});
      } catch (e) {}
      if (typeof loadGoalBar === 'function') loadGoalBar();
      return openGoalExecutionConversation();
    }
    if (dshMode) {
      const d = await api('/api/dsh/direct', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({task: task, mode:'queue'})});
      if (!d || !d.ok) throw new Error((d && d.error) || 'DSH 目标执行提交失败');
      if (typeof agentLogAction === 'function') {
        agentLogAction('目标自动执行→DSH', task.slice(0, 80), true);
      }
      if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
      if (typeof toggleDshMode === 'function') toggleDshMode(true);
      if (typeof openDshCurrentLiveView === 'function') openDshCurrentLiveView();
    } else {
      if (typeof loadDgtfAgentGoal === 'function') loadDgtfAgentGoal();
      playSendFx(task, function () { startDgtfAgentRun(task); });
    }
  } catch (e) {
    if (typeof agentLogAction === 'function') {
      agentLogAction('目标自动执行', '失败：' + e.message, false);
    }
    alert('目标自动执行失败：' + e.message);
  }
}

/* ★ 20261129：DSH 提交（不抛错，返回结构化 JSON）。
   timeout 提到 45s：后端「发现 20s + 提交 25s」会超过 api() 默认的 30s，
   以前用户先看到的是「读取超时」而不是真实原因。 */
async function saDshSubmit(question, opts) {
  opts = opts || {};
  const payload = {
    task: '来自 Super Agent（由 DSH 接管）：' + question,
    mode: opts.mode || 'auto',
  };
  if (opts.attempt_id) payload.attempt_id = opts.attempt_id;
  if (opts.simple) payload.simple = true;
  if (opts.force) payload.force = true;
  try {
    const r = await api('/api/dsh/governed', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      timeout_ms: 45000,
    });
    return r || { ok: false, code: 'empty_response', error: '空响应' };
  } catch (e) {
    return { ok: false, code: 'client_error', error: (e && e.message) || String(e) };
  }
}

/* 只追加、永不整体赋值 —— 以前那个 catch 会把用户刚发的问题气泡一起清掉。 */
function saDshNotice(title, text) {
  const body = $('#runlog-body');
  if (!body) return null;
  const el = document.createElement('div');
  el.className = 'rl-lane rl-boot';
  el.innerHTML = '<div class="rl-lane-head">' + esc(title) + '</div>'
    + '<div class="rl-line"><span class="rl-txt">' + esc(text) + '</span></div>';
  body.appendChild(el);
  body.dataset.html = body.innerHTML;
  const rl = $('#runlog');
  if (rl) rl.classList.remove('hidden');
  return el;
}

/* 降级卡片：告诉用户「现在走本地了、丢了什么」，并给三个出口。 */
function saDshFallbackNotice(question, err) {
  const body = $('#runlog-body');
  if (!body) return;
  const code = String((err && err.code) || 'dsh_error');
  const msg = String((err && err.error) || '').slice(0, 120);
  const el = document.createElement('div');
  el.className = 'rl-lane rl-boot';
  el.innerHTML = '<div class="rl-lane-head">已切换到本地通道</div>'
    + '<div class="rl-line"><span class="rl-txt">DSH 连续 3 次失败，本次任务改用本地内核执行。</span></div>'
    + '<div class="rl-line"><span class="rl-txt">失败原因：' + esc(code)
    + (msg ? (' · ' + esc(msg)) : '') + '</span></div>'
    + '<div class="rl-line"><span class="rl-txt">差别：治理层（任务路由 / 记忆命中 / 治理日志）不生效；'
    + 'DSH 的 subagent / team / workflow / todo / goal / worktree / plugin-market 不可用；'
    + '多步自主上限从「会话内不限轮次」降到最多 6 步；默认只打本地模型 127.0.0.1:8773。</span></div>'
    + '<div class="rl-line"><span class="rl-txt">仍然可用：读写工作区文件、执行命令'
    + '（需 workspace-write 及以上权限）、本地四子 Agent 并行与自检。</span></div>'
    + '<div class="rl-line"><span class="rl-txt">60 秒后熔断自动解除；也可以现在点「重试 DSH」。</span></div>'
    + '<div class="rl-line">'
    + '<button class="pill" data-fb="retry">重试 DSH</button>'
    + '<button class="pill" data-fb="local">本对话都用本地</button>'
    + '<button class="pill" data-fb="status">打开 DSH 状态</button></div>';
  body.appendChild(el);
  body.dataset.html = body.innerHTML;
  const rl0 = $('#runlog');
  if (rl0) rl0.classList.remove('hidden');
  el.querySelectorAll('[data-fb]').forEach(function (b) {
    b.addEventListener('click', function () {
      const k = b.getAttribute('data-fb');
      if (k === 'retry') {
        api('/api/dsh/reset', { method: 'POST',
          headers: { 'Content-Type': 'application/json' }, body: '{}' })
          .catch(function () {})
          .then(function () { return startDshSuperAgentTakeover(question); });
      } else if (k === 'local') {
        /* 只改内存 + 勾选框，不落后端 —— 下次刷新仍按配置走，不会被一次抖动永久关掉。 */
        dgtfAgentCfg.dsh_super_agent_takeover = false;
        const cb = $('#dgtf-agent-dsh-take-super');
        if (cb) cb.checked = false;
        saDshNotice('已切换', '本对话后续都用本地通道（刷新页面后恢复按配置走）。');
      } else if (k === 'status') {
        try { refreshDshHealth(true); } catch (_) {}
        const bn = $('#dsh-health-banner');
        if (bn) { try { bn.scrollIntoView({ block: 'center' }); } catch (_) {} }
      }
    });
  });
}

async function startDshSuperAgentTakeover(question) {
  const body = $('#runlog-body');
  const _hadBubble = !!(body && body.querySelector('.sa-msg.sa-user'));
  if (body && !_hadBubble) {
    body.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">DSH 接管 Super Agent</div>'
      + '<div class="rl-line"><span class="rl-txt">任务已交给 DSH 本对话执行。</span></div></div>';
    body.dataset.html = body.innerHTML;
  }
  const _bubbleRows = body ? body.querySelectorAll('.sa-msg.sa-user') : [];
  const _lastBubble = _bubbleRows.length ? _bubbleRows[_bubbleRows.length - 1] : null;
  /* 同一次点击内的所有请求复用一个 attempt_id：后端按它去重，
     否则 steer→queue 的二次提交会让失败计数翻倍。 */
  const _attemptId = 'sa-' + Date.now().toString(36) + '-' +
    Math.random().toString(36).slice(2, 8);
  let _last = null;

  function _renderSuccess(r) {
    let _delivery = String(r.delivery || 'queue');
    const _wasBusy = !!r.busy || _delivery === 'steer';
    if (_delivery === 'steer') setSaBubbleState(_lastBubble, '已插话');
    else if (_wasBusy) setSaBubbleState(_lastBubble, '排队');
    try { clearDshPasteFiles(); } catch (_) {}
    if (typeof agentLogAction === 'function') {
      agentLogAction('DSH接管Super Agent', question.slice(0, 80), true);
    }
    const _staySa = !!dgtfAgentMode;
    if (!_staySa && typeof toggleDshMode === 'function') toggleDshMode(true);
    if (!_staySa && typeof openDshCurrentLiveView === 'function') openDshCurrentLiveView();
    if (_staySa) {
      enterDgtfAgentConversation();
      setTimeout(function () { loadSaDshTranscript(300).catch(function () {}); }, 250);
    }
    setTimeout(function () { loadGovernanceLast(true); }, 600);
  }

  for (let _round = 1; _round <= 3; _round++) {
    let r = await saDshSubmit(question, {
      attempt_id: _attemptId,
      simple: _round >= 2,      /* 第 2 次起：简化模式，不调工具只出结论 */
      force: _round >= 2,       /* 第 2 次起：强制穿透熔断 */
      mode: 'now',
    });
    _last = r;
    if (r && r.ok) {
      /* 插话没被接收 → 退回排队（同 attempt_id，不重复计数） */
      if (String(r.delivery || '') === 'steer' && !r.accepted) {
        const r2 = await saDshSubmit(question, {
          attempt_id: _attemptId, mode: 'queue', force: true });
        if (r2 && r2.ok) {
          _renderSuccess(r2);
          return;
        }
        _last = r2 || _last;
      } else {
        _renderSuccess(r);
        return;
      }
    }
    /* 失败：到第 3 次或后端已判该降级，就跳出 */
    if (_round >= 3 || (_last && _last.fallback)) break;
    const _kicked = !!(_last && _last.autostart && _last.autostart.kicked);
    const _wait = (_round === 1) ? (_kicked ? 8000 : 1500) : (_kicked ? 12000 : 2500);
    const _why = String((_last && _last.error) || '').slice(0, 100);
    const _code = String((_last && _last.code) || '');
    if (_round === 1) {
      saDshNotice('DSH 暂时不可用',
        '原因：' + _code + (_why ? (' · ' + _why) : '') + '。'
        + (_kicked
          ? ('已尝试启动 DSH（约 15 秒），' + Math.round(_wait / 1000) + ' 秒后自动重试。')
          : (Math.round(_wait / 1000) + ' 秒后自动重试一次。')));
    } else {
      saDshNotice('第 2 次失败',
        '原因：' + _code + (_why ? (' · ' + _why) : '') + '。'
        + '改为简化模式再试一次（不调用工具，只出结论）。');
    }
    await new Promise(function (res) { setTimeout(res, _wait); });
  }

  /* 三次都失败 → 明确告知 + 切本地继续跑（不丢问题） */
  saDshFallbackNotice(question, _last);
  if (typeof agentLogAction === 'function') {
    agentLogAction('DSH接管失败转本地', String((_last && _last.code) || ''), false);
  }
  await new Promise(function (res) { setTimeout(res, 250); });
  return startAutonomousRun(question, dgtfAgentCfg || {}, false);
}

function setSaBubbleState(bubbleRow, text) {
  if (!bubbleRow) return;
  const b = bubbleRow.querySelector ? (bubbleRow.querySelector(".sa-bubble") || bubbleRow) : null;
  if (!b) return;
  let s = b.querySelector(".sa-bubble-state");
  if (!s) {
    s = document.createElement("span");
    s.className = "sa-bubble-state";
    b.appendChild(s);
  }
  s.textContent = String(text || "");
  s.classList.toggle("queued", String(text || "").indexOf("排队") >= 0);
}
function enterDgtfAgentConversation() {
  window.__saFirstScreenHold = false;
  historyView.sa = false;
  historyReturn.sa = null;
  try { showHistoryBack('sa', false); } catch (_) {}
  const rl = document.getElementById("runlog");
  document.body.classList.remove("stage-empty");
  document.body.classList.add("stage-run");
  if (rl) rl.classList.remove("hidden");
  /* 只有 DSH 接管模式才轮询 DSH 会话；本地自主循环模式不拉 DSH transcript。 */
  if (dgtfAgentCfg && dgtfAgentCfg.dsh_super_agent_takeover === true) {
    try { startSaDshEmbed(); } catch (_) {}
  } else {
    try { stopSaDshEmbed(); } catch (_) {}
  }
}

function saTimeText(ts) {
  try {
    var d = new Date(Number(ts) * 1000);
    if (isNaN(d.getTime())) return "";
    var h = d.getHours(), m = d.getMinutes();
    return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m;
  } catch (_) { return ""; }
}

async function loadSaExtStatus() {
  try {
    const [cred, exp] = await Promise.all([
      api("/api/super_agent/outbox/credentials").catch(function () { return null; }),
      api("/api/super_agent/experience?limit=1").catch(function () { return null; })
    ]);
    const parts = [];
    if (cred && cred.ok) {
      parts.push("GitHub " + (cred.github_configured ? "已配置" : "未配置"));
      parts.push("飞书 " + (cred.feishu_configured ? "已配置" : "未配置"));
    }
    const st = (exp && exp.stats) || {};
    if (st.total) {
      parts.push("经验 " + String(st.total) + " 条 · 质量 "
                 + String(st.avg_quality || 0));
    }
    return parts.join(" · ");
  } catch (_) {
    return "";
  }
}

/* ── 外部投递管理页 ───────────────────────────────── */
let outboxChannels = [];
let outboxCredRows = [];
let outboxBound = false;

function outboxDefaultChannel(type) {
  type = String(type || 'file');
  if (type === 'github') {
    return {name: 'github', type: 'github', enabled: true, repo: '',
            token_env: 'GITHUB_TOKEN', api_base: 'https://api.github.com',
            default_issue: 0};
  }
  if (type === 'webhook') return {name: 'webhook', type: 'webhook', enabled: true, url: ''};
  if (type === 'feishu') return {name: 'feishu', type: 'feishu', enabled: true, webhook_url: ''};
  return {name: 'file', type: 'file', enabled: true,
          path: 'dgtf_memory/agent_console/outbox_delivery.jsonl'};
}
function outboxSetMsg(text, bad) {
  const el = document.getElementById('outbox-msg');
  if (!el) return;
  el.textContent = text || '';
  el.style.color = bad ? '#E8A27A' : 'var(--t3)';
}
function outboxCredFor(ch) {
  return (outboxCredRows || []).find(function (r) {
    return (r.name === ch.name) || (r.type === ch.type && !r.name);
  }) || null;
}
function _obField(label, field, value, placeholder) {
  return '<label class="sa-field"><span>' + esc(label) + '</span>'
    + '<input class="pill" data-ob-field="' + esc(field) + '" value="' + esc(value || '')
    + '" placeholder="' + esc(placeholder || '') + '"></label>';
}
function outboxRenderChannels() {
  const box = document.getElementById('outbox-channel-list');
  if (!box) return;
  const count = document.getElementById('outbox-ch-count');
  if (count) count.textContent = String(outboxChannels.length);
  if (!outboxChannels.length) {
    box.innerHTML = '<div class="muted" style="font-size:11px">暂无通道，从下方添加。</div>';
    outboxRenderTestSelect();
    return;
  }
  box.innerHTML = outboxChannels.map(function (ch, i) {
    const typ = String(ch.type || 'file');
    const cred = typ === 'github' ? outboxCredFor(ch) : null;
    let credHtml = '';
    if (typ === 'github') {
      const ok = !!(cred && cred.configured);
      credHtml = '<span class="outbox-ch-token ' + (ok ? 'ok' : 'bad') + '">'
        + (ok ? 'Token 已配置' : 'Token 未配置') + '</span>';
    }
    let fields = '';
    if (typ === 'file') {
      fields += _obField('JSONL 路径', 'path', ch.path, 'dgtf_memory/agent_console/outbox_delivery.jsonl');
    } else if (typ === 'github') {
      fields += _obField('仓库 owner/repo', 'repo', ch.repo, 'liao-wc/Meta-DGTF');
      fields += _obField('Token 环境变量', 'token_env', ch.token_env || 'GITHUB_TOKEN', 'GITHUB_TOKEN');
      fields += _obField('API Base', 'api_base', ch.api_base || 'https://api.github.com', 'https://api.github.com');
      fields += _obField('默认 Issue 编号（可选）', 'default_issue', ch.default_issue || '', '例如 12');
    } else if (typ === 'webhook') {
      fields += _obField('Webhook URL', 'url', ch.url, 'https://...');
    } else if (typ === 'feishu') {
      fields += _obField('飞书 Webhook URL', 'webhook_url', ch.webhook_url || ch.url, 'https://open.feishu.cn/...');
    }
    return '<div class="outbox-ch-card" data-ob-card="' + i + '" data-ob-type="' + esc(typ) + '">'
      + '<div class="outbox-ch-head"><span class="chip">' + esc(typ) + '</span>'
      + '<input class="pill" data-ob-field="name" value="' + esc(ch.name || typ) + '" aria-label="通道名称">'
      + '<label class="sa-check" style="font-size:11px;min-height:0"><input type="checkbox" data-ob-field="enabled"'
      + (ch.enabled === false ? '' : ' checked') + '>启用</label>'
      + credHtml + '<span style="flex:1 1 auto"></span>'
      + '<button type="button" class="outbox-del" data-ob-del="' + i + '">删除</button></div>'
      + '<div class="outbox-ch-fields">' + fields + '</div></div>';
  }).join('');
  outboxRenderTestSelect();
}
function outboxRenderTestSelect() {
  const sel = document.getElementById('outbox-test-channel');
  if (!sel) return;
  const cur = sel.value;
  sel.innerHTML = outboxChannels.map(function (c) {
    const n = c.name || c.type || '';
    return '<option value="' + esc(n) + '">' + esc(n) + ' (' + esc(c.type || '') + ')</option>';
  }).join('');
  if (cur && outboxChannels.some(function (c) { return (c.name || c.type) === cur; })) sel.value = cur;
}
function outboxCollectChannels() {
  const channels = [];
  document.querySelectorAll('#outbox-channel-list [data-ob-card]').forEach(function (card) {
    const typ = String(card.dataset.obType || 'file');
    const ch = {type: typ, enabled: true};
    const en = card.querySelector('[data-ob-field="enabled"]');
    ch.enabled = !!(en && en.checked);
    card.querySelectorAll('[data-ob-field]').forEach(function (inp) {
      const f = inp.dataset.obField;
      if (!f || f === 'enabled') return;
      if (f === 'default_issue') {
        const n = parseInt(inp.value || '0', 10);
        if (n > 0) ch.default_issue = n;
      } else {
        ch[f] = String(inp.value || '').trim();
      }
    });
    ch.name = String(ch.name || typ);
    channels.push(ch);
  });
  return channels;
}
function outboxRenderDeliveries(deliveries) {
  const box = document.getElementById('outbox-deliveries');
  const count = document.getElementById('outbox-del-count');
  const rows = (deliveries || []).slice(0, 20);
  if (count) count.textContent = String((deliveries || []).length);
  if (!box) return;
  if (!rows.length) {
    box.innerHTML = '<div class="muted" style="font-size:11px">暂无投递记录；任务结束或测试投递后会出现在这里。</div>';
    return;
  }
  box.innerHTML = rows.map(function (x) {
    const status = String(x.status || '');
    const ok = status === 'sent' || x.ok === true;
    const bad = status === 'failed' || x.ok === false;
    const label = status === 'sent' || x.ok === true ? '已投递'
      : (status === 'failed' || x.ok === false ? '失败'
        : (status === 'pending' ? '待投递' : '记录'));
    const t = x.delivered_at || x.updated || x.created || x.at || x.time;
    let tText = '';
    try {
      if (typeof t === 'number' && t > 1000000000) tText = new Date(t * 1000).toLocaleString();
      else if (t) tText = String(t);
    } catch (_) { tText = String(t || ''); }
    const kind = String(x.kind || '');
    const ev = x.event || (x.id != null ? ('#' + x.id) : '');
    return '<div class="outbox-delivery"><b>' + esc(ev || '投递')
      + (kind ? (' · ' + esc(kind)) : '')
      + '</b> · <span class="' + (ok ? 'ok' : (bad ? 'bad' : '')) + '">' + esc(label) + '</span>'
      + (x.channel ? (' · 通道 ' + esc(String(x.channel))) : '')
      + (tText ? (' · ' + esc(tText)) : '')
      + (x.last_error ? ('<br><span class="bad">' + esc(String(x.last_error).slice(0, 240)) + '</span>') : '')
      + (x.error ? ('<br><span class="bad">' + esc(String(x.error).slice(0, 240)) + '</span>') : '')
      + '</div>';
  }).join('');
}
function outboxRenderPreflight(pf) {
  const box = document.getElementById('outbox-preflight-result');
  if (!box) return;
  if (!pf || !pf.ok) {
    box.innerHTML = '<div class="muted" style="font-size:11px">'
      + esc((pf && (pf.error || pf.detail)) || '尚未预检') + '</div>';
    return;
  }
  const rows = pf.channels || [];
  box.innerHTML = rows.map(function (x) {
    return '<div class="outbox-delivery"><b>' + esc(String(x.name || x.type || ''))
      + '</b> · <span class="' + (x.ok ? 'ok' : 'bad') + '">'
      + (x.ok ? '通过' : '失败') + '</span> · ' + esc(String(x.detail || ''))
      + (x.status ? (' · HTTP ' + esc(String(x.status))) : '') + '</div>';
  }).join('') || '<div class="muted" style="font-size:11px">没有可预检的通道。</div>';
}
async function loadOutboxPage() {
  outboxBind();
  outboxSetMsg('读取中…');
  try {
    const [chs, cred, out] = await Promise.all([
      api('/api/super_agent/outbox/channels'),
      api('/api/super_agent/outbox/credentials').catch(function () { return {}; }),
      api('/api/super_agent/outbox?limit=20').catch(function () { return {}; })
    ]);
    outboxChannels = ((chs && chs.channels) || []).map(function (c) { return Object.assign({}, c); });
    outboxCredRows = (cred && cred.channels) || [];
    outboxRenderChannels();
    outboxRenderPreflight(null);
    outboxRenderDeliveries((out && out.outbox) || []);
    outboxSetMsg('');
  } catch (e) {
    outboxSetMsg('读取失败：' + String(e.message || e).slice(0, 160), true);
  }
}
function outboxBind() {
  if (outboxBound) return;
  outboxBound = true;
  const refresh = document.getElementById('outbox-refresh');
  if (refresh) refresh.addEventListener('click', function () { loadOutboxPage(); });
  const back = document.getElementById('outbox-back');
  if (back) back.addEventListener('click', function () { openSheet('view-agent'); });
  const add = document.getElementById('outbox-add');
  if (add) add.addEventListener('click', function () {
    const t = document.getElementById('outbox-add-type');
    outboxChannels.push(outboxDefaultChannel(t ? t.value : 'file'));
    outboxRenderChannels();
  });
  const list = document.getElementById('outbox-channel-list');
  if (list) list.addEventListener('click', function (ev) {
    const btn = ev.target && ev.target.closest ? ev.target.closest('[data-ob-del]') : null;
    if (!btn) return;
    const all = outboxCollectChannels();
    const i = parseInt(btn.dataset.obDel || '-1', 10);
    if (i >= 0 && i < all.length) all.splice(i, 1);
    outboxChannels = all;
    outboxRenderChannels();
  });
  const save = document.getElementById('outbox-save');
  if (save) save.addEventListener('click', async function () {
    outboxSetMsg('保存中…');
    try {
      const channels = outboxCollectChannels();
      const r = await api('/api/super_agent/outbox/channels', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({channels: channels})
      });
      if (!r || !r.ok) {
        outboxSetMsg('保存失败：' + ((r && (r.error || r.detail)) || '未知错误'), true);
        return;
      }
      outboxChannels = (r.channels || channels).map(function (c) { return Object.assign({}, c); });
      outboxRenderChannels();
      outboxSetMsg('已保存 ' + outboxChannels.length + ' 个通道');
    } catch (e) { outboxSetMsg('保存失败：' + String(e.message || e).slice(0, 160), true); }
  });
  const pf = document.getElementById('outbox-preflight');
  if (pf) pf.addEventListener('click', async function () {
    outboxSetMsg('预检中…');
    try {
      const r = await api('/api/super_agent/outbox/preflight');
      outboxRenderPreflight(r);
      outboxSetMsg('预检完成');
    } catch (e) { outboxSetMsg('预检失败：' + String(e.message || e).slice(0, 160), true); }
  });
  const test = document.getElementById('outbox-test');
  if (test) test.addEventListener('click', async function () {
    const sel = document.getElementById('outbox-test-channel');
    const issueEl = document.getElementById('outbox-test-issue');
    const textEl = document.getElementById('outbox-test-text');
    const out = document.getElementById('outbox-test-result');
    const channel = sel ? sel.value : '';
    const issue = issueEl ? parseInt(issueEl.value || '0', 10) : 0;
    if (out) out.textContent = '发送中…';
    try {
      const r = await api('/api/super_agent/outbox/test', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({channel: channel, issue_number: issue > 0 ? issue : 0,
                              text: textEl ? textEl.value : ''})
      });
      if (out) out.textContent = JSON.stringify(r, null, 2);
      outboxSetMsg(r && r.ok ? '测试投递完成' : '测试投递失败', !(r && r.ok));
    } catch (e) {
      if (out) out.textContent = '失败：' + String(e.message || e);
    }
  });
}

function saRenderAnswer(text) {
  var s = esc(String(text || ""));
  var parts = s.split("```");
  for (var i = 1; i < parts.length; i += 2) {
    parts[i] = '<div class="sa-code-wrap"><div class="sa-code-head"><span>CODE</span>'
      + '<button type="button" class="sa-code-copy" data-tip="复制这段代码">复制代码</button></div>'
      + '<pre class="sa-code"><code>' + parts[i]
      + '</code></pre></div>';
  }
  s = parts.join("");
  var lines = s.split(String.fromCharCode(10));
  for (var j = 0; j < lines.length; j++) {
    if (lines[j].indexOf("### ") === 0) lines[j] = '<div class="sa-md-h">' + lines[j].slice(4) + '</div>';
    else if (lines[j].indexOf("## ") === 0) lines[j] = '<div class="sa-md-h">' + lines[j].slice(3) + '</div>';
    else if (lines[j].indexOf("# ") === 0) lines[j] = '<div class="sa-md-h">' + lines[j].slice(2) + '</div>';
  }
  return lines.join("<br>");
}
function insertSaUserBubble(text) {
  const _txt = String(text || "");
  const _now = Date.now();
  const body = document.getElementById("runlog-body");
  if (!body) return null;
  window.__saViewGen = (window.__saViewGen || 0) + 1;
  window.__newChatToken = (window.__newChatToken || 0) + 1;
  enterDgtfAgentConversation();
  _saOptimisticText = _txt;
  body.insertAdjacentHTML("beforeend",
    '<div class="sa-msg sa-user" data-text="' + esc(_txt)
    + '" data-ts="' + _now + '"><div class="sa-bubble">' + esc(_txt)
    + '<span class="sa-bubble-time">' + esc(saTimeText(_now / 1000))
    + '</span></div></div>');
  const rows = body.querySelectorAll('.sa-msg.sa-user');
  const bubble = rows.length ? rows[rows.length - 1] : null;
  window.__saLastInsertedBubble = bubble;
  /* 自己发消息：先同步追到气泡，保证后续飞行特效拿到的落点是最终位置。 */
  body.scrollTop = body.scrollHeight;
  if (bubble && bubble.scrollIntoView) {
    bubble.scrollIntoView({block: 'end', behavior: 'auto'});
  }
  logFollow = true;
  requestAnimationFrame(function () {
    if (bubble && bubble.scrollIntoView) {
      bubble.scrollIntoView({block: 'end', behavior: 'auto'});
    }
    body.scrollTop = body.scrollHeight;
  });
  return bubble;
}
async function startUnifiedSaChat(question) {
  /* P2：本地 Super Agent 会话为前台，DSH 为执行后端。
     用户消息气泡已由 startRun 插入；这里只渲染执行状态和最终回复。 */
  const body = $('#runlog-body');
  window.__saUnifiedActive = true;
  try { stopDshViewPoll(); } catch (_) {}
  try { if (typeof stopSaDshEmbed === 'function') stopSaDshEmbed(); } catch (_) {}
  try { if (typeof dshCurrent !== 'undefined') dshCurrent = null; } catch (_) {}
  const show = function (html) {
    if (!body) return;
    if (body.querySelector('.sa-msg.sa-user, .sa-home-turn')) {
      body.insertAdjacentHTML('beforeend', html);
    } else {
      body.innerHTML = html;
    }
  };
  show('<div class="rl-lane rl-boot"><div class="rl-lane-head">本地 Super Agent · DSH 执行</div>'
    + '<div class="rl-line"><span class="rl-txt">正在通过统一会话执行…</span></div></div>');
  const sid = String(dgtfAgentSession || localStorage.getItem('dgtf_agent_session') || '')
    || ('local-' + Date.now().toString(36));
  question = String(question || '').trim();
  let _unifiedDshSid = "";
  let _unifiedStreamTimer = null;
  try {
    const _b = await api('/api/agent/local/bind', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({local_session_id: sid}),
      timeout_ms: 30000
    });
    if (_b && _b.ok) {
      _unifiedDshSid = String(_b.dsh_session_id || '');
      if (_b.local_session_id) sid = String(_b.local_session_id);
    }
  } catch (_) {}
  if (_unifiedDshSid) {
    _unifiedStreamTimer = setInterval(async function () {
      try {
        const _sr = await api('/api/dsh/current/stream?sid='
          + encodeURIComponent(_unifiedDshSid));
        if (_sr && _sr.ok) _dshRenderPartial(_sr.stream || {});
      } catch (_) {}
    }, 200);
  }
  try {
    const _body = JSON.stringify({local_session_id: sid, text: question});
    const _start = await api('/api/agent/local/chat/async', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: _body,
      timeout_ms: 30000
    });
    if (!_start || !_start.ok) throw new Error((_start && _start.error) || '统一提交失败');
    dgtfAgentSession = String(_start.local_session_id || sid);
    try { localStorage.setItem('dgtf_agent_session', dgtfAgentSession); } catch (_) {}
    const ls = $('#dgtf-agent-session');
    if (ls) ls.value = dgtfAgentSession;
    if (_start.dsh_session_id) _unifiedDshSid = String(_start.dsh_session_id);
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">本地 Super Agent · DSH 执行</div>'
      + '<div class="rl-line"><span class="rl-txt" id="sa-unified-progress">已提交 DSH 执行，等待后台完成…</span></div>'
      + '<div class="rl-line"><span class="rl-txt">本地会话：' + esc(dgtfAgentSession)
      + ' · DSH 会话：' + esc(_unifiedDshSid) + '</span> '
      + '<button id="sa-unified-cancel" class="ghost">取消</button></div></div>');
    const _cancelBtn = document.getElementById('sa-unified-cancel');
    if (_cancelBtn) _cancelBtn.addEventListener('click', async function () {
      _cancelBtn.disabled = true;
      try {
        await api('/api/agent/local/chat/cancel', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({local_session_id: dgtfAgentSession}),
          timeout_ms: 30000
        });
        const _pel = document.getElementById('sa-unified-progress');
        if (_pel) _pel.textContent = '已请求取消，等待状态更新…';
      } catch (_) {}
      _cancelBtn.disabled = false;
    });
    let r = null;
    for (let _i = 0; _i < 600; _i++) {
      await new Promise(function (resolve) { setTimeout(resolve, 1500); });
      const _st = await api('/api/agent/local/chat/status?local_session_id='
        + encodeURIComponent(dgtfAgentSession));
      const _entry = (_st && _st.entry) || {};
      if (String(_entry.status || '') === 'running') {
        const _pel = document.getElementById('sa-unified-progress');
        const _pr = _entry.progress || {};
        if (_pel && _pr.waiting_slot) {
          _pel.textContent = '等待执行槽位…';
        } else if (_pel && _pr.elapsed_s != null) {
          _pel.textContent = 'DSH 执行中 · 已运行 ' + String(_pr.elapsed_s) + 's'
            + ' · 消息 ' + String(_pr.messages || 0) + ' 条';
        }
        continue;
      }
      if (String(_entry.status || '') === 'queued') {
        const _pel = document.getElementById('sa-unified-progress');
        if (_pel) _pel.textContent = '排队中 · 第 '
          + String(_entry.queue_position || 1) + ' 位';
        continue;
      }
      if (String(_entry.status || '') === 'interrupted') {
        throw new Error(String(_entry.final || '执行中断'));
      }
      r = {
        ok: true,
        local_session_id: dgtfAgentSession,
        dsh_session_id: _entry.dsh_session_id || _unifiedDshSid,
        reply: String(_entry.final || ''),
        steps: Array.isArray(_entry.steps) ? _entry.steps : []
      };
      break;
    }
    if (!r) throw new Error('统一执行等待超时');
    if (!r.reply) throw new Error('统一执行未返回内容');
    const reply = String(r.reply || '');
    const _steps = Array.isArray(r.steps) ? r.steps : [];
    let _stepsHtml = '';
    if (_steps.length) {
      _stepsHtml = '<details class="rl-fold"><summary>执行步骤 · '
        + _steps.length + '</summary><div class="rl-fold-body">'
        + _steps.map(function (s) {
            return '<div class="rl-line"><span class="rl-txt">'
              + esc(s.type === 'tool' ? ('工具：' + (s.name || '?'))
                  : ('结果：' + (s.ok ? '成功' : '失败'))) + '</span></div>';
          }).join('') + '</div></details>';
    }
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">本地 Super Agent · DSH 执行</div>'
      + '<div class="rl-line"><span class="rl-txt">本地会话：' + esc(dgtfAgentSession)
      + ' · DSH 会话：' + esc(String(r.dsh_session_id || '')) + '</span></div>'
      + '<div class="sa-main-reply"><div class="sa-main-body">'
      + esc(reply) + '</div></div>' + _stepsHtml + '</div>');
    const bd = $('#rl-badge');
    if (bd) { bd.className = 'badge ok'; bd.textContent = '已完成'; }
    setTimeout(function () {
      const _bd = $('#rl-badge');
      if (_bd) { _bd.className = 'badge ok'; _bd.textContent = '已完成'; }
    }, 800);
    const meta = $('#rl-meta');
    if (meta) meta.textContent = '本地会话 · DSH 执行 · seq ' + String(r.reply_seq || '');
    if (typeof agentLogAction === 'function') {
      agentLogAction('本地Super Agent→DSH', question.slice(0, 80), true);
    }
  } catch (e) {
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">本地 Super Agent · DSH 执行失败</div>'
      + '<div class="rl-line"><span class="rl-txt">' + esc(e.message || String(e)) + '</span></div>'
      + '<div class="rl-line"><button id="sa-unified-retry" class="ghost">重试</button> '
      + '<button id="sa-unified-retry-fresh" class="ghost">新会话重试</button></div></div>');
    const bd = $('#rl-badge');
    if (bd) { bd.className = 'badge bad'; bd.textContent = '失败'; }
    const _rb = document.getElementById('sa-unified-retry');
    if (_rb) _rb.addEventListener('click', function () {
      startUnifiedSaChat(question);
    });
    const _rbf = document.getElementById('sa-unified-retry-fresh');
    if (_rbf) _rbf.addEventListener('click', async function () {
      _rbf.disabled = true;
      try {
        await api('/api/agent/local/switch', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({local_session_id: dgtfAgentSession}),
          timeout_ms: 60000});
      } catch (_) {}
      _rbf.disabled = false;
      startUnifiedSaChat(question);
    });
  } finally {
    if (_unifiedStreamTimer) clearInterval(_unifiedStreamTimer);
    const _pn = document.getElementById('dsh-partial');
    if (_pn) _pn.remove();
    setRunBtn('send');
  }
}
function saRouteFor(text) {
  const t = String(text || '').trim();
  if (!t) return 'local';
  if (/^(#local|\/local)\s/i.test(t)) return 'local';
  if (/^(#dsh|\/dsh)\s/i.test(t)) return 'dsh';
  const action = /(读取|检查|运行|执行|修改|创建|删除|安装|测试|验证|修复|构建|文件|命令|终端|网页|搜索|项目|代码|仓库|git|脚本|接口|日志|配置|调度|部署|上传|下载|生成|分析|对比|监控|启动|停止)/i;
  if (/^(你好|hi|hello|在吗|谢谢|你是谁|自我介绍|早上好|晚上好)[!！。.\s]*$/i.test(t)) return 'local';
  if (t.length <= 24 && !action.test(t)) return 'local';
  return 'dsh';
}
function saStripRoute(text) {
  return String(text || '').replace(/^(#local|\/local|#dsh|\/dsh)\s+/i, '').trim();
}
function stopUnifiedSaHomeView() {
  if (window.__saHomeTimelineTimer) {
    clearInterval(window.__saHomeTimelineTimer);
    window.__saHomeTimelineTimer = null;
  }
}
function showUnifiedSaHomeView() {
  window.__saUnifiedActive = true;
  try { if (typeof stopSaDshEmbed === "function") stopSaDshEmbed(); } catch (_) {}
  try { if (typeof stopDshViewPoll === "function") stopDshViewPoll(); } catch (_) {}
  try { if (typeof dshCurrent !== "undefined") dshCurrent = null; } catch (_) {}
  stopUnifiedSaHomeView();
  const body = document.getElementById("runlog-body");
  if (!body) return;
  document.body.classList.remove("stage-empty");
  document.body.classList.add("stage-run");
  const rl = document.getElementById("runlog");
  if (rl) rl.classList.remove("hidden");
  body.innerHTML = '<div class="rl-lane rl-boot rl-sa-home-view" id="sa-home-unified">'
    + '<div class="sa-home-greeting">'
    + '<div class="sa-home-greeting-main">你好！有什么可以帮你的吗？</div>'
    + '<div class="sa-home-greeting-sub">在下方输入框发送任务；发送后显示 Super Agent 过程与所有会话的汇聚结果。</div>'
    + '</div>'
    + '</div>';
}
async function startUnifiedSaHome(question) {
  const task = String(question || "").trim();
  if (!task) return;
  /* 统一视图：本页只展示聚合时间线，不再让 DSH 单会话实时视图覆盖。 */
  window.__saUnifiedActive = true;
  try { if (typeof stopSaDshEmbed === "function") stopSaDshEmbed(); } catch (_) {}
  try { if (typeof stopDshViewPoll === "function") stopDshViewPoll(); } catch (_) {}
  try { if (typeof dshCurrent !== "undefined") dshCurrent = null; } catch (_) {}
  if (window.__saHomeTimelineTimer) {
    clearInterval(window.__saHomeTimelineTimer);
    window.__saHomeTimelineTimer = null;
  }
  const body = document.getElementById("runlog-body");
  if (!body) return;
  document.body.classList.remove("stage-empty");
  document.body.classList.add("stage-run");
  const rl = document.getElementById("runlog");
  if (rl) rl.classList.remove("hidden");
  const _turn = "sa" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const _procId = "sa-home-process-" + _turn;
  const _finalId = "sa-home-final-" + _turn;
  const lane = document.createElement("div");
  lane.className = "rl-lane rl-boot rl-dsh-live sa-home-turn";
  lane.dataset.turn = _turn;
  lane.innerHTML = '<div class="sa-dsh-process" id="' + _procId + '"></div>'
    + '<div id="' + _finalId + '"></div>';
  body.appendChild(lane);
  body.scrollTop = body.scrollHeight;
  const stEl = document.getElementById("sa-home-status");
  const stepEl = document.getElementById("sa-home-steps");
  const finalEl = document.getElementById(_finalId);
  const badge = document.getElementById("rl-badge");
  const _homeQ = document.getElementById("rl-question");
  const _homeMeta = document.getElementById("rl-meta");
  loadSaExtStatus().then(function (t) {
    if (!t) return;
    var el = document.getElementById("sa-ext-status");
    if (!el) {
      el = document.createElement("span");
      el.id = "sa-ext-status";
      el.className = "sa-ext-status";
      var host = document.getElementById("rl-governance");
      if (host && host.parentElement) {
        host.parentElement.insertBefore(el, host.nextSibling);
      } else {
        document.body.appendChild(el);
      }
    }
    el.textContent = t;
  });
  if (_homeQ) _homeQ.textContent = _saViewTitle(null);
  /* 历史消息按钮已移除：改为滚动到顶部时自动加载，见 #runlog-body 的 scroll 监听。 */
  if (badge) { badge.className = "badge"; badge.textContent = "运行中"; }
  const _homeStartTs = Date.now() / 1000;
  const _pollHomeEvents = async function () {
    /* ★ 2026-11-18 效率：后台标签页不拉实时事件；回到前台下一轮自动续上。 */
    if (document.visibilityState === 'hidden') return;
    try {
      const t = await api("/api/super_agent/unified/timeline?live=1&refresh=1");
      const _types = {thinking: 1, tool: 1, command: 1, result: 1};
      const _srcs = {dsh: 1, dsh_child: 1, local: 1, unified: 1};
      const _evs = (t && Array.isArray(t.events) ? t.events : []).filter(function (e) {
        if (Number(e.ts || 0) < _homeStartTs - 2) return false;
        if (!_types[String(e.type || "")]) return false;
        if (!_srcs[String(e.source || "")]) return false;
        if (e.source === "unified" && e.type === "output") return false;
        return true;
      });
      _saRenderDshStyleTimeline(_evs, _procId);
    } catch (_) {}
  };
  _pollHomeEvents();
  window.__saHomeTimelineTimer = setInterval(_pollHomeEvents, 1500);
  const _render = function (run, note) {
    if (!run) return;
    const p = run.progress || {};
    let txt = (note || "统一会话") + " · " + String(run.status || "running");
    if (run.local_session_id) txt += "\n本地会话：" + run.local_session_id;
    if (run.dsh_session_id) txt += " · DSH：" + String(run.dsh_session_id).slice(0, 18);
    if (run.kind === "team" && run.queue_id) txt += "\n团队任务：" + run.queue_id;
    if (run.backend) txt += "\n后端：" + String(run.backend);
    const _arch = run.arch || {};
    if (_arch && Array.isArray(_arch.layers) && _arch.layers.length) {
      const _ex = _arch.layers.filter(function (x) {
        return x && (x.status === "executed" || x.status === "legacy");
      }).length;
      txt += "\n架构：" + _ex + "/" + _arch.layers.length
        + " 层 · 审计 " + String((_arch.audit || {}).status || "-")
        + " · 发布 " + ((_arch.publication || {}).published ? "是" : "否")
        + " · 外部 " + String((_arch.external || {}).status || "-");
    }
    if (Array.isArray(run.attempts) && run.attempts.length > 1) {
      txt += " · 降级链：" + run.attempts.map(function (a) {
        return String((a && a.backend) || "?") + ((a && a.ok) ? "✓" : "✗");
      }).join("→");
    }
    if (run.status === "queued") txt += "\n排队位置：" + String(run.position || 1);
    else if (p.elapsed_s != null) txt += "\n已运行 " + String(p.elapsed_s) + "s · 消息 " + String(p.messages || 0) + " 条";
    if (stEl) stEl.textContent = txt;
    if (_homeMeta) _homeMeta.textContent = "Super Agent";
    if (stepEl) {
      const tl = Array.isArray(run.timeline) ? run.timeline : null;
      if (tl && tl.length) {
        stepEl.innerHTML = tl.map(function (x) {
          const mark = x.ok === false ? "✗" : (x.ok === true ? "✓" : "·");
          return '<div class="rl-line"><span class="rl-txt">'
            + esc(String((x && x.type) || "step")) + " " + mark + " · "
            + esc(String((x && x.text) || "")) + "</span></div>";
        }).join("");
      } else {
        const steps = Array.isArray(run.steps) ? run.steps : [];
        stepEl.innerHTML = steps.map(function (s) {
          const t = String((s && s.type) || "step");
          const d = t === "tool" ? ("工具：" + String((s && s.name) || "?"))
            : (t === "result" ? ("结果：" + (s.ok ? "成功" : "失败")) : t);
          return '<div class="rl-line"><span class="rl-txt">#' + esc(String((s && s.seq) || "")) + " · " + esc(d) + "</span></div>";
        }).join("");
      }
    }
    if (finalEl && run.final) {
      // ★ 过程区（本次 run.timeline）：dispatch 事件不进全局 timeline，
      //   必须直接渲染 cur.timeline，否则「查看执行过程」是空的。
      const _ownTl = Array.isArray(run.timeline) ? run.timeline : [];
      const _procInner = _ownTl.length ? _ownTl.map(function (x, i) {
        const mark = x && x.ok === false ? "✗" : (x && x.ok === true ? "✓" : "·");
        return '<div class="rl-summary">' + esc(mark + " "
          + String((x && x.type) || "step") + " · "
          + String((x && x.text) || "")) + "</div>";
      }).join("") : "";
      // ★ 布局（用户要求）：按钮在左上角；**展开的过程在结果上方**，结果正文在其下。
      //   顺序：head(按钮) → process(过程) → body(结果)
      finalEl.innerHTML = '<div class="sa-main-reply">'
        + '<div class="sa-main-head">'
        + (_procInner ? '<button class="pill sa-toggle-process">查看执行过程</button>' : "")
        + "</div>"
        + (_procInner ? ('<div class="sa-local-process" id="' + _procId + '-local'
            + '" style="display:none">' + _procInner + "</div>") : "")
        + '<div class="sa-main-body">' + esc(String(run.final)) + "</div>"
        + "</div>";
      const _pb = finalEl.querySelector(".sa-toggle-process");
      if (_pb) _pb.onclick = function () {
        // ★ 必须用 -local 后缀：_procId 已被 lane 里的 .sa-dsh-process 占用，
        //   getElementById 只会返回第一个（空壳），导致点了没反应。
        const _p = document.getElementById(_procId + '-local');
        if (!_p) return;
        const _show = _p.style.display === "none";
        _p.style.display = _show ? "" : "none";
        _pb.textContent = _show ? "收起执行过程" : "查看执行过程";
      };
      const _rl = document.getElementById("sa-home-result-label");
      if (_rl) _rl.classList.remove("hidden");
    }
  };
  try {
    const _saBackendEl = document.getElementById("sa-dispatch-backend");
    const _saBackend = _saBackendEl ? String(_saBackendEl.value || "").trim() : "";
    const _saBody = {task: task, mode: "auto", async: true, dispatch: true};
    /* ★ 带图 → 后端走官方 Vision（deepseek-flash），并把任务类型标成多模态 */
    var _saImgs = (window.__saPendingImages || []).map(function (x) {
      return {name: x.name, b64: x.b64};
    });
    if (_saImgs.length) {
      _saBody.images = _saImgs;
      _saBody.needs_tools = false;   // 看图属对话，不触发工具链
      window.__saPendingImages = [];  // 已随消息送出，清空防重复发送
      try { saRenderImageStrip(); } catch (_) {}
    }
    // ★ 文档附件：把解析文本随消息送出，模型才能真正"看到"文件内容
    var _saAtt = (window.__saAttachments || []).map(function (a) {
      return { name: a.name, text: a.text };
    });
    if (_saAtt.length) {
      _saBody.attachments = _saAtt;
      window.__saAttachments = [];
    }
    if (_saBackend) _saBody.backend = _saBackend;
    // ★ 带上会话 id：否则后端只能记 "current"，run 与会话永远关联不上。
    //   若当前还没有会话（首轮/新对话），**先生成一个 sid** ——
    //   否则空串经后端兜底又变回 "current"，等于没修。
    if (!dgtfAgentSession) {
      dgtfAgentSession = "auto-" + Date.now().toString(36);
      try { localStorage.setItem("dgtf_agent_session", dgtfAgentSession); } catch (_) {}
    }
    if (!_saBody.local_session_id) {
      _saBody.local_session_id = String(dgtfAgentSession || "");
    }
    const r = await api("/api/super_agent/unified/run", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(_saBody), timeout_ms: 60000});
    if (!r || !r.ok) throw new Error((r && r.error) || "Super Agent 失败");
    let run = r.run || {};
    _render(run, "已提交");
    if (run.kind === "app_action") {
      try { _saControlExecuteAction(run); } catch (_) {}
      if (run.trace_id) _saControlAck(run.trace_id, 0, true);
    } else if (run.kind === "app_actions") {
      try {
        (run.actions || []).forEach(function (a, i) {
          /* 每个动作必须有唯一 id，否则 _saControlActionDone 初始值为空字符串，
             第二次比较 "" === "" 会直接 return，动作不执行。 */
          _saControlExecuteAction({
            id: String(run.id || "app_actions") + "#" + i,
            kind: "app_action", action: a, index: i,
            trace_id: run.trace_id || ""
          });
          if (run.trace_id && !a.confirm) _saControlAck(run.trace_id, i, true);
        });
      } catch (_) {}
    }
    const rid = String(run.id || "");
    let latest = run;
    for (let i = 0; i < 400; i++) {
      if (["done", "error", "timeout", "interrupted", "canceled"].indexOf(String(latest.status || "")) >= 0) break;
      await new Promise(function (res) { setTimeout(res, 1500); });
      try {
        const sr = await api("/api/super_agent/unified/status?run_id=" + encodeURIComponent(rid));
        const cur = (sr && sr.latest) || {};
        if (rid && String(cur.id || "") !== rid) continue;
        latest = cur;
        _render(latest, latest.status === "running" ? "执行中" : "统一会话");
        if (latest.needs_recovery) {
          try {
            const rr = await api("/api/super_agent/unified/recover", {
              method: "POST", headers: {"Content-Type": "application/json"},
              body: JSON.stringify({}), timeout_ms: 60000});
            if (rr && rr.run) latest = rr.run;
          } catch (_) {}
        }
      } catch (_) {}
    }
    _render(latest, "完成");
    if (badge) {
      const ok = String(latest.status || "") === "done";
      badge.className = "badge " + (ok ? "done" : "bad");
      badge.textContent = ok ? "完成" : "失败";
      try { _saBindRetryBadge(badge); } catch (_) {}
    }
    if (latest.status !== "done") {
      if (finalEl && !latest.final) {
        finalEl.innerHTML = '<div class="rl-line"><span class="rl-txt">任务未完成：'
          + esc(String(latest.error || latest.status || "")) + "</span></div>";
        const _rl2 = document.getElementById("sa-home-result-label");
        if (_rl2) _rl2.classList.remove("hidden");
      }
    }
  } catch (e) {
    if (stEl) stEl.textContent = "Super Agent 失败：" + String(e.message || e).slice(0, 160);
    if (badge) { badge.className = "badge bad"; badge.textContent = "失败"; }
    try { _saBindRetryBadge(badge); } catch (_) {}
  }
  try { await _pollHomeEvents(); } catch (_) {}
  if (window.__saHomeTimelineTimer) {
    clearInterval(window.__saHomeTimelineTimer);
    window.__saHomeTimelineTimer = null;
  }
  body.scrollTop = body.scrollHeight;
}
async function startDgtfAgentRun(question) {
  question = String(question || '').trim();
  if (!question) { alert('请先输入问题'); return; }
  /* Super Agent：本地 Super Agent 是唯一入口；按任务类型自动路由。
     简单问答走本地自主循环，工具/项目/动作类任务交给绑定的 DSH 执行会话。 */
  const _saRawTask = superAgentTaskWithAttachments(question);
  await ensureGoalActiveForMessage(_saRawTask);
  const _saTask = saStripRoute(_saRawTask);
  let _saRoute = saRouteFor(_saRawTask);
  const _forced = /^(#local|\/local|#dsh|\/dsh)\s/i.test(_saRawTask);
  if (!_forced) {
    try {
      const _rr = await api('/api/agent/route', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: _saTask}), timeout_ms: 12000});
      if (_rr && _rr.ok && (_rr.mode === 'local' || _rr.mode === 'dsh')) {
        _saRoute = _rr.mode;
      }
    } catch (_) {}
  }
  const _m = $('#rl-meta');
  if (_m) _m.textContent = '路由 · ' + (_saRoute === 'local' ? '本地快答' : 'DSH 执行');
  if (_saRoute === 'local') {
    return startAutonomousRun(_saTask, dgtfAgentCfg || {}, false);
  }
  return startUnifiedSaChat(_saTask);
}

async function startSuperAgentDshDelegation(question) {
  const body = $('#runlog-body');
  const show = function (html) {
    if (!body) return;
    body.innerHTML = html;
    body.dataset.html = body.innerHTML;
  };
  if (body) {
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">Super Agent · 委派 DSH</div>'
      + '<div class="rl-line"><span class="rl-txt">Super Agent 正在把任务交给 DSH 本对话执行…</span></div></div>');
  }
  try {
    const r = await api('/api/dsh/direct', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({task:'来自 Super Agent 委派任务：' + question, mode:'queue'})});
    if (!r || !r.ok) throw new Error((r && r.error) || 'DSH 委派失败');
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">Super Agent · 已委派 DSH</div>'
      + '<div class="rl-line"><span class="rl-txt">任务已交给 DSH 本对话执行；6 秒后自动切到 DSH 实时视图。</span></div>'
      + '<div class="rl-line"><span class="rl-txt">session=' + esc(String(r.session_id || '')) + '</span></div></div>');
    const bd = $('#rl-badge');
    if (bd) { bd.className = 'badge ok'; bd.textContent = 'DSH 执行'; }
    if (typeof agentLogAction === 'function') agentLogAction('Super Agent→DSH', question.slice(0,80), true);
    setTimeout(function () {
      if (typeof toggleDshMode === 'function') toggleDshMode(true);
      if (typeof openDshCurrentLiveView === 'function') openDshCurrentLiveView();
    }, 6000);
  } catch (e) {
    show('<div class="rl-lane rl-boot"><div class="rl-lane-head">Super Agent · DSH 委派失败</div>'
      + '<div class="rl-line"><span class="rl-txt">' + esc(e.message || String(e)) + '</span></div></div>');
  }
}

async function resumePausedTask() {
  const tid = currentTaskId();
  if (!tid) return;
  try {
    const r = await api('/api/tasks/' + encodeURIComponent(tid) + '/resume', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if (!r || !r.ok || !r.id) throw new Error((r && r.error) || '恢复失败');
    setRunBtn('stop');
    loadDash();
    pollTask(r.id);
  } catch (e) {
    alert('恢复失败：' + (e && e.message ? e.message : e));
  }
}

async function stopRun() {
  const tid = currentTaskId();
  if (!tid) return;
  const t = taskData[tid] || {};
  if (t.status !== 'running' && t.status !== 'queued') return;
  stopRequested = tid;               // 在它真正停下之前，别再翻回「终止」
  setRunBtn('send');                 // 立刻反馈，不等轮询
  await api(`/api/tasks/${tid}/cancel`, { method: 'POST' }).catch(() => {});
  loadDash();
  pollTask(tid);
  pollLanes();
}

/* ── 失败/已终止任务「重试」：原问题新开一次跑次 ─────────────────────
   契约（后端）：POST /api/tasks/<id>/retry → {ok:true, id:<新任务id>, task:{...}}
   · 成功 ⇒ 新任务设为当前会话（activeChat/followLatest），刷新最近跑过并开始跟日志；
   · 失败 ⇒ 只提示，不动旧任务（旧任务与其产物保持原样）。 */
async function retryTask() {
  const btn = $('#rl-retry');
  const id = btn ? String(btn.dataset.retry || '') : '';
  if (!id || retryPending) return;
  retryPending = id;
  if (btn) btn.disabled = true;
  try {
    const r = await api('/api/tasks/' + encodeURIComponent(id) + '/retry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    });
    const nid = String((r && (r.id || (r.task && r.task.id))) || '');
    if (!nid) throw new Error('重试接口未返回新任务 id');
    const old = taskData[id] || {};
    const nt = (r && r.task) || {};
    taskData[nid] = Object.assign({}, nt, {
      id: nid,
      question: nt.question || old.question || '',
      status: nt.status || 'queued',
      created_at: nt.created_at || (Date.now() / 1000),
      opts: nt.opts || old.opts,
      mock: (nt.mock != null) ? !!nt.mock : !!old.mock,
    });
    /* 新任务 = 当前会话（不 followLatest：明确锁定它，和 startRun 一致） */
    activeChat = nid;
    followLatest = false;
    chatMode = 'live';
    archivedTask = null;
    logFollow = true;
    lanes.tid = null; lanes.text = {}; lanes.stats = {}; lanes.meta = {};
    stopRequested = null;
    renderTasks();
    renderMeta();
    pollTask(nid);
    pollLanes();
    loadDash();
  } catch (e) {
    alert('重试失败：' + e.message);
  } finally {
    retryPending = null;
    renderTasks();
  }
}

/* ── 运行中的「输入框寄语」（R23）───────────────────────────────────
   发送后输入框清空，占位文字换成一句引领语，并**随运行进度**每隔一段时间换一句：
   进度取自「哪一层已经有内容」；用户一开始打字就让位（不动他自己的内容）。 */
/* ★ 首屏输入框文案（用户指定原文）—— 与 index.html 的 #question placeholder
   保持同一句（跑完/新对话时 JS 会写回去）。 */
const Q_PLACEHOLDER = '发给Meta-DGTF 一起去探索吧 ...';

/* ★ 首屏热门问题轮询：按领域分组，每次随机选一个**不同领域**的问题；
   只在首屏空闲、非 DSH 模式、非运行寄语时更新 placeholder。
   基础提示左对齐，轮询问题居中（textarea 上的 .ph-question 类）。 */
const KIND_WEIGHT = {hot: 4, interest: 3, mystery: 2, fantasy: 1};
const HOT_QUESTIONS = [
  {domain: 'AI / 科技', kind: 'hot', q: 'AI Agent 会先取代哪类工作？'},
  {domain: 'AI / 科技', kind: 'hot', q: '下一个改变生活的科技是什么？'},
  {domain: 'AI / 科技', kind: 'fantasy', q: '如果意识能上传，你还是你吗？'},
  {domain: '宇宙', kind: 'hot', q: '韦伯望远镜接下来最想回答什么？'},
  {domain: '宇宙', kind: 'mystery', q: '宇宙外面到底是什么？'},
  {domain: '宇宙', kind: 'fantasy', q: '虫洞旅行真的可能吗？'},
  {domain: '生命 / 健康', kind: 'hot', q: '为什么睡够 8 小时还是累？'},
  {domain: '生命 / 健康', kind: 'hot', q: '人类能逆转衰老吗？'},
  {domain: '生命 / 健康', kind: 'mystery', q: '记忆到底储存在大脑的哪里？'},
  {domain: '心理', kind: 'hot', q: '为什么越刷手机越焦虑？'},
  {domain: '心理', kind: 'mystery', q: '人为什么会做梦？'},
  {domain: '心理', kind: 'interest', q: '人为什么会感到孤独？'},
  {domain: '历史', kind: 'mystery', q: '三星堆到底还藏着什么？'},
  {domain: '历史', kind: 'interest', q: '如果某个历史转折点没发生，今天会怎样？'},
  {domain: '历史', kind: 'interest', q: '古代最被低估的发明是什么？'},
  {domain: '经济', kind: 'hot', q: 'AI 会推高还是压低房价？'},
  {domain: '经济', kind: 'hot', q: '全球降息周期结束了吗？'},
  {domain: '经济', kind: 'interest', q: '为什么钱越来越不值钱？'},
  {domain: '环境', kind: 'hot', q: '极端天气为什么越来越频繁？'},
  {domain: '环境', kind: 'hot', q: '城市热岛为什么夜间更明显？'},
  {domain: '环境', kind: 'mystery', q: '如果地球停止自转，会发生什么？'},
  {domain: '哲学', kind: 'mystery', q: '自由意志真的存在吗？'},
  {domain: '哲学', kind: 'interest', q: '人活着到底为了什么？'},
  {domain: '哲学', kind: 'mystery', q: '怎样才算真正理解一件事？'},
  {domain: '未来 / 社会', kind: 'hot', q: '人类真的能移民火星吗？'},
  {domain: '未来 / 社会', kind: 'hot', q: '一百年后的人类会怎样工作？'},
  {domain: '未来 / 社会', kind: 'fantasy', q: '如果人类可以永生，社会会变成什么样？'},
  {domain: '未来 / 社会', kind: 'mystery', q: '外星文明为什么还没联系我们？'},
  {domain: '未来 / 社会', kind: 'fantasy', q: '时间旅行在物理上可行吗？'}
];
let hotQuestionPool = HOT_QUESTIONS.slice();
const PLACEHOLDER_ROTATE_MS = 10000;   // 基础提示 ↔ 热门问题，每 10 秒切换
let placeholderTimer = null;
let placeholderShowsQuestion = false;
let lastHotDomain = '';
let lastHotQuestion = '';
let recentHotQuestions = [];
const HOT_RECENT_LIMIT = 12;
let domainStreak = 0;
let hotDomains = [];

async function refreshHotTopics() {
  try {
    const r = await api('/api/dsh/hot-topics');
    if (r && Array.isArray(r.domains)) hotDomains = r.domains.slice(0, 6);
    if (r && Array.isArray(r.questions) && r.questions.length) {
      const valid = r.questions.filter(x => x && x.q && x.domain);
      if (valid.length) hotQuestionPool = valid;
    }
  } catch (_) { /* 旧服务进程没有该接口时继续用静态问题池 */ }
}

function pickHotQuestion() {
  let pool = hotQuestionPool.filter(x => recentHotQuestions.indexOf(x.q) < 0);
  if (!pool.length) {
    recentHotQuestions = [];
    pool = hotQuestionPool.filter(x => x.q !== lastHotQuestion);
    if (!pool.length) pool = hotQuestionPool.slice();
  }
  if (lastHotDomain && domainStreak >= 2) {
    const diff = pool.filter(x => x.domain !== lastHotDomain);
    if (diff.length) pool = diff;
  }
  const groups = {};
  pool.forEach(x => { (groups[x.domain] = groups[x.domain] || []).push(x); });
  const domains = Object.keys(groups);
  const trend = new Set(hotDomains);
  const dWeight = {};
  let total = 0;
  domains.forEach(d => {
    const w = groups[d].reduce((n, x) => n + (KIND_WEIGHT[x.kind] || 1), 0)
      * (trend.has(d) ? 3 : 1);
    dWeight[d] = w;
    total += w;
  });
  let r = Math.random() * total;
  let d = domains[domains.length - 1];
  for (const k of domains) {
    r -= dWeight[k];
    if (r <= 0) { d = k; break; }
  }
  const list = groups[d];
  const item = list[Math.floor(Math.random() * list.length)];
  domainStreak = (item.domain === lastHotDomain) ? domainStreak + 1 : 1;
  lastHotDomain = item.domain;
  lastHotQuestion = item.q;
  recentHotQuestions.push(item.q);
  if (recentHotQuestions.length > HOT_RECENT_LIMIT) recentHotQuestions.shift();
  return item.q;
}

function applyPlaceholder(text, centered) {
  const ta = $('#question');
  if (!ta) return;
  ta.placeholder = text;
  ta.classList.toggle('ph-question', !!centered);
}

function schedulePlaceholderRotation() {
  if (placeholderTimer) clearTimeout(placeholderTimer);
  placeholderTimer = setTimeout(function () {
    const ta = $('#question');
    if (ta && !dshMode && !whisperTimer && !ta.value.trim()) {
      if (placeholderShowsQuestion) {
        applyPlaceholder(Q_PLACEHOLDER, false);
        placeholderShowsQuestion = false;
      } else {
        applyPlaceholder(pickHotQuestion(), true);
        placeholderShowsQuestion = true;
      }
    }
    schedulePlaceholderRotation();
  }, PLACEHOLDER_ROTATE_MS);
}

function startPlaceholderRotation() {
  stopPlaceholderRotation();
  placeholderShowsQuestion = false;
  lastHotDomain = '';
  applyPlaceholder(Q_PLACEHOLDER, false);
  schedulePlaceholderRotation();
}

function stopPlaceholderRotation() {
  if (placeholderTimer) { clearTimeout(placeholderTimer); placeholderTimer = null; }
}

const RUN_WHISPER = {
  boot: ['Meta-DGTF 引擎已启动 · 您愿意和我一起探寻吗？',
         '我先把这个问题钉牢，再动手…',
         '别急，几个视角正在被唤醒…'],
  '修行': ['锚点已经固化，我正把它摊开…',
          '正在把问题里藏着的假设一条条摆出来…',
          '把含糊的地方逼成可判定的，是我此刻在做的事…'],
  '研究': ['几个视角正在互相质问…',
          '我从反面去找它的破口…',
          '每一条结论都在被追问：凭什么？'],
  '对撞': ['矛盾正被逼到台面上…',
          '我在找它们共同的前提…',
          '两边都成立，就一定还有什么没说出口…'],
  '元': ['正在把散开的结论收紧成一句话…',
        '最后一步：核对结构饱和度…',
        '快成型了，我把话收住…'],
};
/* ★ R40：首屏欢迎语**随时段变**（用户要求「随时间变换打招呼等信息」）。
   分档按**本地小时**；同一档内随机取一句 —— 只在页面初始化时写一次，
   所以不会随日志渲染抖动。`pickWelcome(hour)` 是纯函数，便于探针逐小时驱动。 */
const WELCOME_SLOTS = [
  [[0, 3], ['夜深了 还在想什么？', '这个点还醒着的人 问题往往最好']],
  [[4, 6], ['天快亮了 聊聊吧', '凌晨的安静最适合想硬问题']],
  [[7, 10], ['早上好 今天想弄清什么？', '早 先把手里的困惑说给我听']],
  [[11, 13], ['上午好 随时开始吧', '快到中午了 来一个能想透的问题']],
  [[14, 17], ['下午好 想到什么就问吧', '下午适合把问题往下推一层']],
  [[18, 20], ['傍晚好 今天有什么想问的？', '忙完了 换个问题想想']],
  [[21, 22], ['晚上好 随时开始吧', '晚上的问题往往更深 开始吧']],
  [[23, 23], ['夜深了 最后一问？', '这个点的问题 通常不轻']],
];
function pickWelcome(hour) {
  const h = Number.isFinite(hour) ? hour : new Date().getHours();
  const slot = WELCOME_SLOTS.find(s => h >= s[0][0] && h <= s[0][1]);
  const pool = slot ? slot[1] : ['欢迎回来 随时开始吧'];
  return pool[Math.floor(Math.random() * pool.length)];
}
const WELCOME_TEXT = 'Meta-DGTF-道生三阶模型';
function paintWelcome() {
  const el = $('#welcome-text');
  if (el) { el.textContent = WELCOME_TEXT; el.dataset.text = WELCOME_TEXT; }
}

let whisperTimer = null, whisperIdx = 0;

/* 当前该说哪一组：取**最后一个已经有内容**的层 */
function whisperPool() {
  const src = curLanes();
  let lane = null;
  LANE_NAMES.forEach(n => { if (((src.text && src.text[n]) || '').trim()) lane = n; });
  return RUN_WHISPER[lane] || RUN_WHISPER.boot;
}


let costDashTimer = null;
window.__costDash = null;

function saRuntimeRunning() {
  const b = document.querySelector("#run-btn");
  return !!((b && b.classList.contains("stop")) ||
            (typeof dgtfAgentStreaming !== "undefined" && dgtfAgentStreaming));
}

function fmtCostNum(n) {
  n = Number(n) || 0;
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(1) + "k";
  return String(Math.round(n));
}

function costPromptText(d) {
  if (!d || !d.ok) return "";
  const cur = d.current || {};
  const parts = ["成本看板"];
  parts.push("本会话 " + (cur.calls || 0) + "次/"
    + Math.round((Number(cur.cache_hit_rate) || 0) * 100) + "%");
  parts.push("全局 " + (d.calls || 0) + "次/"
    + Math.round((Number(d.cache_hit_rate) || 0) * 100) + "%");
  if (d.estimated_cost != null) parts.push("≈¥" + Number(d.estimated_cost).toFixed(2));
  const b = d.budget || {};
  if (b.remote_daily_limit) parts.push("远程 " + (b.remote_calls || 0) + "/" + b.remote_daily_limit);
  const bal = d.balance || {};
  if (bal.ok && bal.total != null) parts.push("余额 ¥" + Number(bal.total).toFixed(2));
  else parts.push("余额 --");
  return parts.join(" · ");
}

function updateCostDashLine(d) {
  const el = document.querySelector("#cost-dash-line");
  if (!el) return;
  const txt = costPromptText(d);
  if (!txt) { el.classList.add("hidden"); return; }
  el.textContent = txt;
  el.classList.remove("hidden");
  el.title = txt;
}

async function loadCostDashboard() {
  try {
    const _sid = window.__saCurrentSid || window.__mainSaSession || "";
    const d = await api("/api/llm/cost_dashboard"
      + (_sid ? ("?session_id=" + encodeURIComponent(_sid)) : ""));
    window.__costDash = d;
    updateCostDashLine(d);
    // 兼容旧缓存：以前成本写在 placeholder，现在单独一行显示。
    const ta = document.querySelector("#question");
    if (ta && !ta.value.trim() && String(ta.placeholder || "").indexOf("成本看板") === 0) {
      applyPlaceholder(Q_PLACEHOLDER, false);
      placeholderShowsQuestion = false;
    }
  } catch (_) {}
}

function startCostDashboardPoll() {
  if (costDashTimer) return;
  loadCostDashboard();
  costDashTimer = setInterval(function () {
    if (document.visibilityState !== "hidden") loadCostDashboard();
  }, 7000);
}

function paintWhisper() {
  const ta = $('#question');
  if (!ta) return;
  if (ta.value.trim()) return;             // 用户正在打字：不抢他的内容
  const pool = whisperPool();
  applyPlaceholder(pool[whisperIdx % pool.length], true);
  whisperIdx++;
}

function startWhisper() {
  stopWhisper();
  whisperIdx = 0;
  paintWhisper();
  whisperTimer = setInterval(paintWhisper, 6000);   // 每 6 秒随进度换一句
}

function stopWhisper() {
  if (whisperTimer) { clearInterval(whisperTimer); whisperTimer = null; }
  const ta = $('#question');
  if (ta) applyPlaceholder(Q_PLACEHOLDER, false);
  placeholderShowsQuestion = false;
}


function snapshotRlView() {
  const body = $('#runlog-body');
  const rl = $('#runlog');
  if (!body || !rl || !body.innerHTML.trim()) return null;
  const q = $('#rl-question'), meta = $('#rl-meta'), bd = $('#rl-badge');
  const bar = $('#dsh-conv-bar');
  return {
    body: body.innerHTML,
    question: q ? q.textContent : '',
    meta: meta ? meta.textContent : '',
    badgeClass: bd ? bd.className : '',
    badgeText: bd ? bd.textContent : '',
    barClass: bar ? bar.className : '',
    barCurrent: ($('#dsh-conv-current') || {}).textContent || '',
    barRunning: ($('#dsh-conv-running') || {}).textContent || '',
    hidden: rl.classList.contains('hidden')
  };
}

function restoreSnapshot(mode, v) {
  if (!v) return false;
  const body = $('#runlog-body'), rl = $('#runlog');
  if (!body || !rl) return false;
  body.innerHTML = v.body;
  delete body.dataset.html;
  const q = $('#rl-question'), meta = $('#rl-meta'), bd = $('#rl-badge');
  if (q) q.textContent = v.question;
  if (meta) meta.textContent = v.meta;
  if (bd) { bd.className = v.badgeClass; bd.textContent = v.badgeText; }
  const bar = $('#dsh-conv-bar');
  if (bar) {
    bar.className = v.barClass;
    const c1 = $('#dsh-conv-current'), c2 = $('#dsh-conv-running');
    if (c1) c1.textContent = v.barCurrent;
    if (c2) c2.textContent = v.barRunning;
  }
  rl.classList.remove('hidden', 'fading');
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');
  modeView.active = mode;
  dgtfAgentViewActive = mode === 'sa';
  dshViewActive = mode === 'dsh';
  return true;
}

function captureModeView(mode) {
  if (!mode || historyView[mode]) return;
  const v = snapshotRlView();
  if (v) modeView[mode] = v;
}

function saveModeView() { captureModeView(modeView.active); }

function showHistoryBack(mode, on) {
  const el = mode === 'sa' ? $('#sa-history-back') : $('#dsh-history-back');
  if (el) el.classList.toggle('hidden', !on);
}

function restoreModeView(mode) {
  const v = modeView[mode];
  if (!v) return false;
  const ok = restoreSnapshot(mode, v);
  if (ok) {
    historyView[mode] = false;
    historyReturn[mode] = null;
    showHistoryBack(mode, false);
  }
  return ok;
}


function switchSaSessionLive(sid, kind, label) {
  sid = String(sid || "");
  if (!sid) return Promise.resolve(false);
  return (async function () {
    try {
      const d = await api("/api/dsh/app_state/action", {method:"POST",
        headers:{"Content-Type":"application/json"},
        body: JSON.stringify({action:"select", session_id: sid})});
      applyServerAppState(d);
      kind = String(d.state && d.state.selected_kind || kind || "");
    } catch (_) {
      await pinSaSession(sid);
      if (!window.__mainSaSession) window.__mainSaSession = "";
    }
    if (kind === 'child' && sid && sid !== String(window.__mainSaSession || "")) {
      window.__childSaSession = sid;
    }
    window.__saPendingEntry = null;
    window.__saPendingMode = "";
    window.__saPendingPromise = null;
    window.__saSelectedKind = String(kind || "");
    const _b = document.getElementById('runlog-body');
    if (_b) _b.innerHTML = '';
    _saRenderedSeq = 0; _saRenderedIdx = -1; _saFinalShownSeq = 0;
    window.__lastDshEvKey = null;
    const _q = document.getElementById('rl-question');
    if (_q) _q.textContent = label || saSessionHeaderLabel(kind, sid);
    const _m = document.getElementById('rl-meta');
    if (_m) _m.textContent = '实时会话';
    if (!dgtfAgentMode && typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
    enterDgtfAgentConversation();
    loadSaDshTranscript(300).catch(function () {});
    setTimeout(function () { loadGovernanceLast(true); }, 300);
    return true;
  })();
}

function returnToLiveSa() {
  window.__saPendingEntry = null;
  window.__saPendingMode = "";
  window.__saPendingPromise = null;
  historyView.sa = false;
  historyReturn.sa = null;
  showHistoryBack('sa', false);
  const _b = document.getElementById('runlog-body');
  if (_b) _b.innerHTML = '';
  _saRenderedSeq = 0; _saRenderedIdx = -1; _saFinalShownSeq = 0;
  window.__lastDshEvKey = null;
  const _sid = String(window.__saCurrentSid || '');
  window.__saSelectedKind = _sid && _sid === window.__mainSaSession ? 'main'
    : (_sid && _sid === window.__childSaSession ? 'child' : '');
  const _q = document.getElementById('rl-question');
  if (_q) _q.textContent = saSessionHeaderLabel(window.__saSelectedKind, _sid);
  const _m = document.getElementById('rl-meta');
  if (_m) _m.textContent = '实时会话';
  if (!dgtfAgentMode && typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
  enterDgtfAgentConversation();
  loadSaDshTranscript(300).catch(function () {});
}

function returnFromHistory(mode) {
  const v = historyReturn[mode];
  if (v) {
    const ok = restoreSnapshot(mode, v);
    if (ok) {
      modeView[mode] = v;
      historyView[mode] = false;
      historyReturn[mode] = null;
      showHistoryBack(mode, false);
      return true;
    }
  }
  if (mode === 'sa') { returnToLiveSa(); return true; }
  return false;
}


let saDshEmbedTimer = null;

function startSaDshEmbed() {
  if (window.__saUnifiedActive) return;
  /* 本地自主循环模式（DSH 接管关闭）下不轮询 DSH transcript：
     否则每 1.8s 一次重绘会把本地 Super Agent 的实时过程刷掉。 */
  if (!(dgtfAgentCfg && dgtfAgentCfg.dsh_super_agent_takeover === true)) return;
  loadSaDshTranscript(300);
  if (!saDshEmbedTimer) {
    saDshEmbedTimer = setInterval(function () {
      if (document.visibilityState === 'hidden' || window._saTranscriptBusy) return;
      window._saTranscriptBusy = true;
      Promise.resolve(loadSaDshTranscript()).catch(function () {})
        .finally(function () { window._saTranscriptBusy = false; });
    }, 1800);
  }
}

function stopSaDshEmbed() {
  if (saDshEmbedTimer) {
    clearInterval(saDshEmbedTimer);
    saDshEmbedTimer = null;
  }
}

function setDgtfAgentMode(on) {
  const _was = dgtfAgentMode;
  dgtfAgentMode = !!on;
  try { document.body.classList.toggle("sa-agent-mode", dgtfAgentMode); } catch (_) {}
  if (!dgtfAgentMode || !_was) dgtfAgentHasUI = false;
  const p = $('#pill-dgtf-agent');
  if (p) p.classList.toggle('on', dgtfAgentMode);
  const hwrap = $('#sa-history-wrap');
  if (hwrap) hwrap.classList.toggle('hidden', !dgtfAgentMode);
  if (dgtfAgentMode) showSaHistoryOptions();

  const q = $('#question');
  if (dgtfAgentMode) {
    /* 用户在 3 秒内主动切到 DSH 模式时，避免迟到的自动恢复把模式切走。 */
    const _dshOverride = Number(window.__dshModeUserOverrideAt || 0);
    if (dshMode && Date.now() - _dshOverride > 3000) {
      toggleDshMode(false, true);
    }
    agentTaskMode = false;
    const rlSa = document.getElementById('runlog');
    /* 首屏只选中 Super Agent，不切进会话；发送第一条消息时再切。 */
    const _onFirst = document.body.classList.contains('stage-empty');
    /* 本地自主循环模式（DSH 接管关闭）不轮询 DSH 会话，避免把本地结果刷掉。 */
    const _saDshOn = !!(dgtfAgentCfg && dgtfAgentCfg.dsh_super_agent_takeover === true);
    window.__saUnifiedActive = true;
    if (!_onFirst) {
      // 点击 Super Agent 仅切换模式，不立即切换视图；发送消息时再展开统一会话。
      stopSaDshEmbed();
    } else {
      stopSaDshEmbed();
      if (rlSa) rlSa.classList.add('hidden');
    }
    if (q) applyPlaceholder('Super Agent：输入任务后按回车/发送，自动调度本地 / DSH / 团队并显示过程与结果', false);
  } else {
    stopSaDshEmbed();
    stopUnifiedSaHomeView();
  }
  if (!dgtfAgentMode && !dshMode) {
    if (q) applyPlaceholder(Q_PLACEHOLDER, false);
  }
}

function toggleDshMode(on, silent) {
  if (on) {
    try { window.__saUnifiedActive = false; } catch (_) {}
    try { stopUnifiedSaHomeView(); } catch (_) {}
    try { window.__dshModeUserOverrideAt = Date.now(); } catch (_) {}
  }
  if (on) {
    try { document.body.classList.remove("sa-agent-mode"); } catch (_) {}
    dgtfAgentViewActive = false;
    dgtfAgentMode = false;
    dgtfAgentHasUI = false;
    const p = document.querySelector('#pill-dgtf-agent');
    if (p) p.classList.remove('on');
    const hw = document.querySelector('#sa-history-wrap');
    if (hw) hw.classList.add('hidden');
  }
  dshMode = !!on;
  const p = document.querySelector('#pill-dsh');
  const q = document.querySelector('#question');
  if (p) p.classList.toggle('on', dshMode);
  document.body.classList.toggle('dsh-mode', dshMode);
  const dhw = $('#dsh-history-wrap');
  if (dhw) dhw.classList.toggle('hidden', !dshMode);
  const shw = $('#sa-history-wrap');
  if (shw) shw.classList.toggle('hidden', dshMode || !dgtfAgentMode);
  dshAttachTaskId = null;  // 模式隔离：不再把普通任务自动挂到 DSH 会话
  if (q) applyPlaceholder(dshMode
    ? 'DSH Agent：输入任务，读取项目文件 / outputs 产物 / app 导入文件…'
    : Q_PLACEHOLDER, false);
  if (!dshMode) placeholderShowsQuestion = false;
  if (dshMode) agentTaskMode = false;
  updateDshConvBar();
  if (dshMode) {
    startDshHistoryPoll();
    loadDshChats();
    /* 点击 DSH Agent 只切换模式，不自动进入/恢复会话；
       用户发送第一条消息时由 startDshCurrentRun() 进入当前 DSH 对话。 */
  } else {
    dshViewActive = false;
    stopDshHistoryPoll();
    stopDshViewPoll();
    stopDshConvPoll();
    clearDshPasteFiles();
    setDshHistoryOpen(false);
    const hist = document.querySelector('#dsh-history-toggle');
    if (hist) hist.classList.add('hidden');
    const elapsed = document.querySelector('#dsh-elapsed');
    if (elapsed) elapsed.classList.add('hidden');
    dshViewActive = false;
    if (!silent) renderTasks();
  }
}
const DSH_CONV_KEY = 'dgtf_dsh_current_conv';

function _dshHistStatus(c) {
  c = c || {};
  const ls = String(c.last_status || c.status || "");
  if (c.running || ls === "running") return "运行中";
  if (c.stale || ls === "interrupted" || ls === "canceled") return "中断";
  if (ls === "error" || ls === "failed") return "失败";
  return "完成";
}
function renderDshHistoryOptions() {
  const sel = $('#dsh-history-select');
  if (!sel) return;
  const rows = saHistoryRows || (dshChats || []).map(function (c) {
    return {kind: 'dsh', id: c.id, title: c.last_task || c.title,
            n: c.turns, updated_at: c.updated_at};
  });
  sel.innerHTML = '<option value="">载入历史会话</option>';
  rows.forEach(function (x) {
    const opt = document.createElement('option');
    const kind = x.kind === 'sa' ? 'sa' : 'dsh';
    opt.value = kind + ':' + x.id;
    opt.textContent = (kind === 'sa' ? '[SA] ' : '[DSH] ')
      + ((x.title || x.last_task || x.id) + '').slice(0, 36)
      + ' · ' + (x.n || x.turns || 0) + ' 轮'
      + ' · ' + _dshHistStatus(x);
    sel.appendChild(opt);
  });
  sel.onchange = function () {
    const v = String(sel.value || '');
    if (!v) return;
    const kind = v.indexOf('sa:') === 0 ? 'sa' : 'dsh';
    const id = v.slice(kind === 'sa' ? 3 : 4);
    if (kind === 'sa') {
      if (typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
      loadSaHistory(id);
    } else {
      resumeDshChat(id).catch(function () {});
    }
  };
  sel.onmousedown = function () {
    if (sel.options.length <= 1) loadDshChatsSync();
  };
  sel.onfocus = function () {
    if (sel.options.length <= 1) loadDshChatsSync();
  };
}


function loadDshChatsSync() {
  try {
    const d = dgtfShellFetch('/api/super_agent/sessions?include_dsh=0&limit=80');
    saHistoryRows = (d && d.sessions) || saHistoryRows || [];
    dshChats = saHistoryRows.filter(function (x) { return x.kind === 'dsh'; });
    renderDshHistoryOptions();
  } catch (_) {}
}


async function loadDshChats() {
  try {
    const r = await api('/api/super_agent/sessions');
    saHistoryRows = (r && r.sessions) || saHistoryRows || [];
    dshChats = saHistoryRows.filter(function (x) { return x.kind === 'dsh'; });
    renderDshHistoryOptions();
  } catch (_) { /* 历史列表失败不影响当前会话 */ }
  updateDshConvBar();
  if (dshHistoryOpen) renderDshHistory();
}
function updateDshConvBar() {
  const bar = document.querySelector('#dsh-conv-bar');
  if (!bar) return;
  const _liveView = !!(dshCurrent && dshCurrent.live);
  bar.classList.toggle('hidden', !(dshMode || _liveView));
  if (!(dshMode || _liveView)) return;
  const cur = document.querySelector('#dsh-conv-current');
  const run = document.querySelector('#dsh-conv-running');
  const turns = (dshConversation && dshConversation.turns) || [];
  const busy = turns.some(t => t.status === 'queued' || t.status === 'running');
  if (cur) {
    cur.textContent = dshConversationId
      ? ('当前会话 ' + dshConversationId + (turns.length ? (' · ' + turns.length + ' 轮') : '')
         + (dshHistoryStatusLabel ? (' · ' + dshHistoryStatusLabel) : ''))
      : (dshCurrent ? ('当前 · ' + (dshCurrent.session || 'Super Agent 当前会话')) : '新 DSH 会话');
  }
  if (run) {
    const oldRunning = (dshChats || []).filter(c => c.running
      && c.id !== dshConversationId).length;
    run.classList.toggle('done', !busy && !oldRunning);
    run.textContent = busy ? '运行中' : (oldRunning ? (oldRunning + ' 个历史会话运行中') : '已结束');
  }
}
function renderDshHistory() {
  const box = document.querySelector('#dsh-history');
  const list = document.querySelector('#dsh-history-list');
  if (!box || !list) return;
  box.classList.toggle('hidden', !dshHistoryOpen);
  if (!dshHistoryOpen) return;
  if (!dshChats.length) {
    list.innerHTML = '<div class="dsh-chat-meta">暂无历史会话</div>';
    return;
  }
  list.innerHTML = dshChats.map(function (c) {
    const on = c.id === dshConversationId ? ' on' : '';
    const st = c.running ? 'running' : (c.stale ? 'stale' : (c.last_status || 'done'));
    const _ls = String(c.last_status || '');
    const stLabel = c.running ? '运行中' :
      ((c.stale || _ls === 'interrupted' || _ls === 'canceled') ? '中断' :
        (_ls === 'error' ? '失败' : '完成'));
    return '<div class="dsh-chat-item' + on + '" data-dsh-chat="' + esc(c.id) + '">'
      + '<div class="dsh-chat-top"><span class="dsh-chat-id">' + esc(c.id) + '</span>'
      + '<span class="dsh-chat-st ' + esc(st === 'running' ? 'running' : '') + '">' + esc(stLabel) + '</span></div>'
      + '<div class="dsh-chat-task">' + esc(c.last_task || '（空会话）') + '</div>'
      + '<div class="dsh-chat-meta">' + esc(String(c.turns || 0)) + ' 轮 · '
      + esc(fmtTs(c.updated_at || c.created_at) || '') + '</div></div>';
  }).join('');
}
function setDshHistoryOpen(on) {
  dshHistoryOpen = !!on;
  renderDshHistory();
  if (dshHistoryOpen) loadDshChats();
}
async function resumeDshChat(id) {
  if (!id) return;
  if (!historyView.dsh && modeView.active === 'dsh') {
    const _cur = snapshotRlView();
    if (_cur) { historyReturn.dsh = _cur; historyView.dsh = true; showHistoryBack('dsh', true); }
  }
  if (String(id).indexOf('dsh-current-') === 0) {
    /* 先清空实时切片；GUI 当前会话切换失败不阻塞历史载入 */
    resumeDshCurrentConversation(id).catch(function () {});
    resetDshLiveEvents();
  }
  stopDshConvPoll();
  dshConversationId = id;
  try { localStorage.setItem(DSH_CONV_KEY, id); } catch (_) {}
  dshHistoryOpen = false;
  dshCurrent = null;
  dshConversation = null;
  setRunBtn('send');
  closeSheet(); closeDrawer();
  toggleDshMode(true);
  await loadDshConversation(id);
  startDshConvPoll();
  await loadDshChats();
  setDshHistoryOpen(false);
  const _drow = (dshChats || []).find(function (c) { return c.id === id; });
  dshHistoryStatusLabel = _drow ? _dshHistStatus(_drow) : "";
  renderDshView();
  updateDshConvBar();
  const _dtitle = _drow && (_drow.title || _drow.last_task);
  if (_dtitle) { const _q = $('#rl-question'); if (_q) _q.textContent = _dtitle; }
}
function startDshHistoryPoll() {
  stopDshHistoryPoll();
  dshHistoryTimer = setInterval(function () { loadDshChats(); }, 3000);
}
function stopDshHistoryPoll() {
  if (dshHistoryTimer) { clearInterval(dshHistoryTimer); dshHistoryTimer = null; }
}

function dshToolLabel(name) {
  const map = {run_code:'运行代码', pwsh:'终端命令', read:'读取文件', write:'写入文件',
    edit:'编辑文件', apply_patch:'应用补丁', glob:'查找文件', grep:'搜索内容',
    list_agents:'子代理', spawn_teammate:'子代理', subagent:'子代理'};
  return map[String(name || '')] || String(name || '工具');
}

function dshFoldKey(ev, idx) {
  // 服务端 full=1 事件带稳定的块内序号 idx；用它当折叠 key，
  // 「载入更早」前插 / 700ms 轮询追加都不会丢用户展开状态。
  const sub = (ev && ev.idx !== undefined && ev.idx !== null)
    ? ev.idx : (idx == null ? 'x' : idx);
  return 'dsh-' + String((ev && ev.seq) || 0) + '-' + String(sub)
    + '-' + String((ev && ev.type) || '');
}
function dshArgBrief(input) {
  // 工具调用摘要：优先展示 description/command/path 等人类可读字段。
  let obj = input;
  if (typeof obj === 'string') {
    const s0 = obj.trim();
    if (!s0) return '';
    try { obj = JSON.parse(s0); } catch (_) {
      return s0.replace(/\s+/g, ' ').slice(0, 140);
    }
  }
  if (!obj || typeof obj !== 'object') return String(obj || '').slice(0, 140);
  const keys = ['description', 'command', 'path', 'file_path', 'pattern', 'query',
    'task', 'text', 'url', 'label', 'code'];
  for (const k of keys) {
    const v = obj[k];
    if (typeof v === 'string' && v.trim()) {
      return v.trim().replace(/\s+/g, ' ').slice(0, 140);
    }
  }
  try {
    const s = JSON.stringify(obj);
    return (s && s !== '{}' && s !== '[]') ? s.slice(0, 140) : '';
  } catch (_) { return ''; }
}

function captureDshFoldState(body) {
  const state = {};
  body.querySelectorAll('details[data-dsh-key]').forEach(function (d) {
    state[d.getAttribute('data-dsh-key')] = d.open;
  });
  return state;
}

function restoreDshFoldState(body, state) {
  body.querySelectorAll('details[data-dsh-key]').forEach(function (d) {
    const k = d.getAttribute('data-dsh-key');
    if (Object.prototype.hasOwnProperty.call(state, k)) d.open = state[k];
  });
}


/* App 入口任务包装文案 → 只保留用户真正发送的那句话。 */
function cleanSaUserText(text) {
  let s = String(text || "").replace(/\r\n/g, "\n").trim();
  if (!s) return "";
  const wrapped = /^来自\s*Meta-DGTF\s*app/i.test(s)
    || s.indexOf("“DSH 本对话”入口任务") >= 0
    || s.indexOf("入口任务") >= 0 && s.indexOf("来自") >= 0;
  if (!wrapped) return s;
  const m = s.match(/来自\s*Super\s*Agent[^\n：:]*[：:]\s*([\s\S]*)$/i);
  if (m) return String(m[1] || "").trim();
  const parts = s.split(/\n\s*\n/);
  return String(parts[parts.length - 1] || "").trim();
}

function saUserBubbleHtml(ev) {
  const txt = cleanSaUserText(ev && ev.text);
  if (!txt) return "";
  return '<div class="sa-msg sa-user"><div class="sa-bubble">'
    + esc(txt) + '</div></div>';
}

function dshSummaryBrief(text, maxLen) {
  let s = String(text || "").replace(/\r/g, "").trim();
  if (!s) return "";
  s = s.replace(/^```[a-zA-Z0-9_-]*\s*/g, "").replace(/```\s*$/g, "");
  const line = (s.split("\n").map(function (x) { return x.trim(); })
    .filter(Boolean)[0] || s);
  return line.replace(/\s+/g, " ").slice(0, maxLen || 72);
}
function dshEventHtml(ev, idx) {
  const dk = dshFoldKey(ev, idx);
  if (!ev || !ev.type) return '';
  if (ev.type === 'status') {
    const tn = ev.turn == null ? '' : esc(ev.turn);
    if (ev.phase === 'turn_start') return '<div class="rl-summary">第 ' + tn + ' 轮开始</div>';
    if (ev.phase === 'step_start') return '<div class="rl-summary">第 ' + esc(ev.step || '') + ' 步</div>';
    if (ev.phase === 'turn_end') {
      const why = (ev.reason && ev.reason !== 'completed') ? (' · ' + esc(ev.reason)) : '';
      return '<div class="rl-summary">第 ' + tn + ' 轮结束' + why + '</div>';
    }
    return '';
  }
  if (ev.type === 'user' && ev.text) {
    return saUserBubbleHtml(ev);
  }
  if (ev.type === 'thinking' && ev.text) {
    const _brief = dshSummaryBrief(ev.text, 64);
    return '<details class="rl-fold" data-dsh-key="' + dk + '"><summary>思考过程'
      + (_brief ? (' · ' + esc(_brief)) : '')
      + '</summary><div class="rl-fold-body"><div class="rl-line"><span class="rl-txt muted">' + esc(ev.text) + '</span></div></div></details>';
  }
  if (ev.type === 'tool_call') {
    const zh = dshToolLabel(ev.tool);
    const brief = dshArgBrief(ev.input);
    const what = (ev.input && (ev.input.description || ev.input.task))
      ? dshSummaryBrief(ev.input.description || ev.input.task, 72) : brief;
    const nest = ev.nested ? ' ↳ ' : ' ';
    return '<details class="rl-fold" data-dsh-key="' + dk + '"><summary>🔧' + nest + esc(zh)
      + (what ? ('：' + esc(what)) : (' · ' + esc(ev.tool || '工具')))
      + '</summary><div class="rl-fold-body"><div class="rl-line"><span class="rl-txt">'
      + esc(String(JSON.stringify(ev.input || {})).slice(0, 12000)) + '</span></div></div></details>';
  }
  if (ev.type === 'tool_result') {
    const ok = ev.status === 'ok';
    const full = String(ev.result || '');
    const shown = full.length > 6000
      ? (full.slice(0, 6000) + '\n…（已截断，共 ' + full.length + ' 字符）')
      : full;
    const lowConf = /low_confidence["']?\s*[:=]\s*(true|True)/.test(full);
    return '<details class="rl-fold" data-dsh-key="' + dk + '"><summary>工具结果 · ' + (ok ? '成功' : '失败')
      + (lowConf ? ' · ⚠低置信度' : '')
      + (ev.nested ? '（子调用）' : '')
      + '</summary><div class="rl-fold-body"><div class="rl-line"><span class="rl-txt">' + esc(shown) + '</span></div></div></details>';
  }
  if (ev.type === 'text' && ev.text) {
    /* 主要信息：思考/工具之后再单独显示为正文卡片，不藏进折叠。 */
    return '<div class="sa-main-reply"><div class="sa-main-body">'
      + esc(ev.text) + '</div></div>';
  }
  return '';
}

window.__saCurrentSid = window.__saCurrentSid || null;
window.__mainSaSession = window.__mainSaSession || (function () {
  try { return localStorage.getItem("dgtf_main_dsh_session") || ""; } catch (_) { return ""; }
})();
window.__saChildNames = (function () {
  try { return JSON.parse(localStorage.getItem("dgtf_child_names") || "{}") || {}; }
  catch (_) { return {}; }
})();
window.__saChildSeq = (function () {
  try { return Number(localStorage.getItem("dgtf_child_seq") || 0) || 0; }
  catch (_) { return 0; }
})();

function _saPersistChildNames() {
  try { localStorage.setItem("dgtf_child_names", JSON.stringify(window.__saChildNames)); } catch (_) {}
  try { localStorage.setItem("dgtf_child_seq", String(window.__saChildSeq || 0)); } catch (_) {}
}

function saChildName(sid) {
  sid = String(sid || "");
  if (!sid) return "子会话";
  if (sid === String(window.__mainSaSession || "")) return "主会话";
  // 名称唯一来源：服务端 app_conversation_state；前端不再生成/改名。
  return String((window.__saChildNames || {})[sid] || "子会话");
}


function saSessionHeaderLabel(kind, sid) {
  kind = String(kind || "");
  sid = String(sid || "");
  if (kind === "main" || (sid && sid === String(window.__mainSaSession || "")))
    return "主会话（实时）";
  if (kind === "child" || (!kind && sid && sid === String(window.__childSaSession || "")))
    return saChildName(sid) + "（实时）";
  return "当前会话（实时）";
}


let _saFinalShownSeq = 0;
function ensureFinalAssistantVisible(evs) {
  const body = document.getElementById("runlog-body");
  if (!body) return;
  let last = null;
  (evs || []).forEach(function (e) {
    if (e && e.type === "text" && e.text) last = e;
  });
  if (!last) return;
  const q = _saEvSeq(last);
  const needle = String(last.text || "").slice(0, 80);
  let found = null;
  body.querySelectorAll('.sa-main-reply').forEach(function (d) {
    if (String(d.textContent || "").indexOf(needle) >= 0) found = d;
  });
  if (found) return;
  if (q && q === _saFinalShownSeq) return;
  _saFinalShownSeq = q || Date.now();
  body.insertAdjacentHTML("beforeend", dshEventHtml(last, q || 0));
  openFinalAssistantFolds();
  body.scrollTop = body.scrollHeight;
}
function openFinalAssistantFolds() {
  const body = document.getElementById("runlog-body");
  if (!body) return;
  body.querySelectorAll('details.rl-fold').forEach(function (d) {
    const s = d.querySelector("summary");
    if (s && /助手回复/.test(String(s.textContent || ""))) d.open = true;
  });
}
function updateDshFollowBtn() {
  const b = document.getElementById("dsh-follow-btn");
  if (!b) return;
  b.classList.toggle("paused", !logFollow);
  b.setAttribute("aria-pressed", logFollow ? "true" : "false");
  b.setAttribute("aria-label", logFollow
    ? "跟随最新消息：跟随中（点击暂停）"
    : "跟随最新消息：已暂停（点击恢复）");
  b.dataset.tip = logFollow
    ? "跟随最新消息：蓝灯闪烁=跟随中，点击暂停"
    : "跟随最新消息：已暂停，点击恢复";
}
function scrollDshBottom() {
  if (!logFollow) return;
  const el = document.querySelector('#runlog-body');
  if (!el) return;
  requestAnimationFrame(function () { el.scrollTop = el.scrollHeight; });
}

function renderDshConversationView() {
  if (!dshMode) return;
  updateDshConvBar();
  const c = dshConversation || {};
  const box = document.querySelector('#runlog');
  const body = document.querySelector('#runlog-body');
  if (!box || !body) return;
  box.classList.remove('hidden'); box.classList.remove('fading');
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');
  const turns = c.turns || [];
  const busy = turns.some(t => t.status === 'queued' || t.status === 'running') || !!c.running;
  const interrupted = turns.some(t => ['interrupted', 'canceled', 'error'].includes(t.status));
  const bd = document.querySelector('#rl-badge');
  if (bd) {
    bd.className = 'badge ' + (busy ? 'running' : (interrupted ? 'done' : 'done'));
    bd.textContent = busy ? '运行中' : (interrupted ? '中断/异常' : '完成');
  }
  /* DSH 视图没有任务级「重试」：隐藏按钮，避免沿用上一个失败任务的显示状态 */
  const _rbtn = document.querySelector('#rl-retry');
  if (_rbtn) _rbtn.classList.add('hidden');
  const _earlier = document.querySelector('#rl-earlier');
  if (_earlier) _earlier.classList.add('hidden');
  const _meta = document.querySelector('#rl-meta');
  if (_meta) _meta.textContent = '';
  const q = document.querySelector('#rl-question');
  if (q) q.textContent = String(c.id || '');
  const f = document.querySelector('#rl-files');
  if (f) f.innerHTML = '';
  let inner = '<div class="rl-lane rl-boot"><div class="rl-lane-head">DeepSeek Harness Agent · ' + esc(c.id || '') + '</div>';
  /* ★ V2.0.2：external=dsh-current 会话由服务端返回「自身时段」事件切片
     （start_seq → end_seq），每个会话只记录/展示当时那段内容，互不混入。 */
  if (c.start_seq != null && Array.isArray(c.events)) {
    const _range = 'seq ' + esc(String(c.start_seq)) + ' → ' + esc(String(c.end_seq || '进行中'));
    inner += '<div class="rl-round">本次会话记录（独立会话 · ' + _range + (c.events_truncated ? ' · 仅显示最近部分' : '') + '）</div>';
    if (c.running) inner += '<div class="rl-summary">DSH Agent 运行中…（本会话内容实时更新）</div>';
    (c.events || []).forEach(function (e, i) {
      inner += dshEventHtml(e, 'win-' + i);
    });
    if (!(c.events || []).length) {
      const _ie = c.internal_events || [];
      if (_ie.length) {
        inner += '<div class="rl-round">内部事件（只读留痕）· ' + esc(String(_ie.length)) + ' 条</div>';
        _ie.forEach(function (e, i) {
          inner += '<details class="rl-fold"><summary>seq ' + esc(String(e.seq || '—'))
            + ' · ' + esc(String(e.type || 'event'))
            + (e.tool ? (' · ' + esc(String(e.tool))) : '') + '</summary>'
            + '<div class="rl-fold-body"><div class="rl-line"><span class="rl-txt muted">'
            + esc(JSON.stringify(e).slice(0, 4000)) + '</span></div></div></details>';
        });
      } else {
        inner += '<div class="rl-summary">' + (c.running
          ? '正在载入本次会话内容…'
          : '空占位会话：尚未产生用户或助手内容') + '</div>';
      }
    }
    if (_meta) {
      _meta.textContent = '本会话 ' + _range
        + ' · ' + String((c.events || []).length) + ' 条事件'
        + ((c.internal_events || []).length ? (' · 内部留痕 ' + String(c.internal_events.length) + ' 条') : '');
    }
  } else {
    turns.forEach(function (t, i) {
      inner += '<div class="rl-round">第 ' + (i + 1) + ' 轮 · ' + esc(t.status || '') + '</div>';
      inner += '<div class="rl-line"><span class="rl-lab">用户</span><span class="rl-txt">' + esc(t.task || '') + '</span></div>';
      if (t.status === 'queued') inner += '<div class="rl-summary">已插入，排队等待前一轮完成…</div>';
      if (t.status === 'running') inner += '<div class="rl-summary">DSH Agent 运行中…</div>';
      (t.events || []).forEach(function (e, i) {
        inner += dshEventHtml(e, String(t.id || t.turn || 't') + '-' + i);
      });
      if ((!t.events || !t.events.length) && t.text) {
        inner += '<div class="rl-line"><span class="rl-txt">' + esc(t.text) + '</span></div>';
      }
      if (t.status === 'canceled') inner += '<div class="rl-summary">已终止</div>';
    });
  }
  inner += '</div>';
  const foldState = captureDshFoldState(body);
  /* 暂停跟随时保持用户当前的绝对阅读位置，而不是保持「距底部距离」。 */
  const prevTop = body.scrollTop;
  body.innerHTML = inner;
  restoreDshFoldState(body, foldState);
  if (logFollow) scrollDshBottom();
  else body.scrollTop = Math.max(0, prevTop);
  updateDshFollowBtn();
  updateDshControls();
}

function dshHasActiveTurn() {
  return !!((dshCurrent && (dshCurrent.status === 'queued' || dshCurrent.status === 'running'))
    || (dshConversation && (dshConversation.turns || []).some(t => t.status === 'queued' || t.status === 'running')));
}

let dshElapsedTimer = null;
let dshRunStartedAt = 0;
let dshRunStopped = true;

function fmtDshElapsed(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = s % 60;
  const p = function (n) { return String(n).padStart(2, '0'); };
  return (h ? (h + ':') : '') + p(m) + ':' + p(ss);
}

function updateDshElapsed() {
  const el = document.querySelector('#dsh-elapsed');
  if (!el) return;
  if (!dshRunStartedAt) { el.classList.add('hidden'); el.textContent = ''; return; }
  el.classList.remove('hidden');
  el.textContent = (dshRunStopped ? '用时 ' : '已运行 ') + fmtDshElapsed(Date.now() - dshRunStartedAt);
}

function startDshElapsed(reset) {
  if (reset || !dshRunStartedAt) dshRunStartedAt = Date.now();
  dshRunStopped = false;
  updateDshElapsed();
  if (!dshElapsedTimer) dshElapsedTimer = setInterval(updateDshElapsed, 1000);
}

function stopDshElapsed() {
  if (!dshRunStartedAt) return;
  if (dshElapsedTimer) { clearInterval(dshElapsedTimer); dshElapsedTimer = null; }
  dshRunStopped = true;
  updateDshElapsed();
}

function resetDshElapsed() {
  if (dshElapsedTimer) { clearInterval(dshElapsedTimer); dshElapsedTimer = null; }
  dshRunStartedAt = 0;
  dshRunStopped = true;
  const el = document.querySelector('#dsh-elapsed');
  if (el) { el.classList.add('hidden'); el.textContent = ''; }
}

function updateDshControls() {
  if (!dshMode) return;
  const busy = dshHasActiveTurn();
  const hist = document.querySelector('#dsh-history-toggle');
  if (hist) hist.classList.remove('hidden');
  if (busy) startDshElapsed(false); else stopDshElapsed();
  const q = document.querySelector('#question');
  const hasText = !!(q && q.value.trim());
  setRunBtn(busy && !hasText ? 'stop' : 'send');
  const rb = document.querySelector('#run-btn');
  if (rb) {
    rb.dataset.tip = busy
      ? (hasText ? '发送插话（Enter）' : '终止本轮（空输入点击）')
      : '开始深究';
    rb.title = busy
      ? (hasText ? '发送插话' : '终止本轮')
      : '开始深究';
  }
}

async function cancelDshCurrent() {
  try {
    const r = await api('/api/dsh/current/cancel', {method:'POST',
      headers:{'Content-Type':'application/json'}, body:'{}'});
    if (dshConversation) {
      (dshConversation.turns || []).forEach(function (t) {
        if (t.status === 'queued' || t.status === 'running') t.status = 'canceled';
      });
    }
    if (dshCurrent) {
      dshCurrent.status = 'done';
      /* 实时镜像视图由 /api/dsh/current/events 回填真实内容，不塞合成事件 */
      if (!dshCurrent.live) {
        dshCurrent.events = (dshCurrent.events || []).concat([{type:'text', text:'已请求终止当前 DSH 轮次。'}]);
      }
    }
    if (!(dshCurrent && dshCurrent.live)) stopDshViewPoll();
    stopDshConvPoll();
    renderDshView();
    agentLogAction('终止DSH本轮', r && r.accepted ? '已请求取消' : '请求已发送', true);
  } catch (e) {
    agentLogAction('终止DSH本轮', '失败：' + e.message, false);
  }
}

function renderDshView() {
  if (window.__saUnifiedActive) return;
  if (modeView.active === 'sa') saveModeView();
  modeView.active = 'dsh';
  if (!dshMode) return;  // 普通模式不得被异步 DSH 轮询覆盖
  dshViewActive = true;   // 显式进入 DSH 视图
  updateDshConvBar();
  if (dshConversation) { renderDshConversationView(); return; }
  const c = dshCurrent || {};
  const box = document.querySelector('#runlog');
  const body = document.querySelector('#runlog-body');
  if (!box || !body) return;
  box.classList.remove('hidden'); box.classList.remove('fading');
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');
  const bd = document.querySelector('#rl-badge');
  if (bd) {
    const st = c.status || 'running';
    bd.className = 'badge ' + st;
    if (c.live) {
      bd.textContent = st === 'error' ? '失败'
        : (st === 'queued' ? '排队' : (st === 'running' ? '运行中' : '完成'));
    } else {
      bd.textContent = st === 'done' ? '完成' : (st === 'error' ? '失败'
        : (st === 'queued' ? '排队' : '运行中'));
    }
  }
  /* 同上：DSH 视图没有任务级「重试」 */
  const _rbtn2 = document.querySelector('#rl-retry');
  if (_rbtn2) _rbtn2.classList.add('hidden');
  const earlier = document.querySelector('#rl-earlier');
  const q = document.querySelector('#rl-question');
  const meta = document.querySelector('#rl-meta');
  const f = document.querySelector('#rl-files');
  if (f) f.innerHTML = '';
  const evs = c.events || [];
  let inner;
  if (c.live) {
    /* ★ V2.0.1：与本机 DSH GUI 同一条会话的整段实时视图 */
    const sid = String(c.sessionId || '');
    const sidMain = sid.indexOf('session-') === 0 ? sid.slice(8) : sid;
    if (q) q.textContent = '与 DSH GUI 同一会话 · ' + (sidMain ? sidMain.slice(0, 8) : '…');
    if (meta) {
      const bits = [];
      if (c.turn) bits.push('第 ' + c.turn + ' 轮');
      if (c.step) bits.push('第 ' + c.step + ' 步');
      if (c.inbox) bits.push('排队 ' + c.inbox);
      meta.textContent = bits.join(' · ');
    }
    if (earlier) {
      earlier.classList.toggle('hidden', !c.hasMore);
      earlier.disabled = !!dshLiveLoadingEarlier;
      earlier.textContent = dshLiveLoadingEarlier ? '载入中…' : '载入更早';
    }
    inner = '<div class="rl-lane rl-boot rl-dsh-live">'
      + '<div class="rl-lane-head">DSH 本对话 · 整段会话 · 与 DSH GUI 同一 session</div>';
    if (!evs.length) {
      inner += '<div class="rl-summary">'
        + esc(c.error ? ('读取失败：' + c.error) : '正在载入本会话事件…') + '</div>';
    }
    evs.forEach(function (e, i) { inner += dshEventHtml(e, i); });
    if (c.error && evs.length) {
      inner += '<div class="rl-summary">同步失败：' + esc(c.error) + '</div>';
    }
    if (c.running) inner += '<div class="rl-summary" id="dsh-live-wait">DSH 运行中… · 等待下一步输出</div>';
    inner += '</div>';
  } else {
    if (earlier) earlier.classList.add('hidden');
    if (meta) meta.textContent = '';
    if (q) q.textContent = c.question || 'DeepSeek Harness Agent';
    inner = '<div class="rl-lane rl-boot"><div class="rl-lane-head">DeepSeek Harness Agent · ' + esc(c.session || dshSession || '新会话') + '</div>';
    inner += '<div class="rl-round">Agent 会话</div>';
    inner += '<div class="rl-line"><span class="rl-lab">用户</span><span class="rl-txt">' + esc(c.question || '') + '</span></div>';
    evs.forEach((e, i) => { inner += dshEventHtml(e, i); });
    if (c.status === 'running') inner += '<div class="rl-summary">DSH 运行中…</div>';
    else if (c.status === 'queued') inner += '<div class="rl-summary">已排队，等待当前 DSH 轮次完成…</div>';
    inner += '</div>';
  }
  const foldState = captureDshFoldState(body);
  /* 暂停跟随时保持用户当前的绝对阅读位置，而不是保持「距底部距离」。 */
  const prevTop = body.scrollTop;
  body.innerHTML = inner;
  restoreDshFoldState(body, foldState);
  if (dshPendingScrollAnchor) {
    /* 「载入更早」前插：保持用户当前阅读位置不跳 */
    const anchor = dshPendingScrollAnchor;
    dshPendingScrollAnchor = null;
    logFollow = false;
    requestAnimationFrame(function () {
      body.scrollTop = Math.max(0, anchor.top + (body.scrollHeight - anchor.height));
    });
  } else if (logFollow) scrollDshBottom();
  else body.scrollTop = Math.max(0, prevTop);
  updateDshControls();
} 
function setDetailMeta(text) {
  const el = document.querySelector('#detail-meta');
  if (el) el.textContent = text || '';
}

async function openDshArtifact(id) {
  const r = await api('/api/dsh/artifacts/' + encodeURIComponent(id));
  const det = document.querySelector('#detail');
  const title = document.querySelector('#detail-title');
  const body = document.querySelector('#detail-body');
  if (!det || !body) return;
  if (title) title.textContent = 'Super Agent 产物 · ' + id;
  setDetailMeta(r.running ? ('运行中 · 更新 ' + (fmtTs(r.ts) || ''))
    : (r.ts ? ('生成时间 ' + (fmtTs(r.ts) || '未知')) : '生成时间未知'));
  const files = Array.isArray(r.files) ? r.files : [];
  let filesHtml = '';
  if (files.length) {
    filesHtml = '<div class="dsh-art-files"><div class="dsh-art-files-h">生成/修改文件（点击查看）</div>'
      + files.map(function (x) {
        return '<button type="button" class="dsh-file-link" data-dsh-file="' + esc(x.path || '') + '">'
          + esc(x.path || '') + (x.size ? (' · ' + esc(String(x.size)) + ' B') : '') + '</button>';
      }).join('') + '</div>';
  }
  body.innerHTML = filesHtml + '<pre>' + esc(r.body || '') + '</pre>';
  det.classList.remove('hidden');
}

async function openDshFile(path) {
  if (!path) return;
  const title = document.querySelector('#detail-title');
  const body = document.querySelector('#detail-body');
  if (!body) return;
  try {
    const r = await api('/api/fs/file?path=' + encodeURIComponent(path));
    if (!r || !r.ok) throw new Error((r && r.error) || '文件读取失败');
    if (title) title.textContent = 'DSH 文件 · ' + (r.path || path);
    setDetailMeta('文件 · ' + String(r.size || 0) + ' B');
    if (r.text !== undefined) {
      body.innerHTML = '<pre>' + esc(r.text) + '</pre>';
    } else if (r.data && String(r.mime || '').startsWith('image/')) {
      body.innerHTML = '<div class="dsh-file-img-wrap"><img class="dsh-file-img" src="data:'
        + esc(r.mime) + ';base64,' + esc(r.data) + '" alt="' + esc(path) + '"></div>';
    } else {
      body.innerHTML = '<div class="muted">二进制文件，已记录路径：' + esc(path) + '</div>';
    }
    const det = document.querySelector('#detail'); if (det) det.classList.remove('hidden');
  } catch (e) {
    body.innerHTML = '<div class="muted">读取失败：' + esc(e.message) + '</div>';
  }
}

async function openDshSession(id) {
  const r = await api('/api/dsh/sessions/' + encodeURIComponent(id));
  dshSession = r.id || '';
  dshCurrent = { question: r.task || '', session: dshSession,
    events: (r.events || []).concat(r.text ? [{type:'text', text:r.text}] : []),
    status: r.ok ? 'done' : 'error' };
  closeSheet(); closeDrawer(); toggleDshMode(true); renderDshView();
}
function persistTaskDsh() {
  try {
    const keys = Object.keys(taskDsh);
    if (keys.length > 50) keys.slice(0, keys.length - 50).forEach(k => delete taskDsh[k]);
    localStorage.setItem('dgtf_task_dsh', JSON.stringify(taskDsh));
  } catch (_) {}
}
function renderDshAttachBlock(c) {
  let inner = '<div class="rl-lane rl-dsh-attach"><div class="rl-lane-head">DSH Agent · 属于当前Meta-DGTF 会话 · ' + esc(c.session || '') + '</div>';
  inner += '<div class="rl-line"><span class="rl-lab">用户</span><span class="rl-txt">' + esc(c.question || '') + '</span></div>';
  (c.events || []).forEach(function (e, i) { inner += dshEventHtml(e, i); });
  if (c.status === 'running') inner += '<div class="rl-summary">DSH 运行中…</div>';
  inner += '</div>';
  return inner;
}
function applyDshResult(obj, r) {
  obj.session = r.session_id || obj.session;
  obj.events = r.events || [];
  if (r.repair) obj.events.push({type:'text', text:
    '自动修复：' + (r.repair.committed ? ('已提交 ' + (r.repair.commit || ''))
      : ('未提交：' + (r.repair.why || r.repair.error || ''))) });
  if (r.gate) obj.events.push({type:'text', text:
    'fast_gate：' + (r.gate.ok ? 'PASS' : 'FAIL') + '\n' + (r.gate.tail || '')});
  obj.status = r.ok ? 'done' : 'error';
  if (!r.ok && r.stderr) obj.events.push({type:'text', text:'Agent 退出异常：' + r.stderr});
}

async function loadDshConversation(cid) {
  const want = cid || dshConversationId;
  if (!want) return;
  try {
    const r = await api('/api/dsh/chat/' + encodeURIComponent(want));
    if (want !== dshConversationId) return;   // 切换会话后旧请求不能覆盖新会话
    dshConversation = (r && r.id) ? r : null;
    updateDshConvBar();
    renderDshView();
  } catch (_) {
    if (want === dshConversationId) { dshConversation = null; renderDshView(); }
  }
}
function stopDshConvPoll() {
  if (dshConvTimer) { clearInterval(dshConvTimer); dshConvTimer = null; }
}
function startDshConvPoll() {
  stopDshConvPoll();
  const cid = dshConversationId;
  dshConvTimer = setInterval(async function () {
    if (!dshMode) { stopDshConvPoll(); return; }
    if (cid !== dshConversationId) { stopDshConvPoll(); return; }
    await loadDshConversation(cid);
    if (cid !== dshConversationId) return;
    const turns = (dshConversation && dshConversation.turns) || [];
    const busy = turns.some(t => t.status === 'queued' || t.status === 'running')
      || !!(dshConversation && dshConversation.running);
    if (!busy) { setRunBtn('send'); stopDshConvPoll(); }
  }, 600);
}
function dshPermission() {
  const v = (document.querySelector('#dsh-perm') || {}).value || 'workspace-write';
  try { localStorage.setItem(DSH_PERM_KEY, v); } catch (_) {}
  if (v === 'danger-full-access') {
    if (!confirm('完全访问会让 DSH 越过工作区写入限制，可读取/修改本机更多文件。确认本次使用完全访问？'))
      return '';
  }
  return v;
}

async function loadDshNetworkPolicy() {
  const sel = document.querySelector('#dsh-network');
  try {
    const r = await api('/api/dsh/network-policy');
    if (sel) sel.value = r && r.enabled ? '1' : '0';
    if (sel) sel.dataset.policy = JSON.stringify({enabled: !!(r && r.enabled)});
  } catch (_) {
    if (sel) sel.value = '0';
  }
}

async function saveDshNetworkPolicy() {
  const sel = document.querySelector('#dsh-network');
  if (!sel) return;
  const want = sel.value === '1';
  if (want && !confirm('授权 DSH Agent 访问公开网站？仅允许公开 http(s)；内网/回环/云元数据仍禁止，抓取内容按不可信数据处理。')) {
    sel.value = '0'; return;
  }
  try {
    const r = await api('/api/dsh/network-policy', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({enabled: want})
    });
    sel.value = r && r.policy && r.policy.enabled ? '1' : '0';
    agentLogAction('DSH联网授权', want ? '已授权公开网站检索/抓取' : '已关闭', true);
  } catch (e) {
    sel.value = want ? '0' : '1';
    agentLogAction('DSH联网授权', '失败：' + e.message, false);
    alert('DSH 联网授权保存失败：' + e.message);
  }
}

async function startDshChat(question, presetPerm) {
  logFollow = true;
  const _perm = presetPerm || dshPermission();
  if (!_perm) return;
  if (!dshConversationId) dshConversationId = 'dshconv-' + Date.now().toString(36);
  dshCurrent = null;
  setRunBtn('stop');
  try {
    await api('/api/dsh/chat', { method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ conversation_id: dshConversationId, task: question,
        effort: (document.querySelector('#dsh-effort') || {}).value || '',
        permission: _perm,
        model: (document.querySelector('#dsh-model') || {}).value || 'deepseek-flash' }) });
    try { localStorage.setItem(DSH_CONV_KEY, dshConversationId); } catch (_) {}
    clearDshPasteFiles();
    await loadDshConversation();
    startDshConvPoll();
    loadDshChats();
  } catch (e) {
    dshCurrent = { question: question, session: 'queue', status: 'error',
      events: [{type:'text', text:'提交会话失败：' + e.message}] };
    renderDshView();
    setRunBtn('send');
  }
}

async function startDshRun(question) {
  logFollow = true;
  const _perm = dshPermission();
  if (!_perm) return;
  const attach = dshMode ? dshAttachTaskId : null;
  if (!attach) return startDshChat(question, _perm);
  let target = null;
  if (attach) {
    dshAttachTaskId = attach;
    dshCurrent = null;
    target = taskDsh[attach] = { question: question, session: (taskDsh[attach] || {}).session || '',
      events: [], status: 'running' };
    persistTaskDsh();
    renderTasks();
  } else {
    dshCurrent = { question: question, session: dshSession, events: [], status: 'running' };
    renderDshView();
  }
  const btn = document.querySelector('#run-btn');
  if (btn) btn.disabled = true;
  setRunBtn('stop');
  const obj = target || dshCurrent;
  const redraw = () => { if (target) renderTasks(); else renderDshView(); };
  let result = null, errMsg = '', n = 0;
  try {
    await streamPost('/api/dsh/agent/stream', {
      task: question,
      session_id: target ? target.session : dshSession,
      attach_task_id: attach || '',
      effort: (document.querySelector('#dsh-effort') || {}).value || '',
      permission: _perm,
      model: (document.querySelector('#dsh-model') || {}).value || 'deepseek-flash'
    }, function (m) {
      if (m.type === 'event' && m.event) {
        obj.events.push(m.event);
        if (m.event.type === 'session' && m.event.sessionId) obj.session = m.event.sessionId;
        n++;
        if (target && n % 5 === 0) persistTaskDsh();
        redraw();
      } else if (m.type === 'result') {
        result = m.result;
      } else if (m.type === 'error') {
        errMsg = m.error || '流式执行失败';
      }
    });
    if (!result) throw new Error(errMsg || '没有返回结果');
    if (target) {
      applyDshResult(target, result);
      dshSession = result.session_id || dshSession;
      persistTaskDsh();
      renderTasks();
    } else {
      dshSession = result.session_id || dshSession;
      applyDshResult(dshCurrent, result);
      renderDshView();
    }
  } catch (e) {
    obj.status = 'error';
    obj.events = obj.events || [];
    obj.events.push({type:'text', text:'请求失败：' + e.message});
    if (target) { persistTaskDsh(); renderTasks(); } else renderDshView();
  } finally {
    if (btn) btn.disabled = false;
    setRunBtn('send');
  }
}
async function submitAgentTaskFromComposer(question) {
  try {
    const r = await api('/api/agent/tasks', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: 'user_task', title: question, detail: question }) });
    dshCurrent = { question: question, session: 'app 任务队列', status: 'done',
      events: [{type:'text', text:'Agent 用户任务已入队：' + ((r.task || {}).id || '') + '（daemon 会消费）'}] };
    renderDshView();
  } catch (e) {
    dshCurrent = { question: question, session: 'app 任务队列', status: 'error', events: [{type:'text', text:'提交失败：' + e.message}] };
    renderDshView();
  }
  agentTaskMode = false;
  const q = document.querySelector('#question'); if (q) { q.value = ''; q.style.height = ''; }
  const p = document.querySelector('#pill-dsh'); if (p) p.classList.remove('on');
}

async function startRun() {
  dgtfAgentViewActive = false;
  logFollow = true;
  const question = $('#question').value.trim();
  if (!question) { alert('请先输入问题'); return; }
  try { localStorage.removeItem('dgtf_question_draft'); } catch (_) {}
  if (/^\/(目标停止|停止目标)$/.test(question)
      || /^\/目标(?:\s|$)/.test(question)) { return startGoalInput(question); }
  if (dgtfAgentMode) {
    const _saq = $('#question');
    if (_saq) { _saq.value = ''; _saq.style.height = ''; }
    /* 首屏发送：先执行“完成/新对话”留下的待进入选择，再进入会话。 */
    if (document.body.classList.contains('stage-empty')) {
      const _pending = await Promise.race([
        resolvePendingEntryServer(),
        new Promise(function (res) { setTimeout(function () { res(null); }, 3000); })
      ]);
      window.__saHomeIntent = null;
      window.__saPreferMain = false;
      if (_pending) {
        const _b = document.getElementById('runlog-body');
        if (_b) _b.innerHTML = '';
        _saRenderedSeq = 0; _saRenderedIdx = -1; _saFinalShownSeq = 0;
        window.__lastDshEvKey = null;
        const _q = document.getElementById('rl-question');
        if (_q) _q.textContent = saSessionHeaderLabel(_pending.kind, _pending.sid);
        const _m = document.getElementById('rl-meta');
        if (_m) _m.textContent = '实时会话';
        if (!dgtfAgentMode && typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
        setTimeout(function () { loadSaDshTranscript(300).catch(function () {}); }, 150);
      }
    }
    /* 发送时才展开统一会话；若之前是 DSH 单会话视图，先清理旧内容。 */
    try {
      const _rb = document.getElementById("runlog-body");
      if (_rb && !_rb.querySelector(".sa-home-turn")) _rb.innerHTML = "";
    } catch (_) {}
    /* 发送即插话：先把用户气泡放进会话，再交给 DSH。 */
    enterDgtfAgentConversation();
    const _bubble = insertSaUserBubble(question);
    playSendFx(question, function () { startUnifiedSaHome(question); }, _bubble);
    return;
  }
  if (dshMode) {
    const _dshTask = dshTaskWithAttachments(question);
    if (dshConversation && dshConversation.external !== 'dsh-current') {
      return startDshChat(_dshTask, dshPermission());
    }
    return startDshCurrentRun(_dshTask);
  }
  if (agentTaskMode) { const q = $('#question'); if (q) { q.value=''; q.style.height=''; } return submitAgentTaskFromComposer(question); }
  const opts = collectOpts();
  const real = !opts.mock;
  if (real && !confirm('真实运行会调用 DeepSeek：单次约 30–45 分钟、几十万 token、真花钱（约 ¥4–9）。确认启动？')) return;
  $('#run-btn').disabled = true;
  try {
    const created = await api('/api/tasks', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, opts }),
    });
    const id = created.id;
    /* ★ T3：后端在 201 响应里回显 mode/plan（道生专属模式可审计）。
       任务对象带上 mode ⇒ renderMeta 立刻显示「模式 · 策略」，轮询后 GET 单任务
       也带同一份 mode（resume/重试不丢），不会再被覆盖掉。 */
    taskData[id] = { id, question, status: 'queued', created_at: Date.now() / 1000,
                     opts, mock: !!opts.mock, mode: created.mode || null };
    if (typeof clearDshPasteFiles === 'function') clearDshPasteFiles();
    activeChat = id; followLatest = false;      // 新会话立刻锁定为「当前会话」
    setRunBtn('stop');                  // 立刻切成终止键（不等日志露面）
    /* ★ R23：输入框清空、换上「引擎已启动」寄语（此后随运行进度轮换） */
    const _ta = $('#question');
    if (_ta) { _ta.value = ''; _ta.style.height = ''; }
    startWhisper();
    loadDash();                         // 新任务立刻出现在「最近跑过」
    /* ★ 先放星光动画，动画落点**之后**才露出运行日志页（闸门由 renderTasks 兜住）。 */
    fxPending = true;
    /* ★ 先把日志区收起来，但**只变透明、保留占位**：
       `display:none` 会让输入框顶到最上面（用户报「重新发送时输入框位置变了」）。
       首次发送时它本来就是 hidden，不用动。 */
    const _lg = $('#runlog');
    if (_lg && !_lg.classList.contains('hidden')) _lg.classList.add('fading');
    playSendFx(question, () => {
      fxPending = false;
      const lg = $('#runlog');
      if (lg) lg.classList.remove('fading');
      renderTasks();
      pollTask(id);
    });
  } catch (e) {
    alert('启动失败：' + e.message);
  } finally {
    $('#run-btn').disabled = false;
  }
}

/* ── 读数台 / 最近跑过（个人工作台的两块读数）───────────────────
   ★ 覆盖率必须一起显示：packed.json 与 run.json 都是后来才加的，历史产物大量缺失。
     把「3/296 轮有读数」印出来，别拿部分当全体报累计值。 */
let dashData = null;

function fmtTok(n) {
  const v = Number(n) || 0;
  if (v >= 1e6) return (v / 1e6).toFixed(2) + ' M';
  if (v >= 1e3) return (v / 1e3).toFixed(1) + ' k';
  return String(v);
}

function statRow(k, v, cls) {
  return `<div class="stat-row${cls ? ' ' + cls : ''}">`
    + `<span class="stat-k">${esc(k)}</span><span class="stat-v">${v}</span></div>`;
}

function renderDash(d) {
  const box = $('#stats-body');
  if (!box) return;
  const c = d.counts || {}, p = d.packed || {}, s = d.stop || {};
  const cov = `${p.covered || 0}/${c.main || 0}`;
  const rows = [
    statRow('深究轮次', `${(c.main || 0).toLocaleString()}`, 'big'),
    statRow('近 7 天 / 30 天', `${c.d7 || 0} <span class="u">/</span> ${c.d30 || 0}`),
    statRow('产物文件', `${c.total_files || 0} <span class="u">份 · ${c.total_mb || 0} MB</span>`),
    statRow('累计调用', `${(p.calls || 0).toLocaleString()} <span class="u">次</span>`),
    statRow('累计 token', `${fmtTok(p.tokens)} <span class="u">· ${cov} 轮有读数</span>`),
    statRow('跑完 / 浅跑',
      `<span class="ok">${s.natural || 0}</span> <span class="u">/</span> `
      + `<span class="${s.shallow ? 'no' : 'ok'}">${s.shallow || 0}</span>`
      + ` <span class="u">· ${s.known || 0} 轮可判</span>`),
  ];
  if (d.balance != null) {
    rows.push(statRow('账户余额', `¥${Number(d.balance).toFixed(2)}`));
  }
  let _capHtml = '';
  const _cap = d.capability_pareto;
  if (_cap && _cap.points && Object.keys(_cap.points).length) {
    const _p2 = _cap.protocol || {};
    _capHtml = '<div class="dash-cap">'
      + '<div class="dash-cap-head"><span class="chip">Meta-DGTF 能力帕累托（受控 A/B）</span>'
      + '<span class="dash-cap-note">' + esc(String(_p2.route || '0,1'))
      + ' · rounds ' + esc(String(_p2.rounds || ''))
      + ' · web ' + esc(String(_p2.web || ''))
      + ' · ' + esc(String((_p2.questions || []).length)) + ' 题/臂 · 质量=受控复合指标</span></div>'
      + '<div class="agent-pareto-note">质量均值 ± CI95 vs tokens 均值；点=臂，误差棒=题间方差；数据 docs/capability_pareto_20261102.json</div>'
      + capabilityParetoSvg(_cap)
      + '</div>';
  }
  let _rHtml = '';
  const _r = d.router;
  if (_r && _r.deep) {
    _rHtml = '<div class="dash-router">'
      + '<div class="dash-cap-head"><span class="chip">动态后端路由</span>'
      + '<span class="dash-cap-note">证据 ' + esc(String(_r.evidence || '-'))
      + ' · ' + esc(String(_r.ts || ''))
      + ' · n ' + esc(String((((_r.points || {}).cloud) || {}).n || '-'))
      + '/' + esc(String((((_r.points || {}).hybrid) || {}).n || '-'))
      + ' · 预算档 ' + esc(String(_r.budget_tier || '-'))
      + ' · 本地' + (_r.local_ok ? '健康' : '不可用')
      + (_r.local_busy ? '/忙' : '') + '</span></div>'
      + '<div class="stat-row"><span class="stat-k">深链路默认</span>'
      + '<span class="stat-v">' + esc(String((_r.deep || {}).backend || '-')) + '</span></div>'
      + '<div class="stat-row"><span class="stat-k">浅链路</span>'
      + '<span class="stat-v">' + esc(String((_r.shallow || {}).backend || '-')) + '</span></div>'
      + '<div class="stat-row"><span class="stat-k">质量 CI95</span>'
      + '<span class="stat-v">cloud ±' + esc(String((((_r.points || {}).cloud) || {}).quality_ci95 || '-'))
      + ' / hybrid ±' + esc(String((((_r.points || {}).hybrid) || {}).quality_ci95 || '-')) + '</span></div>'
      + '<div class="agent-pareto-note">' + esc(String((_r.deep || {}).reason || '')) + '</div>'
      + '</div>';
  }
  let _fidHtml = '';
  const _fid = d.fidelity;
  if (_fid) {
    const _fi = _fid.intent || {};
    const _ft = _fid.trace || {};
    let _fidLine = '';
    if (_fi.n != null) {
      _fidLine += 'IntentBench ' + esc(String(_fi.pass || 0)) + '/' + esc(String(_fi.n || 0));
    }
    if (_ft.n != null) {
      _fidLine += (_fidLine ? ' · ' : '')
        + 'trace ' + esc(String(_ft.n)) + ' 份 · 硬违规 '
        + esc(String(_ft.hard_failures != null ? _ft.hard_failures : '-'))
        + ' · 合法弃权 '
        + esc(String(_ft.legitimate_abstentions != null ? _ft.legitimate_abstentions : '-'));
    }
    const _fc = _fid.claims || {};
    const _fcKeys = Object.keys(_fc);
    if (_fcKeys.length) {
      _fidLine += (_fidLine ? ' · ' : '') + '主张 '
        + _fcKeys.map(function (k) { return k + ' ' + _fc[k]; }).join(' / ');
    }
    const _fidGate = _fid.gate || {};
    if (_fidGate.pass != null) {
      _fidLine += (_fidLine ? ' · ' : '') + '门禁 '
        + esc(String(_fidGate.pass)) + '/' + esc(String((Number(_fidGate.pass) || 0) + (Number(_fidGate.fail) || 0)))
        + ( _fidGate.ok ? ' PASS' : ' FAIL')
        + (_fidGate.ts ? ' · ' + esc(String(_fidGate.ts)) : '');
    }
    const _fidReview = _fid.review || {};
    if (_fidReview.status) {
      _fidLine += (_fidLine ? ' · ' : '') + '盲评 '
        + esc(String(_fidReview.status === 'pending' ? 'pending' : (String(_fidReview.n || 0) + ' 条 · mean ' + String(_fidReview.mean != null ? _fidReview.mean : '-'))));
    }
    const _fidQ = _fid.quarantine || {};
    if (_fidQ.n != null) {
      _fidLine += (_fidLine ? ' · ' : '') + 'I6 隔离 '
        + esc(String(_fidQ.n)) + ' 条（历史，不进入最近窗口）';
    }
    const _fidOnt = _fid.ontology || {};
    if (_fidOnt.policy) {
      _fidLine += (_fidLine ? ' · ' : '') + '本体 '
        + esc(String(_fidOnt.policy)) + ' · 张力 '
        + esc(String(_fidOnt.tension_kept != null ? _fidOnt.tension_kept : '-'))
        + ' · ' + esc(String(_fidOnt.integration || '-'));
      if (_fidOnt.answer_available === false) {
        _fidLine += ' · 无答案';
      } else if (_fidOnt.answer_available === true) {
        _fidLine += ' · 有答案';
      }
      const _fidHyg = _fidOnt.answer_hygiene || {};
      if (_fidHyg.clean === false) {
        const _hm = ((_fidHyg.markers || []).length + (_fidHyg.danger_claims || []).length
          + (_fidHyg.contradictions || []).length);
        _fidLine += ' · 答案卫生 ❌' + (_hm ? ' ' + esc(String(_hm)) + ' 项' : '');
      } else if (_fidHyg.clean === true) {
        _fidLine += ' · 答案卫生 ✅';
      }
      const _fidCost = _fidOnt.cost || {};
      if (_fidCost.tokens != null) {
        _fidLine += ' · 成本 ' + esc(String(_fidCost.tokens)) + ' tok'
          + (_fidCost.tokens_per_layer != null ? '/' + esc(String(_fidCost.tokens_per_layer)) + ' 每层' : '');
      }
      const _fidLF = _fidOnt.layer_fidelity || {};
      if (_fidLF.n) {
        _fidLine += ' · 独立保真 ' + esc(String(_fidLF.ok_n || 0)) + '/' + esc(String(_fidLF.n));
      }
      const _fidSem = _fidOnt.semantic || {};
      if (_fidSem.zero && _fidSem.zero.kind) {
        _fidLine += ' · 语义 0=' + esc(String(_fidSem.zero.kind))
          + ' &=' + esc(String((_fidSem.tension || {}).kind || '-'));
      }
      const _fidSch = _fidOnt.scheduler || {};
      if (_fidSch.present) {
        const _fidGoal = _fidSch.goal || {};
        _fidLine += ' · 层调度 ' + esc(String(_fidSch.entry_policy || '-'))
          + (_fidGoal.start ? ' ' + esc(String(_fidGoal.start)) + '→' + esc(String(_fidGoal.end || '-')) : '')
          + (_fidSch.policy_source ? ' [' + esc(String(_fidSch.policy_source)) + ']' : '')
          + (Array.isArray(_fidSch.planned_skips) && _fidSch.planned_skips.length
            ? ' 计划跳过 ' + esc(_fidSch.planned_skips.join(',')) : '')
          + (Array.isArray(_fidSch.added) && _fidSch.added.length
            ? ' 增加 ' + esc(_fidSch.added.join(',')) : '')
          + (_fidSch.shadow ? '（shadow）' : '');
      }
    }
    const _fidDao = _fid.dao_audit || {};
    if (_fidDao.verdict) {
      _fidLine += (_fidLine ? ' · ' : '') + '道审 ' + esc(String(_fidDao.verdict));
    }
    const _fidRes = _fid.research || {};
    if (_fidRes.n != null) {
      _fidLine += (_fidLine ? ' · ' : '') + '议程 ' + esc(String(_fidRes.n))
        + ' 条' + (_fidRes.all_not_started ? '（全部 not_started）' : '');
    }
    const _fidFc = _fid.fullchain || {};
    if (_fidFc.stages != null) {
      _fidLine += (_fidLine ? ' · ' : '') + '全链 '
        + esc(String(_fidFc.ok_n || 0)) + '/' + esc(String(_fidFc.stages))
        + (_fidFc.ok ? ' ok' : ' FAIL');
    }
    let _fidRows = '';
    const _cr = _fid.claims_rows || [];
    if (_cr.length) {
      _fidRows = '<details class="dash-fid-details"><summary>主张明细 · '
        + esc(String(_cr.length)) + ' 条（机制/部分/思辨）</summary><div>';
      _cr.forEach(function (r) {
        _fidRows += '<div class="stat-row"><span class="stat-k">'
          + esc(String(r.id || '') + ' · ' + String(r.status || ''))
          + '</span><span class="stat-v">' + esc(String(r.claim || ''))
          + '</span></div>';
      });
      _fidRows += '</div></details>';
    }
    _fidHtml = '<div class="dash-fidelity">'
      + '<div class="dash-cap-head"><span class="chip">初衷保真</span>'
      + '<span class="dash-cap-note">过程不变量 · IntentBench · 主张账本（零云）</span></div>'
      + '<div class="stat-row"><span class="stat-v">' + esc(_fidLine || '暂无读数') + '</span></div>'
      + _fidRows
      + '</div>';
  }
  let _reHtml = '';
  const _re = d.real_evidence;
  if (_re && _re.arms) {
    _reHtml = '<div class="dash-real">'
      + '<div class="dash-cap-head"><span class="chip">真实 App 质量方差</span>'
      + '<span class="dash-cap-note">cap 中位/均值 · ready 率 · 墙钟（证据索引）</span></div>';
    Object.keys(_re.arms).forEach(function (k) {
      const a = _re.arms[k] || {};
      _reHtml += '<div class="stat-row"><span class="stat-k">' + esc(k)
        + '</span><span class="stat-v">n ' + esc(String(a.n || 0))
        + ' · 中位 ' + esc(String(a.median != null ? a.median : '-'))
        + ' · 均值 ' + esc(String(a.mean != null ? a.mean : '-'))
        + ' · ready ' + esc(String(a.ready_rate != null ? a.ready_rate : '-'))
        + ' · ' + esc(String(a.wall_mean != null ? a.wall_mean : '-')) + 's</span></div>';
    });
    _reHtml += '</div>';
  }
  const _lr = d.live_readout;
  const _liveHtml = (_lr && _lr.ok) ? liveReadoutHtml(_lr)
    : '<div class="dash-readout"><div class="dash-cap-head">'
      + '<span class="chip">Live 读数 · 14 类</span>'
      + '<span class="dash-cap-note">加载中…</span></div></div>';
  box.innerHTML = rows.join('') + _rHtml + _fidHtml
    + '<div id="dash-live-readout">' + _liveHtml + '</div>'
    + '<div id="dash-hierarchy-readout"></div>'
    + _reHtml + _capHtml;
  const asof = $('#stats-asof');
  if (asof) asof.textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false });
}

/* 内存里的任务（本次服务启动后）排前面，run.json 的历史补在后面 —— 服务重启后
   「跑过什么」不能跟着一起丢，这正是把它们落盘的用处。 */
function mergeHistory(tasks, hist) {
  const seen = {};
  const out = [];
  (tasks || []).forEach(t => {
    seen[t.id] = 1;
    out.push({
      id: t.id, question: t.question, status: t.status,
      mock: !!t.mock, dur: t.duration_sec, at: t.created_at,
      output: t.output_name || '', live: true,
      queue_pos: t.queue_pos,               // queued 时后端可能给排队位置
    });
  });
  (hist || []).forEach(h => {
    if (seen[h.id]) return;
    seen[h.id] = 1;
    out.push({
      id: h.id, question: h.question, status: h.status,
      mock: !!h.mock, dur: h.duration_sec, at: h.ended_at || h.ended_at,
      output: h.output_name || '', err: h.error || '',
    });
  });
  return out;
}

function renderHistory(tasks, hist) {
  const box = $('#history-list');
  if (!box) return;
  const list = mergeHistory(tasks, hist);
  const dsh = ((dashData && dashData.dsh_sessions) || []).slice(0, 20);
  const cnt = $('#history-count');
  if (cnt) cnt.textContent = (list.length + dsh.length) ? `${list.length + dsh.length} 次` : '';
  box.innerHTML = list.map(h => {
    const st = h.status || '';
    const when = h.at ? new Date(h.at * 1000).toLocaleString('zh-CN',
      { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }) : '';
    const dur = (h.dur != null && h.dur !== '') ? fmtDur(Math.round(h.dur)) : '';
    /* ★ 中断/失败的任务把**原因**显示出来（用户要求「标注状态原因」）。 */
    /* 质量标签：dashboard 历史项可能带 quality_actual；缺失时保持空。 */
    const _qac = (h.quality_actual && typeof h.quality_actual === 'object')
      ? h.quality_actual : {};
    const _qt = _qac.answer_quality
      ? '<span class="tag" title="实测 ' + esc(_qac.answer_quality) + '">'
        + '实测 ' + esc(_qac.answer_quality) + '</span>' : '';
    const why = (h.err && (st === 'interrupted' || st === 'error'))
      ? `<span class="why" title="${esc(h.err)}">${esc(h.err)}</span>` : '';
    /* ★ R34：日期并到**标题行右侧**（原来是第二行），整条更矮 */
    return `<div class="hist" data-hist="${esc(h.output || '')}">
      <div class="q"><span class="q-t">${esc(h.question || '（无问题）')}</span>
        ${when ? `<span class="q-r">${esc(when)}</span>` : ''}</div>
      <div class="m">
        <span class="st ${esc(st)}">${esc(queueBadgeText(st, h))}</span>
        ${h.mock ? '<span class="tag">mock</span>' : ''}
        ${dur ? `<span>${esc(dur)}</span>` : ''}
        ${h.output ? '<span>产物</span>' : ''}
        ${_qt}${why}
      </div></div>`;
  }).join('') + dsh.map(x => {
    const when = x.ts ? new Date(x.ts * 1000).toLocaleString('zh-CN',
      { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }) : '';
    return '<div class="hist" data-dsh-session="' + esc(x.id || '') + '">'
      + '<div class="q"><span class="q-t">' + esc(x.task || 'Super Agent 会话') + '</span>'
      + (when ? '<span class="q-r">' + esc(when) + '</span>' : '') + '</div>'
      + '<div class="m"><span class="st done">DSH</span>'
      + '<span class="tag">' + (x.auto_repair ? '自动修复' : 'Agent') + '</span>'
      + '<span>会话</span></div></div>';
  }).join('') || '<div class="muted empty" style="padding:14px">还没有通过工作台跑过。</div>';
}

function fmtReadoutVal(v) {
  if (v == null) return '';
  if (Array.isArray(v)) return v.map(fmtReadoutVal).join(' / ');
  if (typeof v === 'object') { try { return JSON.stringify(v); } catch (_) { return String(v); } }
  return String(v);
}

function liveReadoutHtml(d) {
  if (!d || !d.ok) return '';
  const r = d.readout || {};
  const cats = r.categories || [];
  let html = '<div class="dash-readout">'
    + '<div class="dash-cap-head"><span class="chip">Live 读数 · ' + esc(String(r.n_categories || cats.length)) + ' 类</span>'
    + '<span class="dash-cap-note">' + esc(String(d.name || '')) + ' · '
    + esc(String(r.n_categories || cats.length)) + ' 类</span>'
    + '<button type="button" class="readout-refresh">刷新</button></div>';
  cats.forEach(function (c) {
    const items = (c.items || []).map(function (i) {
      return esc(String(i.label || i.key || '')) + '：' + esc(fmtReadoutVal(i.value));
    }).join(' · ');
    html += '<div class="stat-row"><span class="stat-k">' + esc(String(c.label || c.id || ''))
      + '</span><span class="stat-v">' + items + '</span></div>';
  });
  return html + '</div>';
}

function hierarchyReadoutHtml(d) {
  if (!d || !d.ok) return '';
  const ah = d.hierarchy || {};
  if (!ah.schema) return '';
  const sl = ah.sublayers || {};
  let rows = '';
  Object.keys(sl).forEach(function (k) {
    const x = sl[k] || {};
    rows += '<tr><td>' + esc(k) + '</td><td>' + esc(String(x.status || '-')) + '</td><td>'
      + esc(String((x.answer || '').length)) + '</td><td>'
      + esc(JSON.stringify(x.counts || {})) + '</td></tr>';
  });
  const ra = ah.route_answer || {};
  const ca = ah.convergence_answer || {};
  const sa = ah.stop_answer || {};
  let trace = (ah.trace || []).slice(0, 12).map(function (x) {
    return '<li>#' + esc(String(x.seq || '')) + ' [' + esc(String(x.layer || 'route'))
      + '] ' + esc(String(x.action || '')) + (x.why ? (' — ' + esc(String(x.why))) : '') + '</li>';
  }).join('');
  return '<div class="dash-readout"><div class="dash-cap-head">'
    + '<span class="chip">分层答案 · 过程轨迹</span>'
    + '<span class="dash-cap-note">' + esc(String(d.name || '')) + ' · '
    + esc(String(ah.trace_n || 0)) + ' 条</span></div>'
    + '<table style="width:100%;margin-top:6px;border-collapse:collapse">'
    + '<thead><tr><th>子层</th><th>状态</th><th>快照字数</th><th>计数</th></tr></thead><tbody>'
    + rows + '</tbody></table>'
    + '<div style="margin-top:6px">路线答案：' + esc(String(ra.status || '-'))
    + '　route=' + esc(String(ra.route || '-')) + '　source=' + esc(String(ra.answer_source || '-')) + '</div>'
    + (Object.keys(ca).length ? ('<div>收敛答案：' + esc(String(ca.status || '-')) + '　ready=' + esc(String(ca.answer_ready)) + '</div>') : '')
    + (Object.keys(sa).length ? ('<div>停止答案：' + esc(String(sa.status || '-')) + '　source=' + esc(String(sa.answer_source || '-')) + '</div>') : '')
    + (trace ? ('<ul style="margin:6px 0 0 18px">' + trace + '</ul>') : '')
    + '</div>';
}

async function loadHierarchyReadout() {
  const box = document.getElementById('dash-hierarchy-readout');
  if (!box) return;
  try {
    const d = await api('/api/readout/hierarchy/latest');
    const sig = [d && d.name, d && d.hierarchy && d.hierarchy.trace_n,
                 d && d.hierarchy && d.hierarchy.built_at].join('|');
    if (window.__hierSig === sig && box.children.length) return;
    window.__hierSig = sig;
    box.innerHTML = hierarchyReadoutHtml(d);
  } catch (_) { box.innerHTML = ''; }
}

async function loadLatestReadout() {
  const box = document.getElementById('dash-live-readout');
  if (!box) return;
  try {
    const d = await api('/api/readout/latest');
    box.innerHTML = liveReadoutHtml(d);
  } catch (_) { /* 读数失败不拖垮读数台 */ }
}

function _dashSignature(d) {
  const c = (d && d.counts) || {};
  const lr = (d && d.live_readout) || {};
  const rd = lr.readout || {};
  return [c.main, c.total_files, c.d7, c.d30, lr.name,
          rd.n_categories, (d && d.tasks || []).length].join('|');
}

async function loadDash() {
  try {
    const _sb = $('#stats-body');
    if (_sb && !_sb.querySelector('#dash-hierarchy-readout') && !_sb.querySelector('.dash-readout')) {
      _sb.innerHTML = '<div class="muted">读数加载中…</div><div id="dash-hierarchy-readout"></div>';
      loadHierarchyReadout();
    }
    const _fresh = window.__dashLoaded ? '' : '?fresh=1';
    const d = await api('/api/dashboard' + _fresh);
    window.__dashLoaded = true;
    dashData = d;
    const _sig = _dashSignature(d);
    if (_sb && window.__dashSig === _sig && _sb.children.length) {
      loadLatestReadout();
      loadHierarchyReadout();
      renderHistory(d.tasks, d.history);
      return;
    }
    window.__dashSig = _sig;
    renderDash(d);
    renderHistory(d.tasks, d.history);
    loadHierarchyReadout();
    if (!d.live_readout || !d.live_readout.ok) loadLatestReadout();
    if (window._liveReadoutTimer) clearInterval(window._liveReadoutTimer);
    window._liveReadoutTimer = setInterval(function () {
      const panel = document.getElementById('dash-stats');
      if (panel && panel.classList.contains('active')) { loadLatestReadout(); loadHierarchyReadout(); }
    }, 30000);
  } catch (e) {
    const box = $('#stats-body');
    if (box) box.innerHTML = `<div class="muted">读取失败：${esc(e.message)}</div>`;
  }
}

/* ── 产物库 ─────────────────────────────────────────────────────── */
function chip(v) { return v ? `<span class="chip">${esc(v)}</span>` : ''; }

// 可判定性：chip 内嵌一个语义色圆点（decidable/partial/undecidable），其余 chip 保持中性
const DECID_DOT = { decidable: 'ok', partial: 'partial', undecidable: 'no' };
function chipDecid(v) {
  if (!v) return '';
  const d = DECID_DOT[String(v).toLowerCase()] || '';
  return `<span class="chip"><i class="d ${d}"></i>${esc(v)}</span>`;
}

/* 产物状态标：只标「非正常跑完」的（中途终止 / 部分 / 中断 / 失败）——正常完成的不用多说 */
function chipState(r) {
  const st = r && r.status;
  if (st === 'cancelled') return `<span class="chip state">已终止 · 部分</span>`;
  if (st === 'interrupted') return `<span class="chip state">已中断 · 服务异常</span>`;
  if (st === 'error') return `<span class="chip state">失败</span>`;
  return '';
}

/* ★ R22 两步导出：点「导出」先进入**勾选模式**（条目出现勾选框、点条目=勾选），
   勾完再点一次「导出选中 (n)」才导出 —— 不是点一次就把全部导出。
   产物库与联网检索库同一套；一个都没勾时再点一次 = 退出勾选模式。 */
let _libItems = [];
let libExpOn = false;
const libSel = new Set();
let webExpOn = false;
const webSel = new Set();     // 聚合模式存 `g:<问题>`；平铺模式存 `t:<ts>`

function expBtnText(sel, on, n) {
  const b = $(sel);
  if (!b) return;
  b.textContent = on ? `导出选中 (${n})` : '导出';
  b.classList.toggle('on', on);
}

/* ★ R22 分类标签：md/log/json + 总/修行/研究/对撞/元 */
function chipKind(r) {
  const k = r.kind || 'md';
  return `<span class="chip k-${esc(k)}">${esc(k)}</span>`;
}
function chipLayer(r) {
  const l = r.layer || '总';
  return l === '总' ? '' : `<span class="chip lay">${esc(l)}</span>`;
}

function renderLib(items) {
  _libItems = items;
  const sorted = (items || []).slice().sort(function (a, b) {
    const ta = Date.parse(a.time || '') || Number(a.mtime || 0) * 1000;
    const tb = Date.parse(b.time || '') || Number(b.mtime || 0) * 1000;
    return tb - ta;
  });
  items = sorted;
  $('#lib-count').textContent = `共 ${items.length} 份`;
  $('#lib-list').innerHTML = items.map(r => {
    const m = r.meta || {};
    const when = fmtTs(r.time) || fmtTs(r.mtime);
    const sel = libSel.has(r.name);
    return `<div class="item${libExpOn ? ' selmode' : ''}${sel ? ' on' : ''}" data-name="${esc(r.name)}">
      ${libExpOn ? '<span class="ck" aria-hidden="true"></span>' : ''}
      <button type="button" class="exp" data-exp="${esc(r.name)}"
              title="导出这一份产物">导出</button>
      <div class="t"><span class="t-t">${esc(r.title)} ${chipKind(r)} ${chipLayer(r)} ${chipState(r)}</span>
        <span class="t-r"><span class="num">入库 ${esc(when || '时间未知')}</span>
          <span class="num">${(r.size / 1024).toFixed(0)} KB</span>
          <span class="num" style="font-family:var(--f-mono)">RUN ID ${esc(r.stamp || r.run_id || r.name || '')}</span></span></div>
      ${((chipDecid(m['可判定性']) + chip(m['取向']) + chip(m['并行模式'])).trim() || r.has_packed)
        ? `<div class="m">
        ${chipDecid(m['可判定性'])} ${chip(m['取向'])} ${chip(m['并行模式'])}
        ${r.has_packed ? '<span class="chip packed">packed</span>' : ''}
      </div>` : ''}
      ${r.snippet ? `<div class="snip">${esc(r.snippet)}</div>` : ''}
    </div>`;
  }).join('') || '<div class="muted empty">没有匹配的产物。</div>';
  expBtnText('#lib-export', libExpOn, libSel.size);
}

async function loadPackOnly() {
  const box = document.getElementById('pack-only-list');
  if (!box) return;
  box.innerHTML = '<div class="muted">读取 pack-only…</div>';
  try {
    const d = await api('/api/outputs/pack-only?limit=120');
    const rows = d.items || [];
    if (!rows.length) { box.innerHTML = '<div class="muted">无 pack-only 产物。</div>'; return; }
    box.innerHTML = rows.map(function (x) {
      return '<div class="item" data-pack-only-name="' + esc(x.name) + '">'
        + '<div class="item-title"><b>' + esc(x.run_id || x.name) + '</b></div>'
        + '<div class="item-meta">' + esc(String(x.question || '').slice(0, 90))
        + ' · 路线 ' + esc((x.route || []).join('→')) + ' · ' + esc(x.quality || '-')
        + '</div></div>';
    }).join('');
  } catch (e) {
    box.innerHTML = '<div class="muted">读取失败：' + esc(e.message) + '</div>';
  }
}

async function showPackOnly(name) {
  const det = document.getElementById('detail');
  const body = document.getElementById('detail-body');
  const title = document.getElementById('detail-title');
  if (!det || !body) return;
  det.classList.remove('hidden');
  if (title) title.textContent = 'pack-only · ' + name;
  body.innerHTML = '<div class="muted">读取中…</div>';
  try {
    const r = await api('/api/outputs/' + encodeURIComponent(name) + '/packed');
    const d = (r && r.packed) || {};
    const q = d.quality || {};
    body.innerHTML = '<h3>pack-only 只读结构化产物</h3>'
      + '<p><b>问题：</b>' + esc(String(d.question || '')) + '</p>'
      + '<p><b>run_id：</b>' + esc(String(d.id || '')) + '　<b>路线：</b>'
      + esc((d.route || []).join('→')) + '　<b>质量：</b>' + esc(String(q.answer_quality || '-')) + '</p>'
      + '<p><b>答案：</b>' + esc(String((d.answer_summary || {}).answer || '（空）')) + '</p>'
      + _sigHierarchyHtml(d)
      + '<p class="signoff-hint">只读展示 packed；未生成 md，不伪造正文。</p>';
  } catch (e) {
    body.innerHTML = '<div class="muted">读取失败：' + esc(e.message) + '</div>';
  }
}

document.addEventListener('click', function (e) {
  const b = e.target && e.target.closest ? e.target.closest('[data-pack-only-name]') : null;
  if (b) showPackOnly(b.getAttribute('data-pack-only-name') || '');
});

async function loadLib() {
  const q = $('#lib-q').value.trim();
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if ($('#lib-body') && $('#lib-body').checked) params.set('body', '1');
  if ($('#lib-decid').value) params.set('decidability', $('#lib-decid').value);
  if ($('#lib-orient').value) params.set('orientation', $('#lib-orient').value);
  if ($('#lib-days').value) params.set('days', $('#lib-days').value);
  if ($('#lib-kind') && $('#lib-kind').value) params.set('kind', $('#lib-kind').value);
  if ($('#lib-layer') && $('#lib-layer').value) params.set('layer', $('#lib-layer').value);
  $('#lib-list').innerHTML = '<div class="muted">检索中…</div>';
  try {
    const { items } = await api('/api/outputs?' + params.toString());
    renderLib(items);
    loadPackOnly();
  } catch (e) { $('#lib-list').innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`; }
}

/* ── 本地资料库（导入本地文件 → 外部证据锚点）────────────────── */
/* ★ R45：**已导入文件的唯一渲染口** —— 三处都从这里刷：
     · 资料库面板页的 `#local-list`（原来就有）；
     · 回形针上的计数**数字气泡**（在回形针右上角显示已导入文件数）
       —— ★ R48 已按用户要求整条移除，故此处只作历史记录，不再是现状；
     · 输入框下方的清单浮层 `#attach-panel`（「点开可显示已导入文件、可删可关」）。
   把清单缓存进 `localItems`，浮层开关 / 删除后不用重新请求。 */
let localItems = [];

function attachPanelOpen() {
  const p = $('#attach-panel');
  return !!p && !p.classList.contains('hidden');
}

/* R47: 小窗图标 —— 按扩展名给一个能一眼分辨的符号（零依赖）。 */
function fileGlyph(name) {
  const e = String(name || '').toLowerCase().split('.').pop();
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'].includes(e)) return '🖼';
  if (e === 'pdf') return '📕';
  if (['doc', 'docx', 'wps', 'rtf'].includes(e)) return '📘';
  if (['xls', 'xlsx', 'csv', 'tsv'].includes(e)) return '📊';
  if (['ppt', 'pptx'].includes(e)) return '📙';
  if (e === 'json') return '{}';
  if (['md', 'markdown'].includes(e)) return '📝';
  return '📄';
}

/* R47: 图标下的标签 —— 过长时保留头尾（老城区...局部.md），
   比 CSS 的 ellipsis 更能看出是哪一个（这些文件名前缀高度相同）。 */
function shortName(name) {
  const s = String(name || '');
  if (s.length <= 14) return s;
  return s.slice(0, 7) + '…' + s.slice(-5);
}

function paintAttach() {
  const n = localItems.length;
  /* ★★ R48：回形针上的**计数数字气泡**已整条移除（用户「回形针不要有上标」）。
     ⇒ 这里不再写角标，改为在**小窗标题**与**悬停提示**里表达数量。
     ★ 若还留着写角标的代码，它会去取一个**已不存在**的元素、拿到 `null`
       而静默跳过 —— 这种「看起来还在、实际没作用」的残留最容易骗过后来的人。
     ★ ★ 本注释刻意**不写出那个元素的标识符**：判据读源码文本，写了就会被
       当成「还没删干净」而顶红（R47 原形）。 */
  const _ab = $('#attach-btn');
  if (_ab) {
    _ab.removeAttribute('title');   // 不再触发浏览器自带的不透明 title 气泡
    _ab.setAttribute('aria-label', n ? `已导入 ${n} 个文件，点一下展开清单` : '导入文件');
  }
  const cnt = $('#ap-count');
  if (cnt) cnt.textContent = String(n);
  const list = $('#ap-list');
  if (list) {
    /* R47: 小窗里每个文件渲染成一个小图标（不再是一行文字 + 删除按钮）。
       图标右上角挂 x（data-apdel 复用原来的删除链路 => 后端接口不变）。
       字形按扩展名给一个能一眼分辨的符号（零依赖，不引图标库）。
       ★★ 类名必须是 `ap-tile` —— CSS 只给 `.ap-tile` 写了图标格样式
         （`.ap-tile{width:52px;height:56px;...}` + `.ap-tile .rm{...}`）。
         写成老的行式类名则**根本匹配不到任何规则**，看起来「能显示」但
         其实是裸的块级 div（图标/角标全无样式）—— 判据会如实判红。
         本处曾因「补丁锚点没命中却被静默跳过」而退回老类名，现修正。 */
    list.innerHTML = localItems.map(it =>
      `<div class="ap-tile" data-apname="${esc(it.name)}"
            title="${esc(it.name)}${it.size != null ? ' · ' + (it.size / 1024).toFixed(1) + ' KB' : ''}${it.mtime ? ' · 导入/更新 ' + esc(fmtTs(it.mtime)) : ''}">
        <span class="ic">${fileGlyph(it.name)}</span>
        <span class="tn">${esc(shortName(it.name))}</span>
        <button type="button" class="rm" data-apdel="${esc(it.name)}"
                aria-label="删除 ${esc(it.name)}" title="删除这个文件">×</button>
      </div>`).join('')
      || '<div class="ap-empty">还没导入任何文件。点左边的回形针导入。</div>';
  }
  const foot = $('#ap-foot');
  if (foot) {
    foot.textContent = n
      ? '这些文件已解析进外部证据锚点，运行时会读入。'
      : '';
  }
}

/* ★★ R48：把小窗摆到**回形针右侧、输入框内部**（用户图2 的红色箭头指向
   回形针与浮层之间的空档，原话「直接显示在回形针的右侧对话框里」）。

   R47 的落点（输入框**正上方**右对齐）是我为「零遮挡」自己挑的，
   用户这次明确否掉了它 —— 宁可落在输入框内部，也要**紧贴回形针**。
   ⇒ 主路径改回「回形针右侧 M 处」，只在与**发送键**冲突时才降级。

   为什么不能纯 CSS：`.composer` 是满宽居中的（stage-empty 760 / stage-run 1080），
   小窗相对它定位时，无论贴哪条边都得不到「回形针右边」这个点 ——
   回形针的 x 是 flex 排出来的、随胶囊文字长度变。⇒ 一律按**实时坐标现算**
   （`getBoundingClientRect()`），挂 `body` + `position:fixed` 以免被
   `.composer` 的 `border-radius` / `overflow` 裁掉。

   落点优先级：
     ① 回形针右侧 M（**用户要的位置**）；
     ② 右侧放不下（会撞到发送键 / 溢出视口）⇒ **回形针正上方**；
     ③ 上方也放不下 ⇒ 夹进视口兜底（贴右内侧）。
   贯穿约束：与回形针**垂直居中对齐**；不压发送键；不超出视口。 */
function placeAttachPanel() {
  const p = $('#attach-panel');
  const btn = $('#attach-btn');
  if (!p || !btn || p.classList.contains('hidden')) return;
  const r = btn.getBoundingClientRect();
  const w = p.offsetWidth || 300;
  const h = p.offsetHeight || 200;
  const M = 8;                                     // 与回形针 / 发送键的间距
  const VW = window.innerWidth, VH = window.innerHeight;
  const PAD = 8;

  /* 发送键是输入框里**唯一不能压**的东西 —— 压住就没法发消息。
     它的左缘就是小窗向右能走到的最远处（留 M 的间距）。 */
  const sb = $('#run-btn');
  const sr = sb ? sb.getBoundingClientRect() : null;
  const wallRight = sr && sr.width
    ? sr.left - M
    : (document.querySelector('.composer')?.getBoundingClientRect().right ?? VW - PAD) - M;

  /* 与回形针**垂直居中**（视觉上是从回形针旁边长出来的） */
  const cy = r.top + r.height / 2;

  /* ★★ R48：视口**装不下「以回形针为心」的居中位置**时，该往哪边让？
     实测（1600×900 无头视口）：回形针在输入框内偏下（cy≈740），面板高 117
     ⇒ 居中需要 `top = cy - h/2 ≈ 682`，而视口下界只允许 `807-117-8 = 682`
     —— 正好卡在边上，被最后那句 `Math.min(top, VH - h - PAD)` 夹掉 19px
     （判据 `dy=19` 就是这么红的）。

     ★ 简单地把整块往上推到 `PAD` 会让面板「离开回形针」、视觉上不再属于它。
     ★ 更好的取舍：**保留「贴住回形针」这个语义** —— 让它与回形针**底缘对齐**
       （面板往上长），既不出视口，看上去也仍然是从回形针旁边伸出来的。
     ⇒ 所以这里先算「理想的居中 top」，再算「底缘对齐 top」，取**能完整放进
        视口的那个**；两个都放不下才退回夹取。 */
  const topCentered = cy - h / 2;
  const topFlushBottom = r.bottom - h;             // 底缘与回形针底缘对齐
  const topFlushTop = r.top;                       // 上缘与回形针上缘对齐
  const fitsInView = (t) => t >= PAD && t + h <= VH - PAD;

  let left, top;
  const rightAt = r.right + M;                     // ① 回形针右侧（用户要的）
  const fitsRight = rightAt + w <= wallRight;
  if (fitsRight) {
    left = rightAt;
    /* 依次尝试：居中 ⇒ 底缘对齐 ⇒ 上缘对齐，取第一个能完整放进视口的。
       （三个都不行 ⇒ 后面统一夹取，至少不会溢出。） */
    top = fitsInView(topCentered) ? topCentered
        : fitsInView(topFlushBottom) ? topFlushBottom
        : fitsInView(topFlushTop) ? topFlushTop
        : topCentered;
  } else {
    /* ② 右侧放不下 ⇒ 回形针**正上方**（左缘与回形针左缘对齐，
       这样它仍然「属于」回形针这一角，而不是飘到输入框中央）。 */
    left = r.left;
    top = r.top - M - h;
    if (top < PAD) {
      /* ③ 上方也没有空间（视口极矮）⇒ 夹进视口兜底：
         靠右内缘摆，并尽量与回形针同行。 */
      left = Math.max(PAD, Math.min(wallRight - w, VW - w - PAD));
      top = Math.max(PAD, Math.min(cy - h / 2, VH - h - PAD));
    }
  }
  top = Math.max(PAD, Math.min(top, VH - h - PAD));
  left = Math.max(PAD, Math.min(left, VW - w - PAD));
  p.style.position = 'fixed';
  p.style.left = left + 'px';
  p.style.top = top + 'px';
  p.style.right = 'auto';
  p.style.bottom = 'auto';
  /* ★ 刚 `hidden`→显示那一帧 `offsetHeight` 可能还是 0（内容刚注入）⇒
     `top` 会算歪。补一帧重算（幂等：第二次读到的高度已稳定，不会抖动）。 */
  if (!h) requestAnimationFrame(() => placeAttachPanel());
}

function toggleAttachPanel(force) {
  const p = $('#attach-panel');
  if (!p) return;
  const want = (force === undefined) ? p.classList.contains('hidden') : !!force;
  p.classList.toggle('hidden', !want);
  if (want) { paintAttach(); placeAttachPanel(); }
}
/* ★ R47：小窗是按**回形针的实时坐标**定位的 ⇒ 视口一变（resize / 侧栏展开让位）
   就得重算，否则它会停在旧位置、甚至跑到视口外。 */
window.addEventListener('resize', () => {
  if (typeof placeAttachPanel === 'function') placeAttachPanel();
});

async function removeImported(name) {
  try {
    await api('/api/library/delete', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: name }),
    });
    localItems = localItems.filter(it => it.name !== name);
    paintAttach();
    /* 资料库面板页若正开着，一并刷新（那边也是同一份数据） */
    const ll = $('#local-list');
    if (ll && document.body.classList.contains('panel-open')) await loadLocal();
    if (attachPanelOpen()) toggleAttachPanel(true);
  } catch (e) {
    const foot = $('#ap-foot');
    if (foot) foot.textContent = '删除失败：' + e.message;
  }
}

async function loadLocal() {
  const ll = $('#local-list');
  if (ll) ll.innerHTML = '<div class="muted">读取中…</div>';
  try {
    const r = await api('/api/library/local');
    const items = r.items || [];
    localItems = items;
    const lc = $('#local-count');
    if (lc) {
      lc.textContent =
        `已导入 ${items.length} 个资料 · 合并快照 ${r.anchor_file}（${r.anchor_items} 条锚点）`;
    }
    if (ll) {
      ll.innerHTML = items.map(it =>
      `<div class="item" data-local="${esc(it.name)}">
        <div class="t"><span class="t-t">${esc(it.name)}</span>
          <span class="t-r"><span class="num">导入/更新 ${esc(fmtTs(it.mtime) || '时间未知')}</span>
            <span class="num">${(it.size / 1024).toFixed(1)} KB</span></span></div>
        <div class="m">
          <a href="#" class="del" data-del="${esc(it.name)}">删除</a>
        </div>
      </div>`).join('') || '<div class="muted empty">还没导入任何资料。上面「选择文件导入」即可。</div>';
    }
    /* ★ R45：徽章 + 输入框浮层**跟着一起刷**（用户报「导入的文件没显示出来」） */
    paintAttach();
    if (attachPanelOpen()) toggleAttachPanel(true);
    const lo = $('#local-cand');
    if (lo) {
      const cands = r.candidates || [];
      const hint = $('#local-cand-hint');
      if (hint) hint.textContent = `另有 ${cands.length} 个现成的锚点快照 JSON（只读，供参考）：`;
      lo.innerHTML = cands.map(c =>
      `<div class="item" data-local="${esc(c.name)}">
        <div class="t">${esc(c.name)}</div>
        <div class="m"><span class="num">${esc(c.path)}</span>
          <span>${c.items ? c.items + ' 条锚点' : '（名字带 anchor）'}</span></div>
      </div>`).join('') || '<div class="muted empty">无</div>';
    }
  } catch (e) {
    if (ll) ll.innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`;
  }
}

/* ── ★ R44：本地资料库导入（二进制 + 分批 + 逐文件结果）────────────────────
   老实现对**所有**文件都 `f.text()`：PDF / 图片读出来是乱码；也没有大小上限。
   现在前端只做「选 → 读字节 → base64 → 分批发 → 报进度」，
   **解析全在服务端**（`dgtf_app/docparse.py`：docx/xlsx/pptx/pdf/图片/OLE/纯文本），
   并把每个文件的结果摆出来（成功 / 跳过 / 失败原因）—— 不再「点了没反应」。 */
const LIB_MAX_FILES = 50, LIB_MAX_MB = 100, LIB_BATCH_MB = 48;
let importRows = [];

function importPaint(msg) {
  const d = $('#import-detail');
  if (d) {
    d.innerHTML = importRows.map(r => r.ok
      ? `<div class="ok">✓ ${esc(r.name)} — ${esc(r.kind || '')} · `
        + `${Number(r.chars || 0).toLocaleString()} 字`
        + `${r.saved_as && r.saved_as !== r.name ? '（存为 ' + esc(r.saved_as) + '）' : ''}</div>`
      : `<div class="bad">✗ ${esc(r.name)} — ${esc(r.error || '失败')}</div>`).join('');
  }
  const box = $('#import-msg');
  if (box && msg != null) box.textContent = msg;
}

/* File → base64（分块 String.fromCharCode：一次性 apply 大数组会爆栈） */
function fileToB64(file) {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onerror = () => reject(new Error('读取失败'));
    fr.onload = () => {
      const b = new Uint8Array(fr.result);
      let s = '';
      const CH = 0x8000;
      for (let i = 0; i < b.length; i += CH) {
        s += String.fromCharCode.apply(null, b.subarray(i, i + CH));
      }
      resolve(btoa(s));
    };
    fr.readAsArrayBuffer(file);
  });
}

let dshPasteFiles = [];

function clearDshPasteFiles() {
  dshPasteFiles = [];
  renderDshPastePreview();
}

function renderDshPastePreview() {
  const box = $('#dsh-paste-preview');
  if (!box) return;
  if (!dshPasteFiles.length) {
    box.innerHTML = '';
    box.classList.add('hidden');
    return;
  }
  box.classList.remove('hidden');
  box.innerHTML = dshPasteFiles.map(function (it, i) {
    const inner = it.dataUrl
      ? '<img src="' + esc(it.dataUrl) + '" alt="">'
      : '<span class="dsh-paste-ico">' + (it.isImage ? '🖼' : '📄') + '</span>';
    return '<div class="dsh-paste-card" title="' + esc(it.name)
      + '" data-dsh-att-view="' + i + '">'
      + inner + '<span class="dsh-paste-name">' + esc(it.name) + '</span>'
      + '<button type="button" class="dsh-paste-x" data-dsh-att-remove="' + i + '" aria-label="移除附件">×</button>'
      + '</div>';
  }).join('');
  box.querySelectorAll('[data-dsh-att-view]').forEach(function (card) {
    card.addEventListener('click', function (e) {
      if (e.target.closest('[data-dsh-att-remove]')) return;
      const i = Number(card.dataset.dshAttView);
      if (i >= 0 && i < dshPasteFiles.length) openPasteAttachment(i);
    });
  });
  box.querySelectorAll('[data-dsh-att-remove]').forEach(function (b) {
    b.addEventListener('click', function () {
      const i = Number(b.dataset.dshAttRemove);
      if (i >= 0 && i < dshPasteFiles.length) {
        dshPasteFiles.splice(i, 1);
        renderDshPastePreview();
      }
    });
  });
}

async function openPasteAttachment(i) {
  const it = dshPasteFiles[i];
  if (!it) return;
  const det = $('#detail'), title = $('#detail-title'), body = $('#detail-body');
  if (!det || !title || !body) return;
  det.classList.remove('hidden');
  title.textContent = it.name;
  if (it.dataUrl) {
    body.innerHTML = '<div style="display:flex;justify-content:center;padding:8px">'
      + '<img src="' + esc(it.dataUrl) + '" alt="" style="max-width:100%;max-height:70vh;border-radius:10px"></div>';
    return;
  }
  body.innerHTML = '<div class="muted">加载中…</div>';
  try {
    const r = await api('/api/attachments/view?path=' + encodeURIComponent(it.path || ''));
    if (r && r.data_url) {
      body.innerHTML = '<div style="display:flex;justify-content:center;padding:8px">'
        + '<img src="' + esc(r.data_url) + '" alt="" style="max-width:100%;max-height:70vh;border-radius:10px"></div>';
    } else {
      body.innerHTML = '<pre>' + esc((r && r.body) || '') + '</pre>';
    }
  } catch (e) {
    /* 旧服务进程没有 /api/attachments/view：退回资料库按 basename 读取 */
    try {
      const name = String(it.path || '').split('/').pop();
      const r2 = await api('/api/library/local/' + encodeURIComponent(name));
      body.innerHTML = '<pre>' + esc((r2 && r2.body) || '') + '</pre>';
    } catch (e2) {
      body.innerHTML = '<div class="muted">无法打开：' + esc(e2.message) + '</div>';
    }
  }
}

function dshTaskWithAttachments(task) {
  if (!dshMode || !dshPasteFiles.length) return task;
  const paths = dshPasteFiles.map(function (x) {
    return '- ' + x.name + '：' + x.path;
  }).join('\n');
  return task + '\n\n【粘贴附件】\n' + paths;
}

function superAgentTaskWithAttachments(task) {
  if (!dshPasteFiles.length) return task;
  const paths = dshPasteFiles.map(function (x) {
    return '- ' + x.name + '：' + x.path;
  }).join('\n');
  return task + '\n\n【App 附件】\n' + paths;
}

/* ══ Super Agent 图片（官方 Vision）══════════════════════════════════
   回形针选中的图片不再走 RAG 入库（那条路只把图当"资料"存起来，
   模型看不到图）。改为：压缩 → 待发送队列 → run 时以 base64 送 deepseek-flash
   的 vision 能力，模型真正"看图回答"。
   压缩上限 1568px/边：官方按 1300×1300 折算 token（每图≤1024 token），
   超过这个尺寸只是白花带宽。 */
window.__saPendingImages = window.__saPendingImages || [];
/* Super Agent 文档附件（名字 + 解析文本），随消息一起送给模型 */
window.__saAttachments = window.__saAttachments || [];

function saCompressImage(file, maxSide) {
  const LIMIT = maxSide || 1568;
  return new Promise(function (resolve) {
    try {
      const img = new Image();
      const url = URL.createObjectURL(file);
      img.onload = function () {
        try {
          let w = img.naturalWidth, h = img.naturalHeight;
          const s = Math.min(1, LIMIT / Math.max(w, h));
          w = Math.max(1, Math.round(w * s));
          h = Math.max(1, Math.round(h * s));
          const cv = document.createElement('canvas');
          cv.width = w; cv.height = h;
          cv.getContext('2d').drawImage(img, 0, 0, w, h);
          const dataUrl = cv.toDataURL('image/jpeg', 0.86);
          URL.revokeObjectURL(url);
          resolve({ name: file.name || ('image_' + Date.now() + '.jpg'),
                    b64: dataUrl.split(',')[1] || '', w: w, h: h,
                    kb: Math.round((dataUrl.length * 0.75) / 1024) });
        } catch (e) { URL.revokeObjectURL(url); resolve(null); }
      };
      img.onerror = function () { URL.revokeObjectURL(url); resolve(null); };
      img.src = url;
    } catch (e) { resolve(null); }
  });
}

function saRenderImageStrip() {
  const box = $('#sa-img-strip');
  if (!box) return;
  const arr = window.__saPendingImages || [];
  if (!arr.length) { box.innerHTML = ''; box.style.display = 'none'; return; }
  box.style.display = 'flex';
  box.innerHTML = arr.map(function (x, i) {
    return '<span class="sa-img-chip" data-i="' + i + '" title="' +
      esc(x.name + ' · ' + x.w + '×' + x.h + ' · ' + x.kb + 'KB') + '">' +
      '<img alt="" src="data:image/jpeg;base64,' + x.b64 + '">' +
      '<button class="sa-img-x" data-x="' + i + '" aria-label="移除">×</button></span>';
  }).join('');
}

/* 缩略图移除：事件委托（strip 内容会重绘，不能绑在按钮上） */
document.addEventListener('click', function (e) {
  const x = e.target.closest && e.target.closest('.sa-img-x');
  if (!x) return;
  e.preventDefault(); e.stopPropagation();
  const i = Number(x.getAttribute('data-x'));
  const arr = window.__saPendingImages || [];
  if (i >= 0 && i < arr.length) {
    arr.splice(i, 1);
    saRenderImageStrip();
  }
}, true);

async function saStageImages(files) {
  const arr = window.__saPendingImages;
  for (const f of files) {
    if (arr.length >= 8) break;                    // 单次最多 8 张，防 payload 过大
    if (!/^image\//.test(String(f.type || ''))) continue;
    const got = await saCompressImage(f, 1568);
    if (got && got.b64) arr.push(got);
  }
  saRenderImageStrip();
  try {
    if (window.__saToast) window.__saToast('已加入 ' + arr.length + ' 张图（发送时一并理解）');
  } catch (_) {}
}

/* ══ 语音：朗读（官方 TTS）/ 录音转文字（官方 ASR）════════════════════
   官方 ASR 只收「16 位 PCM WAV 或 Ogg Opus」，浏览器 MediaRecorder 默认 webm
   容器不被接受 ⇒ 这里用 AudioContext 采 PCM、自己写 WAV 头。 */
var __saRec = null;

function saLastAssistantText() {
  try {
    const sels = ['#runlog-body .sa-main-body',
                  '#runlog-body .sa-main-reply .sa-main-body',
                  '#runlog-body .rl-summary.sa-assistant',
                  '#runlog-body .rl-lane:last-child .rl-txt',
                  '#runlog-body .sa-assistant'];
    for (const s of sels) {
      const rows = document.querySelectorAll(s);
      if (!rows.length) continue;
      for (let i = rows.length - 1; i >= 0; i--) {
        const txt = String(rows[i].innerText || rows[i].textContent || '').trim();
        // 过短的（时间戳/状态词）跳过，避免朗读"完成"这种废话
        if (txt.length >= 2) return txt;
      }
    }
    return '';
  } catch (_) { return ''; }
}

/* base64 → Uint8Array */
function saB64ToBytes(b64) {
  const bin = atob(String(b64 || ''));
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

/* 前端二次修 WAV 头：官方 TTS 是流式的，RIFF/data 长度常为 0xFFFFFFFF。
   Chrome 遇到这种头会拒绝解码（no supported source）。后端已修一次，
   这里再兜一次，保证任何来源都能播。 */
function saFixWavHeader(bytes) {
  try {
    if (!bytes || bytes.length < 44) return bytes;
    if (!(bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46)) return bytes;
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const total = bytes.length;
    const rl = dv.getUint32(4, true);
    if (rl === 0xFFFFFFFF || rl === 0 || rl !== total - 8) dv.setUint32(4, total - 8, true);
    let i = 12;
    let guard = 0;
    while (i + 8 <= total && guard++ < 64) {
      const id = String.fromCharCode(bytes[i], bytes[i + 1], bytes[i + 2], bytes[i + 3]);
      const sz = dv.getUint32(i + 4, true);
      if (id === 'data') {
        if (sz === 0xFFFFFFFF || sz === 0 || i + 8 + sz > total) {
          dv.setUint32(i + 4, total - (i + 8), true);
        }
        break;
      }
      if (sz === 0xFFFFFFFF || sz === 0) break;
      i += 8 + sz + (sz & 1);
    }
    return bytes;
  } catch (_) { return bytes; }
}

async function saSpeakLast() {
  const btn = $('#sa-tts-btn');
  const txt = saLastAssistantText();
  if (!txt) {
    window.__saToast('还没有回复可朗读——先发一句话让它回答', 'err');
    return;
  }
  const _old = btn ? btn.innerHTML : '';
  try {
    if (btn) { btn.disabled = true; btn.textContent = '…'; }
    window.__saToast('正在合成语音…');
    const r = await api('/api/sa/tts', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: txt.slice(0, 3000), voice: 'stella' }),
    });
    if (!r || !r.ok || !r.b64) throw new Error((r && r.error) || 'TTS 无音频返回');
    // ★ 用 Blob URL 而不是 data: URL —— 后者对音频解码不稳定
    const _bytes = saFixWavHeader(saB64ToBytes(r.b64));
    const _blob = new Blob([_bytes], { type: r.mime || 'audio/wav' });
    const _url = URL.createObjectURL(_blob);
    const audio = new Audio(_url);
    audio.addEventListener('ended', function () { try { URL.revokeObjectURL(_url); } catch (_) {} });
    audio.addEventListener('error', function () {
      window.__saToast('音频解码失败（' + (_bytes.length || 0) + ' 字节）', 'err');
    });
    const _p = audio.play();
    if (_p && typeof _p.then === 'function') {
      _p.then(function () {
        window.__saToast('开始朗读（' + Math.round((r.bytes || 0) / 1024) + 'KB）', 'ok');
      }).catch(function (err) {
        // 浏览器自动播放策略：必须由用户手势触发；这里是点击触发，通常允许
        window.__saToast('播放被浏览器拦截：' + String(err.message || err).slice(0, 50), 'err');
      });
    } else {
      window.__saToast('开始朗读', 'ok');
    }
  } catch (e) {
    window.__saToast('朗读失败：' + String(e.message || e).slice(0, 80), 'err');
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = _old || 'TTS'; }
  }
}

/* PCM Float32 → 16bit WAV（16kHz 单声道，符合官方 ASR 要求） */
function saEncodeWav(samples, sampleRate) {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buf);
  const ws = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  ws(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true);
  ws(8, 'WAVE'); ws(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, sampleRate, true); v.setUint32(28, sampleRate * 2, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  ws(36, 'data'); v.setUint32(40, samples.length * 2, true);
  let off = 44;
  for (let i = 0; i < samples.length; i++, off += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: 'audio/wav' });
}

function saBlobToB64(blob) {
  return new Promise(function (res, rej) {
    const fr = new FileReader();
    fr.onload = function () { res(String(fr.result).split(',')[1] || ''); };
    fr.onerror = rej;
    fr.readAsDataURL(blob);
  });
}

/* 把任意音频文件转成 16kHz/16bit 单声道 WAV（官方 ASR 只认这种） */
async function saAudioFileToWavB64(file) {
  const buf = await file.arrayBuffer();
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  let audio;
  try {
    audio = await ctx.decodeAudioData(buf.slice(0));
  } finally {
    // decode 后可以关，但要先取数据
  }
  // 单声道 + 重采样到 16k
  const off = new OfflineAudioContext(1, Math.ceil(audio.duration * 16000), 16000);
  const src = off.createBufferSource();
  src.buffer = audio;
  src.connect(off.destination);
  src.start(0);
  const rendered = await off.startRendering();
  try { await ctx.close(); } catch (_) {}
  const pcm = rendered.getChannelData(0);
  const blob = saEncodeWav(pcm, 16000);
  return saBlobToB64(blob);
}

/* 回形针选到音频文件 → 转文字填进输入框（不需要麦克风权限） */
async function saTranscribeAudioFile(file) {
  const ta = $('#question');
  try {
    window.__saToast('读取音频：' + (file.name || '') + '…');
    if (file.size > 40 * 1024 * 1024) {
      window.__saToast('音频过大（>40MB），请先裁剪', 'err');
      return;
    }
    const b64 = await saAudioFileToWavB64(file);
    window.__saToast('识别中…');
    const r = await api('/api/sa/asr', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ b64: b64 }),
    });
    if (!r || !r.ok) throw new Error((r && r.error) || 'asr_failed');
    const txt = String(r.text || '').trim();
    if (!txt) { window.__saToast('这段音频里没识别出文字', 'err'); return; }
    if (ta) {
      ta.value = (ta.value ? ta.value + ' ' : '') + txt;
      ta.dispatchEvent(new Event('input', { bubbles: true }));
      try { ta.focus(); } catch (_) {}
    }
    window.__saToast('已填入：' + txt.slice(0, 40), 'ok');
  } catch (e) {
    window.__saToast('转写失败：' + String(e.message || e).slice(0, 80), 'err');
  }
}

async function saToggleRecord() {
  const btn = $('#sa-asr-btn');
  const ta = $('#question');   // ★ 真实输入框 id 是 question（原先写 prompt 永远取不到）
  if (__saRec) { __saRec.stop(); return; }
  // 前置检查：明确说出卡在哪，而不是静默失败
  if (!window.isSecureContext) {
    window.__saToast('当前不是安全上下文（需 https 或 127.0.0.1），浏览器禁用麦克风', 'err');
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    window.__saToast('此浏览器不支持录音（缺 getUserMedia）', 'err');
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 16000 });
    const src = ctx.createMediaStreamSource(stream);
    const proc = ctx.createScriptProcessor(4096, 1, 1);
    const chunks = [];
    proc.onaudioprocess = function (e) {
      chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    };
    // ★ ScriptProcessor 必须连到 destination 才会持续触发，但直连会把麦克风
    //   输入原样播出来（回声/啸叫）。插一个 0 增益节点阻断声音。
    const mute = ctx.createGain();
    mute.gain.value = 0;
    src.connect(proc); proc.connect(mute); mute.connect(ctx.destination);
    if (btn) { btn.classList.add('rec-on'); btn.setAttribute('data-tip', '录音中…再点结束'); }
    if (window.__saToast) window.__saToast('录音中…再点一次结束');
    let _autoStop = null;
    __saRec = {
      stop: async function () {
        try { if (_autoStop) clearTimeout(_autoStop); } catch (_) {}
        try { proc.disconnect(); src.disconnect(); } catch (_) {}
        try { if (typeof mute !== 'undefined' && mute) mute.disconnect(); } catch (_) {}
        try { stream.getTracks().forEach(t => t.stop()); } catch (_) {}
        try { await ctx.close(); } catch (_) {}
        __saRec = null;
        if (btn) { btn.classList.remove('rec-on'); btn.setAttribute('data-tip', '按住说话：录音转文字（官方 ASR）'); }
        let total = 0; chunks.forEach(c => total += c.length);
        if (!total) { if (window.__saToast) window.__saToast('没录到声音'); return; }
        const all = new Float32Array(total);
        let off = 0; chunks.forEach(c => { all.set(c, off); off += c.length; });
        const wav = saEncodeWav(all, ctx.sampleRate || 16000);
        if (window.__saToast) window.__saToast('识别中…');
        try {
          const b64 = await saBlobToB64(wav);
          const r = await api('/api/sa/asr', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ b64: b64 }),
          });
          if (!r || !r.ok) throw new Error((r && r.error) || 'asr_failed');
          const txt = String(r.text || '').trim();
          if (!txt) { if (window.__saToast) window.__saToast('没识别出文字'); return; }
          if (ta) {
            ta.value = (ta.value ? ta.value + ' ' : '') + txt;
            ta.dispatchEvent(new Event('input', { bubbles: true }));
          }
          if (window.__saToast) window.__saToast('已填入：' + txt.slice(0, 30));
        } catch (e) {
          if (window.__saToast) window.__saToast('识别失败：' + String(e.message || e).slice(0, 60));
        }
      },
    };
    // 60s 自动停止（防忘记点结束；官方 ASR 上限 120s，8MiB）
    _autoStop = setTimeout(function () {
      if (__saRec) {
        window.__saToast('已录满 60 秒，自动结束', 'ok');
        __saRec.stop();
      }
    }, 60000);
  } catch (e) {
    const _n = String((e && e.name) || '');
    let _msg = '无法录音：' + String((e && e.message) || e).slice(0, 60);
    if (_n === 'NotAllowedError' || _n === 'SecurityError') {
      _msg = '麦克风被浏览器拒绝。恢复：点地址栏最左侧图标 → 网站设置 → 麦克风 → 允许，' +
             '然后刷新页面。也可直接用回形针选音频文件转文字。';
    } else if (_n === 'NotFoundError' || _n === 'DevicesNotFoundError') {
      _msg = '没找到麦克风设备——请确认已插好麦克风并在系统设置里启用';
    } else if (_n === 'NotReadableError') {
      _msg = '麦克风被其他程序占用——关掉会议/录音软件后重试';
    }
    window.__saToast(_msg, 'err');
  }
}

document.addEventListener('click', function (e) {
  if (e.target.closest && e.target.closest('#sa-tts-btn')) { e.preventDefault(); saSpeakLast(); }
  if (e.target.closest && e.target.closest('#sa-asr-btn')) { e.preventDefault(); saToggleRecord(); }
}, true);

async function attachAppPastedFiles(fileList) {
  const list = [...fileList].slice(0, LIB_MAX_FILES);
  if (!list.length) return;
  /* ★ 三分流：
       图片 → Vision 待发送队列（模型真看图）
       音频 → 官方 ASR 转文字填进输入框（绕过麦克风权限）
       其余 → 原 RAG 入库 */
  const imgs = list.filter(f => /^image\//.test(String(f.type || '')));
  const auds = list.filter(f => /^audio\//.test(String(f.type || '')) ||
    /\.(wav|mp3|m4a|ogg|opus|flac|aac|webm)$/i.test(String(f.name || '')));
  const docs = list.filter(f => imgs.indexOf(f) < 0 && auds.indexOf(f) < 0);
  if (imgs.length) { await saStageImages(imgs); }
  for (const a of auds) { await saTranscribeAudioFile(a); }
  if (!docs.length) return;
  const payload = [];
  for (const f of docs) {
    try {
      const b64 = await fileToB64(f);
      payload.push({ name: f.name || 'pasted_file', size: f.size || 0, b64: b64,
                     mime: f.type || '' });
    } catch (_) {}
  }
  if (!payload.length) return;
  try {
    const r = await api('/api/library/import', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ files: payload.map(x => ({ name: x.name, b64: x.b64 })) }),
    });
    const rows = (r && r.results || []);
    rows.forEach(function (x) {
      if (!x || !x.ok) return;
      // ★ 附件文本随消息送给 Super Agent（否则模型看不到文件内容）
      if (x.excerpt) {
        window.__saAttachments = window.__saAttachments.filter(function (a) {
          return a.name !== x.name;
        });
        window.__saAttachments.push({ name: x.name, text: String(x.excerpt) });
        if (window.__saAttachments.length > 8) window.__saAttachments.shift();
        try {
          window.__saToast('已附加：' + x.name + '（' + x.chars + ' 字，随消息发送）', 'ok');
        } catch (_) {}
      }
      const src = payload.find(p => p.name === x.name) || {};
      dshPasteFiles.push({
        name: x.name, path: 'dgtf_app/anchors/' + (x.saved_as || x.name),
        dataUrl: src.isImage && src.b64
          ? ('data:' + (src.mime || 'image/png') + ';base64,' + src.b64) : '',
        isImage: !!src.isImage,
      });
    });
    renderDshPastePreview();
    loadLocal().catch(function () {});
    const ta = $('#question'); if (ta) ta.focus();
  } catch (e) {
    console.warn('App 导入粘贴文件失败', e);
  }
}

async function attachDshPastedFiles(fileList) {
  const list = [...fileList].slice(0, 10);
  if (!list.length) return;
  const payload = [];
  for (const f of list) {
    try {
      const b64 = await fileToB64(f);
      payload.push({ name: f.name || 'pasted_file', size: f.size || 0, b64: b64,
                     mime: f.type || '', isImage: !!(f.type && f.type.indexOf('image/') === 0) });
    } catch (_) {}
  }
  if (!payload.length) return;
  let ok = [];
  try {
    const r = await api('/api/dsh/attach', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ files: payload.map(x => ({ name: x.name, size: x.size, b64: x.b64 })) }),
    });
    ok = (r && r.attachments || []).filter(x => x && x.ok).map((x, i) => ({
      name: x.name, path: x.path,
    }));
  } catch (e1) {
    /* 旧服务进程尚无 /api/dsh/attach 时，退回已有资料库导入；
       文件落在 dgtf_app/anchors，DSH Agent 可直接 read 该路径。 */
    try {
      const r2 = await api('/api/library/import', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files: payload.map(x => ({ name: x.name, b64: x.b64 })) }),
      });
      ok = (r2 && r2.results || []).filter(x => x && x.ok).map(x => ({
        name: x.name, path: 'dgtf_app/anchors/' + (x.saved_as || x.name),
      }));
    } catch (e2) {
      console.warn('粘贴附件失败', e2);
      return;
    }
  }
  for (const x of ok) {
    const src = payload.find(p => p.name === x.name) || {};
    dshPasteFiles.push({
      name: x.name, path: x.path,
      dataUrl: src.isImage && src.b64
        ? ('data:' + (src.mime || 'image/png') + ';base64,' + src.b64) : '',
      isImage: !!src.isImage,
    });
  }
  renderDshPastePreview();
  const ta = $('#question');
  if (ta) ta.focus();
}

async function importFiles(fileList) {
  const all = [...fileList];
  const list = all.slice(0, LIB_MAX_FILES);
  importRows = [];
  if (all.length > list.length) {
    importRows.push({ ok: false, name: `（另有 ${all.length - list.length} 个）`,
      error: `单次最多 ${LIB_MAX_FILES} 个，超出的已忽略` });
  }
  const send = [];
  list.forEach(f => {
    if (!f.size) {
      importRows.push({ ok: false, name: f.name, error: '空文件' });
    } else if (f.size > LIB_MAX_MB * 1048576) {
      importRows.push({ ok: false, name: f.name,
        error: `文件 ${(f.size / 1048576).toFixed(1)}MB 超过单文件上限 ${LIB_MAX_MB}MB` });
    } else {
      send.push(f);
    }
  });
  const btn = $('#anchor-pick');
  if (btn) btn.disabled = true;
  /* ★★ R48-1：这里原本还有一行「导入中（共 N 个）…」写进 `#attach-msg`，
     连同下面成功/失败两处一起**全部撤掉**（用户要求这行不显示）。
     ★ 顺带删掉 `const am` —— 三处引用都没了，留着就是一个永远读到
       `null` 的死变量，后来人会以为它还在起作用。 */
  importPaint(send.length ? `导入中（共 ${send.length} 个）…` : '没有可导入的文件');
  /* 按体积分批：单批 ≤ LIB_BATCH_MB，免得一个请求把内存顶起来 */
  const batches = [];
  let cur = [], bytes = 0;
  send.forEach(f => {
    if (cur.length && bytes + f.size > LIB_BATCH_MB * 1048576) {
      batches.push(cur); cur = []; bytes = 0;
    }
    cur.push(f); bytes += f.size;
  });
  if (cur.length) batches.push(cur);
  let done = 0;
  try {
    for (const batch of batches) {
      const payload = [];
      for (const f of batch) {
        importPaint(`导入中（${done}/${send.length}）：${f.name}`);
        payload.push({ name: f.name, size: f.size, b64: await fileToB64(f) });
        done++;
      }
      const r = await api('/api/library/import', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files: payload }),
      });
      (r.results || []).forEach(x => importRows.push(x));
      importPaint(`导入中（${done}/${send.length}）…`);
    }
    const okN = importRows.filter(x => x.ok).length;
    const badN = importRows.length - okN;
    const tail = `完成：成功 ${okN} 个` + (badN ? `，失败/跳过 ${badN} 个（原因见下）` : '');
    importPaint(tail);
    /* ★★ R48-1（用户图1「这里不要显示」）：**不再把这行写进 `#attach-msg`**。
       它渲染在输入框内部下沿（实测 top≈311 / `.composer.bottom≈346`），
       一句「完成：成功 1 个」长期挂在输入框里，用户明确要求去掉。
       ★ 导入结果并没有丢：小窗（`#ap-list`）与抽屉里的 `#import-detail`
         仍然逐文件列出成功/失败与原因 —— 那才是「结果要送到眼前」的载体。
       ★ 成功分支与 catch 分支各有一处对该元素的赋值，**必须一起删**，
         只删一处会让失败时仍冒出一行，等于没实现。
       ★ ★ 这里刻意**不写出那行赋值语句本身**：判据会读源码文本，
         注释里出现同样的 token 会把判据顶红（R47 踩过一次，见 SKILL）。 */
    await loadLocal();
    /* ★ R45：导入完成后**自动展开清单** —— 用户报「导入的文件没显示出来」，
       所以结果要自己送到眼前（而不是让他去抽屉里翻）。 */
    if (okN) toggleAttachPanel(true);
  } catch (e) {
    importRows.push({ ok: false, name: '(整批)', error: e.message });
    importPaint('导入失败：' + e.message);
    /* ★★ R48-1：失败文案同样**不写 `#attach-msg`**（理由见上，两处必须同步）。
       失败原因在 `#import-detail`（开小窗/抽屉可见）里逐条列着。 */
  } finally {
    if (btn) btn.disabled = false;
    importPaint();
  }
}

async function openLocal(name) {
  $('#detail').classList.remove('hidden');
  $('#detail-title').textContent = name;
  const _it = localItems.find(x => String(x.name) === String(name));
  setDetailMeta(_it && _it.mtime
    ? ('导入/更新时间 ' + (fmtTs(_it.mtime) || '未知')) : '');
  $('#detail-body').innerHTML = '<div class="muted">加载中…</div>';
  try {
    const { body } = await api('/api/library/local/' + encodeURIComponent(name));
    const clip = body.length > 300000;
    $('#detail-body').innerHTML =
      (clip ? '<p class="muted">（文件较大，仅示前 300 KB）</p>' : '')
      + '<pre>' + esc(clip ? body.slice(0, 300000) : body) + '</pre>';
  } catch (e) {
    $('#detail-body').innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`;
  }
}

/* ── 联网检索库：按问题/关键词聚合、同链接去重后的结果库 ──────────
   webHits  = 原始命中（含重复，平铺模式用）
   webGroups= 服务端按检索问题分好组、组内按 url 去过重的结果 */
let webHits = [];
let webGroups = [];
/* ★ R45：`webClusters` = 把「同一任务」的子问题挂到最初的问题下（树）。
   见 `clusterLocal()`；服务端 `/api/library/web` 也返回同名结构（clusters）。 */
let webClusters = [];
let webReadouts = 0;

/* ★ R45：**引擎派生式子问题**的形态 —— 与 library.py 的 `_DERIVED_RE` 一致。
   只认引擎自己的派生模板（`是否存在 … 的官方指引？`），**不硬编码业务词**。 */
const WEB_DERIVED_RE = /^是否存在.*的官方指引[？?]\s*$/;
function webIsDerived(q) { return WEB_DERIVED_RE.test(String(q || '').trim()); }

/* ★ R45 本地兜底：服务端没给 `clusters` 时，用**同一套规则**现算一棵树。
   归属 = 「时间上不晚于它、最近的根组」；时间缺失/乱序时挂到最早的根。 */
/* ★ 外链只允许 http(s)：挡 javascript:/data: 注入（自检判据读这段） */
const safeUrl = function safeUrl(u) {
  try {
    const x = new URL(String(u || ''), location.href);
    return (x.protocol === 'http:' || x.protocol === 'https:') ? x.href : '';
  } catch (e) { return ''; }
}

/* 外部检索结果链接：挡 localhost/私网/云元数据/用户信息，展示层兜底 */
function publicUrl(u) {
  const s = safeUrl(u);
  if (!s) return '';
  try {
    const h = new URL(s).hostname.toLowerCase().replace(/\.$/, '');
    if (h === 'localhost' || h.endsWith('.localhost') || h.endsWith('.local') || h.endsWith('.internal')) return '';
    if (/^(127\.|10\.|192\.168\.|169\.254\.|0\.|\[?::1\]?$)/.test(h)) return '';
    if (/^172\.(1[6-9]|2[0-9]|3[01])\./.test(h)) return '';
    return s;
  } catch (_) { return ''; }
}

/* ★ 第十八轮：服务端为瘦身把 clusters.items 改成 hits 下标引用；
   这里解析回命中对象（含 children 递归）。 */
function resolveClusterItems(clusters, hits) {
  (clusters || []).forEach(g => {
    if (!g) return;
    if (Array.isArray(g.items) && g.items.length
        && typeof g.items[0] === 'number') {
      g.items = g.items.map(i => hits[i]).filter(Boolean);
    }
    resolveClusterItems(g.children, hits);
  });
  return clusters;
}

function clusterLocal(groups) {
  const gs = (groups || []).map(g => Object.assign({}, g, {
    derived: webIsDerived(g.query), parent: null, children: []
  }));
  const roots = gs.filter(g => !g.derived);
  const kids = gs.filter(g => g.derived);
  if (!roots.length) {
    return gs.sort((a, b) => (b.latest || 0) - (a.latest || 0));
  }
  roots.sort((a, b) => (b.latest || 0) - (a.latest || 0));
  kids.forEach(d => {
    const t = d.latest || 0;
    const cands = roots.filter(r => (r.latest || 0) <= t);
    const owner = cands.length ? cands[0] : roots[roots.length - 1];
    owner.children.push(d);
  });
  roots.forEach(r => r.children.sort((a, b) => (b.latest || 0) - (a.latest || 0)));
  return roots;
}

function webMatch(h, q) {
  if (!q) return true;
  return [h.query, h.claim, h.url, h.kind]
    .some(v => String(v == null ? '' : v).toLowerCase().includes(q));
}

function hitHtml(h, flat) {
  const key = 't:' + String(h.ts == null ? '' : h.ts);
  const sel = (flat && webExpOn) ? webSel.has(key) : false;
  const cls = 'item' + (webExpOn ? ' selmode' : '') + (sel ? ' on' : '');
  const attr = (webExpOn && flat) ? ' data-wtsel="' + esc(key) + '"' : '';
  return `<div class="${cls}"${attr}>
      ${(webExpOn && flat) ? '<span class="ck" aria-hidden="true"></span>' : ''}
      <div class="t"><span class="t-t">${esc(h.claim || '（无内容）')}</span>
        ${h.ts ? `<span class="t-r"><span class="num">检索 ${esc(fmtTs(h.ts))}</span></span>` : ''}</div>
      <div class="m">
        <span class="chip">${esc(h.kind || 'web')}</span>
        ${h.tier != null ? `<span class="num">tier ${esc(String(h.tier))}</span>` : ''}
        ${publicUrl(h.url) ? `<a href="${esc(publicUrl(h.url))}" target="_blank" rel="noopener noreferrer">打开链接</a>` : ''}
      </div>
    </div>`;
}

/* 本地兜底：服务端没给 groups 时（旧后端）自己按 query 分、按 url 去重 */
function groupHitsLocal(hits) {
  const m = new Map();
  hits.forEach(h => {
    const q = String(h.query || '').trim() || '(无检索问题)';
    if (!m.has(q)) m.set(q, { query: q, total: 0, uniq: 0, latest: 0, items: [], seen: {} });
    const g = m.get(q);
    g.total += 1;
    const key = String(h.url || '').trim() || ('claim:' + String(h.claim || '').slice(0, 80));
    if (g.seen[key]) return;
    g.seen[key] = 1;
    g.uniq += 1;
    g.items.push(h);
    g.latest = Math.max(g.latest, h.ts || 0);
  });
  return [...m.values()].sort((a, b) => b.latest - a.latest);
}

/* ★ R45：单组渲染（根组 / 子问题共用）。`sub=true` 时加缩进类。
   子问题组**不折叠内容**（它本来就是「挂在根问题下的一条」，
   内容跟在标题下面走 —— 用户要的是「看得见归类」，不是再套一层折叠）。 */
function wgHtml(g, sub) {
  const gsel = webSel.has('g:' + String(g.query));
  const items = g.items || [];
  const latest = Number(g.latest) || items.reduce((m, h) => Math.max(m, Number(h.ts) || 0), 0);
  const kinds = [...new Set(items.map(h => String(h.kind || '')).filter(Boolean))];
  const when = fmtTs(latest);
  const meta = [(when ? '最近检索 ' + when : ''), kinds.join(' / ')].filter(Boolean).join(' · ');
  const n = g.uniq != null ? g.uniq : items.length;
  const tot = g.total != null ? g.total : items.length;
  return `
    <div class="web-group${sub ? ' wg-sub' : ''}${webExpOn ? ' selmode' : ''}${gsel ? ' on' : ''}">
      ${webExpOn ? '' : `<button type="button" class="exp wg-exp" data-expexp="${esc(g.query)}"
              title="导出这一组检索结果">导出</button>`}
      <button type="button" class="wg-head" ${webExpOn ? `data-wgsel="${esc(g.query)}"` : 'data-wgtoggle'}>
        ${webExpOn ? '<span class="ck" aria-hidden="true"></span>' : ''}
        <svg class="wg-car" width="12" height="12" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M9 5l7 7-7 7" stroke="currentColor" stroke-width="2.2"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        ${sub ? '<span class="wg-submark" aria-hidden="true">└</span>' : ''}
        <span class="wg-q">${esc(g.query)}</span>
        <span class="wg-meta">${esc(meta)}</span>
        <span class="chip">${sub ? '' : '去重后 '}${n} / 共 ${tot} 条</span>
      </button>
      <div class="wg-body scroll">${items.map(h => hitHtml(h, false)).join('')}</div>
    </div>`;
}

function renderWeb() {
  const box = $('#web-list');
  if (!box) return;
  const q = ($('#web-q').value || '').trim().toLowerCase();
  const mode = ($('#web-mode') ? $('#web-mode').value : 'group');
  const flat = mode === 'flat';

  if (flat) {
    const hits = webHits.filter(h => webMatch(h, q));
    $('#web-count').textContent =
      `平铺 ${hits.length} 条（未去重） · 带联网读数的产物 ${webReadouts} 份`;
    box.innerHTML = hits.map(h => hitHtml(h, true)).join('')
      || '<div class="muted empty">没有匹配的命中条目。</div>';
    expBtnText('#web-export', webExpOn, webSel.size);
    return;
  }

  /* ★ R45：**按任务归类** —— 遍历 `webClusters` 这棵树（根 = 最初的问题，
     子 = 引擎派生的子问题），过滤条件对根与子**分别**生效：
     子问题只要自己命中就留下（哪怕根问题没命中关键词 —— 用户搜的往往是子问题的词）。 */
  const hit = (g) => (g.items || []).some(h => webMatch(h, q)
    || String(g.query || '').toLowerCase().includes(q));
  const tree = (webClusters && webClusters.length ? webClusters : clusterLocal(webGroups))
    .map(g => {
      const kids = (g.children || []).filter(hit);
      const self = hit(g);
      if (!self && !kids.length) return null;
      return Object.assign({}, g, { _kids: kids });
    }).filter(Boolean);

  const nRoot = tree.length;
  const nSub = tree.reduce((s, g) => s + g._kids.length, 0);
  const uniq = tree.reduce((s, g) =>
    s + (g.uniq != null ? g.uniq : (g.items || []).length)
    + g._kids.reduce((t, k) => t + (k.uniq != null ? k.uniq : (k.items || []).length), 0), 0);
  $('#web-count').textContent =
    `按任务归类 ${nRoot} 个任务 · 含 ${nSub} 个子问题 · 去重后 ${uniq} 条`
    + ` · 原始命中 ${webHits.length} 条 · 带联网读数的产物 ${webReadouts} 份`;

  box.innerHTML = tree.map(g => {
    const kids = g._kids;
    /* 根组本体的条目：把子问题的 query 从根组里摘掉不可能（它们本就分在不同组），
       这里只渲染根组自己的条目。 */
    return `
    <div class="web-cluster${kids.length ? ' has-sub' : ''}">
      ${wgHtml(g, false)}
      ${kids.length ? `<div class="wg-kids">${kids.map(k => wgHtml(k, true)).join('')}</div>` : ''}
    </div>`;
  }).join('')
    || (q ? '<div class="muted empty">没有匹配的问题 / 关键词。</div>'
          : '<div class="muted empty">还没有命中条目（引擎 v1.23.22 起才会把命中落盘）。</div>');
  expBtnText('#web-export', webExpOn, webSel.size);
}

async function loadWeb() {
  $('#web-list').innerHTML = '<div class="muted">读取中…</div>';
  try {
    const r = await api('/api/library/web');
    webHits = r.hits || [];
    resolveClusterItems(r.clusters, webHits);
    webGroups = (r.groups && r.groups.length) ? r.groups : groupHitsLocal(webHits);
    /* ★ R45：服务端给的**任务树**（同任务的子问题挂在最初的问题下）。
       老后端没有这个字段 ⇒ 前端自己用同一套判据现算（`clusterLocal`），
       「按任务归类」不因后端版本而降级。 */
    webClusters = (r.clusters && r.clusters.length)
      ? r.clusters
      : (r.groups && r.groups.length) ? clusterLocal(webGroups)
      : clusterLocal(groupHitsLocal(webHits));
    webReadouts = (r.items || []).length;
    renderWeb();
  } catch (e) {
    $('#web-list').innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`;
  }
}

/* ── Ctrl+Alt+A 全屏选区后直接截取选区并复制到剪贴板 ───────── */
let _shotBusy = false;
let _shotCleanup = null;

function _shotEl(tag, css, text) {
  const el = document.createElement(tag);
  el.style.cssText = css;
  if (text != null) el.textContent = text;
  return el;
}

function _shotToast(msg) {
  const el = _shotEl('div',
    'position:fixed;left:50%;bottom:44px;transform:translateX(-50%);z-index:21000;background:#1e2028;color:#eee;border:1px solid rgba(255,255,255,.18);border-radius:10px;padding:10px 16px;font-size:13px;box-shadow:0 10px 40px rgba(0,0,0,.45);',
    msg);
  document.body.appendChild(el);
  setTimeout(function () { try { el.remove(); } catch (_) {} }, 3200);
}

function _shotDownload(blob, name) {
  const u = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = u;
  a.download = name || 'screenshot.png';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(function () { URL.revokeObjectURL(u); }, 3000);
}

function _shotDataUrlBlob(dataUrl) {
  const parts = String(dataUrl || '').split(',');
  const m = /;base64/i.test(parts[0] || '');
  const raw = m ? atob(parts[1] || '') : decodeURIComponent(parts[1] || '');
  const arr = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) arr[i] = raw.charCodeAt(i);
  return new Blob([arr], { type: 'image/png' });
}

async function _shotCopyBlob(blob) {
  if (navigator.clipboard && window.ClipboardItem) {
    try {
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
      return true;
    } catch (_) {}
  }
  return false;
}

function _shotClose() {
  if (typeof _shotCleanup === 'function') {
    const fn = _shotCleanup;
    _shotCleanup = null;
    fn();
  }
  _shotBusy = false;
}

/* 全屏透明选区层：不先截图，直接在当前 App 画面上拖框；
   松开后只请求选区坐标，由服务端截取该屏幕区域。 */
function _shotLiveSelect() {
  const ov = _shotEl('div',
    'position:fixed;inset:0;z-index:20000;background:rgba(0,0,0,.04);cursor:crosshair;user-select:none;');
  ov.id = 'shot-overlay';
  document.body.appendChild(ov);
  const tip = _shotEl('div',
    'position:fixed;left:50%;top:22px;transform:translateX(-50%);z-index:20003;background:rgba(20,22,28,.92);color:#ddd;border:1px solid rgba(255,255,255,.16);border-radius:8px;padding:7px 14px;font-size:13px;pointer-events:none;',
    '拖拽选择屏幕区域 · 松开即截取并复制 · Esc 取消');
  document.body.appendChild(tip);
  const sel = _shotEl('div',
    'position:fixed;border:2px solid #6cf;background:rgba(80,180,255,.16);pointer-events:none;display:none;z-index:20002;');
  document.body.appendChild(sel);
  let sx = 0, sy = 0, dragging = false;
  function cleanup() {
    try { sel.remove(); } catch (_) {}
    try { tip.remove(); } catch (_) {}
    try { ov.remove(); } catch (_) {}
    _shotBusy = false;
  }
  _shotCleanup = cleanup;
  function onMove(e) {
    if (!dragging) return;
    const x1 = Math.min(sx, e.clientX), x2 = Math.max(sx, e.clientX);
    const y1 = Math.min(sy, e.clientY), y2 = Math.max(sy, e.clientY);
    sel.style.display = 'block';
    sel.style.left = x1 + 'px';
    sel.style.top = y1 + 'px';
    sel.style.width = (x2 - x1) + 'px';
    sel.style.height = (y2 - y1) + 'px';
  }
  async function onUp(e) {
    if (!dragging) return;
    dragging = false;
    window.removeEventListener('mousemove', onMove);
    window.removeEventListener('mouseup', onUp);
    const x1 = Math.max(0, Math.min(window.innerWidth, Math.min(sx, e.clientX)));
    const x2 = Math.max(0, Math.min(window.innerWidth, Math.max(sx, e.clientX)));
    const y1 = Math.max(0, Math.min(window.innerHeight, Math.min(sy, e.clientY)));
    const y2 = Math.max(0, Math.min(window.innerHeight, Math.max(sy, e.clientY)));
    const w = x2 - x1, h = y2 - y1;
    sel.remove();
    if (w < 8 || h < 8) {
      cleanup();
      _shotToast('选区太小，请重新按 Ctrl+Alt+A');
      return;
    }
    // 浏览器视口坐标 → 屏幕物理像素坐标
    const dpr = Number(window.devicePixelRatio) || 1;
    const chromeX = Math.max(0, ((window.outerWidth || window.innerWidth) - window.innerWidth) / 2);
    const chromeY = Math.max(0, (window.outerHeight || window.innerHeight) - window.innerHeight);
    const px = Math.round(((window.screenX || 0) + chromeX + x1) * dpr);
    const py = Math.round(((window.screenY || 0) + chromeY + y1) * dpr);
    const pw = Math.max(1, Math.round(w * dpr));
    const ph = Math.max(1, Math.round(h * dpr));
    cleanup();
    _shotBusy = true;
    _shotToast('正在截取选区…');
    try {
      const r = await api('/api/screenshot/region', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ x: px, y: py, w: pw, h: ph })
      });
      const blob = _shotDataUrlBlob(r.data_url);
      const ok = await _shotCopyBlob(blob);
      if (ok) {
        _shotToast('已复制到剪贴板 · ' + r.width + '×' + r.height);
      } else {
        _shotDownload(blob, 'screenshot_' + Date.now() + '.png');
        _shotToast('剪贴板不可用，已下载选区图片');
      }
    } catch (err) {
      _shotToast('选区截图失败：' + (err && err.message ? err.message : String(err)));
    } finally {
      _shotBusy = false;
    }
  }
  function onDown(e) {
    if (e.button !== 0) return;
    e.preventDefault();
    sx = e.clientX; sy = e.clientY; dragging = true;
    sel.style.display = 'block';
    sel.style.left = sx + 'px';
    sel.style.top = sy + 'px';
    sel.style.width = '0px';
    sel.style.height = '0px';
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  }
  ov.addEventListener('mousedown', onDown);
  ov.addEventListener('contextmenu', function (e) { e.preventDefault(); cleanup(); });
}

async function takeScreenshot() {
  if (_shotBusy) return;
  _shotBusy = true;
  _shotLiveSelect();
}

async function loadFacets() {
  try {
    const f = await api('/api/outputs/facets');
    const fill = (sel, list, label) => {
      const el = $(sel);
      el.innerHTML = `<option value="">${label}：全部</option>` +
        (list || []).map(o => `<option value="${esc(o.value)}">${esc(o.value)} (${o.count})</option>`).join('');
    };
    fill('#lib-decid', f.decidability, '可判定性');
    fill('#lib-orient', f.orientation, '取向');
  } catch (_) { /* 忽略 */ }
}

async function renderReadout(name) {
  try {
    const r = await api('/api/outputs/' + encodeURIComponent(name) + '/readout');
    const d = (r && r.readout) || {};
    const cats = d.categories || [];
    if (!cats.length) return '';
    const cards = cats.map(c => {
      const rows = (c.items || []).map(it =>
        '<div data-readout-row="1" style="display:flex;gap:8px;border-bottom:1px solid #eee;padding:3px 0">'
        + '<span style="color:#666;min-width:120px">' + esc(it.label) + '</span>'
        + '<span style="flex:1;white-space:pre-wrap">' + esc(it.value) + '</span>'
        + '<span style="color:#aaa;font-size:11px">' + esc(it.source) + '</span></div>').join('');
      return '<div data-readout-card="1" style="border:1px solid #ddd;border-radius:6px;padding:8px;min-width:280px;flex:1">'
        + '<div style="font-weight:600;margin-bottom:4px">' + esc(c.title) + '</div>'
        + '<div style="font-size:11px;color:#999;margin-bottom:4px">来源：' + esc(c.source) + '</div>'
        + rows + '</div>';
    }).join('');
    return '<details style="margin:8px 0 14px"><summary style="cursor:pointer;font-weight:600">'
      + '📊 统一读数台 · ' + esc(cats.length) + ' 类（可追溯投影，不是道本身）</summary>'
      + '<div style="margin-top:8px"><input type="text" class="readout-filter" placeholder="筛选读数 / 来源…" style="width:100%;padding:5px"></div>'
      + '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:8px">' + cards + '</div>'
      + '<div style="margin-top:8px"><button type="button" class="readout-dl" data-name="'
      + esc(name) + '" style="cursor:pointer">下载读数 JSON</button> '
      + '<button type="button" class="readout-shot" style="cursor:pointer">记录当前画面</button>'
      + '<span class="readout-shot-result" style="margin-left:8px;color:#666;font-size:12px"></span></div>'
      + '<div style="color:#999;font-size:11px;margin-top:6px">' + esc(d.note || '') + '</div></details>';
  } catch (_) { return ''; }
}

document.addEventListener('click', async function (e) {
  const b = e.target && e.target.closest ? e.target.closest('.readout-dl') : null;
  if (!b) return;
  const name = b.getAttribute('data-name') || '';
  if (!name) return;
  try {
    const r = await api('/api/outputs/' + encodeURIComponent(name) + '/readout');
    const blob = new Blob([JSON.stringify(r, null, 2)], { type: 'application/json;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name.replace(/\.[^.]+$/, '') + '.readout.json';
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  } catch (err) { alert('读数下载失败：' + (err && err.message ? err.message : err)); }
});

document.addEventListener('input', function (e) {
  const inp = e.target && e.target.classList && e.target.classList.contains('readout-filter') ? e.target : null;
  if (!inp) return;
  const root = inp.closest('details');
  if (!root) return;
  const q = String(inp.value || '').trim().toLowerCase();
  root.querySelectorAll('[data-readout-card]').forEach(function (card) {
    let any = false;
    card.querySelectorAll('[data-readout-row]').forEach(function (row) {
      const hit = !q || String(row.textContent || '').toLowerCase().indexOf(q) >= 0;
      row.style.display = hit ? '' : 'none';
      if (hit) any = true;
    });
    card.style.display = any ? '' : 'none';
  });
});

document.addEventListener('click', async function (e) {
  const b = e.target && e.target.closest ? e.target.closest('.readout-shot') : null;
  if (!b) return;
  const box = b.parentElement ? b.parentElement.querySelector('.readout-shot-result') : null;
  if (box) box.textContent = '截图中…';
  try {
    const r = await api('/api/screenshot', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ save: true }) });
    if (box) box.textContent = r && r.ok ? ('已保存：' + (r.path || r.filename || '')) : ('失败：' + ((r && r.error) || '未知'));
  } catch (err) { if (box) box.textContent = '截图失败：' + (err && err.message ? err.message : err); }
});

async function renderPackedCard(name) {
  try {
    const r = await api('/api/outputs/' + encodeURIComponent(name) + '/packed');
    const d = (r && r.packed) || {};
    const pl = d.process_ledger || {};
    if (!pl.layers && !(d.answer_hierarchy && Object.keys(d.answer_hierarchy).length)) return '';
    const soul = pl.soul || {};
    const rows = Object.entries(pl.layers).map(([k, v]) =>
      '<tr><td>' + esc(k) + '</td><td>' + esc(v.rounds || 0) + '</td>'
      + '<td>' + (v.standard_ok ? '✅' : '⚠') + '</td>'
      + '<td>' + (v.fact_ok ? '✅' : '⚠') + '</td>'
      + '<td>' + esc((v.deps || []).join('、')) + '</td></tr>').join('');
    const aud = d.decidability_audit || {};
    const rec = d.recall || {};
    const _ls = d.layer_scheduler || {};
    const _lg = _ls.goal || {};
    const _tr = (_lg.traversed || []).join('→') || '—';
    const _ex = (_ls.executed_layers || []).join('→') || '—';
    const _add = (_ls.trace || []).filter(x => x && x.action === 'add').map(x => x.layer);
    const _notRun = _add.filter(x => !( _ls.executed_layers || []).includes(x));
    const _jumps = (_ls.trace || []).filter(x => x && x.action === 'jump_policy')
      .map(x => (x.from || '?') + '→' + (x.to || '?'));
    const _entryJumps = (_ls.trace || []).filter(x => x && x.action === 'jump_entry_variant')
      .map(x => (x.from || '?') + '⇄' + (x.to || '?'));
    const _frames = (_ls.trace || []).filter(x => x && (x.action === 'policy_frame_push'
      || x.action === 'policy_frame_return'));
    const _maxDepth = _frames.reduce((m, x) => Math.max(m, Number(x.depth) || 0), 0);
    const _readout = await renderReadout(name);
    const _ah = d.answer_hierarchy || {};
    let _ahHtml = '';
    if (_ah && _ah.schema) {
      let _rows = '';
      Object.keys(_ah.sublayers || {}).forEach(function (k) {
        const x = _ah.sublayers[k] || {};
        _rows += '<tr><td>' + esc(k) + '</td><td>' + esc(String(x.status || '-')) + '</td><td>'
          + esc(String((x.answer || '').length)) + '</td><td>'
          + esc(JSON.stringify(x.counts || {})) + '</td></tr>';
      });
      const _ra = _ah.route_answer || {};
      const _ca = _ah.convergence_answer || {};
      const _sa = _ah.stop_answer || {};
      let _trace = (_ah.trace || []).slice(0, 20).map(function (x) {
        return '<li>#' + esc(String(x.seq || '')) + ' [' + esc(String(x.layer || 'route'))
          + '] ' + esc(String(x.action || '')) + (x.why ? (' — ' + esc(String(x.why))) : '') + '</li>';
      }).join('');
      _ahHtml = '<div class="muted" style="margin:10px 0 16px"><b>分层答案 / 过程轨迹</b>'
        + '　来源 answer_hierarchy　事件 ' + esc(String(_ah.trace_n || 0)) + ' 条'
        + '<table style="width:100%;margin-top:6px;border-collapse:collapse">'
        + '<thead><tr><th>子层</th><th>状态</th><th>快照字数</th><th>计数</th></tr></thead><tbody>'
        + _rows + '</tbody></table>'
        + '<div style="margin-top:6px">路线答案：' + esc(String(_ra.status || '-')) + '　route='
        + esc(String(_ra.route || '-')) + '　source=' + esc(String(_ra.answer_source || '-')) + '</div>'
        + (Object.keys(_ca).length ? ('<div>收敛答案：' + esc(String(_ca.status || '-')) + '　ready=' + esc(String(_ca.answer_ready)) + '</div>') : '')
        + (Object.keys(_sa).length ? ('<div>停止答案：' + esc(String(_sa.status || '-')) + '　source=' + esc(String(_sa.answer_source || '-')) + '</div>') : '')
        + (_trace ? ('<ul style="margin:6px 0 0 18px">' + _trace + '</ul>') : '')
        + '</div>';
    }
    const _route = _ls.entry_policy
      ? ('<div class="muted" style="margin:6px 0 10px"><b>层调度（实际）</b>　'
         + esc(_ls.entry_policy) + ' ' + esc(_lg.start || '?') + '→' + esc(_lg.end || '?')
         + '　traversed <b>' + esc(_tr) + '</b>'
         + '　executed ' + esc(_ex)
         + '　reached_end=' + esc(String(_lg.reached_end))
         + (_notRun.length ? '　已申请未执行 ' + esc(_notRun.join('、')) : '')
         + (_jumps.length ? '　policy 跳转 ' + esc(_jumps.join('；')) : '')
         + (_entryJumps.length ? '　dialectic 入口切换 ' + esc(_entryJumps.join('；')) : '')
         + (_ls.dialectic_entry ? '　dialectic 入口=' + esc(_ls.dialectic_entry) : '')
         + (_frames.length ? '　帧 push/return=' + esc(_frames.length) + '/最大深度=' + esc(_maxDepth) : '')
         + '</div>')
      : '';
    return '<div class="muted" style="margin:10px 0 16px">'
      + '<b>Meta-DGTF 过程账本</b>　'
      + '四层标准：' + (pl.standard_all ? '✅' : '⚠') + '　'
      + '外部来源：官方 ' + esc(soul.external_official || 0)
      + ' / 参考 ' + esc(soul.external_reference || 0) + '　'
      + '侧面 ' + esc(JSON.stringify(soul.facets || {})) + '　'
      + '历史回声 ' + esc((soul.recall || {}).n || 0) + '　'
      + '研究审计：' + esc(aud.status || '未测') + '/bad=' + esc(aud.bad || 0)
      + _route
      + _readout
      + '<table style="width:100%;margin-top:8px;border-collapse:collapse">'
      + '<thead><tr><th>层</th><th>圈</th><th>标准</th><th>事实</th><th>依赖</th></tr></thead>'
      + '<tbody>' + rows + '</tbody></table>'
      + '<div style="margin-top:6px">历史回声：' + esc((rec.hits || []).map(h => h.run_id + '：' + h.answer).join('；') || '—') + '</div>'
      + '</div>' + _ahHtml;
  } catch (_) { return ''; }
}

async function openDetail(name) {
  $('#detail').classList.remove('hidden');
  $('#detail-title').textContent = name;
  const _it = _libItems.find(x => String(x.name) === String(name));
  const _when = _it
    ? (fmtTs(_it.time) || fmtTs(_it.mtime)) : fmtFileStamp(name);
  setDetailMeta(_when ? ('产物时间 ' + _when) : '');
  $('#detail-body').innerHTML = '<div class="muted">加载中…</div>';
  try {
    const { body } = await api('/api/outputs/' + encodeURIComponent(name));
    /* ★ R22：**日志产物**用与「运行日志页」完全同一套（过滤留痕/全文框 + 语义排版）渲染
       —— 这样「入产物的日志文件内容」与日志页显示的一致。json 按原文展示。 */
    const isLog = /\.run\.log$/.test(name);
    const isJson = /\.json$/.test(name);
    if (isLog) {
      const lanes = buildArchiveLanes(body, { created_at: null });
      const parts = [];
      LANE_NAMES.forEach(n => {
        const raw = (lanes.text && lanes.text[n]) || '';
        const lines = raw.split('\n').map(l => l.replace(/\s+$/, '')).filter(l => l.trim());
        if (!lines.length) return;
        const st = (lanes.stats && lanes.stats[n]) || {};
        parts.push('<div class="rl-lane">'
          + `<div class="rl-lane-head">${hlNums(`${n}层 · 共 ${st.round || 1} 圈 · ${(st.tokens || 0).toLocaleString()} tokens`)}</div>`
          + renderLogBody(lines, rlSuspNames(lines)) + '</div>');
      });
      $('#detail-body').innerHTML = parts.length
        ? '<div class="runlog-body">' + parts.join('') + '</div>'
        : '<pre>' + esc(body.slice(0, 200000)) + '</pre>';
      return;
    }
    if (isJson) {
      $('#detail-body').innerHTML = '<pre>' + esc(body.slice(0, 300000)) + '</pre>';
      return;
    }
    const _card = /\.md$/.test(name) ? await renderPackedCard(name) : '';
    $('#detail-body').innerHTML = _card + linkifyFileBlocks(renderMd(body));
  } catch (e) { $('#detail-body').innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`; }
}

async function openArchive(name) {
  $('#detail').classList.remove('hidden');
  $('#detail-title').textContent = name;
  const _it = _libItems.find(x => String(x.name) === String(name));
  const _when = _it ? fmtTs(_it.mtime) : fmtFileStamp(name);
  setDetailMeta(_when ? ('文件时间 ' + _when) : '');
  $('#detail-body').innerHTML = '<div class="muted">加载中…</div>';
  try {
    const { body } = await api('/api/archive/' + encodeURIComponent(name));
    /* ★ R40：JSON 走**美化**（原来 3000+ 行挤成一行，等于打不开）——
       解析得动就 `stringify(…, 2)`；解析不动（截断/非 JSON）就按原文。 */
    let text = body;
    if (/\.json$/.test(name)) {
      try { text = JSON.stringify(JSON.parse(body), null, 2); } catch (_) { /* 原文 */ }
    }
    const MAX = 300000;                 // 超大文件只给头部，避免页面卡死
    const clip = text.length > MAX;
    const head = clip ? text.slice(0, MAX) : text;
    $('#detail-body').innerHTML =
      (clip ? `<p class="muted">（文件较大，仅显示前 ${Math.round(MAX / 1024)} KB；完整内容见 outputs/${esc(name)}）</p>` : '')
      + '<pre>' + esc(head) + '</pre>';
  } catch (e) {
    /* ★ R40：`<stamp>.packed.json` 只有**真跑**才有（mock / 早期产物没有）⇒
       缺了就回落到老的那份 `<stamp>.run.json`，而不是给用户一句「出错」。 */
    if (/\.packed\.json$/.test(name)) {
      return openArchive(name.replace(/\.packed\.json$/, '.run.json'));
    }
    $('#detail-body').innerHTML = `<div class="muted">出错：${esc(e.message)}</div>`;
  }
}

/* ★ R40：产物 md 的「附录 · 全量字段」里，引擎把 packed 文件名**整块**放进一个代码框：
       ```text
       20261012_121240_….packed.json
       ```
   那不是代码，是**指路牌** —— 用户要求「点它可以直接打开」。只在
   「整块就是一个已知后缀的文件名」时生效（不碰正文里出现的文件名，避免误伤）。 */
const FILE_BLOCK_RE = /^[\w\u4e00-\u9fa5（）()·.\-]{4,120}\.(?:packed\.json|run\.json|run\.log|md)$/;
function linkifyFileBlocks(html) {
  return String(html).replace(/<pre>([\s\S]*?)<\/pre>/g, (m, inner) => {
    const name = inner.trim();
    if (!name || name.indexOf('\n') >= 0 || !FILE_BLOCK_RE.test(name)) return m;
    return '<pre class="file-block"><a href="#" data-archive="' + name + '">' + name + '</a></pre>';
  });
}

/* ── 极简 Markdown 渲染（离线，无外部库）────────────────────────── */
function renderMd(src) {
  const lines = esc(src).split('\n');
  const out = [];
  let inCode = false, listOpen = false;
  const closeList = () => { if (listOpen) { out.push('</ul>'); listOpen = false; } };
  for (let raw of lines) {
    if (/^```/.test(raw)) {
      if (inCode) { out.push('</pre>'); inCode = false; }
      else { closeList(); out.push('<pre>'); inCode = true; }
      continue;
    }
    if (inCode) { out.push(raw); continue; }
    const line = raw
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/`([^`]+)`/g, '<code>$1</code>');
    let m;
    if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
      closeList(); const lv = m[1].length; out.push(`<h${lv}>${m[2]}</h${lv}>`); continue;
    }
    if (/^(---|\*\*\*)\s*$/.test(line)) { closeList(); out.push('<hr>'); continue; }
    if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
      if (!listOpen) { out.push('<ul>'); listOpen = true; }
      out.push(`<li>${m[1]}</li>`); continue;
    }
    if ((m = line.match(/^>\s?(.*)$/))) { closeList(); out.push(`<blockquote>${m[1]}</blockquote>`); continue; }
    if (!line.trim()) { closeList(); out.push(''); continue; }
    closeList(); out.push(`<p>${line}</p>`);
  }
  closeList();
  if (inCode) out.push('</pre>');
  return out.join('\n');
}

function renderAgentMarkdown(src) {
  const lines = String(src || '').split('\n');
  const out = [];
  let buf = [];
  let inCode = false;
  const fence = String.fromCharCode(96, 96, 96);
  function flush() {
    if (buf.length) { out.push(renderMd(buf.join('\n'))); buf = []; }
  }
  function cells(line) {
    return line.trim().replace(/^\||\|$/g, '').split('|').map(function (x) {
      return esc(x.trim());
    });
  }
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const tr = line.trim();
    if (tr.indexOf(fence) === 0) { inCode = !inCode; buf.push(line); continue; }
    if (!inCode && tr.startsWith('|') && i + 1 < lines.length
        && /^\s*\|?[\s:|-]+\|?\s*$/.test(lines[i + 1])
        && lines[i + 1].indexOf('-') >= 0) {
      flush();
      out.push('<table><thead><tr>'
        + cells(lines[i]).map(function (x) { return '<th>' + x + '</th>'; }).join('')
        + '</tr></thead><tbody>');
      i += 2;
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        out.push('<tr>'
          + cells(lines[i]).map(function (x) { return '<td>' + x + '</td>'; }).join('')
          + '</tr>');
        i++;
      }
      i--;
      out.push('</tbody></table>');
      continue;
    }
    buf.push(line);
  }
  flush();
  return out.join('\n');
}

/* ── 配置与初始化 ───────────────────────────────────────────────── */
let lastEnv = {config: null, health: null, llm: null, guard: null};
let lastActivity = {};
let _appActivityUntil = 0;
function pulseAppActivity(ms) {
  _appActivityUntil = Math.max(_appActivityUntil, Date.now() + (Number(ms) || 2500));
  applyEnvActivity();
}
function _isEnvActive(key) {
  return !!(lastActivity[key] || (key === 'app' && Date.now() < _appActivityUntil));
}

function envKeyOf(label) {
  const m = {'应用':'app', '引擎':'engine', '模型':'model', '联网':'web',
             '本地 LLM':'local_llm', 'Agent':'agent', '产物':'products'};
  return m[String(label || '')] || '';
}

let _envFastBusy = false;

let _envLlmSeq = 0;

function renderEnvInfo(c, h, l, g) {
  if (!c) return;
  const k = c.creds || {};
  const checks = (h && h.checks) || {};
  const backs = (l && l.backends) || [];
  const nBack = backs.filter(b => b.ok).length;
  const localOk = !!(l && (l.watchdog_ok || nBack > 0));
  const dshOk = !!checks.dsh_headless;
  const guardOn = !!(g && g.thread_running);
  const agentOk = !!dshOk;  // Agent 就绪取决于 DSH 可用；守护开关只影响自治巡检
  const agentText = dshOk
    ? ('Super Agent 守护' + (guardOn ? ' 运行中' : ' 关闭'))
    : '未就绪';
  const appVer = (h && h.app && h.app.version) ? String(h.app.version) : '';
  const engineOk = !!(c.engine && (h.ok !== false) && checks.engine_file !== false);
  const env = $('#env-info');
  if (!env) return;
  /* 原貌：灯 + 标签 + 数值；按北斗七星（天枢→摇光）排成一条斜向星链。 */
  const ORDER = [
    { star: '天枢', label: '应用', value: 'v' + esc(appVer || '—'), short: 'v' + (appVer || '—'), ok: !!appVer,
      meaning: '斗口主星、指极星；应用是系统入口与核心' },
    { star: '天璇', label: '引擎', value: esc(c.engine || '—'), short: 'V2.2.3', ok: engineOk,
      meaning: '与天枢共同指北；引擎是驱动系统运转的枢纽' },
    { star: '天玑', label: '模型', value: 'DeepSeek-Flash', short: 'Flash', ok: !!k.api_key,
      meaning: '古“璇玑”用于观测推演；模型是智能核心' },
    { star: '天权', label: '联网', value: 'DeepSeek官方', short: '官方', ok: !!(k.web_search || k.api_key),
      meaning: '斗魁最暗，外部联网是可选能力' },
    { star: '玉衡', label: '本地 LLM', value: '默认Qwen0.5B', short: 'Qwen0.5B', ok: localOk,
      meaning: '斗柄最亮；代表本地可用的近端能力' },
    { star: '开阳', label: 'Agent', value: esc(agentText.replace(/ /g, '')), short: dshOk ? (guardOn ? '守护中' : '就绪') : '未就绪', ok: agentOk,
      meaning: '开阳为双星/辅星系统；对应 Agent 协作' },
    { star: '摇光', label: '产物', value: esc((c.outputs && c.outputs.count != null ? c.outputs.count : '—') + '份'
      + (c.outputs && c.outputs.total_mb != null ? c.outputs.total_mb : '—') + 'MB'), short: (c.outputs && c.outputs.count != null ? String(c.outputs.count) : '—') + '/' + (c.outputs && c.outputs.total_mb != null ? String(c.outputs.total_mb) : '—') + 'M', ok: !!(c.outputs && c.outputs.count > 0),
      meaning: '斗柄末端；对应最终产物' }
  ];
  /* 上下压缩约 8%，连线仍连灯心 */
  const layout = [
    { left: -6, top: 93 },
    { left: 26, top: 123 },
    { left: 68, top: 108 },
    { left: 75, top: 68 },
    { left: 103, top: 42 },
    { left: 122, top: 15 },
    { left: 171, top: -10 }
  ];
  const pairs = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6]];
  const svg = '<svg class="bd-lines" viewBox="0 0 230 140" preserveAspectRatio="none" aria-hidden="true">'
    + pairs.map(([a, b]) => '<line x1="' + (layout[a].left + 4.5) + '" y1="' + (layout[a].top + 8)
        + '" x2="' + (layout[b].left + 4.5) + '" y2="' + (layout[b].top + 8) + '"></line>').join('')
    + '</svg>';
  const rows = ORDER.map((it, i) => {
    const gy = layout[i];
    const mirror = (i === 6);   // 产物镜像到灯左侧
    const pos = mirror
      ? ('right:' + (221 - gy.left) + 'px;top:' + gy.top + 'px')
      : ('left:' + gy.left + 'px;top:' + gy.top + 'px');
    const akey = envKeyOf(it.label);
    return '<div class="bd-row' + (mirror ? ' mirror-left' : '') + '" data-env-key="' + akey + '" style="' + pos + '">'
      + '<span class="dot ' + (it.ok ? 'ok' : 'no') + (_isEnvActive(akey) ? ' active' : '') + '" title="' + esc(it.star + ' ↔ ' + it.label + '：' + it.meaning + '｜当前 ' + it.value) + '"></span>'
      + '<span class="env-k' + (i === 1 ? ' val-down lab-right2 eng-right2' : '') + (i === 6 ? ' lab-left5 mv-up2' : (i === 3 ? ' lab-right2down2 net-right2' : (i === 4 || i === 5 ? ' lab-right2down2 mv-down4' : (i === 2 ? ' lab-right2down2' : '')))) + '">' + esc(it.label) + '</span>'
      + '<span class="env-v' + (i === 1 ? ' val-down' : (i === 6 ? ' mv-up2' : (i === 3 ? ' val-down2 net-right2' : ((i === 4 || i === 5) ? ' val-down2 mv-down4' : (i === 2 ? ' val-down2' : ''))))) + '">' + it.value + '</span></div>';
  }).join('');
  env.innerHTML = '<div class="env-beidou">' + svg + rows + '</div>';
}

function applyEnvActivity() {
  document.querySelectorAll('#env-info .bd-row[data-env-key]').forEach(function (row) {
    const k = row.getAttribute('data-env-key') || '';
    const dot = row.querySelector('.dot');
    if (dot) dot.classList.toggle('active', _isEnvActive(k));
  });
}

let _activityBusy = false;
async function loadActivity() {
  if (_activityBusy || document.visibilityState === 'hidden') return;
  _activityBusy = true;
  try {
    const r = await api('/api/status/activity');
    lastActivity = (r && r.flags) || {};
    applyEnvActivity();
  } catch (_) {
  } finally {
    _activityBusy = false;
  }
}

async function loadConfig() {
  // 首屏先画骨架，不等慢接口。
  if (!lastEnv.config) {
    renderEnvInfo({engine: '读取中…', creds: {}, outputs: {}},
                  {app: {version: ''}, checks: {}}, {}, {});
  }
  try {
    // 单一轻量聚合接口；不再并发等 config/health/llm/guard。
    const st = await api('/api/status/sidebar');
    const c = (st && st.config) || {};
    const h = (st && st.health) || {};
    const g = (st && st.guard) || {};
    lastEnv = {config: c, health: h, llm: (st && st.llm) || {}, guard: g};
    renderEnvInfo(c, h, lastEnv.llm, g);
    applyEnvActivity();
    const k = c.creds || {};
    /* ★ 2026-11-18：演练模式已移除，不再从 mock_default 回填勾选（也没有勾选框了）。 */
    $('#cost-warn').textContent = k.api_key
      ? '' : '⚠ .env 里没有 Super_Agent_API_KEY，真实运行会失败；请先配置 API Key。';
    // 本地 LLM 适配器状态较慢，异步补齐，不阻塞首屏星链。
    const _seq = (_envLlmSeq = (_envLlmSeq || 0) + 1);
    api('/api/schedule/llm/status').then(function (l) {
      if (_seq !== _envLlmSeq) return;
      lastEnv.llm = Object.assign({}, lastEnv.llm || {}, l || {});
      renderEnvInfo(lastEnv.config, lastEnv.health || {}, lastEnv.llm, lastEnv.guard || {});
      applyEnvActivity();
    }).catch(function () {});
  } catch (e) {
    $('#env-info').textContent = '无法读取配置：' + e.message;
  }
}

/* 侧边栏环境信息：4s 轻量刷新（单一聚合接口，不重置用户改过的配置值）。 */
async function refreshEnvInfoFast() {
  if (_envFastBusy || document.visibilityState === 'hidden') return;
  _envFastBusy = true;
  try {
    const st = await api('/api/status/sidebar');
    const c = (st && st.config) || {};
    const h = (st && st.health) || {};
    const g = (st && st.guard) || {};
    lastEnv.config = c;
    lastEnv.health = h;
    lastEnv.guard = g;
    lastEnv.llm = (st && st.llm) || lastEnv.llm || {};
    renderEnvInfo(c, h, lastEnv.llm, g);
    applyEnvActivity();
  } catch (_) {
    /* 静默失败：保留上一轮读数，不把侧栏刷成错误 */
  } finally {
    _envFastBusy = false;
  }
}

async function refreshOutputsStat() { await loadConfig(); await loadDash(); }

async function loadExistingTasks() {
  try {
    const { tasks } = await api('/api/tasks');
    tasks.forEach(t => {
      taskData[t.id] = t;
      const running = t.status === 'running' || t.status === 'queued';
      polls[t.id] = { offset: 0, final: !running };
      if (running) {
        pollTask(t.id);
      } else {
        // 已完成任务：拉折叠版整段
        api(`/api/tasks/${t.id}/log?offset=0&mode=filtered`).then(lg => {
          if (!lg) return;
          const el = $('#log-' + t.id);
          if (el) el.textContent = lg.text || '';
          polls[t.id].offset = lg.offset || 0;
          polls[t.id].hidden = lg.hidden || 0;
          renderTasks();
        }).catch(() => {});
      }
    });
    if (tasks.length) renderTasks();
  } catch (_) { /* 忽略 */ }
}

/* ── 搜索对话产物（左上角放大镜）─────────────────────────────────
   搜的就是历史产物（标题 + 头部元数据 + 正文），复用 /api/outputs。 */
let searchTimer = null;

function openSearch() {
  const ov = $('#search-overlay');
  if (!ov) return;
  ov.classList.remove('hidden');
  const inp = $('#search-input');
  if (inp) { inp.value = ''; inp.focus(); }
  runSearch('');                       // 空查询 → 先列最近若干份，给个底
}
function closeSearch() {
  const ov = $('#search-overlay');
  if (ov) ov.classList.add('hidden');
}

function renderSearchResults(items) {
  const box = $('#search-results');
  if (!box) return;
  box.innerHTML = items.map(r => {
    const m = r.meta || {};
    const when = fmtTs(r.time) || fmtTs(r.mtime);
    /* ★ R34：**时间 / 大小挪到标题行右侧**；别的 chips 没有了就整条只占一行 */
    const chips = (chipDecid(m['可判定性']) + ' ' + chip(m['取向'])).trim();
    return `<div class="item" data-name="${esc(r.name)}">
      <div class="t"><span class="t-t">${esc(r.title)} ${chipState(r)}</span>
        <span class="t-r"><span class="num">产物 ${esc(when || '时间未知')}</span>
          <span class="num">${(r.size / 1024).toFixed(0)} KB</span></span></div>
      ${chips ? `<div class="m">${chips}</div>` : ''}
      ${r.snippet ? `<div class="snip">${esc(r.snippet.slice(0, 160))}</div>` : ''}
    </div>`;
  }).join('') || '<div class="muted empty">没有匹配的产物。</div>';
}

async function runSearch(q) {
  const box = $('#search-results');
  if (!box) return;
  box.innerHTML = '<div class="muted empty">检索中…</div>';
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  params.set('body', '1');            // 正文也搜 —— 产物的内容主要在正文里
  try {
    const { items } = await api('/api/outputs?' + params.toString());
    renderSearchResults((items || []).slice(0, 40));
  } catch (e) {
    box.innerHTML = `<div class="muted empty">出错：${esc(e.message)}</div>`;
  }
}

/* ── 开启新对话：清掉当前显示、回到首屏 ─────────────────────────────
   **只清前端显示**，服务端任务不删 —— 它仍在抽屉「最近跑过」和产物库里。 */
/* ── 历史对话：会话列表 + 逐个还原 ────────────────────────────────
   `GET /api/chats` = 内存任务（有实时日志）+ `outputs/*.run.json` 归档（重启后仍在）。
   点一条 → live 的继续跟随实时；归档的读它**当时那份 .run.log** 原文再按同一套规则渲染。 */
async function loadChats() {
  const box = $('#chats-list');
  if (box) box.innerHTML = '<div class="muted empty">读取中…</div>';
  try {
    const r = await api('/api/chats');
    renderChats(r.chats || []);
  } catch (e) {
    if (box) box.innerHTML = `<div class="muted empty">出错：${esc(e.message)}</div>`;
  }
}

function renderChats(items) {
  _chats = items;
  const box = $('#chats-list');
  if (!box) return;
  const c = $('#chats-count');
  if (c) c.textContent = `共 ${items.length} 次会话`;
  if (!items.length) { box.innerHTML = '<div class="muted empty">还没有会话。</div>'; return; }
  box.innerHTML = items.map((it, i) => {
    const t = it.created_at
      ? new Date(it.created_at * 1000).toLocaleString('zh-CN', { hour12: false })
      : '';
    const st = it.status || 'queued';
    /* ★ `interrupted`（服务崩溃/被强杀后回填的中断任务）单列一档 —— 它既不是
       「失败」（引擎没报错、进程可能压根没退出），也不是「已终止」（用户没点终止）。 */
    const cls = st === 'running' || st === 'queued' ? 'running'
              : (st === 'interrupted' ? 'interrupted'
              : (st === 'error' ? 'error' : (st === 'cancelled' ? 'cancelled' : 'done')));
    /* ★ [V2.2.56] 历史卡片：预期 vs 实测（只读标签，无新按钮） */
    const _qe = (it.quality_expected != null)
      ? Math.round(Number(it.quality_expected) * 100) : null;
    const _qac = (it.quality_actual && typeof it.quality_actual === 'object')
      ? it.quality_actual : {};
    const _qp = [];
    if (_qe != null) _qp.push('预期 ' + _qe + '%');
    if (_qac.answer_quality) _qp.push('实测 ' + _qac.answer_quality);
    const _qt = _qp.length
      ? '<span class="tag" title="' + esc(_qp.join(' · ')) + '">'
        + esc(_qp.join(' · ')) + '</span>' : '';
    const why = (it.error && (st === 'interrupted' || st === 'error'))
      ? `<span class="why" title="${esc(it.error)}">${esc(it.error)}</span>` : '';
    /* ★ R34：日期并到**标题行右侧**，整条更矮 */
    return `<div class="hist" data-chat="${i}">
      <div class="q"><span class="q-t">${esc(it.question || '(无题)')}</span>
        ${t ? `<span class="q-r">${esc(t)}</span>` : ''}</div>
      <div class="m">
        <span class="st ${cls}">${esc(ST_TXT[st] || st)}</span>
        ${it.live ? '' : '<span class="tag">归档</span>'}
        ${it.partial ? '<span class="tag">部分</span>' : ''}
        ${it.mock ? '<span class="tag">演练</span>' : ''}
        ${_qt}${why}
      </div>
    </div>`;
  }).join('');
}

async function openChat(c) {
  if (!c) return;
  if (c.live) {
    if (!taskData[c.id]) {
      try { taskData[c.id] = await api('/api/tasks/' + encodeURIComponent(c.id)); } catch (_) {}
    }
    chatMode = 'live'; archivedTask = null; activeChat = c.id; followLatest = false;
    logFollow = true;
    lanes.tid = null; lanes.text = {}; lanes.stats = {}; lanes.meta = {};
  } else {
    let raw = '';
    try {
      const r = await api('/api/archive/' + encodeURIComponent(c.archive_log || ''));
      raw = r.body || '';
    } catch (_) { raw = ''; }
    chatMode = 'archive'; activeChat = null; followLatest = false;
    archivedTask = { id: c.id, question: c.question, status: c.status,
                     quality_expected: c.quality_expected,
                     quality_actual: c.quality_actual,
                     created_at: c.created_at, started_at: c.started_at,
                     ended_at: c.ended_at,
                     output_name: c.output_name, mock: c.mock,
                     error: c.error, duration_sec: c.duration_sec };
    archiveLanes = buildArchiveLanes(raw, archivedTask);
  }
  const q = $('#question');
  if (q && c.question) { q.value = c.question; q.style.height = ''; }
  sheetFromDrawer = false;      // 选了会话就直接进会话 —— 别把抽屉弹回来挡日志
  closeSheet();                 // 面板收掉（R27：面板是「本页内容」，关掉即回主视图）
  closeDrawer();
  renderTasks();
  renderMeta();
  if (c.live) pollLanes();
}


window.__saPreferMain = false;
window.__childSaSession = window.__childSaSession || "";

function govRowHtml(x) {
  const r = x.r || {};
  const t = new Date((Number(r.ts) || 0) * 1000);
  const ts = isNaN(t.getTime()) ? "-" : t.toLocaleString();
  const task = String(r.task || "（无任务摘要）");
  if (x.kind === "learn") {
    const _ans = String(r.answer_preview || "");
    return '<div class="gov-row learn" title="点击查看答案预览"><span class="gov-time">'
      + esc(ts) + '</span>'
      + '<div class="gov-main"><div class="gov-line">学习：' + esc(task) + '</div>'
      + '<div class="gov-sub">质量 ' + esc(String(r.quality || 0))
      + ' · ' + (r.blocked ? "门控未通过" : "门控通过")
      + (r.gates_verdict ? (' · verdict ' + esc(String(r.gates_verdict))) : '')
      + ' · ' + (r.remembered ? "已写入记忆" : "未写入记忆")
      + (r.retry_queued ? ' · 已自动重试' : '') + '</div>'
      + (_ans ? ('<div class="gov-answer" hidden>答：' + esc(_ans) + '</div>') : '')
      + '</div></div>';
  }
  return '<div class="gov-row"><span class="gov-time">' + esc(ts) + '</span>'
    + '<div class="gov-main"><div class="gov-line">' + esc(task) + '</div>'
    + '<div class="gov-sub">' + esc(String(r.route || "未分类"))
    + ' · 记忆' + esc(String(r.memory_hits || 0))
    + ' · ' + esc(String(r.prompt_chars || 0)) + '字'
    + (r.dry_run ? " · dry-run" : "") + '</div></div></div>';
}

function renderGovRows() {
  const list = document.getElementById("gov-list");
  if (!list) return;
  const q = String((document.getElementById("gov-search") || {}).value || "").trim().toLowerCase();
  const rows = (window.__govMerged || []).filter(function (x) {
    return !q || String((x.r || {}).task || "").toLowerCase().indexOf(q) >= 0;
  });
  list.innerHTML = String(window.__govHead || "")
    + (rows.length ? rows.map(govRowHtml).join("")
      : '<div class="gov-sub">没有匹配的任务记录。</div>');
}

async function openGovernanceHistory() {
  const ov = document.getElementById("gov-overlay");
  const list = document.getElementById("gov-list");
  if (!ov || !list) return;
  list.innerHTML = '<div class="gov-sub">加载中…</div>';
  ov.classList.remove("hidden");
  try {
    const sid = String(window.__saCurrentSid || "");
    const qs = sid ? ("&session_id=" + encodeURIComponent(sid)) : "";
    const parts = await Promise.all([
      api("/api/dsh/governance/recent?limit=30" + qs).catch(function () { return null; }),
      api("/api/dsh/learning/recent?limit=30" + qs).catch(function () { return null; }),
      api("/api/dsh/learning/stats" + (sid ? ("?session_id=" + encodeURIComponent(sid)) : "")).catch(function () { return null; }),
      api("/api/dsh/learning/trend?days=7").catch(function () { return null; }),
      api("/api/dsh/learning/audit").catch(function () { return null; }),
    ]);
    const govRows = ((parts[0] || {}).records || []).map(function (r) {
      return {kind: "gov", ts: Number(r.ts) || 0, r: r};
    });
    const learnRows = ((parts[1] || {}).records || []).map(function (r) {
      return {kind: "learn", ts: Number(r.ts) || 0, r: r};
    });
    const merged = govRows.concat(learnRows).sort(function (a, b) { return b.ts - a.ts; });
    const st = (parts[2] || {}).stats || {};
    window.__govMerged = merged;
    const _tr = (parts[3] && parts[3].trend) || [];
    const _trTotal = _tr.reduce(function (a, x) { return a + (x.total || 0); }, 0);
    const _trBlocked = _tr.reduce(function (a, x) { return a + (x.blocked || 0); }, 0);
    const _trQ = _tr.filter(function (x) { return x.total; });
    const _trAvg = _trQ.length
      ? Math.round(_trQ.reduce(function (a, x) { return a + (x.avg_quality || 0); }, 0) / _trQ.length * 10) / 10
      : 0;
    window.__govHead = '<div class="gov-stats">学习累计 ' + (st.total || 0)
      + ' · 已记忆 ' + (st.remembered || 0)
      + ' · blocked ' + (st.blocked || 0)
      + ' · 平均质量 ' + (st.avg_quality || 0)
      + '<br>近7日 ' + _trTotal + ' 条 · blocked ' + _trBlocked
      + ' · 均质 ' + _trAvg
      + ' · 审计异常 ' + ((parts[4] && parts[4].audit && parts[4].audit.issue_count) || 0)
      + '</div>';
    renderGovRows();
  } catch (e) {
    list.innerHTML = '<div class="gov-sub">加载失败：' + esc(e.message || String(e)) + '</div>';
  }
}

function closeGovernanceHistory() {
  const ov = document.getElementById("gov-overlay");
  if (ov) ov.classList.add("hidden");
}

async function loadGovernanceLast(force) {
  const el = document.getElementById("rl-governance");
  if (!el) return;
  const sid = String(window.__saCurrentSid || "");
  if (!sid) { el.textContent = ""; return; }
  const now = Date.now();
  if (!force && window.__govSid === sid
      && (now - (window.__govAt || 0)) < 4000) return;
  if (window.__govSid !== sid) {
    el.textContent = "";
    el.onclick = null;
  }
  window.__govSid = sid;
  window.__govAt = now;
  try {
    const d = await api("/api/dsh/governance/last?session_id=" + encodeURIComponent(sid));
    const r = d && d.record;
    if (!r) { el.textContent = ""; return; }
    el.textContent = "治理 · " + (r.route || "未分类")
      + " · 记忆" + (r.memory_hits || 0)
      + " · " + (r.prompt_chars || 0) + "字";
    el.style.cursor = "pointer";
    el.onclick = openGovernanceHistory;
    el.title = "治理层最近一次发送：route=" + (r.route || "")
      + " memory_hits=" + (r.memory_hits || 0)
      + " prompt_chars=" + (r.prompt_chars || 0);
  } catch (_) {}
}

function applyServerAppState(d) {
  const st = (d && d.state) || {};
  if (st.main_session_id) {
    window.__mainSaSession = String(st.main_session_id);
  }
  if (Array.isArray(st.children)) {
    const names = {};
    let maxIdx = 0;
    st.children.forEach(function (c) {
      const sid = String(c.session_id || "");
      const name = String(c.name || "");
      if (!sid) return;
      names[sid] = name;
      maxIdx = Math.max(maxIdx, Number(c.index) || 0);
    });
    window.__saChildNames = names;
    window.__saChildSeq = maxIdx;
    const arr = st.children.slice().sort(function (a, b) {
      return (Number(a.index) || 0) - (Number(b.index) || 0);
    });
    if (arr.length) window.__childSaSession = String(arr[arr.length - 1].session_id || "");
    else if (st.selected_kind !== "child") window.__childSaSession = "";
  }
  if (d && d.current_session_id) window.__saCurrentSid = String(d.current_session_id);
  else if (st.current_session_id) window.__saCurrentSid = String(st.current_session_id);
  window.__saSelectedKind = String(st.selected_kind || "");
  window.__saPendingEntry = st.pending_target || null;
  window.__saPendingMode = String(st.pending_mode || "");
  window.__saPendingPromise = null;
}

let _serverStateLoading = null;
function loadServerAppState() {
  if (_serverStateLoading) return _serverStateLoading;
  _serverStateLoading = (async function () {
    try {
      let d = await api("/api/dsh/app_state");
      if (!d || !d.ok) return null;
      const _localChildren = Object.keys(window.__saChildNames || {}).map(function (sid) {
        return {session_id: sid, name: window.__saChildNames[sid]};
      });
      const _st0 = (d && d.state) || {};
      const _needMigrate = !d.initialized
        || (!(_st0.children || []).length && _localChildren.length > 0);
      if (_needMigrate) {
        d = await api("/api/dsh/app_state/action", {method:"POST",
          headers:{"Content-Type":"application/json"},
          body: JSON.stringify({action:"migrate",
            main_session_id: String(window.__mainSaSession || ""),
            children: _localChildren})});
      }
      applyServerAppState(d);
      return d;
    } catch (_) {
      return null;
    } finally {
      _serverStateLoading = null;
    }
  })();
  return _serverStateLoading;
}


async function saRunningSet() {
  try {
    const d = await api("/api/dsh/running_sessions");
    return new Set((d && d.running) || []);
  } catch (_) { return new Set(); }
}

async function pinSaSession(sid) {
  sid = String(sid || "");
  if (!sid) return false;
  try {
    const r = await api("/api/dsh/pin", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({session_id: sid})});
    if (r && r.ok) { window.__saCurrentSid = sid; return true; }
  } catch (_) {}
  return false;
}

window.__saPendingEntry = null;
window.__saPendingPromise = null;
window.__saPendingMode = "";

async function resolvePendingEntryServer() {
  try {
    if (window.__saPendingPromise) {
      try { await window.__saPendingPromise; } catch (_) {}
    }
    const d = await api("/api/dsh/app_state/action", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({action:"enter"})});
    applyServerAppState(d);
    return d && d.target ? d.target : null;
  } catch (_) {
    return null;
  }
}

async function finishSaConversationHome(skipServer) {
  /* ★ 20261117：点「完成」徽章必须**立即**回首屏。
     旧实现第一行就 await complete；后端 complete 会对主会话 + 每个 child
     各发一次 session/rename RPC（timeout 20s/次），UI 清理排在全部慢 RPC 之后
     —— 实测「点完勋章，展开视图久久不退」。现在 UI 清理原样提前同步执行，
     complete 后台落盘，响应只更新会话状态，不再阻塞。
     paintWelcome() 仍留在本函数内（selftest R40 白名单不变）。 */
  const sid = String(window.__saCurrentSid || "");
  if (sid && sid !== window.__mainSaSession) window.__childSaSession = sid;
  window.__saPreferMain = true;
  window.__saCompletedSession = sid;
  window.__saHomeIntent = null;
  window.__saPendingMode = "complete";
  window.__saPendingEntry = null;
  window.__saPendingPromise = null;
  window.__saFirstScreenHold = true;
  dgtfAgentStreaming = false;
  dgtfAgentViewActive = false;
  try { setRunBtn("send"); } catch (_) {}
  try { stopSaDshEmbed(); } catch (_) {}
  window.__saViewGen = (window.__saViewGen || 0) + 1;
  try { if (typeof stopSaDshEmbed === "function") stopSaDshEmbed(); } catch (_) {}
  historyView.sa = false; historyReturn.sa = null; showHistoryBack("sa", false);
  const rb = document.getElementById("runlog-body");
  if (rb) { rb.innerHTML = ""; delete rb.dataset.html; }
  const rl = document.getElementById("runlog");
  if (rl) rl.classList.add("hidden");
  document.body.classList.add("stage-empty");
  document.body.classList.remove("stage-run");
  try { closeSheet(); } catch (_) {}
  try { closeDrawer(); } catch (_) {}
  try { paintWelcome(); } catch (_) {}
  centerHomeHero();
  setTimeout(centerHomeHero, 80);
  /* complete 后台落盘：首屏已就位，这里慢也不再挡 UI；失败静默。
     skipServer=true 用于演练任务自动回首屏（演练不是 SA 会话，不写状态机）。 */
  if (skipServer) return;
  try {
    window.__saPendingPromise = api("/api/dsh/app_state/action", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({action:"complete"})}).then(function (_sd) {
        applyServerAppState(_sd);
        return _sd;
      }).catch(function () { return null; });
  } catch (_) {}
}
async function newChat() {
  const wasDsh = dshMode;
  const wasSa = dgtfAgentMode;
  const _ncToken = window.__newChatToken = (window.__newChatToken || 0) + 1;
  window.__saHomeIntent = "newchat";
  /* 新对话后给首屏 30 秒静默期，避免目标/会话自动切换把首屏顶掉。 */
  window.__suppressAutoConversationUntil = Date.now() + 30000;
  window.__saFirstScreenHold = true;
  window.__saViewGen = (window.__saViewGen || 0) + 1;
  if (typeof stopGoalExecPoll === 'function') stopGoalExecPoll();
  /* ★ 新会话统一回到首屏：清空**当前视图**，但不动历史任务/DSH 会话数据。
     Meta-DGTF 与 DSH 的原对话分别保留在任务历史 / DSH 会话库里，可随时回溯。 */
  chatMode = 'live'; activeChat = null; followLatest = false;
  dgtfAgentViewActive = false;
  dgtfAgentStreaming = false;
  dgtfAgentRunId = '';
  dgtfAgentSession = '';
  try { localStorage.removeItem('dgtf_agent_session'); } catch (_) {}
  setDgtfAgentMode(false);
  logFollow = true;
  archivedTask = null;
  archiveLanes = { text: {}, stats: {}, meta: {} };
  lanes.tid = null; lanes.text = {}; lanes.stats = {}; lanes.meta = {};
  dgtfSessionId = 'dgtf-' + Date.now().toString(36);
  agentTaskMode = false;
  dshAttachTaskId = null;
  dshCurrent = null;
  dshConversationId = null;
  dshConversation = null;
  try { localStorage.removeItem(DSH_CONV_KEY); } catch (_) {}
  stopDshConvPoll();
  dshSession = '';
  setDshHistoryOpen(false);
  toggleDshMode(false);
  const rb = $('#runlog-body');
  if (rb) { rb.innerHTML = ''; delete rb.dataset.html; }
  _saRenderedSeq = 0; _saRenderedIdx = -1; _saOptimisticText = ''; _saFinalShownSeq = 0;
  const rl = $('#runlog');
  if (rl) rl.classList.add('hidden');
  const q = $('#question');
  if (q) { q.value = ''; q.style.height = ''; }
  const am = $('#attach-msg');
  if (am) am.textContent = '';
  document.body.classList.remove('stage-run');
  document.body.classList.add('stage-empty');
  setRunBtn('send');
  stopWhisper();
  modeView = {active: '', sa: null, dsh: null};
  historyView = {sa: false, dsh: false};
  historyReturn = {sa: null, dsh: null};
  showHistoryBack('sa', false);
  showHistoryBack('dsh', false);
  dgtfAgentHasUI = false;
  dgtfAgentLastTask = '';
  const sah = $('#sa-history-select'); if (sah) sah.value = '';
  const dhh = $('#dsh-history-select'); if (dhh) dhh.value = '';
  updateRlBar();
  closeSearch();
  closeDrawer();
  renderTasks();
  renderMeta();
  try { paintWelcome(); } catch (_) {}
  centerHomeHero();
  setTimeout(centerHomeHero, 30);
  setTimeout(centerHomeHero, 160);
  if (wasDsh || wasSa) {
    // 开启新会话：先回首屏；目标选择由服务端状态机决定。
    if (wasSa && typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
    if (wasDsh && !wasSa && typeof toggleDshMode === 'function') toggleDshMode(true);
    window.__saPendingMode = 'newchat';
    window.__saPendingEntry = null;
    window.__saPendingPromise = (async function () {
      try {
        if (wasSa) {
          const d = await api("/api/dsh/app_state/action", {method:"POST",
            headers:{"Content-Type":"application/json"},
            body: JSON.stringify({action:"new_chat"})});
          if (window.__newChatToken !== _ncToken) return;
          applyServerAppState(d);
        } else {
          const r = await newDshCurrentConversation('新对话',
            {silent: true, newSession: true, forceNew: true});
          const c = (r && r.conversation) || {};
          if (c.session_id) await pinSaSession(String(c.session_id));
        }
        document.body.classList.add('stage-empty');
        document.body.classList.remove('stage-run');
        const _rl = document.querySelector('#runlog');
        if (_rl) _rl.classList.add('hidden');
        try { loadSaHistoryOptions(); } catch (_) {}
        try { loadDshChats(); } catch (_) {}
      } catch (e) {
        if (window.__newChatToken !== _ncToken) return;
        document.body.classList.add('stage-empty');
        document.body.classList.remove('stage-run');
        const _rl2 = document.querySelector('#runlog');
        if (_rl2) _rl2.classList.add('hidden');
        if (wasSa && typeof setDgtfAgentMode === 'function') setDgtfAgentMode(true);
        else if (wasDsh && typeof toggleDshMode === 'function') toggleDshMode(true);
        agentLogAction('新对话', '失败：' + e.message, false);
      }
    })();
  }
}

/* ── 侧边抽屉：读数台 / 最近跑过 / 产物库 / 资料库 / 检索库 / 高级参数 ──
   首屏要和对话工具一样干净，这些面板平时不占位，点左上角图标才拉开。 */
/* ★ 开抽屉时给 body 挂 `drawer-open`：首屏**整体右移让位**（而不是被盖住）。
   也**不再显示遮罩** —— 抽屉既然没压住首屏，就没有要挡的点击，
   留着半透明遮罩反而会让首屏点不动。 */
function openDrawer() {
  const d = $('#drawer');
  if (!d) return;
  d.classList.add('open');
  d.setAttribute('aria-hidden', 'false');
  document.body.classList.add('drawer-open');
  /* ★ 2026-11-18 效率：侧栏的环境/活动灯只在抽屉打开时刷新，打开时补一次。 */
  try { refreshEnvInfoFast(); } catch (_) {}
  try { loadActivity(); } catch (_) {}
}
function closeDrawer() {
  const d = $('#drawer');
  if (!d) return;
  d.classList.remove('open');
  d.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('drawer-open');
  hideTip();
}

/* ── 悬停描述气泡（`.tip`）───────────────────────────────────────
   ★ 抽屉体 `.drawer-body{overflow:auto}` 会把按钮自带的 `::after` 气泡**整块裁掉**
     （用户报过「悬停没有描述」）。所以气泡**挂在 `<body>` 上、`position:fixed`** ——
     fixed 后代不受祖先 `overflow` 裁剪（除非祖先是 `transform`/`filter` 包含块）。
   ★ 外观按要求：**背景透明 + 白字**（配暗色 text-shadow 保可读）。
   ★ 事件委托绑在 document 上：`#sheet-close` 的 `data-tip` 是随页面动态换的。 */
let _tip = null;
function hideTip() { if (_tip) _tip.classList.remove('show'); }

function initTips() {
  const tip = document.createElement('div');
  tip.className = 'tip';
  document.body.appendChild(tip);
  _tip = tip;

  const tipTextFor = (el) => {
    let t = (el.dataset && el.dataset.tip) || '';
    if (!t) t = (el.getAttribute && el.getAttribute('aria-label')) || '';
    if (!t) t = (el.textContent || '').trim();
    return String(t || '').trim();
  };

  const place = (el) => {
    const txt = tipTextFor(el);
    if (!txt) { hideTip(); return; }
    tip.textContent = txt;
    tip.style.left = '0px'; tip.style.top = '0px';   // 先归零，量真实宽高
    const r = el.getBoundingClientRect();
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    let left, top;
    if (el.closest('#drawer')) {
      /* 抽屉是竖排窄列 ⇒ 气泡落**右侧、刚好超出侧边栏**，与按钮垂直居中 */
      const dr = el.closest('#drawer').getBoundingClientRect();
      left = Math.max(r.right + 10, dr.right + 8);
      top = r.top + r.height / 2 - th / 2;
      if (left + tw > window.innerWidth - 8) left = Math.max(8, r.left - tw - 10);
    } else {
      /* 其余：默认落在**下方左对齐**，下方放不下就翻到上方 */
      left = r.left;
      top = r.bottom + 9;
      if (top + th > window.innerHeight - 8) top = Math.max(8, r.top - th - 9);
      if (left + tw > window.innerWidth - 8) left = Math.max(8, window.innerWidth - tw - 8);
    }
    top = Math.min(Math.max(top, 8), window.innerHeight - th - 8);
    tip.style.left = Math.round(left) + 'px';
    tip.style.top = Math.round(top) + 'px';
    tip.classList.add('show');
  };

  document.addEventListener('mouseover', e => {
    const el = e.target && e.target.closest && e.target.closest('button, [data-tip]');
    if (el) place(el);
  });
  document.addEventListener('mouseout', e => {
    const el = e.target && e.target.closest && e.target.closest('button, [data-tip]');
    if (!el) return;
    const to = e.relatedTarget;                 // 还在同一个按钮内部移动 ⇒ 不收
    if (to && el.contains(to)) return;
    hideTip();
  });
  // 键盘焦点也给出提示：可视化里的任务行等可用 Tab/Enter 操作。
  document.addEventListener('focusin', e => {
    const el = e.target && e.target.closest && e.target.closest('[data-tip]');
    if (el) place(el);
  });
  document.addEventListener('focusout', hideTip);
  // 气泡是相对视口定位的 ⇒ 任何滚动/失焦都让位置失效，直接收掉
  window.addEventListener('scroll', hideTip, true);
  window.addEventListener('blur', hideTip);
}

/* ── 发送的星光动画：问题化作光点飞向日志区、并把日志区点亮 ──────────
   一次性、纯装饰（`#fx` 是 `pointer-events:none`），尊重 reduced-motion。 */
function playSendFx(question, onDone, targetEl) {
  /* ★ `onDone`：粒子**落点**后再回调 —— 用来「动画放完才显示运行日志页」。
     命中 reduced-motion 时也**必须**立刻回调，否则日志永远不出现。 */
  const reduced = (() => {
    try {
      return window.matchMedia
        && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    } catch (_) { return false; }
  })();
  const done = () => { if (onDone) { try { onDone(); } catch (_) {} } };
  if (reduced) { done(); return; }

  const fx = $('#fx'), from = $('.composer');
  /* ★ 起点用**输入框（textarea）本身**：先在对话框里把问题散成星光点，再飞走。 */
  const ta = $('#question');
  /* 目标区：日志还没露出来时，星光飞向**舞台上半区**（日志即将出现的位置） */
  const logEl = $('#runlog');
  const visible = logEl && !logEl.classList.contains('hidden');
  const to = (targetEl && targetEl.isConnected) ? targetEl
    : (visible ? logEl : document.querySelector('main.stage'));
  if (!fx || !from || !to) { done(); return; }
  const a = (ta || from).getBoundingClientRect(), b = to.getBoundingClientRect();
  if (!a.width || !b.width) { done(); return; }
  const sx = a.left + a.width / 2, sy = a.top + Math.min(a.height * 0.5, 34);
  const _toBubble = !!(targetEl && targetEl.isConnected);
  const tx = b.left + b.width / 2;
  const ty = _toBubble ? (b.top + b.height / 2) : (b.top + Math.min(b.height * 0.28, 120));

  // ① 问题文字：**逐字裂解**成星光点（R23）——每个字朝随机方向散开、缩小消失，
  //    不再是一整块残影整体上飘。逐字排版按「输入框居中」估算起点。
  if (question) {
    const chars = Array.from(question);
    const cw = 15;                                   // 近似字宽（font-size:15px）
    const x0 = a.left + a.width / 2 - Math.min(chars.length * cw, a.width - 16) / 2;
    chars.forEach((ch, i) => {
      const g = document.createElement('span');
      g.className = 'q-char';
      g.textContent = ch;
      g.style.left = Math.round(x0 + i * cw + cw / 2) + 'px';
      g.style.top = Math.round(sy) + 'px';
      g.style.setProperty('--dx', ((Math.random() - 0.5) * 170).toFixed(1) + 'px');
      g.style.setProperty('--dy', (-24 - Math.random() * 78).toFixed(1) + 'px');
      g.style.animationDelay = Math.round(i * 13) + 'ms';
      fx.appendChild(g);
      setTimeout(() => g.remove(), 940 + i * 13);
    });
  }

  // ② 星光点：从输入框一带散开、汇聚到目标区
  const N = 18;
  for (let i = 0; i < N; i++) {
    const p = document.createElement('i');
    p.className = 'spark';
    const jx = (Math.random() - 0.5) * Math.min(a.width * 0.72, 520);
    const jy = (Math.random() - 0.5) * 16;
    p.style.setProperty('--sx', Math.round(sx + (Math.random() - 0.5) * a.width * 0.5) + 'px');
    p.style.setProperty('--sy', Math.round(sy + (Math.random() - 0.5) * 8) + 'px');
    /* 中点：先在对话框里散开（仍在输入框范围内） */
    p.style.setProperty('--mx', Math.round(sx + jx * 0.5) + 'px');
    p.style.setProperty('--my', Math.round(sy + jy - 10) + 'px');
    p.style.setProperty('--tx', Math.round(tx + (Math.random() - 0.5) * 120) + 'px');
    p.style.setProperty('--ty', Math.round(ty + (Math.random() - 0.5) * 60) + 'px');
    p.style.setProperty('--sz', (4 + Math.random() * 4).toFixed(1) + 'px');
    p.style.animationDelay = Math.round(i * 18) + 'ms';
    fx.appendChild(p);
    setTimeout(() => p.remove(), 920 + i * 18);
  }

  // ③ 轨迹光带：输入框 → 气泡，让飞行方向可见。
  if (_toBubble) {
    const dx = tx - sx, dy = ty - sy;
    const dist = Math.max(24, Math.hypot(dx, dy));
    const ang = Math.atan2(dy, dx) * 180 / Math.PI;
    const tr = document.createElement('div');
    tr.className = 'fx-trail';
    tr.style.left = Math.round(sx) + 'px';
    tr.style.top = Math.round(sy) + 'px';
    tr.style.width = Math.round(dist) + 'px';
    tr.style.setProperty('--ang', ang.toFixed(1) + 'deg');
    fx.appendChild(tr);
    setTimeout(function () { tr.remove(); }, 620);
  }

  // ④ 发送请求不等待飞行动画；动画独立完成落点/点亮。
  done();
  const land = 780 + N * 18;
  setTimeout(() => {
    if (_toBubble && to && to.isConnected) {
      const bub = to.querySelector('.sa-bubble') || to;
      bub.classList.add('lit');
      setTimeout(() => bub.classList.remove('lit'), 620);
    } else {
      const lg = $('#runlog');
      if (lg && !lg.classList.contains('hidden')) {
        lg.classList.add('lit');
        setTimeout(() => lg.classList.remove('lit'), 620);
      }
    }
  }, land);
}

/* ── 全屏面板层：抽屉里的按钮把对应面板**铺满整页**（背景半透明）──────
   六个面板都放在 `#sheet` 里当「页」，点按钮就切到那一页并铺满。 */
const SHEET_TITLES = {
  'adv-panel': '高级参数',
  'dash-stats': '读数台',
  'dash-history': '最近跑过',
  'view-chats': '历史对话',
  'view-lib': '产物库',
  'view-local': '本地资料库',
  'view-web': '联网检索库',
  'view-signoff': '人类签署',
  'view-backup': '备份恢复',
  'view-external': '外部验证',
  'view-agent': 'Super Agent 面板',
  'view-agent-config': 'Super Agent 配置',
  'sa-viz': 'SA可视化',
  'view-agent-feedback-form': 'SA 反馈 · 填写',
  'view-outbox': '外部投递',
  'adv-group-page': '高级参数',      // 分组名由页内小标题承担，顶部不重复
};

/* 右上角那个键：进了参数分组页 ⇒ 显示成「← 返回」（点一下退回分组列表）；
   其余页显示「× 关闭」。行为本身已由 closeSheet() 承担（分组页上它就是「退回上一级」）。
   两种形态都带一行说明文字（按钮 + 描述，纯文字、透明底）。 */
const _SVG_X = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
  + '<path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>';
const _SVG_BACK = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
  + '<path d="M15 5l-7 7 7 7" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>';
function setSheetClose(back) {
  const b = $('#sheet-close');
  if (!b) return;
  b.classList.toggle('back', back);
  b.innerHTML = back ? _SVG_BACK : _SVG_X;      // **只留图标**（说明走悬停气泡）
  b.dataset.tip = back ? '返回上一级（不保存）' : '关闭面板（Esc）';
  b.setAttribute('aria-label', back ? '返回上一级' : '关闭面板');
}

async function loadBackup() {
  const box = document.querySelector('#backup-body');
  if (!box) return;
  box.innerHTML = '<p class="signoff-hint">读取备份列表…</p>';
  try {
    const d = await api('/api/backup/list');
    const rows = d.backups || [];
    let h = '<h3>备份列表</h3>';
    if (!rows.length) h += '<p class="signoff-hint">还没有备份。输入密码后创建。</p>';
    else {
      h += '<table><tr><th>文件</th><th>大小</th><th>SHA256</th><th>操作</th></tr>';
      for (const b of rows) {
        h += '<tr><td>' + esc(b.name) + '</td><td>' + Math.round((b.bytes || 0) / 1024) + ' KB</td>'
          + '<td><code>' + esc(String(b.sha256 || '').slice(0, 16)) + '…</code></td>'
          + '<td><button class="ghost" data-bk-action="verify" data-bk-name="' + esc(b.name) + '">校验</button> '
          + '<button class="danger" data-bk-action="restore" data-bk-name="' + esc(b.name) + '">恢复</button></td></tr>';
      }
      h += '</table>';
    }
    h += '<p class="signoff-hint">恢复会覆盖 docs 账本/签署/用户配置，并提示重启 App；请先创建新备份。</p>';
    box.innerHTML = h;
  } catch (e) { box.innerHTML = '<p>读取失败：' + esc(e && e.message || e) + '</p>'; }
}
async function createBackup() {
  const pw = (document.querySelector('#backup-pw') || {}).value || '';
  const msg = document.querySelector('#backup-msg');
  if (msg) msg.textContent = '创建中…';
  try {
    const d = await api('/api/backup/create', { method: 'POST', body: JSON.stringify({ password: pw }) });
    if (msg) msg.textContent = '已创建：' + d.name;
    await loadBackup();
  } catch (e) { if (msg) msg.textContent = '创建失败：' + (e && e.message || e); }
}
async function verifyBackup(name) {
  const pw = prompt('输入备份密码（校验用）');
  if (pw === null) return;
  const msg = document.querySelector('#backup-msg');
  try {
    const d = await api('/api/backup/verify', { method: 'POST', body: JSON.stringify({ name: name, password: pw }) });
    if (msg) msg.textContent = '校验通过：' + (d.verify && d.verify.files ? d.verify.files.length : '') + ' 个文件';
  } catch (e) { if (msg) msg.textContent = '校验失败：' + (e && e.message || e); }
}
async function restoreBackup(name) {
  const pw = prompt('输入备份密码（恢复将覆盖当前账本/签署/用户配置）');
  if (pw === null) return;
  if (prompt('危险：输入 RESTORE 确认恢复 ' + name) !== 'RESTORE') return;
  const msg = document.querySelector('#backup-msg');
  try {
    const d = await api('/api/backup/restore', { method: 'POST', body: JSON.stringify({ name: name, password: pw, confirm: 'RESTORE' }) });
    if (msg) msg.textContent = '恢复完成，请重启 App：' + (d.note || '');
  } catch (e) { if (msg) msg.textContent = '恢复失败：' + (e && e.message || e); }
}
document.addEventListener('click', function (e) {
  const b = e.target && e.target.closest ? e.target.closest('[data-bk-action]') : null;
  if (!b) return;
  const a = b.getAttribute('data-bk-action');
  if (a === 'refresh') loadBackup();
  else if (a === 'create') createBackup();
  else if (a === 'verify') verifyBackup(b.getAttribute('data-bk-name') || '');
  else if (a === 'restore') restoreBackup(b.getAttribute('data-bk-name') || '');
});

const _pageLoadedAt = {};
function _pageNeedsLoad(key, ttl) {
  const now = Date.now();
  const last = Number(_pageLoadedAt[key] || 0);
  if (last && now - last < ttl) return false;
  _pageLoadedAt[key] = now;
  return true;
}

function openSheet(key) {
  document.body.classList.toggle('sa-config-open', key === 'view-agent-config');
  /* ★ 2026-11-18 面板分层：配置页只拉配置；运行/观测数据只在「SA 运行」页拉。
     两个入口都可能从别处直接 openSheet，所以加载挂在这里而不是按钮事件里。 */
  if (key === 'view-agent-config' && _pageNeedsLoad('sa-config', 10000)) {
    loadSaConfigPage();
  }
  if (key === 'view-agent-config') {
    try { loadSaApprovals(); } catch (_) {}
    try { loadBackendCircuit(); } catch (_) {}
    try { loadDshReuse(); } catch (_) {}
    try { loadSaDiagnostics(); } catch (_) {}
    try { loadSaDeliveries(); } catch (_) {}
    try { loadLongTasks(); } catch (_) {}
    try { loadDshReuse(); } catch (_) {}
  }

  if (!sheet) return;
  /* ★ R27：面板不再是「另起一页的全屏浮层」，而是**本页的内容** ⇒
     进来时把抽屉收回去（给它让出整页），关闭时再弹回来（见 closeSheet）。
     只有「从隐藏 → 打开」这一下才收抽屉；面板内部换页（分组页等）不动抽屉。 */
  const wasHidden = sheet.classList.contains('hidden');
  if (wasHidden) {
    const _lb = $('#runlog-body');
    _sheetPrevFocus = (document.activeElement
      && document.activeElement !== document.body) ? document.activeElement : null;
    _sheetScrollState = {
      log: _lb ? _lb.scrollTop : 0,
      win: window.scrollY || 0
    };
    const d = $('#drawer');
    sheetFromDrawer = !!(d && d.classList.contains('open'));
    if (sheetFromDrawer) closeDrawer();
    document.body.classList.add('panel-open');
  }
  sheet.classList.remove('hidden');
  document.querySelectorAll('#sheet .sheet-page').forEach(p => {
    p.classList.toggle('active', p.id === key);
  });
  if (key === 'sa-viz') {
    try { loadSaViz(); } catch (_) {}
  }
  syncLayerLightsVisibility();
  const t = $('#sheet-title');
  if (t) t.textContent = SHEET_TITLES[key] || key;
  /* ★ R28：标题旁只显示**当前这一页**的描述（计数 / 更新时间 / 说明） */
  const _desc = $('#sheet-desc');
  if (_desc) {
    _desc.querySelectorAll('.sd').forEach(s => s.classList.toggle('on', s.dataset.for === key));
  }
  setSheetClose(key === 'adv-group-page');
  /* ★ R38：参数页的**共用底栏**（保存 / 恢复出厂设置）只在这两页出现 ——
     它是 `.sheet` 的直接子项，不属于任何 `.sheet-page`，所以要显式开关。 */
  syncAdvBar(key);
  /* ★ R44：切到「读数台」立刻拉一次（不用等下一个 5s 周期） */
  if (key === 'dash-stats') loadDash();
  /* 大库按需加载 + 页面级短缓存：30s 内重进直接复用 DOM，
     不再每次进页面都把 15 个接口重读一遍；过期后才后台刷新。 */
  if (key === 'view-lib' && _pageNeedsLoad('view-lib', 30000)) { loadLib(); loadFacets(); }
  if (key === 'view-local' && _pageNeedsLoad('view-local', 30000)) loadLocal();
  if (key === 'view-web' && _pageNeedsLoad('view-web', 30000)) loadWeb();
  if (key === 'view-signoff' && _pageNeedsLoad('view-signoff', 30000)) loadSignoff();
  if (key === 'view-backup' && _pageNeedsLoad('view-backup', 30000)) loadBackup();
  if (key === 'view-external' && _pageNeedsLoad('view-external', 30000)) loadExternalValidation();
  if (key === 'view-outbox' && _pageNeedsLoad('view-outbox', 5000)) loadOutboxPage();
  if (key === 'view-chats' && _pageNeedsLoad('view-chats', 30000)) loadChats();
  /* Agent 面板：30s 内重进复用现有列表，不重复拉任务/结果/知识/会话/产物。 */
  if (key === 'view-agent' && _pageNeedsLoad('view-agent', 30000)) {
    loadAgent(agentTabScope(agentVisibleTab()));
    loadGitStatus();
    try { loadDshGuard(); } catch (_) {}
  }
  /* 面板铺开时浏览器可能把对话滚动重置到顶部：打开后恢复一次。 */
  if (wasHidden && _sheetScrollState) {
    requestAnimationFrame(_restoreSheetScroll);
    [60, 200, 500].forEach(function (ms) {
      setTimeout(_restoreSheetScroll, ms);
    });
  }
  setTimeout(function () {
    const ap = document.querySelector('#sheet .sheet-page.active');
    if (!ap) return;
    const target = ap.querySelector('input:not([type="hidden"]), textarea, '
      + 'select, button.primary, button.ghost, button');
    if (target) {
      try { target.focus({preventScroll: true}); } catch (_) {}
    } else {
      try {
        sheet.setAttribute('tabindex', '-1');
        sheet.focus({preventScroll: true});
      } catch (_) {}
    }
  }, 80);
  // 高级参数默认展开 —— 不然点进来只看到一行标题
  if (key === 'adv-panel') {
    const a = document.querySelector('.advanced');
    if (a) a.open = true;
  }
}

/* 「不保存直接关闭」：把这一组改过的值整组还原成进页面时的样子 */
function rollbackAdvGroup() {
  if (!advBackup) return;
  Object.keys(advBackup).forEach(k => {
    const b = advBackup[k];
    if (b.had) advOverrides[k] = b.val;
    else delete advOverrides[k];
  });
  advBackup = null;
}

/* ── 参数页的三个出口 ────────────────────────────────────────────
/* ── 参数页的出口 ────────────────────────────────────────────────
   ★ R38 语义定型（用户原话驱动，逐条对上）：
     · 「保存按钮就是保存**所有**参数设置的按钮，保存参数改动设置并退出」
         ⇒ saveAdvToFile() 提交**全部**待保存键（跨分组 + CLM 组），成功后关闭面板；
     · 「恢复出厂设置是把**所有**参数值改成默认…默认就是原始 yaml 参数里的值」
         ⇒ resetAdv() 删用户配置 ⇒ 全部回落到后端出厂 dgtf_config.yaml；
     · 「用户不改不保存就是默认值，改动保存再变化」「永久写进用户参数配置文件里」
         ⇒ 保存即持久（用户配置 dgtf_config.user.yaml），面板回显的就是那份； */

/* 全部「改了但还没保存」的键（`{键: 值}`）—— **跨分组**，含 CLM/CLI 组。
   ★ 这是 R38 修「CLM 参数设置了保存不了」的核心：
     原来 `advDirtyOfGroup(g)` 只扫当前分组、且只认 `data-cfg`（CLI 项是 `data-adv`），
     ⇒ CLM 组永远「0 项待保存」、点保存永远报「没有要保存的改动」。 */
function advDirtyAll() {
  const out = {};
  Object.keys(advOverrides).forEach(k => {
    if (advSaved[k] !== advOverrides[k]) out[k] = advOverrides[k];
  });
  return out;
}

/* 某个分组里「改了但还没保存」的键（分组按钮上的「N 项待保存」小标用） */
function advDirtyOfGroup(g) {
  const out = {};
  (g.items || []).forEach(it => {
    if (!it.key || !(it.key in advOverrides)) return;
    if (advSaved[it.key] !== advOverrides[it.key]) out[it.key] = advOverrides[it.key];
  });
  return out;
}

/* 底部出口上的计数（**全局**：所有分组 + CLM 一起算）+ 无改动时置灰 */
function updateAdvActions() {
  const n = Object.keys(advDirtyAll()).length;
  const sv = $('#adv-save');
  if (sv) {
    sv.disabled = !n;
    sv.dataset.tip = n
      ? `保存所有参数改动（${n} 项）到用户配置 dgtf_config.user.yaml，然后退出`
      : '当前没有要保存的改动';
    sv.classList.toggle('has-dirty', !!n);
  }
}

/* ★ R38：这一条底栏只在**参数相关的页**出现（首页 + 分组页），其它页隐藏。
   它是 `.sheet` 的直接子项，不属于任何一个 `.sheet-page` ⇒ 必须由 JS 显式开关。 */
function syncAdvBar(key) {
  const bar = $('#adv-actions');
  if (!bar) return;
  const on = (key === 'adv-panel' || key === 'adv-group-page');
  bar.classList.toggle('hidden', !on);
  if (on) updateAdvActions();
}

/* 面板里的一条短提示（保存成功 / 失败 / 无改动），3 秒后自己消失。
   ★ 挂 `#sheet` 上（**不是** `#adv-group-page`）：保存完会切回分组列表页，
     挂分组页上的话提示会跟着那一页一起被 `display:none` 掉 —— 等于没提示。 */
let advToastTimer = null;
function advToast(msg, kind) {
  const host = $('#sheet') || document.body;
  let el = document.getElementById('adv-toast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'adv-toast';
    host.appendChild(el);
  } else if (el.parentElement !== host) {
    host.appendChild(el);
  }
  el.className = 'adv-toast show' + (kind ? ' ' + kind : '');
  el.textContent = msg;
  clearTimeout(advToastTimer);
  advToastTimer = setTimeout(() => { el.className = 'adv-toast'; }, 3000);
}

/* 「保存」：把**所有**参数改动**持久化写回用户配置** dgtf_config.user.yaml，然后退出面板。
   ★ R38：「所有」= 跨分组的 `advOverrides` 全部 + CLM（CLI）组 —— 不只是当前这一组。
   ★ 用户原话：「保存按钮就是保存所有参数设置的按钮，保存参数改动设置并退出」。 */
async function saveAdvToFile() {
  const dirty = advDirtyAll();
  const n = Object.keys(dirty).length;
  if (!n) {
    advToast('没有要保存的改动', 'warn');
    return;
  }
  const btn = $('#adv-save');
  if (btn) btn.disabled = true;
  try {
    const r = await api('/api/params', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ overrides: dirty }),
    });
    if (r.error) throw new Error(r.error);
    /* ★ 真的存进去了才记 `advSaved` —— 顺序不能反：先记就等于「不管成没成都说存了」。 */
    Object.keys(dirty).forEach(k => { advSaved[k] = advOverrides[k]; });
    advBackup = null;                       // 已落盘，不必再回滚
    /* ★ 保存后**把面板从服务端重读一遍** —— 面板显示的就是配置文件里的真值，
       而不是「我以为存进去了」。这一步本身就是「保存生效了」的自证。 */
    await buildAdv();
    advCurGroup = null;
    const miss = (r.missing || []).length;
    const skip = (r.skipped || []).length;
    let msg = `已保存 ${(r.saved || []).length} 项到用户配置 ${r.user_file || 'dgtf_config.user.yaml'}`;
    if (miss) msg += ` · ${miss} 项不在配置文件里，已跳过`;
    if (skip) msg += ` · ${skip} 项密钥参数不写回`;
    /* ★ R38：保存 = **保存并退出**（用户明确要求）。先给一条提示，再关面板 ——
       提示挂在 `#sheet` 上，关面板后仍在（见 advToast 的注释）。 */
    advToast(msg, miss || skip ? 'warn' : 'ok');
    closeSheet();
  } catch (e) {
    advToast('保存失败：' + e.message, 'err');
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* 「恢复出厂设置」：删掉用户配置 ⇒ **所有**参数回落到后端出厂的 dgtf_config.yaml。
   ★ R38 文案对齐用户原话：「恢复出厂设置是把所有参数值改成默认，默认就是原始 yaml 参数里的值」。
   ★ 会丢掉用户此前保存的全部改动 ⇒ 二次确认（写错一次要一个个改回来）。 */
async function resetAdv() {
  const btn = $('#adv-reset');
  if (!window.confirm('恢复出厂设置会把所有参数改回出厂默认值，\n你在工作台保存过的全部改动都会被丢弃。确定继续？')) {
    return;
  }
  if (btn) btn.disabled = true;
  try {
    const r = await api('/api/params/reset', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
    });
    if (r.error) throw new Error(r.error);
    /* ★ 内存里的累积表 / 快照 / 待保存集合也一并清空 —— 不清的话旧值还留在 `advOverrides`
       里，下一轮 `collectOpts()` 会把它们当「当前面板值」提交，用户会以为「恢复了默认但没生效」。 */
    Object.keys(advOverrides).forEach(k => delete advOverrides[k]);
    Object.keys(advSaved).forEach(k => delete advSaved[k]);
    advBackup = null;
    advCurGroup = null;
    await buildAdv();                     // 从服务端重读 ⇒ 面板显示出厂值
    if (advGroups.length <= 1) {           // 一次性刷新失败再补一次，别让分组按钮整块消失
      await new Promise(r => setTimeout(r, 300));
      await buildAdv();
    }
    openSheet('adv-panel');               // 始终回分组列表：CLM + 其他所有分组都要在
    renderAdvGroups();
    advToast(r.removed ? '已恢复出厂设置（用户配置已删除，全部参数回落到出厂 yaml）'
                       : '本来就是出厂默认值，无需恢复', 'ok');
  } catch (e) {
    advToast('恢复出厂设置失败：' + e.message, 'err');
  } finally {
    if (btn) btn.disabled = false;
  }
}

function closeSheet() {
  const sheet = $('#sheet');
  if (!sheet || sheet.classList.contains('hidden')) return;
  /* ★ 在**参数分组页**上关闭（× / Esc / 点遮罩）＝「不保存 + 退回上一级」，
     而不是把整个面板层关掉 —— 用户要的是「关闭后跳回上一级页面」。 */
  const gp = $('#adv-group-page');
  if (gp && gp.classList.contains('active')) {
    rollbackAdvGroup();
    openSheet('adv-panel');        // 退回「高级参数」的分组列表页
    return;
  }
  sheet.classList.add('hidden');
  document.body.classList.remove('panel-open');
  document.body.classList.remove('sa-config-open');
  try { loadAppLiveStatus(); } catch (_) {}
  try {
    const _ap = document.querySelector('#sheet .sheet-page.active');
    if (_ap) _ap.classList.remove('active');
  } catch (_) {}
  syncLayerLightsVisibility();
  if (_sheetScrollState) {
    const _st = _sheetScrollState;
    _sheetScrollState = null;
    requestAnimationFrame(function () {
      const lb = $('#runlog-body');
      if (lb) lb.scrollTop = _st.log;
      window.scrollTo(0, _st.win);
    });
  }
  /* ★ R27：面板是「从抽屉点进来的」，关掉它就把抽屉**弹回原位**。 */
  if (sheetFromDrawer) { sheetFromDrawer = false; openDrawer(); }
  setTimeout(function () {
    if (_sheetPrevFocus && _sheetPrevFocus.isConnected) {
      try { _sheetPrevFocus.focus({preventScroll: true}); } catch (_) {}
    }
    _sheetPrevFocus = null;
  }, 40);
}

/* ★ R27：记住「这个面板是从抽屉点开的」——关闭时据此把抽屉弹回来。
   （从别处打开面板（如历史对话里点会话）不该顺手把抽屉拉出来。） */
let sheetFromDrawer = false;
let _sheetScrollState = null;
let _sheetPrevFocus = null;
function _restoreSheetScroll() {
  if (!_sheetScrollState) return;
  const lb = $('#runlog-body');
  if (lb) lb.scrollTop = _sheetScrollState.log;
  try { window.scrollTo(0, _sheetScrollState.win); } catch (_) {}
}

/* ── Agent 面板：任务队列 / 用户任务 / 消费者 / 技术知识 / 结果 ────────
   数据面全部走服务端已有的只读/提交接口（不改 server.py）：
     GET  /api/agent/tasks      GET  /api/agent/results
     GET  /api/agent/knowledge  POST /api/agent/knowledge
     POST /api/agent/tasks      POST /api/agent/run
   所有渲染都 esc()；接口失败只落到面板提示行，不抛到全局（UI 不崩）。 */
let agentTasks = [];
let agentResults = [];
let agentKnowledge = [];
let agentHotTopics = [];
let agentDsh = [];
let agentSaSessions = [];
let agentSaOutputs = [];
let agentDshArt = [];
let agentProps = [];
let agentPropSummary = null;
let propFilter = 'active';
let propQuery = '';
let propLimit = 20;
let propExpanded = {};
let agentAutopilot = null;
let dshGuardOn = false;
let dshGuardStatus = null;
let agentLoadSig = '';
let agentLastRun = null;
try { const _lr = JSON.parse(localStorage.getItem('dgtf_agent_last_run') || 'null'); if (_lr && _lr.at) agentLastRun = _lr; } catch (_) {}
let agentV2 = null;
let agentPareto = null;
let agentV2AB = null;
let agentV2Pareto = null;
let agentCapPareto = null; /* Meta-DGTF 能力帕累托（受控 A/B） */
let agentSchedulePolicy = null;
let agentV2Online = null;
let agentModel = null;
let agentLLM = null;
const AGENT_ACTION_KEY = 'dgtf_agent_action_log';
let agentActionLog = [];
try { agentActionLog = JSON.parse(localStorage.getItem(AGENT_ACTION_KEY) || '[]') || []; } catch (_) { agentActionLog = []; }

function renderAgentActionLog() {
  const el = document.querySelector('#agent-action-log-list') || document.querySelector('#agent-action-log');
  if (!el) return;
  if (!agentActionLog.length) {
    el.innerHTML = '<span class="muted">最近动作：暂无</span>';
    const emptyAsof = document.querySelector('#agent-asof');
    if (emptyAsof) emptyAsof.textContent = '更新于 —';
    return;
  }
  const x = agentActionLog[0];
  el.innerHTML = '<div class="' + (x.ok ? 'ok' : 'bad') + '">' + esc(x.label || '')
    + (x.detail ? (' · ' + esc(x.detail)) : '') + '</div>';
  const asof = document.querySelector('#agent-asof');
  if (asof) asof.textContent = '更新于 ' + new Date(x.ts || Date.now()).toLocaleTimeString();
  const live = document.querySelector('#agent-action-log');
  if (live) live.title = '实时信息屏 · ' + (x.label || '') + (x.detail ? (' · ' + x.detail) : '');
}

function agentLogAction(label, detail, ok) {
  agentActionLog.unshift({ts: Date.now(), label: String(label || ''), detail: String(detail || ''), ok: ok !== false});
  agentActionLog = agentActionLog.slice(0, 1);
  try { localStorage.setItem(AGENT_ACTION_KEY, JSON.stringify(agentActionLog)); } catch (_) {}
  renderAgentActionLog();
}

function setLibStamp(name, count, extra) {
  const el = document.querySelector('#agent-' + name + '-stamp');
  if (!el) return;
  const t = new Date().toLocaleTimeString('zh-CN', {hour12: false});
  el.textContent = '更新 ' + t + ' · ' + String(count == null ? '—' : count) + ' 项'
    + (extra ? (' · ' + extra) : '');
}

function updateAgentLibStamps(errs) {
  const suffix = errs ? '读数异常' : '';
  setLibStamp('task', agentTasks.length, suffix);
  setLibStamp('result', agentResults.length, suffix);
  setLibStamp('kn', agentKnowledge.length, suffix);
  setLibStamp('hot', agentHotTopics.length, suffix);
  setLibStamp('dsh', agentDsh.length, suffix);
  setLibStamp('dsh-art', agentDshArt.length, suffix);
  const _liveProps = agentProps.filter(x => x.status !== 'expired').length;
  setLibStamp('prop', _liveProps, '总 ' + agentProps.length + (suffix ? ' · ' + suffix : ''));
  setLibStamp('runbox', agentLastRun ? 1 : 0, suffix);
  setLibStamp('v2', agentV2 ? 1 : 0, suffix);
  setLibStamp('consistency', agentConsistency && agentConsistency.ok ? 1 : 0, suffix);
}


let agentConsistency = null;

/* 统一时间格式化：兼容 epoch 秒 / epoch 毫秒 / ISO 字符串。
   ★ 旧 agentIsoShort 把「秒」当「毫秒」传给 new Date，导致最近运行显示 1970 年；
   这里用 1e12 阈值区分秒/毫秒，无法解析时返回空串（不再把批次名当时间）。 */
function fmtTs(v) {
  if (v == null || v === '') return '';
  let d;
  const s = String(v).trim();
  if (typeof v === 'number' || /^\d+(\.\d+)?$/.test(s)) {
    let n = Number(v);
    if (n < 1e12) n *= 1000;
    d = new Date(n);
  } else {
    d = new Date(s);
  }
  if (isNaN(d.getTime())) return '';
  return d.toLocaleString('zh-CN', {hour12: false});
}

function agentIsoShort(x) {
  return fmtTs(x) || '—';
}

/* 产物/归档文件名前缀 `YYYYMMDD_HHMMSS` → 可读时间。
   从运行日志右栏直接打开产物时，产物库列表可能还没加载，用它兜底。 */
function fmtFileStamp(name) {
  const m = String(name || '').match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/);
  return m ? fmtTs(m[1] + '-' + m[2] + '-' + m[3] + 'T'
    + m[4] + ':' + m[5] + ':' + m[6]) : '';
}

function agentDetailHtml(detail) {
  const s = String(detail == null ? '' : detail).trim();
  if (!s) return '';
  return '<details class="agent-detail"><summary>详情</summary><pre>'
    + esc(s) + '</pre></details>';
}

function agentEmpty(msg) {
  return '<div class="agent-empty muted">' + esc(msg) + '</div>';
}


/* SA 人工反馈：独立页面 + 分类标签（分类编码进 note 前缀，旧服务也能持久化）。 */
const SAFB_CATS = [
  ['quality', '回答质量'],
  ['tool', '工具调用'],
  ['speed', '速度/成本'],
  ['ui', '界面体验'],
  ['bug', '问题/Bug'],
  ['other', '其他'],
];
function safbCatLabel(key) {
  const hit = SAFB_CATS.find(function (x) { return x[0] === key; });
  return hit ? hit[1] : '';
}
function safbParseNote(raw) {
  const s = String(raw || '');
  const m = s.match(/^【分类：([^】]+)】\s*/);
  if (!m) return {category: '', note: s};
  const hit = SAFB_CATS.find(function (x) { return x[1] === m[1]; });
  return {category: hit ? hit[0] : 'other', note: s.slice(m[0].length)};
}
function safbTimeText(ts) {
  try {
    let n = Number(ts);
    if (!n) return '—';
    const d = new Date(n > 1e12 ? n : n * 1000);
    if (isNaN(d.getTime())) return '—';
    const p = function (v) { return (v < 10 ? '0' : '') + v; };
    return (d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
  } catch (_) { return '—'; }
}
function agentSafbReturnToList() {
  openSheet('view-agent');
  const tab = document.querySelector('[data-agent-tab="10"]');
  if (tab) tab.click();
}
let agentSafb = { items: [], stats: {}, selected: '', q: '', cat: '', category: 'quality', includeSynthetic: false, signedOnly: false };

function agentRenderSafbCats() {
  const box = $('#agent-safb-cats');
  if (!box) return;
  const mk = function (key, label) {
    return '<button class="pill' + (agentSafb.cat === key ? ' on' : '')
      + '" data-safb-filter="' + key + '">' + esc(label) + '</button>';
  };
  box.innerHTML = mk('', '全部分类')
    + SAFB_CATS.map(function (x) { return mk(x[0], x[1]); }).join('');
}

async function agentLoadSafb() {
  const box = $('#agent-safb-list');
  if (!box) return;
  box.innerHTML = '<div class="agent-empty muted">读取 SA 反馈…</div>';
  const qs = '?limit=300' + (agentSafb.q ? '&q=' + encodeURIComponent(agentSafb.q) : '')
    + (agentSafb.includeSynthetic ? '&include_synthetic=1' : '')
    + (agentSafb.signedOnly ? '&signed_only=1' : '');
  try {
    const d = await api('/api/sa/feedback' + qs);
    agentSafb.items = (d && d.items) || [];
    agentSafb.stats = (d && d.stats) || {};
    agentSafb.counts = (d && d.counts) || {};
    agentSafb.selected = agentSafb.selected || '';
    const _n = document.querySelector('#agent-safb-n');
    if (_n) _n.textContent = String(agentSafb.items.length);
    const _c = (d && d.counts) || {};
    setLibStamp('safb', agentSafb.items.length,
      '真实 ' + String(_c.real || 0) + ' · 合成 ' + String(_c.synthetic || 0));
    agentRenderSafb();
  } catch (e) {
    box.innerHTML = '<div class="agent-empty muted">SA 反馈读取失败：' + esc(String(e && e.message || e)) + '</div>';
  }
}

function agentRenderSafb() {
  const box = $('#agent-safb-list');
  if (!box) return;
  agentRenderSafbCats();
  if (!agentSafb.items.length) {
    box.innerHTML = '<div class="agent-empty muted">还没有 SA run 反馈记录；先跑一次 SA 任务。</div>';
    return;
  }
  const filtered = agentSafb.cat
    ? agentSafb.items.filter(function (it) {
        return (it.human_category || safbParseNote(it.human_note).category) === agentSafb.cat;
      })
    : agentSafb.items;
  if (!filtered.length) {
    box.innerHTML = agentEmpty('该分类下还没有反馈记录。');
    return;
  }
  box.innerHTML = filtered.map(function (it) {
    const rid = String(it.run_id || '');
    const on = rid && rid === agentSafb.selected;
    const parsed = safbParseNote(it.human_note);
    const catLabel = safbCatLabel(it.human_category || parsed.category);
    return '<div class="agent-item" data-safb-item="' + esc(rid) + '">'
      + '<div class="agent-row"><span class="chip">SA</span>'
      + '<span class="muted">' + esc(rid || '(no run_id)') + '</span>'
      + '<span class="chip">' + esc(String(it.mode || '-')) + '</span>'
      + '<span class="chip">' + (it.ok ? 'ok' : 'fail') + '</span>'
      + (it.human_signed ? '<span class="chip">已签署 ' + esc(String(it.human_label || '')) + '</span>' : '')
      + (catLabel ? '<span class="chip">' + esc(catLabel) + '</span>' : '')
      + '<span class="muted">reward=' + esc(String(it.reward)) + '</span>'
      + '<span class="muted">human=' + esc(String(it.human_rating == null ? '-' : it.human_rating)) + '</span>'
      + '<span class="muted" style="margin-left:auto;white-space:nowrap">入库 ' + esc(safbTimeText(it.ts)) + '</span>'
      + '<button class="ghost" data-safb-select="' + esc(rid) + '">'
      + (on ? '已选中' : '选择反馈') + '</button>'
      + '</div><div>' + esc(String(it.task || '').slice(0, 220)) + '</div>'
      + (parsed.note ? '<div class="muted">' + esc(parsed.note.slice(0, 300)) + '</div>' : '')
      + '</div>';
  }).join('');
}

/* 「选择反馈」后打开的独立填写页（不是列表页内嵌编辑器）。 */
function agentRenderSafbForm() {
  const box = $('#agent-safb-form');
  if (!box) return;
  const it = agentSafb.items.find(function (x) {
    return String(x.run_id || '') === String(agentSafb.selected || '');
  });
  if (!it) {
    box.innerHTML = agentEmpty('未找到该反馈对应的 run；请返回列表重新选择。');
    return;
  }
  const parsed = safbParseNote(it.human_note);
  agentSafb.category = agentSafb.category || it.human_category || parsed.category || 'quality';
  const cur = agentSafb.category;
  const catBtns = SAFB_CATS.map(function (x) {
    return '<button class="pill' + (x[0] === cur ? ' on' : '')
      + '" data-safb-cat="' + x[0] + '">' + esc(x[1]) + '</button>';
  }).join('');
  const rating = it.human_rating == null ? 0 : Number(it.human_rating);
  const opt = function (v, label) {
    return '<option value="' + v + '"' + (Number(v) === rating ? ' selected' : '') + '>' + label + '</option>';
  };
  const meta = [String(it.mode || '-'), it.ok ? 'ok' : 'fail',
    'reward=' + String(it.reward)].join(' · ');
  box.innerHTML = '<div class="agent-item"><div class="agent-row"><span class="chip">SA</span>'
    + '<span class="muted">' + esc(String(it.run_id || '')) + '</span>'
    + '<span class="muted">' + esc(meta) + '</span></div>'
    + '<div id="agent-safb-run-detail" class="safb-run-detail"><div class="muted">读取问题过程与结果…</div></div>'
    + '<p><span class="muted">分类</span> <span id="agent-safb-cat-tags" class="sa-fb-cats">' + catBtns + '</span></p>'
    + '<p><label>评级 <select id="agent-safb-rating">'
    + opt(1, '+1 好') + opt(0, '0 中性') + opt(-1, '-1 差')
    + '</select></label></p>'
    + '<p><label>备注 <textarea id="agent-safb-note" rows="4" style="width:80%">' + esc(parsed.note) + '</textarea></label></p>'
    + '<p><button data-safb-submit="1">提交 SA 反馈</button>'
    + ' <button class="ghost" data-safb-cancel="1">返回反馈列表</button>'
    + ' <span class="muted" id="agent-safb-msg"></span></p></div>';
  agentLoadSafbRunDetail(String(it.run_id || ''));
}

function safbFmtSize(n) {
  const v = Number(n || 0);
  if (v >= 1024 * 1024) return (v / 1024 / 1024).toFixed(1) + ' MB';
  if (v >= 1024) return (v / 1024).toFixed(1) + ' KB';
  return v + ' B';
}

function safbExtractLinks(texts) {
  const out = [];
  const seen = {};
  texts.forEach(function (t) {
    const m = String(t || '').match(/https?:\/\/[^\s"'<>）)]+/g) || [];
    m.forEach(function (u) {
      const v = u.replace(/[.,;]+$/, '');
      if (!seen[v]) { seen[v] = true; out.push(v); }
    });
  });
  return out.slice(0, 20);
}

function agentRenderSafbRunDetail(latest, fallbackTask) {
  const box = $('#agent-safb-run-detail');
  if (!box) return;
  const run = latest || {};
  const arch = run.arch || {};
  const pub = arch.publication || {};
  const task = String(run.task || fallbackTask || '');
  const steps = Array.isArray(run.timeline) ? run.timeline : [];
  const finalText = String(run.final || run.answer || '');
  const links = safbExtractLinks([task, finalText].concat(
    steps.map(function (s) { return String((s && s.text) || ''); })));
  const sizeMap = {};
  (Array.isArray(arch.artifacts) ? arch.artifacts : []).forEach(function (a) {
    const nm = String((a && a.name) || '');
    if (nm) sizeMap[nm] = a && a.size;
  });
  const fileNames = [];
  const fileSeen = {};
  const pubFiles = (Array.isArray(pub.files) ? pub.files : []).map(function (n) {
    return String(n || '');
  }).filter(Boolean);
  const artFiles = (Array.isArray(arch.artifacts) ? arch.artifacts : []).map(function (a) {
    return String((a && a.name) || '');
  }).filter(Boolean);
  (pubFiles.length ? pubFiles : artFiles).forEach(function (v) {
    if (v && !fileSeen[v]) { fileSeen[v] = true; fileNames.push(v); }
  });
  const dir = String(pub.final_dir || '');
  let h = '';
  h += '<div class="safb-detail-sec"><div class="safb-detail-h">问题</div>'
    + '<div class="safb-detail-body">' + esc(task || '（无任务描述）') + '</div></div>';
  h += '<div class="safb-detail-sec"><div class="safb-detail-h">过程 <span class="muted">'
    + steps.length + ' 步</span></div>';
  if (!steps.length) {
    h += '<div class="muted">没有过程记录。</div>';
  } else {
    h += '<ol class="safb-steps">' + steps.slice(0, 120).map(function (s) {
      const ok = s && s.ok === false;
      let txt = String((s && s.text) || '');
      if (!txt) {
        const title = String((s && s.title) || '');
        const summary = String((s && s.summary) || '');
        txt = title ? (title + (summary ? '：' + summary : '')) : String((s && s.type) || '');
      }
      return '<li class="' + (ok ? 'bad' : '') + '">' + esc(txt) + '</li>';
    }).join('') + '</ol>';
    if (steps.length > 120) h += '<div class="muted">仅显示前 120 / ' + steps.length + ' 步。</div>';
  }
  h += '</div>';
  h += '<div class="safb-detail-sec"><div class="safb-detail-h">结果</div>'
    + '<pre class="safb-result">' + esc(finalText || '（无结果文本）') + '</pre></div>';
  h += '<div class="safb-detail-sec"><div class="safb-detail-h">文件 / 链接</div>';
  if (dir) {
    h += '<div class="safb-path">' + esc(dir)
      + ' <button class="ghost" data-safb-copy="' + esc(dir) + '">复制目录</button></div>';
  }
  if (fileNames.length) {
    h += '<div class="safb-files">' + fileNames.slice(0, 60).map(function (n) {
      const full = dir ? (dir + '\\' + n) : n;
      const sz = sizeMap[n] != null ? ' <span class="muted">' + esc(safbFmtSize(sizeMap[n])) + '</span>' : '';
      return '<span class="safb-file">' + esc(n) + sz
        + ' <button class="ghost" data-safb-copy="' + esc(full) + '">复制路径</button></span>';
    }).join('') + '</div>';
    if (fileNames.length > 60) h += '<div class="muted">仅显示前 60 / ' + fileNames.length + ' 个文件。</div>';
  } else if (!dir) {
    h += '<div class="muted">没有发布文件记录。</div>';
  } else {
    h += '<div class="muted">没有文件清单。</div>';
  }
  if (links.length) {
    h += '<div class="safb-links">' + links.map(function (u) {
      return '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + esc(u) + '</a>';
    }).join('') + '</div>';
  } else {
    h += '<div class="muted" style="margin-top:4px">没有检测到链接。</div>';
  }
  h += '</div>';
  box.innerHTML = h;
}

async function agentLoadSafbRunDetail(runId) {
  const box = $('#agent-safb-run-detail');
  if (!box) return;
  if (!runId) { box.innerHTML = '<div class="muted">该反馈没有关联 run，无法读取过程/结果。</div>'; return; }
  try {
    const d = await api('/api/sa/feedback/run?run_id=' + encodeURIComponent(runId));
    if (String(agentSafb.selected || '') !== String(runId)) return;
    const latest = (d && d.latest) || {};
    if (!latest || !Object.keys(latest).length) {
      box.innerHTML = '<div class="muted">未找到该 run 的过程/结果记录（可能已归档或清理）。</div>';
      return;
    }
    agentRenderSafbRunDetail(latest, '');
  } catch (e) {
    box.innerHTML = '<div class="muted">过程/结果读取失败：' + esc(String(e && e.message || e)) + '</div>';
  }
}

async function agentSubmitSafb() {
  if (!agentSafb.selected) return;
  const r = $('#agent-safb-rating');
  const n = $('#agent-safb-note');
  const msg = $('#agent-safb-msg');
  const rawNote = String((n && n.value) || '');
  try {
    const j = await api('/api/sa/feedback', { method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({run_id: agentSafb.selected,
        rating: Number((r && r.value) || 0), note: rawNote,
        category: agentSafb.category || 'other'}) });
    if (!j || !j.ok) throw new Error((j && j.error) || '反馈失败');
    agentSafb.selected = '';
    agentSafb.category = 'quality';
    await agentLoadSafb();
    agentSafbReturnToList();
  } catch (e) {
    if (msg) msg.textContent = '反馈失败：' + String(e && e.message || e);
  }
}

document.addEventListener('click', function (e) {
  const t = e.target && e.target.closest ? e.target.closest(
    '[data-safb-select],[data-safb-submit],[data-safb-cancel],[data-safb-filter],[data-safb-cat]') : null;
  if (!t) return;
  if (t.hasAttribute('data-safb-filter')) {
    agentSafb.cat = t.getAttribute('data-safb-filter') || '';
    agentRenderSafb();
  } else if (t.hasAttribute('data-safb-cat')) {
    agentSafb.category = t.getAttribute('data-safb-cat') || '';
    document.querySelectorAll('#agent-safb-cat-tags [data-safb-cat]').forEach(function (x) {
      x.classList.toggle('on', (x.getAttribute('data-safb-cat') || '') === agentSafb.category);
    });
  } else if (t.hasAttribute('data-safb-select')) {
    agentSafb.selected = t.getAttribute('data-safb-select') || '';
    const it = agentSafb.items.find(function (x) {
      return String(x.run_id || '') === String(agentSafb.selected || '');
    });
    agentSafb.category = it ? safbParseNote(it.human_note).category : '';
    agentRenderSafbForm();
    openSheet('view-agent-feedback-form');
  } else if (t.hasAttribute('data-safb-cancel')) {
    agentSafb.selected = '';
    agentSafbReturnToList();
  } else if (t.hasAttribute('data-safb-submit')) {
    agentSubmitSafb();
  }
});

document.addEventListener('click', function (e) {
  const t = e.target && e.target.closest ? e.target.closest('[data-safb-copy]') : null;
  if (!t) return;
  const text = t.getAttribute('data-safb-copy') || '';
  const old = t.textContent;
  try {
    if (window.__saCopySync && window.__saCopySync(text)) {
      t.textContent = '已复制';
      setTimeout(function () { t.textContent = old; }, 1200);
      return;
    }
    navigator.clipboard.writeText(text).then(function () {
      t.textContent = '已复制';
      setTimeout(function () { t.textContent = old; }, 1200);
    }).catch(function () { t.textContent = '复制失败'; });
  } catch (_) { t.textContent = '复制失败'; }
});

document.addEventListener('click', function (e) {
  if (e.target && e.target.id === 'agent-safb-refresh') {
    agentSafb.q = String((document.querySelector('#agent-safb-q') || {}).value || '');
    agentLoadSafb();
  }
});

document.addEventListener('input', function (e) {
  if (e.target && e.target.id === 'agent-safb-q') {
    agentSafb.q = String(e.target.value || '');
  }
});

document.addEventListener('change', function (e) {
  if (e.target && e.target.id === 'agent-safb-q') {
    agentSafb.q = String(e.target.value || '');
    agentLoadSafb();
  }
  if (e.target && e.target.id === 'agent-safb-synthetic') {
    agentSafb.includeSynthetic = !!e.target.checked;
    agentLoadSafb();
  }
  if (e.target && e.target.id === 'agent-safb-signed-only') {
    agentSafb.signedOnly = !!e.target.checked;
    agentLoadSafb();
  }
});

document.addEventListener('keydown', function (e) {
  if (e.target && e.target.id === 'agent-safb-q' && e.key === 'Enter') {
    e.preventDefault();
    agentSafb.q = String(e.target.value || '');
    agentLoadSafb();
  }
});


function agentRenderTasks() {
  const box = $('#agent-tasks');
  if (!box) return;
  const n = $('#agent-task-n');
  if (n) n.textContent = String(agentTasks.length);
  if (!agentTasks.length) {
    box.innerHTML = agentEmpty('队列为空。引擎跑完会自反馈入队；也可点「提交用户任务…」。');
    return;
  }
  const doneIds = new Set(agentResults.map(r => String(r.task_id || '')));
  const rows = _activeFirst(agentTasks, t => !doneIds.has(String(t.id || '')), _agentTs).map(t => {
    const kind = String(t.kind || 'task');
    const sev = String(t.severity || 'med');
    const title = String(t.title || t.id || '(无标题)');
    const src = t.source_run ? ('源跑次 ' + String(t.source_run)) : '无源跑次';
    const st = doneIds.has(String(t.id || '')) ? '已消费' : '待消费';
    const when = fmtTs(t.ts);
    return '<div class="agent-item">'
      + '<div class="agent-row"><span class="chip">' + esc(kind) + '</span>'
      + '<span class="chip sev-' + esc(sev) + '">' + esc(sev) + '</span>'
      + '<span class="chip">' + esc(st) + '</span>'
      + '<span class="agent-t">' + esc(title) + '</span></div>'
      + '<div class="agent-meta"><span>' + esc(String(t.id || '—'))
      + '</span><span>' + esc(src) + '</span>'
      + '<span>' + (when ? ('创建 ' + esc(when)) : '创建时间未知') + '</span>'
      + '</div>'
      + agentDetailHtml(t.detail)
      + '</div>';
  });
  box.innerHTML = rows.join('');
}

function agentRenderResults() {
  const box = $('#agent-results');
  if (!box) return;
  const n = $('#agent-result-n');
  if (n) n.textContent = String(agentResults.length);
  if (!agentResults.length) {
    box.innerHTML = agentEmpty('还没有消费者结果。点「运行消费者」处理未消费任务。');
    return;
  }
  const rows = _activeFirst(agentResults, null, _agentTs).map(r => {
    const title = String(r.title || r.task_id || '(无标题)');
    const status = String(r.status || '—');
    const act = String(r.action || '');
    const when = fmtTs(r.ts);
    return '<div class="agent-item">'
      + '<div class="agent-row"><span class="chip">' + esc(String(r.kind || 'task'))
      + '</span><span class="chip">' + esc(status) + '</span>'
      + '<span class="agent-t">' + esc(title) + '</span></div>'
      + '<div class="agent-meta"><span>task ' + esc(String(r.task_id || '—'))
      + '</span>' + (r.source_run ? ('<span>源跑次 ' + esc(String(r.source_run)) + '</span>') : '')
      + (r.ts ? ('<span>处理 ' + esc(when) + '</span>') : '<span>处理时间未知</span>')
      + '</div>'
      + (act ? '<div class="agent-q">' + esc(act) + '</div>' : '')
      + '</div>';
  });
  box.innerHTML = rows.join('');
}

function confPct(v) {
  if (v == null || v === '') return null;
  const m = {high: 90, medium: 70, low: 40, verified: 95, unknown: 50};
  let n = Number(v);
  if (!Number.isFinite(n)) n = m[String(v).trim().toLowerCase()];
  if (!Number.isFinite(n)) return null;
  if (n <= 1) n = n * 100;
  return Math.max(0, Math.min(100, Math.round(n)));
}

function agentRenderKnowledge() {
  const box = $('#agent-knowledge');
  if (!box) return;
  const n = $('#agent-kn-n');
  if (n) n.textContent = String(agentKnowledge.length);
  if (!agentKnowledge.length) {
    box.innerHTML = agentEmpty('知识库为空。点「知识检索」经 DSH 会话拉取官方/权威/最新资料。');
    return;
  }
  const rows = _activeFirst(agentKnowledge, null, _agentTs).map(k => {
    const title = String(k.title || k.query || '(无标题)');
    const url = String(k.url || '');
    const safeUrl = publicUrl(url);
    const t = safeUrl
      ? '<a href="' + esc(safeUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(title) + '</a>'
      : (k.url_blocked ? ('<span class="muted">[不安全链接已拦截] ' + esc(title) + '</span>') : esc(title));
    const claim = String(k.claim || '');
    const flag = k.fetched ? '已爬取正文' : '仅检索';
    /* ★ 技术知识必须分别标「检索时间」和「爬取时间」：
       retrieved_at = Search 调用时间；fetched_at = Fetch/PDF 完成时间。
       老记录没有这两个字段，明确标「历史记录」而不是拿批次名冒充时间。 */
    const rAt = fmtTs(k.retrieved_at);
    const fAt = fmtTs(k.fetched_at);
    const batch = String(k.run || '');
    const srcMap = {official:'官方', paper:'论文', community:'社区', other:'其他'};
    const src = srcMap[String(k.source_type || '')] || '';
    const _cf = confPct(k.confidence);
    const conf = (_cf != null) ? ('置信 ' + _cf + '%') : '';
    const pub = String(k.published || '').slice(0, 10);
    const pdfName = String(k.pdf_name || '');
    const pdfOk = /^[A-Za-z0-9_.-]+\.pdf$/.test(pdfName);
    const pdfLink = pdfOk
      ? '<a class="chip" href="/api/agent/knowledge/pdf?name=' + encodeURIComponent(pdfName)
        + '" target="_blank" rel="noopener noreferrer">PDF 原文</a>'
      : (publicUrl(k.pdf_url) ? '<a class="chip" href="' + esc(publicUrl(k.pdf_url)) + '" target="_blank" rel="noopener noreferrer">PDF 链接</a>' : '');
    const zh = String(k.zh_note || '');
    const triMap = {actionable:'可落地', already_applied:'已应用', evaluate:'待评估', observe:'观察'};
    const tri = triMap[String(k.triage || '')] || '';
    const action = String(k.action || '');
    return '<div class="agent-item">'
      + '<div class="agent-row"><span class="chip">' + esc(flag) + '</span>'
      + (src ? '<span class="chip">' + esc(src) + '</span>' : '')
      + (conf ? '<span class="chip">' + esc(conf) + '</span>' : '')
      + (tri ? '<span class="chip">' + esc(tri) + '</span>' : '')
      + (pdfLink ? pdfLink : '')
      + '<span class="agent-t">' + t + '</span></div>'
      + '<div class="agent-meta"><span>查询 ' + esc(String(k.query || '—'))
      + '</span>' + (pub ? '<span>发布 ' + esc(pub) + '</span>' : '')
      + (rAt ? '<span>检索 ' + esc(rAt) + '</span>'
             : '<span>检索时间未知（历史记录）</span>')
      + (fAt ? '<span>爬取 ' + esc(fAt) + '</span>'
             : (k.fetched ? '<span>爬取时间未知（历史记录）</span>'
                          : '<span>未爬取正文</span>'))
      + (batch ? '<span>批次 ' + esc(batch) + '</span>' : '')
      + '</div>'
      + (claim ? '<div class="agent-q">' + esc(claim) + '</div>' : '')
      + (action ? '<div class="agent-q"><b>落地动作</b>：' + esc(action) + '</div>' : '')
      + (zh ? '<div class="agent-q"><b>中文注释</b><br>' + esc(zh) + '</div>' : '')
      + agentDetailHtml(k.content)
      + '</div>';
  });
  box.innerHTML = rows.join('');
}

function agentRenderRun() {
  const box = $('#agent-runbox');
  if (!box) return;
  if (!agentLastRun) {
    box.innerHTML = agentEmpty('本次会话还没运行过消费者（运行结果只在本页显示；处理结果会进「消费者结果」）。');
    return;
  }
  const run = agentLastRun.run || {};
  const prop = agentLastRun.proposals || {};
  box.innerHTML = '<div class="agent-item">'
    + '<div class="agent-row"><span class="chip">triaged '
    + esc(String(run.triaged == null ? '—' : run.triaged)) + '</span>'
    + '<span class="chip">提案 ' + esc(String(prop.n == null ? '—' : prop.n)) + '</span>'
    + '<span class="agent-t">运行于 ' + esc(agentIsoShort(agentLastRun.at)) + '</span></div>'
    + '<div class="agent-meta"><span>提案文件 ' + esc(String(prop.path || '—'))
    + '</span></div>'
    + '<pre>' + esc(JSON.stringify(agentLastRun, null, 2).slice(0, 8000)) + '</pre>'
    + '</div>';
}

function agentRenderDsh() {
  const box = document.querySelector('#agent-dsh');
  const n = document.querySelector('#agent-dsh-n');
  // ★ 首次渲染后切到分页接口：旧接口只有 50 条且无 pinned 字段，
  //   导致「置顶」按钮状态永远显示为未置顶。用标志位防重入。
  if (!window.__saTabInited) {
    window.__saTabInited = 1;
    setTimeout(function () {
      if (typeof _saTabLoad === "function") _saTabLoad(true);
    }, 260);
  }
  let rows = [];
  (agentSaSessions || []).forEach(function (x) {
    rows.push({ kind: 'sa', x: x,
                ts: Number(x.updated_at || 0) });
  });
  (agentDsh || []).forEach(function (x) {
    rows.push({ kind: 'dsh', x: x,
                ts: Number(x.updated_at || x.created_at || 0) });
  });
  // ★ 树形：DSH 执行会话挂到它所绑定的 Super Agent 会话下面，
  //   而不是平级平铺 —— 用户视角「一个对话」应是一条主线，执行过程是它的分支。
  //   绑定表里存 `session-<uuid>`，列表里是 `dsh-current-session-<uuid>`，必须先归一化。
  const _normSid = function (s) {
    return String(s || "").replace(/^dsh-current-session-/, "").replace(/^session-/, "");
  };
  const saRows = [], dshRows = [];
  rows.forEach(function (r) { (r.kind === "sa" ? saRows : dshRows).push(r); });
  const _boundKey = {};
  saRows.forEach(function (r) {
    const d = (r.x.binding || {}).dsh_session_id;
    if (d) _boundKey[r.x.id] = _normSid(d);
  });
  // 统计每个 DSH 被执行会话被多少个 SA 绑定：>=3 视为**共享执行会话**，
  // 不挂到任何单个 SA 下（否则会随机挂给"第一个匹配的"，误导用户）。
  const _dshUse = {};
  Object.keys(_boundKey).forEach(function (sid) {
    const k = _boundKey[sid];
    if (k) _dshUse[k] = (_dshUse[k] || 0) + 1;
  });
  const _SHARED_MIN = 3;
  const _usedDsh = {};
  const tree = [];
  // ★ 用户要求「排序活跃在前」：运行中 > 置顶 > 最近更新
  saRows.sort(function (a, b) {
    const ra = String(a.x.status || "") === "running" ? 1 : 0;
    const rb = String(b.x.status || "") === "running" ? 1 : 0;
    if (ra !== rb) return rb - ra;
    const pa = a.x.pinned ? 1 : 0, pb = b.x.pinned ? 1 : 0;
    if (pa !== pb) return pb - pa;
    return b.ts - a.ts;
  });
  saRows.forEach(function (r) {
    tree.push({ kind: "sa", x: r.x, ts: r.ts, depth: 0 });
    const k = _boundKey[r.x.id];
    if (!k) return;
    if ((_dshUse[k] || 0) >= _SHARED_MIN) return;  // 共享执行会话不挂在单个 SA 下
    dshRows.forEach(function (dr) {
      if (_usedDsh[dr.x.id]) return;
      if (_normSid(dr.x.id) === k) {
        _usedDsh[dr.x.id] = 1;
        tree.push({ kind: "dsh", x: dr.x, ts: dr.ts, depth: 1 });
      }
    });
  });
  dshRows.sort(function (a, b) { return b.ts - a.ts; });
  dshRows.forEach(function (dr) {
    // orphan = 没有任何 Super Agent 会话绑定它（数据现实，不是缺陷）
    if (!_usedDsh[dr.x.id]) {
      const _k = _normSid(dr.x.id);
      const _shared = (_dshUse[_k] || 0) >= _SHARED_MIN;
      tree.push({ kind: "dsh", x: dr.x, ts: dr.ts, depth: 0,
                  orphan: !_shared, shared: _shared });
    }
  });
  rows = tree;
  if (n) n.textContent = String(rows.length);
  if (!box) return;
  if (!rows.length) { box.innerHTML = agentEmpty('还没有 Super Agent 会话。'); return; }
  box.innerHTML = rows.map(function (it) {
    const x = it.x || {};
    const when = fmtTs(it.ts || x.updated_at || x.created_at);
    if (it.kind === 'sa') {
      return '<div class="agent-item agent-dsh-item' + (x.pinned ? ' is-pin' : '')
        + '" data-sa-session="' + esc(x.id || '') + '">'
        + '<div class="agent-row"><span class="chip">Super Agent</span>'
        + '<span class="chip' + (String(x.status || '') === 'running' ? ' chip-run' : '')
        + '">' + (String(x.status || '') === 'running' ? '进行中' : '历史会话') + '</span>'
        + (x.pinned ? '<span class="chip">★ 置顶</span>' : '')
        + '<span class="agent-t">' + esc(x.title || x.last_task || x.id) + '</span>'
        + '<span class="agent-acts">'
        + '<button type="button" data-sa-act="pin" data-sid="' + esc(x.id || '') + '">'
        + (x.pinned ? '取消置顶' : '置顶') + '</button>'
        + '<button type="button" data-sa-act="rename" data-sid="' + esc(x.id || '') + '">重命名</button>'
        + '<button type="button" data-sa-act="del" data-sid="' + esc(x.id || '') + '">删除</button>'
        + '</span></div>'
        + '<div class="agent-meta"><span>RUN ID：' + esc(x.run_id || '—') + '</span>'
        + '<span>会话 ID：' + esc(x.id || '') + '</span>'
        + (when ? '<span>更新 ' + esc(when) + '</span>' : '<span>时间未知</span>')
        + '<span>' + esc(String(x.n || 0)) + ' 轮</span></div>'
        + '<div class="agent-q">点此查看历史会话</div></div>';
    }
    const st = String(x.last_status || '');
    const label = x.running ? '运行中' :
      ((x.stale || st === 'interrupted' || st === 'canceled') ? '中断' :
        (st === 'error' ? '失败' : (st === 'queued' ? '排队' : '完成')));
    return '<div class="agent-item agent-dsh-item' + (it.depth ? ' is-child' : '')
      + '" data-dsh-chat="' + esc(x.id || '') + '">'
      + '<div class="agent-row"><span class="chip">' + (x.external === 'dsh-current' ? '当前对话' : 'DSH') + '</span>'
      + (it.orphan ? '<span class="chip chip-warn" title="没有任何 Super Agent 会话绑定它；在该会话执行一次任务会自动补上绑定">未关联</span>' : '')
      + (it.shared ? '<span class="chip" title="多个 Super Agent 会话共用这个执行会话">共享执行</span>' : '')
      + (x.system ? '<span class="chip" title="系统任务：自动巡检/入口包装消息，不是用户自然对话">系统任务</span>' : '')
      + '<span class="chip' + (x.running ? ' gh-bad' : '') + '">' + esc(label) + '</span>'
      + '<span class="agent-t">' + esc(x.title || x.last_task || x.id) + '</span></div>'
      + '<div class="agent-meta"><span>' + esc(x.id || '') + '</span>'
      + (when ? '<span>更新 ' + esc(when) + '</span>' : '<span>时间未知</span>')
      + (x.start_seq ? '<span>入口 ' + esc(String(x.start_seq)) + '</span>' : '')
      + '<span>' + esc(String(x.turns || 0)) + ' 轮</span>'
      + (x.artifacts ? '<span>产物 ' + esc(String(x.artifacts)) + '</span>' : '')
      + '</div>'
      + '<div class="agent-q">点此打开/续聊</div></div>';
  }).join('');
}

/* 产物标题可读化：去掉 `run_20261117_095434_23496_55628e51_` 这类机器前缀。
   原始 title 形如 `run_20261117_095434_23496_55628e51_LAMOST等…trace · json`，
   直接显示既占宽又看不出内容。 */
function _saOutTitle(x) {
  let s = String((x && (x.title || x.stamp || x.question || x.name)) || "");
  s = s.replace(/^run_\d{8}_\d{6}_\d+_[0-9a-z]{6,12}_/i, "");
  s = s.replace(/^run_\d{8}_\d{6}_\d+_/i, "");
  return s.trim() || String((x && x.name) || "");
}

/* 从产物名里提取 run 标识（时间戳）。
   实测 300 条产物里 298 条带此格式（99%），三种写法：
     run_20261117_095434_23496_55628e51_标题
     20261116_225836_c26f9b_标题
     20261115_184054_标题
   统一退到「只取时间戳」—— 只到秒级，同秒不同 run 会被并成一组的概率极低且无害。 */
function _saOutRunId(x) {
  const s = String((x && (x.stamp || x.name || x.title || x.question)) || "");
  const m = s.match(/(?:run_)?(\d{8}_\d{6})/);
  return m ? m[1] : "";
}

function _saOutRunLabel(rid) {
  if (!rid || rid === "_other") return "未归组";
  const m = String(rid).match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})/);
  if (!m) return rid;
  return m[2] + "-" + m[3] + " " + m[4] + ":" + m[5];
}

function agentRenderDshArt() {
  const box = document.querySelector('#agent-dsh-art');
  const n = document.querySelector('#agent-dsh-art-n');
  const rows = [];
  (agentDshArt || []).forEach(function (x) {
    rows.push({ kind: 'dsh-art', x: x, ts: _agentTs(x) });
  });
  (agentSaOutputs || []).forEach(function (x) {
    rows.push({ kind: 'output', x: x, ts: _agentTs(x) });
  });
  rows.sort(function (a, b) { return b.ts - a.ts; });
  if (n) n.textContent = String(rows.length);
  if (!box) return;
  if (!rows.length) { box.innerHTML = agentEmpty('还没有 Super Agent 产物。'); return; }
  // 产物按 run 分组：同一 run 的多份产物（trace/md/json…）原先平铺在一起，
  // 名字几乎一样，看不出是一批的。dsh-art 保持平铺排在最前。
  const _outRows = rows.filter(function (it) { return it.kind === 'output'; });
  const _artRows = rows.filter(function (it) { return it.kind !== 'output'; });
  const _groups = {};
  _outRows.forEach(function (it) {
    const rid = _saOutRunId(it.x) || "_other";
    (_groups[rid] = _groups[rid] || []).push(it);
  });
  const _groupKeys = Object.keys(_groups).sort(function (a, b) {
    if (a === "_other") return 1;
    if (b === "_other") return -1;
    return a < b ? 1 : (a > b ? -1 : 0);
  });

  function _outRowHtml(it) {
    const x = it.x || {};
    if (it.kind === 'output') {
      const when = fmtTs(it.ts);
      const _outRid = String(x.stamp || x.run_id || _saOutRunId(x) || '');
      return '<div class="agent-item agent-dsh-art-item" data-name="' + esc(x.name || '') + '">'
        + '<div class="agent-row"><span class="chip">历史产物</span>'
        + '<span class="chip">' + esc(x.kind || 'md') + '</span>'
        + '<span class="agent-t">' + esc(_saOutTitle(x)) + '</span></div>'
        + '<div class="agent-meta">'
        + '<span>RUN ID：' + esc(_outRid || '—') + '</span>'
        + (when ? '<span>生成 ' + esc(when) + '</span>' : '')
        + '<span>' + esc(String(x.size || 0)) + ' B</span>'
        + (x.layer ? '<span>层 ' + esc(x.layer) + '</span>' : '')
        // ★ 2026-11-17：有旁路文件（.sa_link.json）才显示归属，
        //   读不到就不显示 —— 引擎与 SA 两条线，不猜关系。
        + (x.session_id ? '<span class="sa-out-owner">来自会话 '
            + esc(String(x.session_id).slice(0, 26)) + '</span>' : '')
        + '</div></div>';
    }
    const when = fmtTs(x.ts);
    const st = x.running ? '运行中' : (x.ok === true ? '完成' : (x.ok === false ? '失败' : '产物'));
    return '<div class="agent-item agent-dsh-art-item" data-dsh-art="' + esc(x.id || '') + '">'
      + '<div class="agent-row"><span class="chip">产物</span>'
      + '<span class="chip">' + esc(st) + '</span>'
      + '<span class="agent-t">' + esc(x.title || x.task || x.id) + '</span></div>'
      + '<div class="agent-meta"><span>RUN ID：' + esc(x.run_id || x.id || '') + '</span>'
      + (when ? '<span>生成 ' + esc(when) + '</span>' : '<span>生成时间未知</span>')
      + '<span>' + esc(String(x.size || 0)) + ' B</span>'
      + ((x.task_title || x.session_title) ? '<span>任务 ' + esc(x.task_title || x.session_title) + '</span>' : '')
      + '</div>'
      + ((x.task_title || x.session_title) ? '<div class="prop-actions"><button class="ghost" data-art-session="' + esc(x.id || '') + '">打开关联任务</button></div>' : '')
      + '</div>';
  }

  box.innerHTML = _artRows.map(_outRowHtml).join("")
    + _groupKeys.map(function (rid) {
      const items = _groups[rid];
      const head = '<div class="sa-out-group">'
        + '<span class="sa-out-group-t">' + esc(_saOutRunLabel(rid)) + "</span>"
        + '<span class="sa-out-group-n">' + items.length + " 份</span></div>";
      return head + items.map(_outRowHtml).join("");
    }).join("");
}

function agentRenderProps() {
  const box = document.querySelector('#agent-proposals');
  const n = document.querySelector('#agent-prop-n');
  if (!box) return;
  if (!agentProps.length) {
    box.innerHTML = agentEmpty('还没有修复提案。点「DSH 全流程闭环」生成提案。');
    return;
  }
  const ST = {pending: '待确认', confirmed: '已确认待修复', applied: '已应用', failed: '失败', rolled_back: '已回退', rejected: '已拒绝不修', superseded: '已另行处理', expired: '已过期'};
  const counts = {pending: 0, confirmed: 0, applied: 0, failed: 0, rolled_back: 0,
                  rejected: 0, superseded: 0, expired: 0};
  agentProps.forEach(function (x) { const k = String(x.status || 'pending'); counts[k] = (counts[k] || 0) + 1; });
  const _st = function (x) { return String((x || {}).status || 'pending'); };
  const pendingN = (counts.pending || 0) + (counts.confirmed || 0);
  const failedN = (counts.failed || 0) + (counts.rolled_back || 0);
  const closedN = (counts.rejected || 0) + (counts.superseded || 0);
  const expiredN = counts.expired || 0;
  if (n) n.textContent = String(agentProps.length - expiredN);
  let sumHtml = '<div class="agent-meta" style="padding:6px 2px 8px;gap:10px">'
    + '<span>待处理 ' + esc(String(pendingN)) + '</span>'
    + '<span>失败/可重试 ' + esc(String(failedN)) + '</span>'
    + '<span>已应用 ' + esc(String(counts.applied || 0)) + '</span>'
    + '<span>已关闭 ' + esc(String(closedN)) + '</span>'
    + '<span>过期/去重 ' + esc(String(expiredN)) + '</span>'
    + '<span>总计 ' + esc(String(agentProps.length)) + '</span></div>';
  let rows = agentProps.slice();
  if (propFilter === 'active') rows = rows.filter(function (x) { const st = _st(x); return st === 'pending' || st === 'confirmed' || st === 'failed' || st === 'rolled_back'; });
  else if (propFilter === 'pending') rows = rows.filter(function (x) { const st = _st(x); return st === 'pending' || st === 'confirmed'; });
  else if (propFilter === 'failed') rows = rows.filter(function (x) { const st = _st(x); return st === 'failed' || st === 'rolled_back'; });
  else if (propFilter === 'applied') rows = rows.filter(function (x) { return _st(x) === 'applied'; });
  else if (propFilter === 'closed') rows = rows.filter(function (x) { const st = _st(x); return st === 'rejected' || st === 'superseded'; });
  else if (propFilter === 'expired') rows = rows.filter(function (x) { return _st(x) === 'expired'; });
  const q = String(propQuery || '').trim().toLowerCase();
  if (q) rows = rows.filter(function (x) {
    const t = x.task || {};
    const hit = [x.id, t.title, t.detail, x.plan, x.resolution_reason,
                 (x.triage || {}).category, (x.triage || {}).reason]
      .map(function (v) { return String(v || '').toLowerCase(); }).join(' ');
    return hit.indexOf(q) >= 0;
  });
  const PR = {P0: 0, P1: 1, P2: 2, P3: 3};
  rows.sort(function (a, b) {
    const pa = (PR[(a.triage || {}).priority] == null ? 9 : PR[(a.triage || {}).priority]);
    const pb = (PR[(b.triage || {}).priority] == null ? 9 : PR[(b.triage || {}).priority]);
    const aa = (_st(a) === 'pending' || _st(a) === 'confirmed') ? 0 : 1;
    const bb = (_st(b) === 'pending' || _st(b) === 'confirmed') ? 0 : 1;
    if (aa !== bb) return aa - bb;
    if (pa !== pb) return pa - pb;
    return Number(b.ts || 0) - Number(a.ts || 0);
  });
  let html = sumHtml + (rows.length ? '' : agentEmpty('当前筛选条件下没有提案。'));
  rows.slice(0, propLimit).forEach(function (x) {
    const when = fmtTs(x.ts); const st = _st(x);
    let acts = '';
    if (st === 'pending') {
      acts = (x.plan_gap
        ? '<button class="ghost" data-prop-plan="' + esc(x.id) + '">补充方案</button>'
        : '<button class="ghost" data-prop-confirm="' + esc(x.id) + '">我确认</button>'
          + '<button class="ghost" data-prop-auto="' + esc(x.id) + '">DSH 自动代理</button>'
          + '<button class="ghost" data-prop-split="' + esc(x.id) + '">拆分提案</button>')
        + '<button class="ghost" data-prop-reject="' + esc(x.id) + '">不修复</button>'
        + '<button class="ghost" data-prop-superseded="' + esc(x.id) + '">已另行处理</button>';
    } else if (st === 'confirmed') {
      acts = (x.plan_gap
        ? '<span class="muted">方案待补充，未执行修复</span>'
          + '<button class="ghost" data-prop-plan="' + esc(x.id) + '">补充方案</button>'
        : '<span class="muted">已确认，等待 DSH 自动修复</span>')
        + '<button class="ghost" data-prop-reject="' + esc(x.id) + '">不修复</button>'
        + '<button class="ghost" data-prop-superseded="' + esc(x.id) + '">已另行处理</button>';
    } else if (st === 'applied') {
      acts = '<button class="ghost danger" data-prop-rollback="' + esc(x.id) + '">回退并撤销修复</button>';
      if (x.acceptance) acts += '<button class="ghost" data-acceptance="' + esc(x.id) + '">验收对话</button>';
    } else if (st === 'rejected' || st === 'superseded') {
      acts = '<button class="ghost" data-prop-reopen="' + esc(x.id) + '">重新打开</button>';
    } else if (st === 'failed' || st === 'rolled_back') {
      acts = '<button class="ghost" data-prop-reopen="' + esc(x.id) + '">重新打开/重试修复</button>'
        + '<button class="ghost" data-prop-reject="' + esc(x.id) + '">不修复</button>'
        + '<button class="ghost" data-prop-superseded="' + esc(x.id) + '">已另行处理</button>';
    }
    const tri = x.triage || {};
    const _res = x.result || (x.last_failure || {}).result || {};
    const _sec = (x.security || (x.last_failure || {}).security || {});
    const _failWhy = String((_res.repair || {}).why || (_res.security || {}).why ||
      (((_sec.findings || []).length) ? ('安全审查命中 ' + _sec.findings.length + ' 项') : ''));
    const _plan = String(x.plan || '');
    const _expanded = !!propExpanded[x.id];
    const _short = _plan.length > 420 ? (_plan.slice(0, 420) + '…') : _plan;
    const _detail = _expanded ? _plan : _short;
    html += '<div class="agent-item" data-prop-open="' + esc(x.id) + '">'
      + '<div class="agent-row"><span class="chip">' + esc(tri.priority || 'P2') + '</span>'
      + '<span class="chip">' + esc(tri.category || 'other') + '</span>'
      + '<span class="chip st-' + esc(st) + '">' + esc(ST[st] || st) + '</span>'
      + (x.plan_gap ? '<span class="chip">方案待补</span>' : '')
      + (x.self_learned ? '<span class="chip">自学习</span>' : '')
      + '<span class="agent-t">' + esc((x.task || {}).title || x.id) + '</span></div>'
      + '<div class="agent-meta"><span>' + esc(x.id || '') + '</span>'
      + (when ? '<span>创建 ' + esc(when) + '</span>' : '<span>创建时间未知</span>')
      + (x.version ? '<span>版本 ' + esc(x.version) + '</span>' : '')
      + (x.artifact ? '<span>产物 ' + esc(String(x.artifact).split(String.fromCharCode(92)).pop()) + '</span>' : '')
      + (x.expired_reason ? '<span>过期：' + esc(x.expired_reason) + '</span>' : '')
      + (tri.reason ? '<span>分诊：' + esc(tri.reason) + '</span>' : '')
      + (tri.auto_decision ? '<span>路由：' + esc(tri.auto_decision === 'auto' ? '自动修复' : '人工确认') + '</span>' : '')
      + (x.resolution_reason ? '<span>关闭原因：' + esc(String(x.resolution_reason).slice(0, 160)) + '</span>' : '')
      + (_failWhy ? '<span>失败原因：' + esc(_failWhy.slice(0, 200)) + '</span>' : '')
      + (x.conversation_id ? '<span>对话 ' + esc(x.conversation_id) + '</span>' : '')
      + (function () {
          const ra = (x.reassessments || []).slice(-1)[0];
          if (!ra) return '';
          const v = ra.verdict === 'resolved' ? '已消解' : ra.verdict === 'improved' ? '有改善' : '未变化';
          return '<span>复核 ' + esc(v) + ' · ' + esc(String(ra.current == null ? '—' : ra.current)) + '</span>';
        })()
      + '</div>'
      + '<div class="agent-q">' + esc(_detail) + '</div>'
      + (_plan.length > 420 ? '<div class="prop-actions"><button class="ghost" data-prop-expand="' + esc(x.id) + '">' + (_expanded ? '收起详情' : '展开详情') + '</button></div>' : '')
      + '<div class="prop-actions">' + acts + '</div></div>';
  });
  if (rows.length > propLimit) html += '<div class="prop-actions"><button class="ghost" data-prop-more="1">加载更多（剩余 ' + esc(String(rows.length - propLimit)) + '）</button></div>';
  if (propFilter !== 'expired' && propFilter !== 'all' && expiredN > 0) {
    html += '<div class="agent-meta" style="padding:8px 2px;gap:10px"><span>已过期/去重 ' + esc(String(expiredN)) + ' 条默认隐藏，可在筛选器切换</span></div>';
  }
  box.innerHTML = html;
}

function agentV2ParetoSvg(d) {
  const pts = (d && d.points) || [];
  if (!pts.length) return '';
  const W = 1000, H = 270, L = 70, R = 26, T = 28, B = 54;
  const XMIN = 0, XMAX = (Number(d && d.x_max) > 0 ? Number(d.x_max) : 200000);
  const x0 = L, x1 = W - R, y0 = H - B, y1 = T;
  const clamp01 = function (v) { return Math.max(0, Math.min(1, Number(v) || 0)); };
  function X(p) { return x0 + ((Math.max(XMIN, Math.min(Number(p.tokens) || 0, XMAX)) - XMIN) / (XMAX - XMIN)) * (x1 - x0); }
  function Y(p) { return y0 - clamp01(p.low) * (y0 - y1); }
  function fmtT(v) { return v >= 1000 ? Math.round(v / 1000) + 'k' : String(Math.round(v)); }
  function fmtQ(v) { return Number(v || 0).toFixed(2); }
  const rec = d.recommended || {};
  const fr = (d.frontier || []).slice().sort(function (a, b) { return (a.tokens || 0) - (b.tokens || 0); });
  const over = pts.filter(function (p) { return (Number(p.tokens) || 0) > XMAX; }).length;
  const under = pts.filter(function (p) { return (Number(p.tokens) || 0) < XMIN; }).length;
  let s = '<svg class="agent-pareto-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="V2 观测质量-成本前沿（非能力评测；x 轴按数据自适应）">';
  for (let i = 0; i <= 4; i++) {
    const tx = x0 + (x1 - x0) * i / 4;
    s += '<line x1="' + tx.toFixed(1) + '" y1="' + y1 + '" x2="' + tx.toFixed(1) + '" y2="' + y0 + '" stroke="currentColor" opacity=".08"/>';
    s += '<text x="' + tx.toFixed(1) + '" y="' + (y0 + 15) + '" text-anchor="middle" font-size="9" fill="currentColor" opacity=".6">' + esc(fmtT(XMIN + (XMAX - XMIN) * i / 4)) + '</text>';
    const ty = y0 - (y0 - y1) * i / 4;
    s += '<line x1="' + x0 + '" y1="' + ty.toFixed(1) + '" x2="' + x1 + '" y2="' + ty.toFixed(1) + '" stroke="currentColor" opacity=".08"/>';
    s += '<text x="' + (x0 - 7) + '" y="' + (ty + 3.5).toFixed(1) + '" text-anchor="end" font-size="9" fill="currentColor" opacity=".6">' + esc(fmtQ(i / 4)) + '</text>';
  }
  s += '<line x1="' + x0 + '" y1="' + y0 + '" x2="' + x1 + '" y2="' + y0 + '" stroke="currentColor" opacity=".4"/>';
  s += '<line x1="' + x0 + '" y1="' + y1 + '" x2="' + x0 + '" y2="' + y0 + '" stroke="currentColor" opacity=".4"/>';
  s += '<text x="' + ((x0 + x1) / 2) + '" y="' + (H - 24) + '" text-anchor="middle" font-size="9.5" fill="currentColor" opacity=".85">成本（tokens，0–200k）</text>';
  s += '<text x="14" y="' + ((y0 + y1) / 2) + '" transform="rotate(-90 18 ' + ((y0 + y1) / 2) + ')" text-anchor="middle" font-size="9.5" fill="currentColor" opacity=".85">质量下界（0–1）</text>';
  s += '<g font-size="9.5" fill="currentColor" opacity=".85">'
    + '<circle cx="' + (W - 280) + '" cy="14" r="3.5" fill="var(--accent)"/><text x="' + (W - 272) + '" y="18">观测推荐</text>'
    + '<circle cx="' + (W - 220) + '" cy="14" r="3.5" fill="var(--accent-hi)"/><text x="' + (W - 212) + '" y="18">前沿</text>'
    + '<circle cx="' + (W - 160) + '" cy="14" r="3" fill="currentColor" opacity=".45"/><text x="' + (W - 152) + '" y="18">其他</text>'
    + '<line x1="' + (W - 95) + '" y1="14" x2="' + (W - 78) + '" y2="14" stroke="currentColor" opacity=".35" stroke-dasharray="3 3"/><text x="' + (W - 72) + '" y="18">趋势</text>'
    + '</g>';
  const trendN = 6;
  const buckets = {};
  pts.forEach(function (p) {
    const t = Number(p.tokens) || 0;
    if (t < XMIN || t > XMAX) return;
    const b = Math.min(trendN - 1, Math.floor((t - XMIN) / (XMAX - XMIN) * trendN));
    (buckets[b] = buckets[b] || []).push(Number(p.low) || 0);
  });
  const trend = Object.keys(buckets).map(Number).sort(function (a, b) { return a - b; }).map(function (b) {
    const arr = buckets[b].slice().sort(function (x, y) { return x - y; });
    const med = arr[Math.floor(arr.length / 2)];
    return { x: x0 + (b + 0.5) / trendN * (x1 - x0), y: y0 - clamp01(med) * (y0 - y1), n: arr.length };
  });
  if (trend.length > 1) {
    let dpath = 'M' + trend[0].x.toFixed(1) + ',' + trend[0].y.toFixed(1);
    for (let ti = 1; ti < trend.length; ti++) {
      const pv = trend[ti - 1], cu = trend[ti];
      const mx = ((pv.x + cu.x) / 2).toFixed(1);
      dpath += ' C' + mx + ',' + pv.y.toFixed(1) + ' ' + mx + ',' + cu.y.toFixed(1) + ' ' + cu.x.toFixed(1) + ',' + cu.y.toFixed(1);
    }
    s += '<path d="' + dpath + '" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="6 4" opacity=".5"/>';
  }
  if (fr.length > 1) {
    s += '<polyline fill="none" stroke="var(--accent)" stroke-width="1.8" opacity=".85" points="'
      + fr.map(function (p) { return X(p).toFixed(1) + ',' + Y(p).toFixed(1); }).join(' ') + '"/>';
  }
  pts.forEach(function (p, i) {
    const isRec = rec && p.template === rec.template;
    const isFront = fr.some(function (q) { return q.template === p.template; });
    const cx = X(p), cy = Y(p);
    const clamped = (Number(p.tokens) || 0) > XMAX;
    s += '<circle cx="' + cx.toFixed(1) + '" cy="' + cy.toFixed(1) + '" r="' + (isRec ? 5 : isFront ? 4 : 2.6) + '" fill="' + (isRec ? 'var(--accent)' : isFront ? 'var(--accent-hi)' : 'currentColor') + '" opacity="' + (isFront ? '.95' : (clamped ? '.5' : '.35')) + '"><title>' + esc(String(p.template || '')) + ' · tokens ' + esc(String(Math.round(p.tokens || 0))) + ' · quality低界 ' + esc(fmtQ(p.low)) + ' · n=' + esc(String(p.n || 0)) + '</title></circle>';
    if (isRec || isFront) {
      const label = String(p.template || '');
      const short = label.length > 18 ? label.slice(0, 17) + '…' : label;
      let ly = cy + (i % 2 === 0 ? -8 : 14);
      if (ly < T + 12) ly = cy + 14;
      if (ly > y0 - 3) ly = cy - 10;
      const lx = cx > (x1 - 90) ? cx - 6 : cx + 6;
      const anchor = cx > (x1 - 90) ? 'end' : 'start';
      s += '<text x="' + lx.toFixed(1) + '" y="' + ly.toFixed(1) + '" text-anchor="' + anchor + '" font-size="8.5" fill="currentColor" opacity=".9">' + esc(short) + '</text>';
    }
    if (clamped) {
      s += '<text x="' + (x1 - 1) + '" y="' + (cy + 3).toFixed(1) + '" text-anchor="end" font-size="9" fill="currentColor" opacity=".55">→</text>';
    } else if ((Number(p.tokens) || 0) < XMIN) {
      s += '<text x="' + (x0 + 1) + '" y="' + (cy + 3).toFixed(1) + '" text-anchor="start" font-size="9" fill="currentColor" opacity=".55">←</text>';
    }
  });
  s += '<text x="' + x1 + '" y="' + (H - 6) + '" text-anchor="end" font-size="8.5" fill="currentColor" opacity=".55">非支配 ' + fr.length + ' / 总 ' + pts.length + '；X 范围 0–200k；虚线=分箱中位数趋势' + ((over || under) ? '，超出 ' + (over + under) + ' 点贴边（实际 ' + fmtT(Math.min.apply(null, pts.map(function (p) { return Number(p.tokens) || 0; }))) + '–' + fmtT(Math.max.apply(null, pts.map(function (p) { return Number(p.tokens) || 0; }))) + '）' : '') + '</text>';
  return s + '</svg>';
}

function capabilityParetoSvg(d) {
  const P = (d && d.points) || {};
  const arms = Object.keys(P);
  if (!arms.length) return '';
  const W = 1000, H = 320, L = 84, R = 30, T = 40, B = 66;
  const xs = arms.map(function (a) { return Number((P[a] || {}).tokens_mean) || 0; });
  const qs = arms.map(function (a) { return Number((P[a] || {}).quality_mean) || 0; });
  const cis = arms.map(function (a) { return Math.abs(Number((P[a] || {}).quality_ci95) || 0); });
  const xmax = Math.max(50000, Math.ceil((Math.max.apply(null, xs) * 1.12) / 10000) * 10000);
  let lo = Math.min.apply(null, qs.map(function (q, i) { return q - cis[i]; }));
  let hi = Math.max.apply(null, qs.map(function (q, i) { return q + cis[i]; }));
  lo = Math.max(0, lo - 0.06); hi = Math.min(1.0, hi + 0.06);
  if (hi - lo < 0.2) { const mid = (hi + lo) / 2; lo = Math.max(0, mid - 0.1); hi = Math.min(1, mid + 0.1); }
  const x0 = L, x1 = W - R, y0 = H - B, y1 = T;
  function X(v) { return x0 + Math.max(0, Math.min(1, (Number(v) || 0) / xmax)) * (x1 - x0); }
  function Y(v) { return y0 - Math.max(0, Math.min(1, (Number(v) - lo) / (hi - lo || 1))) * (y0 - y1); }
  function fmtT(v) { return v >= 1000 ? Math.round(v / 1000) + 'k' : String(Math.round(v)); }
  function fmtQ(v) { return Number(v || 0).toFixed(2); }
  const COLORS = ['var(--accent)', 'var(--accent-hi)', '#d08c2a', '#5a9e6f', '#9a6fd0'];
  let s = '<svg class="agent-pareto-svg agent-cap-pareto" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Meta-DGTF 能力帕累托（受控 A/B；质量均值 CI95 vs tokens）">';
  // grid
  for (let i = 0; i <= 4; i++) {
    const tx = x0 + (x1 - x0) * i / 4;
    s += '<line x1="' + tx.toFixed(1) + '" y1="' + y1 + '" x2="' + tx.toFixed(1) + '" y2="' + y0 + '" stroke="currentColor" opacity=".08"/>';
    s += '<text x="' + tx.toFixed(1) + '" y="' + (y0 + 15) + '" text-anchor="middle" font-size="9" fill="currentColor" opacity=".6">' + esc(fmtT(xmax * i / 4)) + '</text>';
    const ty = y0 - (y0 - y1) * i / 4;
    s += '<line x1="' + x0 + '" y1="' + ty.toFixed(1) + '" x2="' + x1 + '" y2="' + ty.toFixed(1) + '" stroke="currentColor" opacity=".08"/>';
    s += '<text x="' + (x0 - 8) + '" y="' + (ty + 3.5).toFixed(1) + '" text-anchor="end" font-size="9" fill="currentColor" opacity=".6">' + esc(fmtQ(lo + (hi - lo) * i / 4)) + '</text>';
  }
  s += '<line x1="' + x0 + '" y1="' + y0 + '" x2="' + x1 + '" y2="' + y0 + '" stroke="currentColor" opacity=".4"/>';
  s += '<line x1="' + x0 + '" y1="' + y1 + '" x2="' + x0 + '" y2="' + y0 + '" stroke="currentColor" opacity=".4"/>';
  s += '<text x="' + ((x0 + x1) / 2) + '" y="' + (H - 24) + '" text-anchor="middle" font-size="9.5" fill="currentColor" opacity=".85">成本（tokens 均值，自适应上限 ' + esc(fmtT(xmax)) + '）</text>';
  s += '<text x="16" y="' + ((y0 + y1) / 2) + '" transform="rotate(-90 20 ' + ((y0 + y1) / 2) + ')" text-anchor="middle" font-size="9.5" fill="currentColor" opacity=".85">质量（受控复合指标，均值 ± CI95）</text>';
  arms.forEach(function (a, i) {
    const p = P[a] || {};
    const x = X(p.tokens_mean), y = Y(p.quality_mean);
    const c = Number(p.quality_ci95) || 0;
    const yl = Y((Number(p.quality_mean) || 0) - c), yh = Y((Number(p.quality_mean) || 0) + c);
    const col = COLORS[i % COLORS.length];
    s += '<line x1="' + x.toFixed(1) + '" y1="' + yh.toFixed(1) + '" x2="' + x.toFixed(1) + '" y2="' + yl.toFixed(1) + '" stroke="' + col + '" stroke-width="2" opacity=".55"/>';
    s += '<line x1="' + (x - 5).toFixed(1) + '" y1="' + yh.toFixed(1) + '" x2="' + (x + 5).toFixed(1) + '" y2="' + yh.toFixed(1) + '" stroke="' + col + '" opacity=".55"/>';
    s += '<line x1="' + (x - 5).toFixed(1) + '" y1="' + yl.toFixed(1) + '" x2="' + (x + 5).toFixed(1) + '" y2="' + yl.toFixed(1) + '" stroke="' + col + '" opacity=".55"/>';
    s += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="5" fill="' + col + '"/>';
    s += '<text x="' + (x + 9).toFixed(1) + '" y="' + (y - 8).toFixed(1) + '" font-size="10.5" fill="' + col + '">' + esc(String(a)) + ' · n=' + esc(String(p.n || 0)) + '</text>';
    s += '<text x="' + (x + 9).toFixed(1) + '" y="' + (y + 4).toFixed(1) + '" font-size="9" fill="currentColor" opacity=".65">' + esc(fmtQ(p.quality_mean)) + ' ± ' + esc(fmtQ(c)) + '</text>';
  });
  s += '</svg>';
  return s;
}

function agentRenderV2() {
  const box = $('#agent-v2');
  if (!box) return;
  const n = $('#agent-v2-n');
  const d = agentV2 || {};
  if (n) n.textContent = String(d.n || 0);
  if (!d || !d.n) { box.innerHTML = agentEmpty('还没有 V2 影子调度事件。'); return; }
  const kinds = d.by_kind || {};
  const layers = d.by_layer || {};
  let html = '<div class="agent-item"><div class="agent-row">'
    + '<span class="chip">事件 ' + esc(String(d.n || 0)) + '</span>'
    + Object.keys(kinds).sort().map(function (k) {
        return '<span class="chip">' + esc(k) + ' ' + esc(String(kinds[k])) + '</span>';
      }).join('')
    + '</div><div class="agent-meta">'
    + Object.keys(layers).sort().map(function (k) {
        return '<span>' + esc(k) + ' · ' + esc(String(layers[k])) + '</span>';
      }).join('')
    + '</div></div>';
  if (agentSchedulePolicy && agentSchedulePolicy.template_identifiable === false) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">模板胜者不可识别</span>'
      + '<span class="agent-t">同一 run 内各模板共享整跑 quality；V2 仅作影子参考，自动写入已冻结</span></div></div>';
  }
  if (agentV2Online && agentV2Online.ok) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">在线自动策略</span>'
      + '<span class="agent-t">assign ' + esc(String(agentV2Online.assignments || 0))
      + ' / outcome ' + esc(String(agentV2Online.outcomes || 0))
      + ' / pending ' + esc(String(agentV2Online.pending || 0))
      + ' · 探索 ' + esc(String(Math.round((agentV2Online.exploration_rate || 0) * 100))) + '%</span></div>';
    const _arms = agentV2Online.arms || {};
    Object.keys(_arms).sort().forEach(function (k) {
      const v = _arms[k] || {};
      html += '<div class="agent-meta"><span>' + esc(k)
        + '</span><span>n=' + esc(String(v.n || 0))
        + '</span><span>quality ' + esc(String(v.quality || 0))
        + '</span><span>low ' + esc(String(v.low == null ? '—' : v.low))
        + '</span><span>tokens ' + esc(String(v.tokens || 0)) + '</span></div>';
    });
    html += '</div>';
  }
  const _pa = agentPareto || {};
  const _fr = (_pa.frontier || []);
  if (_fr.length) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">路由级帕累托 '
      + esc(String(_fr.length)) + ' 点</span><span class="chip">推荐 coverage '
      + esc(String(((_pa.recommended || {}).coverage == null) ? '—' : ((_pa.recommended || {}).coverage)))
      + '</span><span class="agent-t">coverage=四层覆盖数/4，不等于 V2 模板质量</span></div>';
    _fr.forEach(function (p) {
      html += '<div class="agent-meta"><span>' + esc(String(p.route || ''))
        + '</span><span>tokens ' + esc(String(p.tokens))
        + '</span><span>coverage ' + esc(String(p.coverage))
        + '</span><span>n=' + esc(String(p.runs)) + '</span></div>';
    });
    html += '</div>';
  }
  if (agentV2AB && agentV2AB.ok) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">FDR 显著 '
      + esc(String(agentV2AB.n_significant || 0)) + ' / ' + esc(String((agentV2AB.pairs || []).length))
      + ' 对</span><span class="agent-t">alpha ' + esc(String(agentV2AB.alpha || 0.05))
      + '</span></div></div>';
  }
  if (agentLLM && agentLLM.ok && agentLLM.eval_summary) {
    const _lr = (agentLLM.eval_summary.lora || {});
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">LLM LoRA</span>'
      + '<span class="agent-t">JSON ' + esc(String(_lr.json_rate || 0))
      + ' · route ' + esc(String(_lr.route_exact || 0))
      + ' · MAE ' + esc(String(_lr.round_mae || 0)) + '</span></div></div>';
  }
  if (agentModel && agentModel.ok && agentModel.model) {
    const _qm = (agentModel.model.quality_test || {});
    const _qb = (agentModel.model.quality_baseline || {});
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">学习模型</span>'
      + '<span class="agent-t">MAE ' + esc(String(_qm.mae || 0))
      + ' / 基线 ' + esc(String(_qb.mae || 0))
      + ' · R² ' + esc(String(_qm.r2 || 0)) + '</span></div></div>';
  }
  const _ts = d.by_template || {};
  const _tkeys = Object.keys(_ts);
  if (_tkeys.length) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">V2 模板 A/B</span>'
      + '<span class="agent-t">按质量下界排序；n<5 单列小样本；quality=层局部信号（锚定整跑）</span></div>';
    _tkeys.sort(function (a, b) { return ((_ts[b].low == null ? _ts[b].quality : _ts[b].low) || 0) - ((_ts[a].low == null ? _ts[a].quality : _ts[a].low) || 0); })
      .forEach(function (k) {
        const v = _ts[k] || {};
        html += '<div class="agent-meta"><span>' + esc(k)
          + '</span><span>n=' + esc(String(v.n || 0))
          + '</span><span>' + ((v.n || 0) < 5 ? '小样本 ' : '') + 'quality ' + esc(String(v.quality || 0))
          + ' ± ' + esc(String(v.ci95 || 0))
          + '</span><span>tokens ' + esc(String(v.tokens || 0))
          + '</span><span>calls ' + esc(String(v.calls || 0)) + '</span></div>';
      });
    html += '</div>';
  }
  if (agentV2Pareto && agentV2Pareto.points && agentV2Pareto.points.length) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">质量-成本观测前沿（非能力评测）</span>'
      + '<span class="agent-t">' + esc(String(agentV2Pareto.metric_note || '质量下界 (low) 越高越好，tokens 越低越好'))
      + ' · ' + esc(String((agentV2Pareto.points || []).length)) + ' 个模板点 · x 轴按数据自适应（≤'
      + esc(String(agentV2Pareto.x_max || '200k')) + '） · 虚线=分箱中位数趋势</span></div>'
      + '<div class="agent-pareto-note">观测先验，用于调度选档；不代表 Meta-DGTF 能力结论（未独立 A/B）</div>'
      + agentV2ParetoSvg(agentV2Pareto) + '</div>';
  }
  if (agentCapPareto && agentCapPareto.points && Object.keys(agentCapPareto.points).length) {
    const _proto = agentCapPareto.protocol || {};
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">Meta-DGTF 能力帕累托（受控 A/B）</span>'
      + '<span class="agent-t">受控协议：' + esc(String(_proto.route || '0,1')) + ' · rounds '
      + esc(String(_proto.rounds || '1')) + ' · web ' + esc(String(_proto.web || 'off'))
      + ' · ' + esc(String((agentCapPareto.protocol && agentCapPareto.protocol.questions || []).length)) + ' 题 / 臂 · '
      + '质量=受控复合指标；非外部评测</span></div>'
      + '<div class="agent-pareto-note">质量均值 ± CI95 vs tokens 均值；点=臂，误差棒=题间方差</div>'
      + capabilityParetoSvg(agentCapPareto) + '</div>';
  }
  (d.recent || []).slice().reverse().forEach(function (e) {
    html += '<div class="agent-item"><div class="agent-row">'
      + '<span class="chip">' + esc(String(e.kind || '')) + '</span>'
      + '<span class="chip">' + esc(String(e.layer || '')) + '</span>'
      + '<span class="agent-t">' + esc(String(e.key || e.id || '')) + '</span></div>'
      + '<div class="agent-meta"><span>批次 ' + esc(fmtTs(e.ts) || '时间未知')
      + '</span><span>run ' + esc(String(e.run_id || '—'))
      + '</span><span>conf ' + esc(String(e.confidence == null ? '—' : e.confidence)) + '</span></div>'
      + '<div class="agent-q">' + esc(JSON.stringify(e.payload || {}).slice(0, 800)) + '</div></div>';
  });
  box.innerHTML = html;
}

function agentRenderConsistency() {
  const box = $('#agent-consistency');
  if (!box) return;
  const d = agentConsistency || {};
  const n = $('#agent-consistency-n');
  const checks = d.checks || {};
  if (n) n.textContent = String(Object.keys(checks).length);
  if (!checks || !Object.keys(checks).length) {
    box.innerHTML = agentEmpty('还没有自洽审计读数。');
    return;
  }
  let html = '<div class="agent-item"><div class="agent-row"><span class="chip">'
    + (d.ok ? '自洽通过' : '存在警告') + '</span><span class="agent-t">'
    + esc(String((d.warnings || []).length)) + ' 项诊断</span></div>'
    + '<div class="agent-meta"><span>审计 '
    + esc(fmtTs(d.ts) || '时间未知') + '</span></div>';
  Object.keys(checks).sort().forEach(function (k) {
    const v = checks[k] || {};
    const st = v.ok ? '通过' : '诊断';
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">'
      + esc(k) + '</span><span class="chip">' + st + '</span>'
      + '<span class="agent-t">' + esc(JSON.stringify(v).slice(0, 320)) + '</span></div></div>';
  });
  const _hist = d.history || [];
  if (_hist.length) {
    html += '<div class="agent-item"><div class="agent-row"><span class="chip">审计历史 '
      + esc(String(_hist.length)) + ' 条</span><span class="agent-t">最近 5 次</span></div>';
    _hist.slice(-5).reverse().forEach(function (h) {
      const when = fmtTs(h.ts);
      html += '<div class="agent-meta"><span>' + (h.ok ? '通过' : '告警')
        + '</span><span>' + esc(when) + '</span><span>V2 ' + esc(String(h.v2 == null ? '—' : h.v2))
        + '</span><span>paired ' + esc(String(h.paired == null ? '—' : h.paired))
        + '</span><span>' + esc(String(h.template || '—')) + '</span></div>';
    });
    html += '</div>';
  }
  html += '</div>';
  box.innerHTML = html;
}

function agentRenderAutopilot() {
  const b = $('#agent-autopilot-btn');
  if (!b) return;
  const cg = (dshGuardStatus && dshGuardStatus.chief_guardian) || null;
  const chiefOn = cg ? cg.enabled !== false : true;
  const bothOn = !!dshGuardOn && chiefOn;
  b.textContent = 'Super Agent守护：' + (bothOn ? '开' : '关');
  b.classList.toggle('on', bothOn);
  const iv = dshGuardStatus && dshGuardStatus.interval
    ? Math.round(Number(dshGuardStatus.interval) / 60) + ' 分钟' : '10 分钟';
  const chiefTip = cg
    ? ('；SA 总守护：' + (cg.online ? '运行中' : (cg.enabled ? '启动中' : '已停')))
    : '';
  b.dataset.tip = bothOn
    ? ('Super Agent守护运行中：DSH 按 ' + iv + ' 周期执行巡检；高风险留人工' + chiefTip)
    : ('开启 Super Agent守护：同时启动 SA 总守护，DSH 自动巡检；高风险留人工' + chiefTip);
  b.setAttribute('aria-pressed', bothOn ? 'true' : 'false');
}

async function loadDshGuard() {
  try {
    const r = await api('/api/dsh/guard');
    dshGuardStatus = r || null;
    dshGuardOn = !!(r && r.enabled);
    agentRenderAutopilot();
  } catch (_) { /* 保持现有状态 */ }
}
function _agentTs(x) {
  const v = x && (x.ts || x.created_at || x.updated_at || x.retrieved_at ||
                  x.fetched_at || x.mtime || x.at || x.confirmed_ts || x.resolved_ts || x.applied_ts || x.approved_ts || x.failed_ts || 0);
  if (typeof v === 'number') return v < 1e12 ? v * 1000 : v;
  const s = String(v || '');
  if (/^\d+(\.\d+)?$/.test(s)) return Number(s) * (Number(s) < 1e12 ? 1000 : 1);
  const d = Date.parse(s);
  return isNaN(d) ? 0 : d;
}

function _activeFirst(items, isActive, tsFn) {
  return (items || []).slice().sort(function (a, b) {
    const aa = isActive && isActive(a) ? 0 : 1;
    const bb = isActive && isActive(b) ? 0 : 1;
    return (aa - bb) || ((tsFn || _agentTs)(b) - (tsFn || _agentTs)(a));
  });
}

async function refreshAgentDshLive() {
  if (!document.querySelector('#view-agent.active')) return;
  try {
    const [r, s] = await Promise.all([
      api('/api/dsh/chats').catch(function () { return {}; }),
      api('/api/agent/sessions').catch(function () { return {}; })
    ]);
    agentDsh = (r && r.chats) || [];
    agentSaSessions = (s && s.sessions) || [];
    agentRenderDsh();
    setLibStamp('dsh', agentDsh.length + agentSaSessions.length, '');
  } catch (_) {}
}

function agentRenderHotTopics() {
  const box = $('#agent-hot-topics');
  if (!box) return;
  const n = $('#agent-hot-n');
  if (n) n.textContent = String(agentHotTopics.length);
  if (!agentHotTopics.length) {
    box.innerHTML = agentEmpty('热门话题库为空。DSH 守护抓取热点后会自动入库。');
    return;
  }
  const rows = agentHotTopics.slice(0, 120).map(function (k) {
    const title = String(k.q || k.title || '(无问题)');
    const url = String(k.url || '');
    const safeUrl = publicUrl(url);
    const link = safeUrl
      ? '<a href="' + esc(safeUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(title) + '</a>'
      : esc(title);
    const dom = String(k.domain || '—');
    const kind = String(k.kind || 'hot');
    const src = String(k.source || k.run || '');
    const ts = fmtTs(k.ts);
    const query = String(k.query || '');
    const content = String(k.content || k.claim || '');
    return '<div class="agent-item"><div class="agent-row">'
      + '<span class="chip">' + esc(dom) + '</span>'
      + '<span class="chip">' + esc(kind) + '</span>'
      + '<span class="agent-t">' + link + '</span></div>'
      + '<div class="agent-meta">'
      + (query ? '<span>检索 ' + esc(query) + '</span>' : '')
      + (src ? '<span>来源 ' + esc(src) + '</span>' : '')
      + (ts ? '<span>抓取 ' + esc(ts) + '</span>' : '')
      + (k.fetched ? '<span>已爬取正文</span>' : '<span>仅检索</span>')
      + (safeUrl ? '<span><a href="' + esc(safeUrl) + '" target="_blank" rel="noopener noreferrer">原文链接</a></span>' : '')
      + '</div>'
      + (content ? '<div class="agent-q">' + esc(content) + '</div>' : '')
      + '</div>';
  });
  box.innerHTML = rows.join('');
}

function agentRenderAll() {
  agentRenderAutopilot();
  agentRenderTasks();
  agentRenderResults();
  agentRenderKnowledge();
  agentRenderHotTopics();
  agentRenderDsh();
  agentRenderDshArt();
  agentRenderProps();
  agentRenderRun();
  agentRenderV2();
  agentRenderConsistency();
}

async function autopilotAction(action) {
  const labels = {learn: '学习刷新', spawn: '从队列发起提案', scan: '项目自主审视', selflearn: '自学习提案'};
  const label = (labels[action] || action) + '（DSH本对话）';
  const tasks = {
    learn: '请经当前 DeepSeek Harness 对话执行技术知识检索/学习刷新，整理高置信知识并给出摘要。',
    spawn: '请从当前 Agent 任务队列挑一条高价值任务，经当前 DSH 对话生成可执行修复提案；高风险保留人工确认。',
    scan: '请经当前 DSH 对话自主审视Meta-DGTF项目，提出并执行可安全验证的优化/修复；给出验证结果。',
    selflearn: '请结合项目现状与技术知识库自学习，提出并执行可安全验证的优化/修复；给出验证结果。'
  };
  try { await dshDispatchAction(label, tasks[action] || ('执行 DSH 动作：' + action)); }
  catch (e) { const m = document.querySelector('#agent-msg'); if (m) m.textContent = label + '失败：' + e.message; }
}

async function refreshV2Panel() {
  // 只在 Agent 面板的 V2 标签页可见时刷新；真跑写入 v2_events 后最多 10s 可见。
  if (document.visibilityState === 'hidden') return;
  const active = document.querySelector('[data-agent-tab].on');
  if (!active || String(active.dataset.agentTab) !== '7') return;
  try {
    const [v2, vab, vpar, vcap] = await Promise.all([
      api('/api/schedule/v2').catch(function () { return agentV2 || {}; }),
      api('/api/schedule/v2/ab?all=1').catch(function () { return agentV2AB || {}; }),
      api('/api/schedule/v2/pareto').catch(function () { return agentV2Pareto || {}; }),
      api('/api/schedule/capability/pareto').catch(function () { return agentCapPareto || {}; }),
    ]);
    agentV2 = v2 || agentV2;
    agentV2AB = vab || agentV2AB;
    agentV2Pareto = vpar || agentV2Pareto;
    agentCapPareto = vcap || agentCapPareto;
    agentRenderV2();
  } catch (_) {}
}

async function refreshAgentAll() {
  const msg = $('#agent-msg');
  if (msg) msg.textContent = '正在刷新 Agent 面板全部库…';
  try {
    const jobs = [
      loadAgent(), loadGitStatus(), loadDash(), loadLib(), loadLocal(),
      loadWeb(), loadChats(), loadExistingTasks()
    ];
    await Promise.allSettled(jobs);
    if (msg) msg.textContent = '已刷新 Agent 面板全部库：队列/结果/知识/热点/Super Agent会话/Super Agent产物/提案/运行/V2/审计/资料库/联网库/最近跑过';
    updateAgentLibStamps(false);
    if (typeof showDgtfAgentOverview === 'function') showDgtfAgentOverview();
    agentLogAction('刷新全部库', '队列/结果/知识/Super Agent会话/产物/提案/资料库/联网库', true);
  } catch (e) {
    if (msg) msg.textContent = '刷新失败：' + e.message;
    agentLogAction('刷新全部库', '失败：' + e.message, false);
  }
}

/* ★ 20261112 性能：Agent 面板原来一次并发 19 个请求。浏览器同域只有 6 条连接、
   服务端还要抢 GIL —— 实测并发下每个请求都比单独跑慢 3~10 倍（单跑 0.042s 的
   /api/dsh/proposals 并发时变 2.7s），总耗时 3.4s，用户点按钮的请求只能排在后面。
   改成「打开面板只拉当前标签页需要的组，切标签再补」；「刷新全部库」和各类写操作
   之后的刷新仍然全量（它们本来就是要全量对齐），传 scope 才走懒加载。 */
const AGENT_GROUPS_BY_TAB = {
  0: ['tasks'], 1: ['results'], 2: ['knowledge', 'hot'],
  3: ['chats', 'sessions'], 4: ['artifacts', 'outputs'],
  5: ['proposals'], 6: [], 7: ['schedule'], 8: ['schedule'], 9: ['hot'],
  10: [],
};
function agentTabScope(idx) {
  const g = AGENT_GROUPS_BY_TAB[Number(idx) || 0] || [];
  return g.concat(['autopilot']);
}
function agentVisibleTab() {
  const b = document.querySelector('#view-agent .pill.on[data-agent-tab]');
  return b ? Number(b.dataset.agentTab || 0) : 0;
}
let agentLoadedScope = null;      // 记录上次懒加载覆盖到哪个标签页

async function loadAgent(scope) {
  const want = scope ? new Set(scope) : null;
  const need = function (g) { return !want || want.has(g); };
  const box = $('#agent-tasks');
  if (!box) return;
  ['agent-tasks','agent-results','agent-knowledge','agent-hot-topics','agent-dsh','agent-dsh-art',
   'agent-proposals','agent-runbox','agent-v2','agent-consistency'].forEach(function (id) {
    const el = $('#' + id);
    if (el) el.innerHTML = agentEmpty('读取中…');
  });
  /* ★ V2.0.1：读库偶发瞬时网络错误（Failed to fetch）时自动重试 1 次，
     并在最终失败时点名是哪个库，避免信息屏只显示「部分失败：Failed to fetch」。 */
  async function _lib(path, label, fallback) {
    for (let attempt = 0; attempt < 2; attempt++) {
      try { return await api(path); }
      catch (e) {
        if (attempt === 0) {
          await new Promise(function (res) { setTimeout(res, 350); });
          continue;
        }
        const fb = Object.assign({}, fallback || {});
        fb.error = label + '：' + ((e && e.message) ? e.message : '读取失败');
        return fb;
      }
    }
    return Object.assign({}, fallback || {}, { error: label + '：未知错误' });
  }
  const [t, r, k, ds, da, pr, ap, v2, pa, vab, vpar, von, con, mdl, llm, ss, outs, hot] = await Promise.all([
    need('tasks') ? _lib('/api/agent/tasks', '任务队列', { tasks: [] }) : null,
    need('results') ? _lib('/api/agent/results', '消费者结果', { results: [] }) : null,
    need('knowledge') ? _lib('/api/agent/knowledge', '知识库', { items: [] }) : null,
    need('chats') ? _lib('/api/dsh/chats', 'Super Agent 会话', { chats: [] }) : null,
    need('artifacts') ? _lib('/api/dsh/artifacts', 'Super Agent 产物', { artifacts: [] }) : null,
    need('proposals') ? _lib('/api/dsh/proposals', '修复提案', { proposals: [] }) : null,
    _lib('/api/agent/autopilot', 'Autopilot', { enabled: false }),
    need('schedule') ? api('/api/schedule/v2').catch(e => ({ n: 0, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/pareto?prefer=' + encodeURIComponent((document.querySelector('#pareto-prefer') || {}).value || 'balanced')).catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/v2/ab?all=1').catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/v2/pareto').catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/v2/online').catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/consistency').catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/model').catch(e => ({ ok: false, error: e.message })) : null,
    need('schedule') ? api('/api/schedule/llm/status').catch(e => ({ ok: false, error: e.message })) : null,
    need('sessions') ? _lib('/api/agent/sessions', 'Super Agent 会话', { sessions: [] }) : null,
    need('outputs') ? _lib('/api/outputs?limit=40', 'Super Agent 产物', { items: [] }) : null,
    need('hot') ? _lib('/api/agent/hot-topics', '热门话题库', { items: [] }) : null,
  ]);
  agentLoadedScope = want ? scope.slice() : null;
  /* scope 模式下未请求的组返回 null —— 必须保留上次的数据，不能让空数组把它冲掉
     （否则切一次标签页，之前那个标签的列表就变空了）。 */
  if (t) agentTasks = t.tasks || [];
  if (r) agentResults = r.results || [];
  if (k) agentKnowledge = k.items || [];
  if (ds) agentDsh = ds.chats || [];
  if (da) agentDshArt = da.artifacts || [];
  if (pr) { agentProps = pr.proposals || []; agentPropSummary = pr.summary || null; }
  agentAutopilot = ap || null;
  if (v2) agentV2 = v2;
  if (pa) agentPareto = pa;
  if (vab) agentV2AB = vab;
  if (vpar) agentV2Pareto = vpar;
  if (von) agentV2Online = von;
  if (con) agentConsistency = con;
  if (mdl) agentModel = mdl;
  if (llm) agentLLM = llm;
  if (hot) agentHotTopics = hot.items || [];
  if (ss) agentSaSessions = ss.sessions || [];
  if (outs) agentSaOutputs = outs.items || [];
  const sp = need('schedule') ? await _lib('/api/schedule/policy', 'V2 策略', {}) : null;
  const _pol = (sp && sp.policy) || {};
  agentSchedulePolicy = _pol || null;
  const _v2st = document.querySelector('#v2-auto-status');
  const _v2btn = document.querySelector('#v2-auto-apply');
  if (_v2st) {
    const _frozen = !!_pol.auto_frozen_reason;
    _v2st.textContent = _frozen
      ? '已冻结：待校准'
      : (_pol.auto_strategy
        ? ('当前：' + String(_pol.auto_strategy) + ' / ' + String(_pol.auto_template || ''))
        : '未自动应用');
    _v2st.title = _frozen ? String(_pol.auto_frozen_reason || '') : '';
    if (_v2btn) {
      _v2btn.disabled = _frozen;
      _v2btn.dataset.tip = _frozen
        ? 'V2 模板不可识别，自动写入已冻结；需人工确认'
        : '显式应用 V2 最优策略；打开面板不会自动改写';
    }
  }
  agentRenderAll();
  const errs = [t && t.error, r && r.error, k && k.error, hot && hot.error, sp && sp.error, ds && ds.error, da && da.error, pr && pr.error].filter(Boolean);
  updateAgentLibStamps(errs.length);
  const msg = $('#agent-msg');
  if (msg) msg.textContent = errs.length ? ('部分读数不可用：' + errs.join('；')) : '';
  const asof = $('#agent-asof');
  if (asof) asof.textContent = '更新于 ' + new Date().toLocaleTimeString();
  const _detail = errs.length ? ('部分失败：' + errs.join('；').slice(0,120)) :
    ('任务 ' + agentTasks.length + ' · 结果 ' + agentResults.length + ' · 知识 ' + agentKnowledge.length + ' · 热点 ' + agentHotTopics.length
      + ' · 会话 ' + agentDsh.length + ' · 提案 ' + agentProps.filter(x => x.status !== 'expired').length);
  const _sig = errs.join('|') + '#' + _detail;
  if (_sig !== agentLoadSig) {
    agentLoadSig = _sig;
    agentLogAction('读取全部库', _detail, !errs.length);
  } else {
    renderAgentActionLog();
  }
}

let dshLibPollBusy = false;
let _dshLibLastAt = 0;
async function refreshDshLibraries() {
  if (dshLibPollBusy) return;
  if (Date.now() - _dshLibLastAt < 5000) return;
  dshLibPollBusy = true;
  _dshLibLastAt = Date.now();
  try {
    await loadDshGuard();
    // 触发当前 DSH 会话归档/产物同步（不显示在 Agent 面板）。
    await api('/api/dsh/current/messages?limit=1').catch(function () {});
    const [ds, da, ss] = await Promise.all([
      api('/api/dsh/chats').catch(function () { return {}; }),
      api('/api/dsh/artifacts').catch(function () { return {}; }),
      api('/api/agent/sessions').catch(function () { return {}; })
    ]);
    agentDsh = (ds && ds.chats) || [];
    agentDshArt = (da && da.artifacts) || [];
    agentSaSessions = (ss && ss.sessions) || [];
    agentRenderDsh();
    agentRenderDshArt();
    updateAgentLibStamps(false);
  } finally {
    dshLibPollBusy = false;
  }
}

function openAgentDialog() {
  const ov = $('#agent-overlay');
  if (!ov) return;
  const msg = $('#agent-dlg-msg');
  if (msg) msg.textContent = '';
  ov.classList.remove('hidden');
  const t = $('#agent-title');
  if (t) t.focus();
}

function closeAgentDialog() {
  const ov = $('#agent-overlay');
  if (ov) ov.classList.add('hidden');
}

async function submitAgentTask() {
  const msg = $('#agent-dlg-msg');
  const title = ($('#agent-title') ? $('#agent-title').value : '').trim();
  const detail = ($('#agent-detail') ? $('#agent-detail').value : '').trim();
  const kind = $('#agent-kind') ? $('#agent-kind').value : 'user_task';
  const severity = $('#agent-severity') ? $('#agent-severity').value : 'med';
  if (!title) {
    if (msg) msg.textContent = '标题不能为空';
    return;
  }
  const btn = $('#agent-submit');
  if (btn) btn.disabled = true;
  try {
    const r = await api('/api/agent/tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: kind, severity: severity, title: title, detail: detail }),
    });
    const task = (r && r.task) || {};
    closeAgentDialog();
    if ($('#agent-title')) $('#agent-title').value = '';
    if ($('#agent-detail')) $('#agent-detail').value = '';
    const m2 = $('#agent-msg');
    if (m2) m2.textContent = '已提交任务 ' + String(task.id || '');
    agentLogAction('提交任务', '已入队 ' + String(task.id || ''), true);
    await loadAgent();
  } catch (e) {
    if (msg) msg.textContent = '提交失败：' + e.message;
    agentLogAction('提交任务', '失败：' + e.message, false);
  } finally {
    if (btn) btn.disabled = false;
  }
}

function showAcceptanceInDgtf(prop) {
  logFollow = true;
  const acc = prop.acceptance || {};
  const checks = acc.checks || [];
  const lines = [];
  lines.push('修复提案：' + (prop.id || ''));
  lines.push('版本：' + (prop.version || '—'));
  lines.push('验收结果：' + (acc.ok ? 'PASS' : 'FAIL'));
  checks.forEach(function (c) {
    lines.push((c.name || 'check') + '：' + (c.ok ? 'PASS' : 'FAIL'));
    String(c.tail || '').split('\n').slice(-30).forEach(function (x) { if (x.trim()) lines.push(x); });
  });
  if (prop.artifact) lines.push('产物目录：' + prop.artifact);
  const id = 'accept-' + String(prop.id || 'proposal');
  const text = lines.join('\n');
  taskData[id] = { id: id, question: '修复验收对话 · ' + (prop.version || prop.id),
    status: 'done', created_at: Date.now() / 1000, mock: true, opts: {} };
  activeChat = id; followLatest = false; chatMode = 'live';
  lanes.tid = id; lanes.text = { '__head__': text }; lanes.stats = {}; lanes.meta = {};
  closeSheet(); closeDrawer();
  const lg = document.querySelector('#runlog');
  if (lg) { lg.classList.remove('hidden'); lg.classList.remove('fading'); }
  document.body.classList.remove('stage-empty'); document.body.classList.add('stage-run');
  renderTasks();
}

async function analyzeProposalInDsh(prop, mode) {
  if (!prop) return;
  const _perm = dshPermission();
  if (!_perm) return;
  const isSplit = mode === 'split';
  const task = String((prop.task || {}).title || prop.id || '');
  const plan = String(prop.plan || '').slice(0, 5000);
  const prompt = (isSplit
    ? '请分析下面这条复合提案，判断是否适合拆分、如何拆分、每部分风险与验收点。只分析，不要修改文件，也不要执行拆分；最后由用户/工作台确认。\n\n'
    : '请分析下面这条修复提案：涉及文件、风险、可否自动修复、建议的执行步骤。只分析，不要修改文件；最后由用户/工作台确认。\n\n')
    + '提案 ID：' + String(prop.id || '') + '\n标题：' + task + '\n方案：\n' + plan;
  showAutoDsh((isSplit ? '提案拆分分析 · ' : '提案分析 · ') + String(prop.id || ''), [
    {type:'text', text:'进入 Super Agent 会话进行只读分析；确认前不会修改文件。'},
    {type:'text', text:'提案：' + task}
  ], 'running');
  setRunBtn('stop');
  let result = null, errMsg = '';
  try {
    await streamPost('/api/dsh/agent/stream', {
      task: prompt, session_id: '', permission: _perm,
      model: (document.querySelector('#dsh-model') || {}).value || 'deepseek-flash'
    }, function (m) {
      if (m.type === 'event' && m.event) {
        if (dshCurrent) dshCurrent.events.push(m.event);
        renderDshView();
      } else if (m.type === 'result') {
        result = m.result;
      } else if (m.type === 'error') {
        errMsg = m.error || 'DSH 分析失败';
      }
    });
    if (dshCurrent) {
      dshCurrent.status = result ? 'done' : 'error';
      if (result) dshCurrent.session = result.session_id || dshCurrent.session || '';
    }
    setRunBtn('send');
    if (result && result.conversation_id) {
      dshConversationId = result.conversation_id;
      try { localStorage.setItem(DSH_CONV_KEY, dshConversationId); } catch (_) {}
    }
    loadDshChats();
    if (!result) {
      if (dshCurrent) dshCurrent.events.push({type:'text', text:'分析失败：' + (errMsg || '没有返回结果')});
    } else if (isSplit) {
      const ok = confirm('DSH 已完成拆分分析。是否确认按该提案拆分？');
      if (ok) {
        const r = await api('/api/dsh/proposals/' + encodeURIComponent(prop.id) + '/split',
          {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
        if (dshCurrent) dshCurrent.events.push({type:'text', text:'已拆分为 ' + ((r.children || []).length) + ' 条独立提案。'});
        agentLogAction('拆分提案', prop.id + ' → ' + String((r.children || []).length) + ' 条', true);
        loadAgent();
      }
    }
    renderDshView();
  } catch (e) {
    if (dshCurrent) {
      dshCurrent.status = 'error';
      dshCurrent.events.push({type:'text', text:'分析失败：' + e.message});
    }
    setRunBtn('send');
    renderDshView();
  }
}

function showAutoDsh(question, events, status) {
  logFollow = true;
  dshConversationId = null;
  dshConversation = null;
  stopDshConvPoll();
  toggleDshMode(true);
  dshAttachTaskId = null;
  dshCurrent = { question: question, session: 'auto-cycle', events: events || [],
    status: status || 'running' };
  closeSheet();
  closeDrawer();
  setRunBtn(status === 'running' ? 'stop' : 'send');
  renderDshView();
}

async function resumeAutoJobView(jid, kind) {
  const label = kind === '自动修复' ? '自动修复' : '自动闭环';
  showAutoDsh('恢复后台任务 · ' + label, [
    {type:'text', text:'页面刷新后恢复轮询：' + jid + '，任务由服务端继续执行。'}
  ], 'running');
  setRunBtn('stop');
  let idx = 0, netErrs = 0, final = null, errMsg = '';
  while (!final) {
    let jr = null;
    try {
      jr = await api('/api/agent/auto/job/' + encodeURIComponent(jid) + '?since=' + idx);
      netErrs = 0;
    } catch (ne) {
      netErrs++;
      if (dshCurrent) {
        dshCurrent.events.push({type:'text', text:'恢复轮询网络中断（重试 ' + netErrs + '/8）…'});
        renderDshView();
      }
      if (netErrs > 8) { errMsg = ne.message; break; }
      await new Promise(res => setTimeout(res, 800));
      continue;
    }
    (jr.events || []).forEach(function (m) {
      if (!dshCurrent) return;
      if (m.type === 'stage') {
        dshCurrent.events.push({type:'text', text:'── 阶段：' + m.stage + ' ──'});
      } else if (m.type === 'event' && m.event) {
        dshCurrent.events.push(m.event);
      } else if (m.type === 'proposal_result') {
        const p = m.proposal || {};
        dshCurrent.events.push({type:'text', text:'提案 ' + (p.id || '') + ' → ' + (p.status || '')});
      } else if (m.type === 'result') {
        final = m.result;
      }
      renderDshView();
    });
    idx = jr.next || idx;
    if (jr.status === 'done') { final = final || jr.result; break; }
    if (jr.status === 'error' || jr.status === 'interrupted') {
      errMsg = jr.error || ('后台任务状态：' + (jr.status || ''));
      break;
    }
    await new Promise(res => setTimeout(res, 700));
  }
  if (dshCurrent) {
    if (final) {
      dshCurrent.events.push({type:'text', text:label + '恢复完成。'});
      dshCurrent.status = 'done';
    } else {
      dshCurrent.events.push({type:'text', text:label + '恢复停止：' + (errMsg || '无结果')});
      dshCurrent.status = 'error';
    }
    renderDshView();
  }
  setRunBtn('send');
  try {
    localStorage.removeItem(kind === '自动修复' ? 'dgtf_last_autofix_job' : 'dgtf_last_auto_job');
  } catch (_) {}
  try { await loadAgent(); loadGitStatus(); } catch (_) {}
}

async function resumeLastAutoJobNotice() {
  const pairs = [['dgtf_last_auto_job', '自动闭环'],
                 ['dgtf_last_autofix_job', '自动修复']];
  let text = '';
  for (const [key, label] of pairs) {
    let jid = '';
    try { jid = localStorage.getItem(key) || ''; } catch (_) { jid = ''; }
    if (!jid) continue;
    try {
      const j = await api('/api/agent/auto/job/' + encodeURIComponent(jid) + '?since=0');
      if (j.status === 'running' || j.status === 'queued') {
        await resumeAutoJobView(jid, label);
        return;
      } else if (j.status === 'done') {
        text += label + '上次后台任务已完成。';
        try { localStorage.removeItem(key); } catch (_) {}
      } else {
        text += label + '上次后台任务状态：' + (j.status || '未知') + '。';
        try { localStorage.removeItem(key); } catch (_) {}
      }
    } catch (_) {}
  }
  const m = document.querySelector('#agent-msg');
  if (m && text) m.textContent = text;
}

async function autoFixProposals() {
  const nConf = (agentProps || []).filter(x => x.status === 'confirmed').length;
  const nPend = (agentProps || []).filter(x => x.status === 'pending').length;
  if (!nConf && !nPend) {
    const m = document.querySelector('#agent-msg');
    if (m) m.textContent = '没有待修复的提案';
    return;
  }
  const _perm = dshPermission();
  if (!_perm) return;
  showAutoDsh('自动修复提案 · ' + (nConf + nPend) + ' 条待处理', [
    {type:'text', text:'DSH Agent 先分流：拿得准的安全提案自动修复；高风险/弱计划保留人工确认。'}
  ], 'running');
  let final = null, errMsg = '';
  try {
    const job = await api('/api/dsh/proposals/autofix/start', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({model: (document.querySelector('#dsh-model') || {}).value || 'deepseek-flash',
                            permission: _perm})});
    try { localStorage.setItem('dgtf_last_autofix_job', job.job_id || ''); } catch (_) {}
    let idx = 0, netErrs = 0;
    while (!final) {
      let jr = null;
      try {
        jr = await api('/api/agent/auto/job/' + encodeURIComponent(job.job_id) + '?since=' + idx);
        netErrs = 0;
      } catch (ne) {
        netErrs++;
        if (dshCurrent) {
          dshCurrent.events.push({type:'text', text:'轮询网络中断，后台修复继续执行（重试 ' + netErrs + '/8）…'});
          renderDshView();
        }
        if (netErrs > 8) throw ne;
        await new Promise(res => setTimeout(res, 800));
        continue;
      }
      (jr.events || []).forEach(function (m) {
        if (!dshCurrent) return;
        if (m.type === 'event' && m.event) {
          dshCurrent.events.push(m.event);
        } else if (m.type === 'stage') {
          dshCurrent.events.push({type:'text', text:'── ' + m.stage + ' ──'});
        } else if (m.type === 'proposal_result') {
          const p = m.proposal || {};
          dshCurrent.events.push({type:'text', text:'提案 ' + (p.id || '') + ' → ' + (p.status || '')});
        } else if (m.type === 'result') {
          final = m.result;
        }
        renderDshView();
      });
      idx = jr.next || idx;
      if (final) break;
      if (jr.status === 'error') { errMsg = jr.error || '后台自动修复失败'; break; }
      if (jr.status === 'done') { errMsg = '后台自动修复结束但没有返回结果'; break; }
      await new Promise(res => setTimeout(res, 700));
    }
    if (!final) throw new Error(errMsg || '没有返回结果');
    const ps = final.proposals || [];
    dshCurrent.events.push({type:'text', text:'自动修复完成：' + ps.filter(p => p.status === 'applied').length + ' 条已应用 / ' + ps.filter(p => p.status !== 'applied').length + ' 条失败；待人工确认 ' + ((final.manual_pending || []).length) + ' 条'});
    dshCurrent.status = final.ok ? 'done' : 'error';
    dshCurrent.question = '自动修复提案 · 完成';
    renderDshView();
    setRunBtn('send');
    await loadAgent(); loadGitStatus();
    const applied = (final.proposals || []).filter(p => p.status === 'applied');
    const withChecks = applied.find(p => ((p.acceptance || {}).checks || []).length);
    if (withChecks) setTimeout(function () { showAcceptanceInDgtf(withChecks); }, 400);
  } catch (e) {
    if (dshCurrent) {
      dshCurrent.events.push({type:'text', text:'自动修复失败：' + e.message});
      dshCurrent.status = 'error';
      renderDshView();
    }
    setRunBtn('send');
  }
}

async function autoAgent(stage) {
  // 合并后的“DSH 接管：闭环 + 修复”动作：不在 app 内起本地自动任务/headless，
  // 直接交给当前 DeepSeek Harness 对话执行。
  const label = 'DSH 接管：闭环 + 修复';
  const task = '执行Meta-DGTF DSH接管自动化闭环，由你（当前 DeepSeek Harness 对话）完成：'
    + '1) 读取任务队列、提案、知识库、项目现状与最近日志；'
    + '2) 自我反馈：定位质量/流程/测试/依赖缺口；'
    + '3) 学习：检索并筛选可复用知识，必要时更新知识库；'
    + '4) 修复：只执行可安全验证的修复，合并“全流程闭环 + 安全提案自动修复”；'
    + '5) 验证：运行 fast_gate、selftest、依赖审计等门禁；'
    + '6) 迭代：验证失败时带着失败信息继续修复和重跑，直到通过或明确阻塞；'
    + '7) 高风险/不确定项保留人工确认；完成后给出修改摘要、验证结果、剩余风险。'
    + '阶段标记：' + String(stage || 'full') + '。';
  try { await dshDispatchAction(label, task); }
  catch (e) { const m = document.querySelector('#agent-msg'); if (m) m.textContent = label + '失败：' + e.message; }
}

async function runAgentConsumer() {
  const btn = $('#agent-run');
  const msg = $('#agent-msg');
  if (btn) btn.disabled = true;
  if (msg) msg.textContent = '消费者运行中…';
  try {
    const r = await api('/api/agent/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    agentLastRun = {
      at: new Date().toISOString(),
      run: (r && r.run) || {},
      proposals: (r && r.proposals) || {},
    };
    try { localStorage.setItem('dgtf_agent_last_run', JSON.stringify(agentLastRun)); } catch (_) {}
    if (msg) msg.textContent = '消费者已运行：triaged '
      + String((r && r.run && r.run.triaged) || 0);
    await loadAgent();
  } catch (e) {
    if (msg) msg.textContent = '运行失败：' + e.message;
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function dedupeAgentKnowledge() {
  const btn = $('#agent-kn-dedupe');
  const msg = $('#agent-msg');
  if (btn) btn.disabled = true;
  if (msg) msg.textContent = '知识库去重中…';
  try {
    const r = await api('/api/agent/knowledge/dedupe', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
    if (msg) msg.textContent = '库去重完成：' + (r.before || 0) + ' → '
      + (r.after || 0) + '，移除重复 ' + (r.removed || 0) + ' 条';
    agentLogAction('知识库去重', (r.before || 0) + ' → ' + (r.after || 0), true);
    await loadAgent();
  } catch (e) {
    if (msg) msg.textContent = '库去重失败：' + e.message;
    agentLogAction('知识库去重', '失败：' + e.message, false);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function refreshAgentKnowledge(mode) {
  const raw = ($('#agent-kn-q') ? $('#agent-kn-q').value : '').trim();
  const btns = ['#agent-knowledge-btn', '#agent-kn-search']
    .map(s => document.querySelector(s)).filter(Boolean);
  const msg = $('#agent-msg');
  btns.forEach(b => { b.disabled = true; });
  if (msg) msg.textContent = '创建 DSH 知识检索会话…';
  try {
    const r = await api('/api/agent/knowledge/agent-search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ q: raw, mode: raw ? 'query' : 'refresh', limit: 3 }),
    });
    const items = (r && r.items) || [];
    if (msg) msg.textContent = r.ok
      ? ('DSH 知识检索：筛选 ' + items.length + ' 条高质量结果，正在打开会话…')
      : ('知识检索失败：' + (r.error || '无高质量结果'));
    agentLogAction('知识检索', r.ok ? ('筛选 ' + items.length + ' 条 · ' + String(r.conversation_id || '')) : ('失败：' + String(r.error || '无结果')), !!r.ok);
    await loadAgent();
    if (r && r.conversation_id) {
      closeSheet(); closeDrawer();
      await resumeDshChat(r.conversation_id);
    }
    if (items.length) {
      const tab = document.querySelector('[data-agent-tab="2"]');
      if (tab) tab.click();
    }
  } catch (e) {
    if (msg) msg.textContent = '知识检索失败：' + e.message;
  } finally {
    btns.forEach(b => { b.disabled = false; });
  }
}

/* ── DeepSeek Harness Agent：按钮 + 对话框；事件映射与 DSH headless --json 一致 ── */
function dshAppend(html) {
  const log = document.querySelector('#dsh-log');
  if (!log) return;
  const empty = log.querySelector('.dsh-empty');
  if (empty) empty.remove();
  const el = document.createElement('div');
  el.innerHTML = html;
  log.appendChild(el.firstElementChild || el);
  log.scrollTop = log.scrollHeight;
}
function openDshAgent() {
  const ov = document.querySelector('#dsh-overlay');
  if (!ov) return;
  ov.classList.remove('hidden');
  setTimeout(() => { const t = document.querySelector('#dsh-task'); if (t) t.focus(); }, 30);
}
function closeDshAgent() {
  const ov = document.querySelector('#dsh-overlay');
  if (ov) ov.classList.add('hidden');
}
function saDshEventHtml(ev) {
  if (!ev || !ev.type) return '';
  if (ev.type === 'status') {
    if (ev.phase === 'turn_start')
      return '<div class="dsh-status">▸ 开始 turn ' + esc(ev.turn || '') + '</div>';
    if (ev.phase === 'step_start')
      return '<div class="dsh-status">· step ' + esc(ev.step || '') + '</div>';
    return '';
  }
  if (ev.type === 'user' && ev.text) {
    return saUserBubbleHtml(ev);
  }
  if (ev.type === 'thinking' && ev.text) {
    return '<details class="dsh-think"><summary>思考</summary><pre>'
      + esc(String(ev.text).slice(0, 12000)) + '</pre></details>';
  }
  if (ev.type === 'tool_call') {
    return '<div class="dsh-tool"><b>🔧 ' + esc(ev.tool || 'tool')
      + '</b><pre>' + esc(JSON.stringify(ev.input || {}, null, 2).slice(0, 8000))
      + '</pre></div>';
  }
  if (ev.type === 'tool_result') {
    return '<details class="dsh-tool-res"><summary>工具结果 '
      + esc(ev.status || '') + '</summary><pre>'
      + esc(String(ev.result || '').slice(0, 12000)) + '</pre></details>';
  }
  if (ev.type === 'text' && ev.text) {
    return '<div class="dsh-msg assistant">'
      + esc(String(ev.text).slice(0, 12000)) + '</div>';
  }
  return '';
}

function renderDshEvent(ev) {
  if (!ev || !ev.type) return;
  if (ev.type === 'session') {
    dshSession = ev.sessionId || dshSession;
    const s = document.querySelector('#dsh-session');
    if (s) s.textContent = '会话 ' + (dshSession || '—');
    return;
  }
  dshAppend(saDshEventHtml(ev));
}
async function sendDshAgent() {
  const taskEl = document.querySelector('#dsh-task');
  const msgEl = document.querySelector('#dsh-msg');
  const btn = document.querySelector('#dsh-send');
  const task = (taskEl && taskEl.value || '').trim();
  if (!task) { if (msgEl) msgEl.textContent = '请输入任务'; return; }
  if (taskEl) taskEl.value = '';
  dshAppend('<div class="dsh-msg user">' + esc(task) + '</div>');
  if (btn) btn.disabled = true;
  if (msgEl) msgEl.textContent = 'DSH Agent 运行中…（可读项目文件/产物）';
  try {
    const r = await api('/api/dsh/agent', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ task: task, session_id: dshSession }) });
    dshSession = r.session_id || dshSession;
    (r.events || []).forEach(renderDshEvent);
    if (r.text && !(r.events || []).some(e => e.type === 'text' && e.text)) {
      dshAppend('<div class="dsh-msg assistant">' + esc(r.text) + '</div>');
    }
    if (!r.ok) dshAppend('<div class="dsh-status err">Agent 退出异常：' + esc(r.stderr || r.error || '') + '</div>');
    if (msgEl) msgEl.textContent = r.ok ? '完成' : '失败（见日志）';
  } catch (e) {
    dshAppend('<div class="dsh-status err">请求失败：' + esc(e.message) + '</div>');
    if (msgEl) msgEl.textContent = '失败';
  }
  if (btn) btn.disabled = false;
}

let dshViewPollTimer = null;
let dshLiveSeq = 0;
let dshLiveEvents = [];
let dshLiveFirstSeq = 0;
let dshLiveHasMore = false;
let dshLiveInited = false;
let dshLiveLoadingEarlier = false;
let dshLiveSessionId = '';
let dshLiveState = {running: false, queued: false, turn: 0, step: 0, inbox: 0, asOf: 0};
let dshLiveError = '';
let dshPendingScrollAnchor = null;
let dshWaitSince = 0;
let dshWaitTicker = null;
let dshPartialTimer = null;
let dshPartialBusy = false;
let dshPartialText = "";
const DSH_LIVE_BATCH = 200;      // 首次载入最近约 200 条
const DSH_LIVE_POLL_MS = 1200;    // 与 DSH GUI 实时同步的轮询间隔
const DSH_LIVE_MAX_EVENTS = 4000;

function resetDshLiveEvents() {
  dshLiveSeq = 0;
  dshLiveEvents = [];
  dshLiveFirstSeq = 0;
  dshLiveHasMore = false;
  dshLiveInited = false;
  dshLiveLoadingEarlier = false;
  dshLiveSessionId = '';
  dshLiveState = {running: false, queued: false, turn: 0, step: 0, inbox: 0, asOf: 0};
  dshLiveError = '';
  dshPendingScrollAnchor = null;
}

function stopDshViewPoll() {
  if (dshViewPollTimer) { clearInterval(dshViewPollTimer); dshViewPollTimer = null; }
  if (dshWaitTicker) { clearInterval(dshWaitTicker); dshWaitTicker = null; }
  if (dshPartialTimer) { clearInterval(dshPartialTimer); dshPartialTimer = null; }
}
function _dshPartialSection(step) {
  const sec = document.createElement("div");
  sec.className = "dsh-partial-step";
  const head = document.createElement("div");
  head.className = "dsh-partial-step-head";
  const turn = Number(step.turn || 0);
  const num = Number(step.step || 0);
  head.textContent = turn || num
    ? ("第 " + (turn || "?") + " 轮 · 第 " + (num || "?") + " 步")
    : "当前步骤";
  sec.appendChild(head);
  const reasoning = String(step.reasoning || "");
  const text = String(step.text || "");
  const tool = String(step.tool || "");
  if (reasoning || text || tool) {
    const h = document.createElement("div");
    h.className = "dsh-partial-head";
    h.textContent = "思考过程（流式中）";
    sec.appendChild(h);
  }
  if (reasoning) {
    const b = document.createElement("div");
    b.className = "dsh-partial-think";
    b.textContent = reasoning.slice(-2000);
    sec.appendChild(b);
  }
  if (text) {
    const b = document.createElement("div");
    b.className = "dsh-partial-out";
    b.textContent = text;
    sec.appendChild(b);
  }
  if (tool) {
    const b = document.createElement("div");
    b.className = "dsh-partial-tool";
    b.textContent = "工具调用生成中：" + tool + "\n"
      + String(step.tool_args || "").slice(-400);
    sec.appendChild(b);
  }
  return sec;
}
let _dshStreamRecoverKey = "";
function _dshRenderPartial(s) {
  const body = document.getElementById("runlog-body");
  if (!body) return;
  let node = document.getElementById("dsh-partial");
  const _err = String((s && s.error) || "");
  if (_err) {
    if (!node) {
      node = document.createElement("div");
      node.id = "dsh-partial";
      node.className = "dsh-partial rl-summary";
      body.appendChild(node);
    }
    node.textContent = "";
    const box = document.createElement("div");
    box.className = "rl-line";
    box.textContent = "DSH 流错误：" + _err.slice(0, 240);
    node.appendChild(box);
    if (/invalid JSON|tool input/i.test(_err)) {
      const _sid = String(dshLiveSessionId || (dshCurrent && dshCurrent.sessionId) || "");
      const _rkey = _err.slice(0, 80) + "|" + _sid;
      if (_sid && _dshStreamRecoverKey !== _rkey) {
        _dshStreamRecoverKey = _rkey;
        const tip = document.createElement("div");
        tip.className = "rl-line";
        tip.textContent = "Super Agent 正在自动让 DSH 继续执行…";
        node.appendChild(tip);
        api("/api/dsh/stream/recover", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({session_id: _sid}), timeout_ms: 30000
        }).catch(function () {});
      }
      const b = document.createElement("button");
      b.className = "ghost";
      b.textContent = "让 Super Agent 继续执行";
      b.addEventListener("click", async function () {
        b.disabled = true;
        b.textContent = "正在请求继续…";
        try {
          const sid = String(dshLiveSessionId || (dshCurrent && dshCurrent.sessionId) || "");
          const r = await api("/api/dsh/stream/recover", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({session_id: sid}), timeout_ms: 30000});
          b.textContent = (r && r.ok) ? "已请求继续，等待 DSH 恢复…" : "继续失败";
        } catch (e) { b.textContent = "继续失败：" + String(e.message || e).slice(0, 60); }
        b.disabled = false;
      });
      node.appendChild(b);
    }
    return;
  }
  const steps = (s && Array.isArray(s.steps)) ? s.steps.filter(function (x) {
    return x && (x.reasoning || x.text || x.tool);
  }) : [];
  const active = !!(s && s.active) || steps.length > 0;
  if (!active) {
    if (node) node.remove();
    dshPartialText = "";
    return;
  }
  if (!node) {
    node = document.createElement("div");
    node.id = "dsh-partial";
    node.className = "dsh-partial rl-summary";
    body.appendChild(node);
  }
  node.textContent = "";
  if (steps.length) {
    steps.forEach(function (step) { node.appendChild(_dshPartialSection(step)); });
    dshPartialText = steps.map(function (x) {
      return [x.turn, x.step, x.reasoning, x.text, x.tool].join("|");
    }).join("\n");
  } else {
    node.appendChild(_dshPartialSection({
      reasoning: (s && s.reasoning) || "", text: (s && s.text) || "",
      tool: (s && s.tool) || "", tool_args: (s && s.tool_args) || "",
      turn: (s && s.turn) || 0, step: (s && s.step) || 0
    }));
    dshPartialText = String((s && s.text) || "");
  }
  if (logFollow) body.scrollTop = body.scrollHeight;
}
async function _dshPollPartial() {
  if (!dshCurrent || !dshCurrent.live) return;
  if (document.visibilityState === "hidden" || dshPartialBusy) return;
  dshPartialBusy = true;
  try {
    const _sid = String(dshLiveSessionId || (dshCurrent && dshCurrent.sessionId) || "");
    const r = await api("/api/dsh/current/stream" + (_sid ? "?sid=" + encodeURIComponent(_sid) : ""));
    if (r && r.ok) _dshRenderPartial(r.stream || {});
  } catch (_) {
    /* stream is an enhancement; durable polling continues */
  } finally {
    dshPartialBusy = false;
  }
}
function updateDshWaitLabel() {
  const el = document.getElementById("dsh-live-wait");
  if (!el) return;
  if (!dshCurrent || !dshCurrent.running) return;
  if (!dshWaitSince) dshWaitSince = Date.now();
  const sec = Math.max(0, Math.round((Date.now() - dshWaitSince) / 1000));
  const turn = Number((dshLiveState || {}).turn || 0);
  const step = Number((dshLiveState || {}).step || 0);
  const _ts = new Date();
  const _clock = [String(_ts.getHours()).padStart(2, "0"),
    String(_ts.getMinutes()).padStart(2, "0"),
    String(_ts.getSeconds()).padStart(2, "0")].join(":");
  let _tool = "";
  const _lastEv = (typeof dshLiveEvents !== "undefined" && dshLiveEvents.length)
    ? dshLiveEvents[dshLiveEvents.length - 1] : null;
  if (_lastEv && _lastEv.type === "tool_call" && dshLiveState.running) {
    _tool = String(_lastEv.tool || "工具");
  }
  el.textContent = (_tool ? ("工具执行中：" + _tool + " · 已运行 " + sec + "s")
      : ("DSH 运行中… · 已运行 " + sec + "s"))
    + (turn ? " · 第 " + turn + " 轮" : "")
    + (step ? " 第 " + step + " 步" : "")
    + " · 同步 " + _clock
    + (_tool ? " · 等待工具返回" : " · 等待下一步输出");
}

function _dshLiveFail(msg) {
  if (!dshCurrent || !dshCurrent.live) return;
  msg = String(msg || '读取 DSH 会话失败');
  if (dshLiveError === msg) return;
  dshLiveError = msg;
  dshCurrent.status = 'error';
  dshCurrent.error = msg;
  dshCurrent.full = true;
  dshCurrent.events = dshLiveEvents;
  renderDshView();
}

function dshLiveMerge(incoming, prepend) {
  // 追加 / 前插实时事件：按 fold key（seq+idx+type）去重，工具调用/结果再按
  // call_id+type 去重 —— 分页边界可能把 assistant 内嵌 tool-call 与独立
  // tool/call 事件切到两页，这里保证同一工具卡只出现一次。
  const seenKeys = {};
  const callKeys = {};
  dshLiveEvents.forEach(function (ev) {
    if (!ev) return;
    seenKeys[dshFoldKey(ev, null)] = true;
    if (ev.call_id) callKeys[String(ev.type) + ':' + String(ev.call_id)] = true;
  });
  const add = [];
  (incoming || []).forEach(function (ev) {
    if (!ev) return;
    const k = dshFoldKey(ev, null);
    if (seenKeys[k]) return;
    if (ev.call_id) {
      const ck = String(ev.type) + ':' + String(ev.call_id);
      if (callKeys[ck]) return;
      callKeys[ck] = true;
    }
    seenKeys[k] = true;
    add.push(ev);
  });
  if (!add.length) return 0;
  if (prepend) {
    add.sort(function (a, b) { return Number(a.seq || 0) - Number(b.seq || 0); });
    dshLiveEvents = add.concat(dshLiveEvents);
  } else {
    dshLiveEvents = dshLiveEvents.concat(add);
  }
  return add.length;
}

function _dshLiveStateFrom(r, firstLoad) {
  const inbox = Number(r.inbox_next_turn || 0) + Number(r.inbox_next_step || 0);
  return {
    running: !!r.running,
    queued: inbox > 0,
    turn: Number(r.turn || 0) || (firstLoad ? 0 : dshLiveState.turn),
    step: Number(r.step || 0) || (firstLoad ? 0 : dshLiveState.step),
    inbox: inbox,
    asOf: Number(r.as_of || 0),
    updatedAt: r.updated_at || 0
  };
}

async function syncDshCurrentView() {
  if (window.__saUnifiedActive) return;
  if (!dshCurrent || !dshCurrent.live) return;
  const firstLoad = !dshLiveInited;
  let r;
  try {
    r = firstLoad
      ? await api('/api/dsh/current/events?full=1&limit=' + DSH_LIVE_BATCH)
      : await api('/api/dsh/current/events?full=1&since=' + encodeURIComponent(dshLiveSeq)
          + '&limit=' + DSH_LIVE_BATCH);
  } catch (e) {
    if (firstLoad) _dshLiveFail((e && e.message) || '读取 DSH 会话失败');
    return;
  }
  if (!r || !dshCurrent || !dshCurrent.live) return;
  if (!r.ok) {
    if (firstLoad) _dshLiveFail(r.error || '读取 DSH 会话失败');
    return;
  }
  /* DSH 首快照仍在后台构建（warming）：保持当前视图，下一轮轮询再取 */
  if (r.warming) return;
  /* 后台子会话调度期间不跟着切视图，避免首屏乱跳 */
  if (r.dispatch_active) {
    window._saDispatchActive = true;
    return;
  }
  window._saDispatchActive = false;
  let changed = false;
  if (firstLoad) {
    dshLiveEvents = (r.events || []).slice();
    dshLiveInited = true;
    changed = true;
  } else if (dshLiveMerge(r.events || [], false)) {
    changed = true;
  }
  if (dshLiveEvents.length > DSH_LIVE_MAX_EVENTS) {
    dshLiveEvents = dshLiveEvents.slice(-DSH_LIVE_MAX_EVENTS);
    changed = true;
  }
  const nextState = _dshLiveStateFrom(r, firstLoad);
  const nextSession = String(r.session_id || dshLiveSessionId || '');
  const nextHasMore = firstLoad ? !!r.has_more : (!!r.has_more || dshLiveHasMore);
  const nextStatus = nextState.running ? (nextState.queued ? 'queued' : 'running') : 'done';
  if (nextStatus !== dshCurrent.status) changed = true;
  if (nextState.turn !== dshLiveState.turn || nextState.step !== dshLiveState.step) changed = true;
  if (nextState.inbox !== dshLiveState.inbox) changed = true;
  if (nextHasMore !== dshLiveHasMore) changed = true;
  if (nextSession !== dshLiveSessionId) changed = true;
  const lastSeq = Number(r.last_seq || 0);
  if (lastSeq > dshLiveSeq) dshLiveSeq = lastSeq;
  if (dshLiveEvents.length) {
    const firstSeq = Number(dshLiveEvents[0].seq || 0);
    if (firstSeq !== dshLiveFirstSeq) { dshLiveFirstSeq = firstSeq; changed = true; }
  } else if (firstLoad) {
    dshLiveFirstSeq = Number(r.first_seq || 0);
  }
  dshLiveHasMore = nextHasMore;
  dshLiveSessionId = nextSession;
  dshLiveState = nextState;
  dshLiveError = '';
  if (dshCurrent.error) { dshCurrent.error = ''; changed = true; }
  dshCurrent.sessionId = dshLiveSessionId;
  dshCurrent.session = dshLiveSessionId;
  dshCurrent.events = dshLiveEvents;
  dshCurrent.status = nextStatus;
  dshCurrent.full = true;
  dshCurrent.running = dshLiveState.running;
  dshCurrent.hasMore = dshLiveHasMore;
  dshCurrent.firstSeq = dshLiveFirstSeq;
  dshCurrent.lastSeq = dshLiveSeq;
  dshCurrent.turn = dshLiveState.turn;
  dshCurrent.step = dshLiveState.step;
  dshCurrent.inbox = dshLiveState.inbox;
  /* 是否跟随只由「跟随中 / 已暂停」按钮和用户滚动决定；
     不再按时间自动跳回末尾。 */
  if (changed) renderDshView();
  updateDshConvBar();
}

function startDshViewPoll() {
  stopDshViewPoll();
  if (!dshWaitSince) dshWaitSince = Date.now();
  dshWaitTicker = setInterval(updateDshWaitLabel, 1000);
  if (!dshPartialTimer) dshPartialTimer = setInterval(_dshPollPartial, 300);
  syncDshCurrentView();
  dshViewPollTimer = setInterval(function () {
    if (document.visibilityState === 'hidden' || window._dshSyncBusy) return;
    window._dshSyncBusy = true;
    Promise.resolve(syncDshCurrentView()).catch(function () {})
      .finally(function () { window._dshSyncBusy = false; });
  }, DSH_LIVE_POLL_MS);
}

async function loadEarlierDshEvents() {
  if (!dshCurrent || !dshCurrent.live || dshLiveLoadingEarlier || !dshLiveHasMore) return;
  const before = Number(dshLiveFirstSeq
    || (dshLiveEvents.length ? dshLiveEvents[0].seq : 0) || 0);
  if (!before) return;
  dshLiveLoadingEarlier = true;
  const body = document.querySelector('#runlog-body');
  const anchor = body ? {top: body.scrollTop, height: body.scrollHeight} : null;
  renderDshView();   // 按钮先显示「载入中…」
  try {
    const r = await api('/api/dsh/current/events?full=1&before=' + encodeURIComponent(before)
      + '&limit=' + DSH_LIVE_BATCH);
    if (!r || !r.ok) throw new Error((r && r.error) || '接口返回失败');
    const add = (r.events || []).filter(function (ev) {
      return ev && Number(ev.seq || 0) < before;
    });
    const added = dshLiveMerge(add, true);
    dshLiveFirstSeq = dshLiveEvents.length ? Number(dshLiveEvents[0].seq || 0) : before;
    dshLiveHasMore = !!(r.has_more && added);
    dshCurrent.events = dshLiveEvents;
    dshCurrent.firstSeq = dshLiveFirstSeq;
    dshCurrent.hasMore = dshLiveHasMore;
    dshCurrent.error = '';
    dshPendingScrollAnchor = anchor;
  } catch (e) {
    if (dshCurrent) dshCurrent.error = '载入更早失败：' + ((e && e.message) || '未知错误');
  } finally {
    dshLiveLoadingEarlier = false;
    renderDshView();
  }
}

function ensureDshLiveBackground() {
  /* 面板打开或首屏恢复时，确保后台会话视图仍在实时轮询。
     不触发 closeSheet / 不切换视图，只补上 live 标记与轮询定时器。 */
  if (typeof dshCurrent === "undefined" || !dshCurrent) {
    dshCurrent = { question: "", session: "当前 DSH 对话",
      status: "running", live: true, sessionId: "", running: true,
      full: true, events: [] };
  }
  if (!dshCurrent.live) {
    dshCurrent.live = true;
    dshCurrent.full = true;
  }
  if (!dshViewPollTimer) startDshViewPoll();
  return true;
}
function openDshCurrentLiveView() {
  if (window.__saUnifiedActive) return;
  // 直接打开「DSH 本对话」实时视图：由 /api/dsh/current/events?full=1 填充当前
  // DSH GUI 会话的整段内容；没有内容时显示「正在载入本会话事件…」。
  if (dshCurrent && dshCurrent.live) { if (dshMode) startDshViewPoll(); return; }
  resetDshLiveEvents();
  logFollow = true;
  dshCurrent = { question: '', session: '当前 DSH 对话', status: 'running',
    live: true, sessionId: '', running: true, full: true, events: [] };
  const _sh = document.getElementById('sheet');
  if (!(document.body.classList.contains('panel-open')
        || (_sh && !_sh.classList.contains('hidden')))) {
    closeSheet(); closeDrawer();
  }
  renderDshView();
  startDshViewPoll();
}

async function newDshCurrentConversation(title, opts) {
  opts = opts || {};
  resetDshLiveEvents();
  resetDshElapsed();
  logFollow = true;
  const r = await api('/api/dsh/current/conversation', {method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({mode:'new', title: String(title || '新对话'),
                          new_session: opts.newSession !== false,
                          force_new: !!opts.forceNew})});
  if (!r || !r.ok) throw new Error((r && r.error) || '新对话创建失败');
  if (!opts.silent) {
    dshConversation = null; dshConversationId = null; stopDshConvPoll();
    dshCurrent = { question: String(title || '新对话'), session: '当前 DSH 对话',
      status: 'queued', live: true, sessionId: '', running: true, full: true,
      events: [{type:'text', text:'已开启新的 DSH 对话，输入后开始。'}] };
    renderDshView();
    startDshViewPoll();
  }
  return r;
}

async function resumeDshCurrentConversation(cid) {
  const r = await api('/api/dsh/current/conversation', {method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({mode:'resume', conversation_id: cid})});
  if (!r || !r.ok) throw new Error((r && r.error) || '续聊会话切换失败');
  return r;
}

async function submitDshCurrentTask(task, mode) {
  /* 防止重复点击/重复回车把同一条消息提交两次。 */
  if (window.__saSendingTask) {
    return {ok: false, code: 'send_in_progress', error: '上一条消息仍在提交'};
  }
  window.__saSendingTask = true;
  try {
    if (dshConversation) { dshConversation = null; dshConversationId = null; }
    stopDshConvPoll();
    /* 单执行链：DSH 本对话与 Super Agent 入口都走治理层。 */
    const r = await api('/api/dsh/governed', {method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify({task: task, mode: mode === 'steer' ? 'steer' : 'now'})});
    if (!r || !r.ok) throw new Error((r && r.error) || '提交失败');
    return r;
  } finally {
    window.__saSendingTask = false;
  }
}

async function dshDispatchAction(label, task) {
  // Agent 面板执行动作统一入口：先交给当前 DSH 对话，再切到 DSH 视图。
  label = String(label || 'DSH动作');
  try {
    if (!dshMode) toggleDshMode(true);
    closeSheet(); closeDrawer();
    resetDshElapsed();
    logFollow = true;
    await newDshCurrentConversation(label, {silent: true});
    const r = await submitDshCurrentTask(String(task || label));
    dshCurrent = { question: label, session: '当前 DSH 对话', status: 'queued',
      live: true, sessionId: '', running: true, full: true,
      events: [
        { type: 'text', text: '已交给当前 DSH 对话；等待当前轮次完成后执行。' }
      ]};
    renderDshView();
    startDshViewPoll();
    agentLogAction(label, '已交给 DSH 本对话', true);
    const msg = document.querySelector('#agent-msg');
    if (msg) msg.textContent = label + '：已交给当前 DSH 对话';
    return r;
  } catch (e) {
    agentLogAction(label, '失败：' + e.message, false);
    const msg = document.querySelector('#agent-msg');
    if (msg) msg.textContent = label + '失败：' + e.message;
    throw e;
  }
}

async function startDshCurrentRun(question) {
  const q = document.querySelector('#question');
  if (q) { q.value = ''; q.style.height = ''; }
  const _steer = !!((dshCurrent && (dshCurrent.status === 'queued' || dshCurrent.status === 'running'))
    || (dshConversation && (dshConversation.turns || []).some(t => t.status === 'queued' || t.status === 'running')));
  if (!_steer) resetDshElapsed();
  logFollow = true;
  resetDshLiveEvents();
  toggleDshMode(true);
  if (dshConversation) { dshConversation = null; dshConversationId = null; stopDshConvPoll(); }
  dshCurrent = { question: question, session: '当前 DSH 对话', status: 'queued',
    live: true, sessionId: '', running: true, full: true,
    events: [
      { type: 'text', text: _steer ? '已发送插话，正在插入当前 DSH 轮次。' : '已交给当前 DSH 对话；等待当前轮次完成后执行。' }
    ]};
  renderDshView();
  try {
    const r = await submitDshCurrentTask(question, _steer ? 'steer' : 'queue');
    if (r && r.mode === 'super-agent-takeover') {
      dshCurrent.status = r.ok ? 'done' : 'error';
      dshCurrent.running = false;
      dshCurrent.events.push({
        type: 'text',
        text: 'Super Agent 接管执行结果：\n' + (r.text || '（无文本结果）')
          + (r.route ? '\nroute=' + r.route : '')
          + (r.tools && r.tools.length ? '\ntools=' + r.tools.join(',') : '')
      });
      renderDshView();
      clearDshPasteFiles();
      if (typeof agentLogAction === 'function') {
        agentLogAction('Super Agent 接管', String(r.route || ''), true);
      }
      return;
    }
    dshCurrent.events.push({ type: 'text', text: r.text || '已进入当前 DSH 对话队列' });
    renderDshView();
    startDshViewPoll();
    clearDshPasteFiles();
    if (typeof agentLogAction === 'function') agentLogAction('首屏→DSH本对话', question.slice(0, 80), true);
  } catch (e) {
    dshCurrent.status = 'error';
    dshCurrent.events.push({ type: 'text', text: '提交失败：' + e.message });
    renderDshView();
  }
}
function initDshAgent() {
  const earlier = document.querySelector('#rl-earlier');
  if (earlier) earlier.addEventListener('click', loadEarlierDshEvents);
  const b = document.querySelector('#dsh-agent-btn');
  if (b) b.addEventListener('click', openDshAgent);
  const c = document.querySelector('#dsh-close');
  if (c) c.addEventListener('click', closeDshAgent);
  const n = document.querySelector('#dsh-new');
  if (n) n.addEventListener('click', () => {
    dshSession = '';
    const log = document.querySelector('#dsh-log');
    if (log) log.innerHTML = '<div class="dsh-empty">新会话。Agent 已授权读取项目文件与 outputs/ 产物。</div>';
    const s = document.querySelector('#dsh-session'); if (s) s.textContent = '新会话';
  });
  const send = document.querySelector('#dsh-send');
  if (send) send.addEventListener('click', sendDshAgent);
  const ta = document.querySelector('#dsh-task');
  if (ta) ta.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); sendDshAgent(); }
  });
  const ov = document.querySelector('#dsh-overlay');
  if (ov) ov.addEventListener('click', e => { if (e.target === ov) closeDshAgent(); });
}

async function loadGitStatus() {
  const s = document.querySelector('#gh-status');
  if (!s) return;
  try {
    const d = await api('/api/git/status');
    s.innerHTML = '<span class="gh-ok">' + esc(d.branch || '') + '</span>'
      + ' · 变更 ' + esc(d.changes || 0)
      + ' · ' + esc(d.last || '无提交');
  } catch (e) { s.textContent = 'git 状态读取失败：' + e.message; }
}
async function openGithubDesktop() {
  const s = document.querySelector('#gh-status');
  try { const r = await api('/api/git/open', {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    if (s) s.textContent = r.ok ? '已打开 GitHub Desktop' : ('打开失败：' + (r.error || ''));
  } catch (e) { if (s) s.textContent = '打开失败：' + e.message; }
}
async function commitGithub() {
  const msg = prompt('提交信息（只提交源码/文档；dgtf_memory/产物/日志/缓存不会进入 Git；不 push）：', 'Agent 修复');
  if (!msg) return;
  const s = document.querySelector('#gh-status');
  if (s) s.textContent = '提交中…';
  try { const r = await api('/api/git/commit', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
    if (s) s.textContent = r.ok ? ('已提交 ' + (r.count || 0) + ' 个文件：' + (r.out || '').split('\n')[0]) : ('提交失败：' + (r.err || ''));
    agentLogAction('Git提交', (r.staged || []).length + ' 个源码/文档文件', !!r.ok);
    loadGitStatus();
  } catch (e) { if (s) s.textContent = '提交失败：' + e.message; agentLogAction('Git提交', '失败：' + e.message, false); }
}
function centerHomeHero() {
  // 以输入框为基准：先归零，再量输入框中心，整体平移到视口中心。
  const root = document.documentElement;
  root.style.setProperty('--home-shift', '0px');
  const c = document.querySelector('.composer');
  if (!c) return;
  const r = c.getBoundingClientRect();
  const delta = (window.innerHeight / 2) - (r.top + r.height / 2);
  root.style.setProperty('--home-shift', delta.toFixed(2) + 'px');
}

/* ── 运行日志诊断面板（只读尾部：app / err / daemon）────────────────────
   数据面：GET /api/logs?name=app|err|daemon&tail=N
            → {ok:true,name,lines:[...],truncated:bool,redacted:int}
   · 服务端只认白名单名字、返回内容已脱敏，且不含绝对路径 / token；
   · 前端一律 textContent 注入（不拼 HTML）⇒ 日志文本无法变成 DOM / 脚本（防 XSS）；
   · 本模块不读、不写、不显示任何 token / 口令。 */
const DIAG_TAIL = 500;
let diagLines = [];
let diagName = 'app';
let diagBusy = false;

function openDiag() {
  const ov = $('#diag-overlay');
  if (!ov) return;
  ov.classList.remove('hidden');
  const msg = $('#diag-msg');
  if (msg) msg.textContent = '';
  loadDiag();
}

function closeDiag() {
  const ov = $('#diag-overlay');
  if (ov) ov.classList.add('hidden');
}

async function loadDiag() {
  if (diagBusy) return;
  const body = $('#diag-body');
  const meta = $('#diag-meta');
  const msg = $('#diag-msg');
  const btn = $('#diag-refresh');
  const sel = $('#diag-name');
  const name = (sel && sel.value) ? String(sel.value) : 'app';
  diagBusy = true;
  if (btn) btn.disabled = true;
  if (msg) msg.textContent = '读取中…';
  if (body) body.textContent = '读取中…';
  if (meta) meta.textContent = '';
  try {
    const r = await api('/api/logs?name=' + encodeURIComponent(name)
      + '&tail=' + String(DIAG_TAIL));
    if (!r || r.ok === false) throw new Error((r && r.error) || '日志接口未返回 ok');
    const lines = Array.isArray(r.lines)
      ? r.lines.map(function (x) { return String(x); }) : [];
    diagLines = lines;
    diagName = String(r.name || name);
    if (body) body.textContent = lines.length ? lines.join('\n') : '（日志为空）';
    if (meta) {
      meta.textContent = '日志 ' + diagName + ' · ' + lines.length + ' 行 · '
        + (r.truncated ? '已截断（只显示尾部）' : '未截断')
        + (r.redacted ? ' · 已脱敏 ' + String(r.redacted) + ' 处' : '');
    }
    if (msg) msg.textContent = '';
  } catch (e) {
    diagLines = [];
    const why = (e && e.message) ? e.message : String(e);
    if (body) body.textContent = '读取失败：' + why;
    if (meta) meta.textContent = '日志 ' + name + ' 读取失败（不显示 token / 绝对路径）';
    if (msg) msg.textContent = '读取失败';
  } finally {
    diagBusy = false;
    if (btn) btn.disabled = false;
  }
}

async function copyDiag() {
  const msg = $('#diag-msg');
  const text = diagLines.join('\n');
  if (!text) { if (msg) msg.textContent = '没有可复制的内容'; return; }
  try {
    if (window.__saCopySync && window.__saCopySync(text)) {
      /* sync path */
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand && document.execCommand('copy');
      ta.remove();
      if (!ok) throw new Error('浏览器不支持剪贴板');
    }
    if (msg) msg.textContent = '已复制 ' + diagLines.length + ' 行';
  } catch (e) {
    if (msg) msg.textContent = '复制失败：' + ((e && e.message) ? e.message : String(e));
  }
}

function downloadDiag() {
  const msg = $('#diag-msg');
  const text = diagLines.join('\n');
  if (!text) { if (msg) msg.textContent = '没有可下载的内容'; return; }
  try {
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'dgtf-log-' + diagName + '-'
      + new Date().toISOString().replace(/[:.]/g, '-') + '.txt';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    if (msg) msg.textContent = '已开始下载 ' + diagLines.length + ' 行';
  } catch (e) {
    if (msg) msg.textContent = '下载失败：' + ((e && e.message) ? e.message : String(e));
  }
}

/* ★ 所有 Super Agent 回复卡片统一带时间：observer 注入，不依赖各渲染点。 */
function saStampReplyEl(el) {
  if (!el) return;
  var head = el.querySelector(':scope > .sa-main-head');
  if (!head) {
    head = document.createElement('div');
    head.className = 'sa-main-head';
    el.insertBefore(head, el.firstChild);
  }
  /* 不再显示 Super Agent 文本标签，只保留执行过程按钮。 */
  head.querySelectorAll('.sa-main-label').forEach(function (n) { n.remove(); });
  var stamp = el.querySelector('.sa-reply-time');
  if (!stamp) {
    var now = new Date();
    var hh = String(now.getHours()).padStart(2, '0');
    var mm = String(now.getMinutes()).padStart(2, '0');
    stamp = document.createElement('span');
    stamp.className = 'sa-reply-time';
    stamp.textContent = hh + ':' + mm;
  }
  /* 时间与结果内容对齐：贴在正文末尾右侧。 */
  var bodyEl = el.querySelector('.sa-main-body');
  if (bodyEl) {
    if (stamp.parentNode !== el || stamp.previousSibling !== bodyEl) {
      bodyEl.insertAdjacentElement('afterend', stamp);
    }
  } else if (stamp.parentNode !== head) {
    head.appendChild(stamp);
  }
}
function saInstallReplyTimeObserver() {
  var body = document.getElementById('runlog-body');
  if (!body || window.__saReplyTimeObserver) return;
  try {
    var ob = new MutationObserver(function (muts) {
      muts.forEach(function (m) {
        (m.addedNodes || []).forEach(function (n) {
          if (!n || n.nodeType !== 1) return;
          if (n.classList && n.classList.contains('sa-main-reply')) saStampReplyEl(n);
          (n.querySelectorAll ? n.querySelectorAll('.sa-main-reply') : [])
            .forEach(saStampReplyEl);
        });
      });
    });
    ob.observe(body, {childList: true, subtree: true});
    window.__saReplyTimeObserver = ob;
    body.querySelectorAll('.sa-main-reply').forEach(saStampReplyEl);
  } catch (_) {}
}

function init() {
  saInstallReplyTimeObserver();
  loadDshGuard();
  /* 原「SA 面板内的 DSH 配置条」已并入 SA 配置页，initDshConfig 不再需要调用。 */
  /* ★ 2026-11-18：配置页先做「只留真配置 + 运行观测区隐藏」的整理，再初始化各控件。 */
  layoutSaConfigPage();
initDgtfAgentConfig();
  /* ★ 2026-11-18 效率：DSH 守护状态只给 Agent 面板的按钮用，面板不可见时不轮询。 */
  setInterval(function () {
    if (document.visibilityState === 'hidden') return;
    if (!document.querySelector('#view-agent.active')) return;
    loadDshGuard();
  }, 5000);
  setInterval(function () {
    const sh = document.querySelector('#sheet');
    const va = document.querySelector('#view-agent');
    if (!sh || sh.classList.contains('hidden') || !va || !va.classList.contains('active')) return;
    refreshDshLibraries();
  }, 5000);
  try { taskDsh = JSON.parse(localStorage.getItem('dgtf_task_dsh') || '{}') || {}; } catch (_) { taskDsh = {}; }
  try {
    const _pv = localStorage.getItem(DSH_PERM_KEY);
    const _pe = document.querySelector('#dsh-perm');
    if (_pv && _pe) _pe.value = _pv;
    if (_pe) _pe.addEventListener('change', function () {
      try { localStorage.setItem(DSH_PERM_KEY, _pe.value); } catch (_) {}
    });
  } catch (_) {}
  const _netSel = document.querySelector('#dsh-network');
  if (_netSel) {
    loadDshNetworkPolicy();
    _netSel.addEventListener('change', saveDshNetworkPolicy);
  }
  const _questionInput = document.querySelector('#question');
  if (_questionInput) {
    _questionInput.addEventListener('input', function () {
      try {
        if (String(_questionInput.value || '').trim()) {
          localStorage.setItem('dgtf_question_draft', _questionInput.value);
        } else {
          localStorage.removeItem('dgtf_question_draft');
        }
      } catch (_) {}
      updateDshControls();
    });
    try {
      const _draft = localStorage.getItem('dgtf_question_draft');
      if (_draft && !_questionInput.value) _questionInput.value = _draft;
    } catch (_) {}
  }
  const _followBtn = document.getElementById('dsh-follow-btn');
  if (_followBtn) {
    _followBtn.addEventListener('click', function () {
      logFollow = !logFollow;
      if (logFollow) scrollDshBottom();
      updateDshFollowBtn();
    });
  }
  const _logBody = document.querySelector('#runlog-body');
  if (_logBody) {
    let _logScrollTimer = null;
    let _earlierTopLoaded = false;
    _logBody.addEventListener('scroll', function () {
      _lastUserScrollAt = Date.now();
      const near = _logBody.scrollTop + _logBody.clientHeight >= _logBody.scrollHeight - 24;
      logFollow = near;
      updateDshFollowBtn();
      /* 滚到顶 = 加载更早的历史消息（仅当 DSH 本会话还有更早事件）。
         一次到顶只拉一页；离开顶部后再回来才会继续拉。 */
      if (_logBody.scrollTop > 80) _earlierTopLoaded = false;
      try {
        if (_logBody.scrollTop <= 32 && !_earlierTopLoaded
            && typeof dshLiveHasMore !== 'undefined' && dshLiveHasMore
            && !dshLiveLoadingEarlier
            && typeof dshCurrent !== 'undefined' && dshCurrent && dshCurrent.live) {
          _earlierTopLoaded = true;
          loadEarlierDshEvents().catch(function () {});
        }
      } catch (_) {}
      if (_logScrollTimer) clearTimeout(_logScrollTimer);
      _logScrollTimer = setTimeout(function () { if (near) logFollow = true; }, 500);
    }, { passive: true });
    /* 空闲时自动追踪新消息：新增/流式更新后滚到最新；一旦用户向上滚动
       scroll 监听会把 logFollow 置 false，这里就不再抢滚动位置。 */
    if (window.MutationObserver) {
      let _afTimer = null;
      const _af = new MutationObserver(function () {
        if (!logFollow) return;
        if (document.visibilityState === 'hidden') return;
        if (document.body.classList.contains('panel-open')) return;
        if (_logBody.offsetParent === null) return;
        if (_afTimer) clearTimeout(_afTimer);
        _afTimer = setTimeout(function () {
          if (!logFollow) return;
          const dist = _logBody.scrollHeight - _logBody.scrollTop - _logBody.clientHeight;
          if (dist > 2) _logBody.scrollTop = _logBody.scrollHeight;
          updateDshFollowBtn();
        }, 90);
      });
      _af.observe(_logBody, {childList: true, subtree: true, characterData: true});
    }
    updateDshFollowBtn();
  }
  renderEnvInfo({engine: '读取中…', creds: {}, outputs: {}},
                {app: {version: ''}, checks: {}}, {}, {});
  buildAdv();
  pollLanes();
  setInterval(pollLanes, 1500);
  loadConfig();
  setInterval(refreshAgentDshLive, 5000);
  // 侧栏环境信息：抽屉打开时每 3s 轻量刷新；完整配置仍 30s 一轮
  /* ★ 20261112 性能：环境/活动这两个灯原来 700ms 一轮，实测一直在占 HTTP 连接，
     用户点按钮要排在它们后面（浏览器同域 6 连接）。
     ★ 2026-11-18 效率：这两个灯只在侧栏（抽屉）里可见 ⇒ **抽屉打开才轮询**，
     关着时零请求；打开抽屉时补刷一次（见 openDrawer）。
     pollLanes 保持 1500：它只在有任务时发请求（无任务直接 return），是运行日志的关键链路。 */
  setInterval(function () {
    if (!document.body.classList.contains('drawer-open')) return;
    refreshEnvInfoFast();
  }, 3000);
  setInterval(function () {
    if (!document.body.classList.contains('drawer-open')) return;
    loadActivity();
  }, 4000);
  setInterval(refreshV2Panel, 10000);
  setInterval(() => { if (document.visibilityState !== 'hidden') loadConfig(); }, 30000);
  /* 首屏不做重库预热：历史/产物/看板/任务列表改为打开对应面板或点击时加载。 */
  setTimeout(function () {
    try {
      api('/api/dsh/current/status').then(function (d) {
        if (!d || !d.session_id) return;
        window.__saCurrentSid = d.session_id;
        if (!window.__mainSaSession) {
          window.__mainSaSession = d.session_id;
          try { localStorage.setItem("dgtf_main_dsh_session", d.session_id); } catch (_) {}
        }
        // 主/子会话、命名、pending 全部由服务端状态机加载。
        loadServerAppState();
      }).catch(function () {});
    } catch (_) {}
  }, 900);
  setTimeout(function () { try { loadExistingTasks(); } catch (_) {} }, 1500);
  setTimeout(function () { try { startCostDashboardPoll(); } catch (_) {} }, 1200);
  setTimeout(function () { try { loadServerAppState(); } catch (_) {} }, 1600);
  document.addEventListener("click", function (e) {
    if (e.target && e.target.id === "gov-close") closeGovernanceHistory();
    if (e.target && e.target.id === "gov-maintain") {
      api("/api/dsh/learning/maintain", {method:"POST",
        headers:{"Content-Type":"application/json"}, body:"{}"})
        .then(function () { openGovernanceHistory(); })
        .catch(function () {});
    }
    const ov = document.getElementById("gov-overlay");
    if (ov && e.target === ov) closeGovernanceHistory();
  });
  document.addEventListener("input", function (e) {
    if (e.target && e.target.id === "gov-search") renderGovRows();
  });
  document.addEventListener("click", function (e) {
    const row = e.target && e.target.closest ? e.target.closest(".gov-row.learn") : null;
    if (!row) return;
    const ans = row.querySelector(".gov-answer");
    if (ans) ans.hidden = !ans.hidden;
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeGovernanceHistory();
  });
  setInterval(function () {
    if (document.visibilityState === "hidden") return;
    /* ★ 2026-11-18 效率：治理行在对话页头部，首屏/面板打开时不可见 ⇒ 不查。 */
    const gov = document.getElementById("rl-governance");
    if (!gov || gov.offsetParent === null) return;
    loadGovernanceLast();
  }, 8000);
  /* ★ R44：读数台**实时更新** —— 5 秒一轮，且只在「读数台」这一页可见、页面不在后台时拉。
     接口侧不用怕：`dashboard.scan()` 有**目录签名缓存**，余额自带 **15s 缓存** ⇒ 不会打爆。 */
  setInterval(() => {
    const p = $('#dash-stats');
    if (p && p.classList.contains('active') && document.visibilityState !== 'hidden') loadDash();
  }, 30000);

  paintWelcome();                    // ★ R40：首屏欢迎语按时段写一次
  refreshHotTopics();                // ★ DSH Agent 追踪分析热门领域
  setInterval(refreshHotTopics, 30000);
  startPlaceholderRotation();        // ★ 首屏提示语/热门问题每 10s 交替
  $('#run-btn').addEventListener('click', onRunBtn);
  /* 用户 10 秒没点击/滑动/查看，自动追到底部。 */
  ["pointerdown", "click", "keydown", "touchstart", "scroll"].forEach(function (ev) {
    document.addEventListener(ev, _saTouchActivityForBottom, {capture: true, passive: true});
  });
  _saScheduleAutoBottom();
  const _dstb = $('#dgtf-agent-dsh-take-super');
  if (_dstb) _dstb.addEventListener('change', function () {
    dgtfAgentCfg.dsh_super_agent_takeover = !!_dstb.checked;
    api('/api/agent/config', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({dsh_super_agent_takeover: !!_dstb.checked})}).catch(function(){});
  });
  [['#goal-bar-toggle', toggleGoalBar], ['#goal-bar-edit', editGoalBar],
   ['#goal-bar-delete', deleteGoalBar],
   ['#dgtf-agent-goal-toggle', toggleGoalBar],
   ['#dgtf-agent-goal-pause', function () { return controlGoalBar('pause'); }],
   ['#dgtf-agent-goal-resume', function () { return controlGoalBar('resume'); }],
   ['#dgtf-agent-goal-edit', editGoalBar],
   ['#dgtf-agent-goal-delete', deleteGoalBar],
   ['#dgtf-agent-goal-budget-save', saveGoalBudget],
   ['#dgtf-agent-goal-run', runGoalNextRound],
   ['#dgtf-agent-code-apply', applyCodeGate],
   ['#dgtf-agent-sa-dsh-save', saveSaDshConfig]].forEach(function (it) {
    const el = $(it[0]);
    if (el) el.addEventListener('click', it[1]);
  });
  const _goalInput = $('#dgtf-agent-goal-input');
  if (_goalInput) _goalInput.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); runGoalNextRound(); }
  });
  /* 任务完成徽章 → 回到首屏（只处理 done；运行中/失败不响应）。 */
  const _rlBadge = $('#rl-badge');
  if (_rlBadge) _rlBadge.addEventListener('click', () => {
    if (_rlBadge.classList.contains('done')) finishSaConversationHome();
  });
  /* 失败/已终止任务的「重试」按钮（静态节点，事件用 addEventListener：CSP 禁止内联） */
  const _rlRetryBtn = $('#rl-retry');
  if (_rlRetryBtn) _rlRetryBtn.addEventListener('click', retryTask);
  const _rlCopyAll = $('#rl-copy-all');
  if (_rlCopyAll) _rlCopyAll.addEventListener('click', function () {
    const body = document.querySelector('#runlog-body');
    const txt = String(body ? body.innerText : '').trim();
    if (!txt) { if (window.__saToast) window.__saToast('当前对话为空'); return; }
    let ok = false;
    try { ok = window.__saCopySync && window.__saCopySync(txt); } catch (_) { ok = false; }
    if (ok) {
      if (window.__saToast) window.__saToast('当前对话已复制');
      return;
    }
    try {
      if (navigator.clipboard) {
        navigator.clipboard.writeText(txt).then(function () {
          if (window.__saToast) window.__saToast('当前对话已复制');
        }).catch(function () {});
        ok = true;
      }
    } catch (_) { ok = false; }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = txt; ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        document.execCommand('copy'); ta.remove();
        if (window.__saToast) window.__saToast('当前对话已复制');
      } catch (_) {}
    }
  });

  /* ★ R33：日志滚动指示跟着走（滚动 / 尺寸变化 / 内容变化）
     ★ R37：改成**可拖动的圆点** —— 绑一次拖拽（内部自己挂 scroll 监听） */
  const _rlb = $('#runlog-body');
  if (_rlb) _rlb.addEventListener('scroll', updateRlBar);
  window.addEventListener('resize', updateRlBar);
  /* ★ R40：圆点改成 `position:fixed`（视口坐标）⇒ 页面滚动时它的落点也会变，
     补一个 window 的 scroll 监听（passive：绝不能拖慢滚动）。 */
  window.addEventListener('scroll', updateRlBar, { passive: true });
  bindRlBarDrag();

  // 抽屉：左上角图标拉开 / 关闭键 / 点遮罩 / Esc 收起
  const _db = $('#drawer-btn'), _dc = $('#drawer-close'), _dm = $('#drawer-mask');
  if (_db) _db.addEventListener('click', openDrawer);
  if (_dc) _dc.addEventListener('click', closeDrawer);
  if (_dm) _dm.addEventListener('click', closeDrawer);
  initTips();   // 悬停描述气泡（挂 body 的 fixed 气泡，抽屉的 overflow 裁不到）

  // 抽屉里的按钮 → 打开对应的全屏面板页；× / Esc 关闭
  document.querySelectorAll('.nav-btn').forEach(b => {
    b.addEventListener('click', () => {
      openSheet(b.dataset.sheet);
    });
  });
  const _vizQuick = $('#viz-quick-btn');
  if (_vizQuick) _vizQuick.addEventListener('click', function () {
    try { openSheet('sa-viz'); } catch (_) {}
  });
  const _shc = $('#sheet-close');
  if (_shc) _shc.addEventListener('click', closeSheet);
  /* 参数页底栏的**两个出口**（★ R38：底栏是 `.sheet` 的直接子项、参数两页共用）：
       「保存」        → 把所有参数改动写回用户配置 dgtf_config.user.yaml（持久）**并退出**；
       「恢复出厂设置」→ 删用户配置，全部参数回落到后端出厂 yaml。
       （`#adv-once`「仅本次」已按用户要求移除。） */
  const _advSave = $('#adv-save');
  if (_advSave) _advSave.addEventListener('click', saveAdvToFile);
  const _advReset = $('#adv-reset');
  if (_advReset) _advReset.addEventListener('click', resetAdv);

  /* 导出：单份产物（条目右上角）/ 单组检索结果 —— 直接用浏览器下载 */
  document.addEventListener('click', e => {
    const one = e.target.closest('[data-exp]');
    if (one) {
      e.preventDefault();
      e.stopPropagation();
      const a = document.createElement('a');
      a.href = '/api/export/output?name=' + encodeURIComponent(one.dataset.exp);
      a.download = '';
      document.body.appendChild(a); a.click(); a.remove();
      return;
    }
    const grp = e.target.closest('[data-expexp]');
    if (grp) {
      e.preventDefault();
      e.stopPropagation();
      const a = document.createElement('a');
      a.href = '/api/export/web?q=' + encodeURIComponent(grp.dataset.expexp);
      a.download = '';
      document.body.appendChild(a); a.click(); a.remove();
    }
  });

  // 产物库 / 检索库工具条上的「导出当前列表」
  const _le = $('#lib-export');
  if (_le) _le.addEventListener('click', () => {
    if (!libExpOn) { libExpOn = true; libSel.clear(); renderLib(_libItems); return; }
    if (!libSel.size) { libExpOn = false; renderLib(_libItems); return; }
    const p2 = new URLSearchParams();
    libSel.forEach(n => p2.append('names', n));
    const a = document.createElement('a');
    a.href = '/api/export/outputs?' + p2.toString();
    a.download = '';
    document.body.appendChild(a); a.click(); a.remove();
    libExpOn = false; libSel.clear(); renderLib(_libItems);
  });
  const _we = $('#web-export');
  if (_we) _we.addEventListener('click', () => {
    if (!webExpOn) { webExpOn = true; webSel.clear(); renderWeb(); return; }
    if (!webSel.size) { webExpOn = false; renderWeb(); return; }
    const p2 = new URLSearchParams();
    const qs = [], tss = [];
    webSel.forEach(k => (k.startsWith('g:') ? qs : tss).push(k.slice(2)));
    qs.forEach(x => p2.append('qs', x));
    tss.forEach(x => p2.append('ts', x));
    const a = document.createElement('a');
    a.href = '/api/export/web?' + p2.toString();
    a.download = '';
    document.body.appendChild(a); a.click(); a.remove();
    webExpOn = false; webSel.clear(); renderWeb();
  });

  // 历史对话列表：点一条 → 回到那一次会话（内容异步渲染 ⇒ 事件委托）
  const _cl = $('#chats-list');
  if (_cl) _cl.addEventListener('click', e => {
    const it = e.target.closest('[data-chat]');
    if (it) openChat(_chats[Number(it.dataset.chat)]);
  });

  // 高级参数页里的分组按钮（内容是异步渲染的 ⇒ 用事件委托）
  const _ag = $('#adv-groups');
  if (_ag) _ag.addEventListener('click', e => {
    const b = e.target.closest('[data-advgroup]');
    if (b) openAdvGroup(b.dataset.advgroup);
  });

  // 参数值一改就记进 `advOverrides`（分组页会按需重建，靠它留住用户输入、
  // 也靠它把**所有分组**的改动一起提交），并同步底部按钮上的计数。
  // ★ R38：**`data-adv`（CLM/CLI 参数）也要收** —— 原来只认 `data-cfg`，
  //   于是 CLM 组的输入永远进不了累积表 ⇒ 点保存报「没有要保存的改动」（用户报的正是这个）。
  const _advGrid = $('#adv-grid');
  if (_advGrid) {
    ['input', 'change'].forEach(ev => _advGrid.addEventListener(ev, e => {
      const el = e.target.closest && e.target.closest('[data-cfg],[data-adv]');
      if (el) { rememberAdv(el); updateAdvActions(); }
    }));
  }

  // 左上角另两个：搜索对话产物 / 开启新对话
  const _sb = $('#search-btn'), _sc = $('#search-close'), _nc = $('#newchat-btn'),
        _si = $('#search-input'), _sov = $('#search-overlay');
  if (_sb) _sb.addEventListener('click', openSearch);
  if (_sc) _sc.addEventListener('click', closeSearch);
  if (_nc) _nc.addEventListener('click', newChat);
  if (_si) _si.addEventListener('input', () => {          // 边打边搜（防抖 300ms）
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => runSearch(_si.value.trim()), 300);
  });
  if (_sov) _sov.addEventListener('click', e => {          // 点浮层空白处收起
    if (e.target === _sov) closeSearch();
  });
  /* 输入框里的回形针 → 触发隐藏的文件选择（复用抽屉里那一个 #anchor-file）。
     ★★ R48：**回形针上的计数数字气泡已移除**（用户「回形针不要有上标」），
     于是「点徽章展开清单」这条路没了 ⇒ **改点回形针本身**来分派：
       · 已经有已导入文件 ⇒ 点一下 **展开/收起小窗**（看一眼清单仍是一下）；
       · 一个都没有      ⇒ 点一下 **打开文件选择框**（否则新用户点了没反应）。
     ★ 这个分派必须**两边都测**（有文件 / 无文件），否则很容易做成
       「有文件时永远点不出选择框」这种死角。 */
  const _at = $('#attach-btn');
  /* 回形针 = 统一文件选择入口；选完文件走 composer 缩略图/文件卡预览。 */
  if (_at) _at.addEventListener('click', () => {
    const f = $('#anchor-file');
    if (f) f.click();
  });
  const _apx = $('#ap-close');
  if (_apx) _apx.addEventListener('click', () => toggleAttachPanel(false));
  /* 清单里的「删除」（内容是重建的 ⇒ 事件委托） */
  const _apl = $('#ap-list');
  if (_apl) _apl.addEventListener('click', async (e) => {
    const d = e.target.closest('[data-apdel]');
    if (!d) return;
    e.preventDefault();
    await removeImported(d.dataset.apdel);
  });
  /* 清单开着时，点输入框/别处就收起（免得一直占着地方）——
     只收起，不拦别的行为。 */
  document.addEventListener('click', (e) => {
    if (!attachPanelOpen()) return;
    if (e.target.closest('#attach-panel') || e.target.closest('#attach-btn')) return;
    toggleAttachPanel(false);
  });

  // 输入框随内容增高（封顶 180px，再多就内部滚）
  const ta = $('#question');
  if (ta) ta.addEventListener('input', () => {
    ta.classList.remove('ph-question');
    ta.style.height = 'auto';
    ta.style.height = Math.min(ta.scrollHeight, 180) + 'px';
  });
  /* 回车发送；Ctrl/Cmd+回车、Shift+回车、Alt+回车保留换行。 */
  if (ta) ta.addEventListener('keydown', e => {
    if (e.key !== 'Enter') return;
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    try {
      const _lastQ = String(ta.value || '').trim();
      if (_lastQ) localStorage.setItem('dgtf_last_question', _lastQ);
    } catch (_) {}
    startRun();
  });
  document.addEventListener('keydown', function (e) {
    const q = e.target;
    if (!q || q.id !== 'question') return;
    if (e.key === 'ArrowUp' && !String(q.value || '').trim()) {
      let last = '';
      try {
        const rl = document.querySelector('#rl-question');
        last = String((rl && rl.textContent) || ''
          || localStorage.getItem('dgtf_last_question') || '').trim();
      } catch (_) {}
      if (last) {
        e.preventDefault();
        q.value = last;
        q.dispatchEvent(new Event('input', {bubbles: true}));
        try { q.setSelectionRange(last.length, last.length); } catch (_) {}
      }
      return;
    }
    if (e.key === 'Escape' && !String(q.value || '').trim()) {
      const rb = document.querySelector('#run-btn');
      if (rb && rb.classList.contains('stop')) {
        e.preventDefault();
        rb.click();
      }
    }
  }, true);
  /* 粘贴图片/文件：普通模式走 App 导入；DSH 模式走 /api/dsh/attach，
     并把本地路径回填输入框，DSH Agent 可直接 read 这些路径。 */
  if (ta) ta.addEventListener('paste', e => {
    const dt = e.clipboardData || window.clipboardData;
    const files = dt && dt.files ? [...dt.files] : [];
    if (!files.length) return;
    e.preventDefault();
    if (dshMode) attachDshPastedFiles(files);
    else attachAppPastedFiles(files);
  });
  /* ★ R44：「选择文件导入」改成**真按钮**去点隐藏的 input —— 原来靠 `<label>` 包着
     `display:none` 的 input，用户报「点了没反应」；按钮这条路最直、最不容易被样式影响。
     `value=''` 保证同一个文件删了还能再选一次。 */
  const _ap = $('#anchor-pick'), _af = $('#anchor-file');
  if (_ap && _af) _ap.addEventListener('click', () => _af.click());
  if (_af) _af.addEventListener('change', e => {
    /* ★★ R46 修：`e.target.files` 是 **FileList 活引用**（拿到的就是同一个对象）。
       原来写成 `const fs = e.target.files; e.target.value = '';` ——
       清 value 会**连带把 fs 清空**（实测 `fs === af.files` 为 true），
       于是 `fs.length` 变 0，`importFiles(fs)` **永远不会被调用** ⇒
       用户报「点了「选择文件导入…」选完文件没任何反应、也不显示」的**唯一根因**。
       修法：**先拷成真数组（快照）**，再清 value。清不清都不影响已拷出的这份。 */
    const fs = e.target.files ? [...e.target.files] : [];
    e.target.value = '';
    if (fs.length) {
      if (dshMode) attachDshPastedFiles(fs);
      else attachAppPastedFiles(fs);
    }
  });
  $('#lib-search').addEventListener('click', loadLib);
  $('#lib-q').addEventListener('keydown', e => { if (e.key === 'Enter') loadLib(); });
  $('#lib-body').addEventListener('change', loadLib);
  ['#lib-decid', '#lib-orient', '#lib-days', '#lib-kind', '#lib-layer'].forEach(s =>
    $(s).addEventListener('change', loadLib));

  // 联网检索结果库：点组标题展开/收起该组内容（内容是重建的 ⇒ 事件委托）
  const _wl = $('#web-list');
  if (_wl) _wl.addEventListener('click', e => {
    const s = e.target.closest('[data-wgsel]');   /* 勾选模式：点组 = 切勾选 */
    if (s) {
      const k = 'g:' + s.dataset.wgsel;
      if (webSel.has(k)) webSel.delete(k); else webSel.add(k);
      const g0 = s.closest('.web-group');
      if (g0) g0.classList.toggle('on', webSel.has(k));
      expBtnText('#web-export', true, webSel.size);
      return;
    }
    const h = e.target.closest('.wg-head');
    if (!h) return;
    const g = h.closest('.web-group');
    if (g) g.classList.toggle('open');
  });

  // 联网检索结果库：过滤 / 聚合模式切换
  $('#web-search').addEventListener('click', loadWeb);
  $('#web-q').addEventListener('input', renderWeb);
  $('#web-mode').addEventListener('change', renderWeb);

  // 高级参数：自绘下拉（开合 / 定位 / 点外面或滚动就收起）
  document.addEventListener('click', onDdClick);
  window.addEventListener('resize', closeDDs);
  document.addEventListener('scroll', onDdScroll, true);
  /* ★ 2026-11-18：演练模式胶囊已从输入框那排移除（用户要求），相关监听一并删掉。 */
  /* 仪表盘：所有面板常驻可见，**没有标签页了** —— 初始化时一次全加载。
     各面板自己的刷新按钮（搜索 / 刷新）仍然单独触发。 */

  document.body.addEventListener('click', async (e) => {
    /* ★ R44：点**对话框**（含里面的功能胶囊 / 回形针 / 发送键）或**首屏空白区** ⇒ 抽屉自动收起。
       **只做「收起」这一件事**：抽屉的开关仍由左上角图标 / 遮罩 / Esc 管，
       被点的那个元素该有的行为（发消息、切胶囊…）一律照旧。 */
    if (document.body.classList.contains('drawer-open')
        && (e.target.closest('.composer')
            || (document.body.classList.contains('stage-empty')
                && e.target.closest('main.stage')))) {
      closeDrawer();
    }
    const _dchat = e.target.closest('[data-dsh-chat]');
    if (_dchat) { e.preventDefault(); resumeDshChat(_dchat.dataset.dshChat).catch(function(){}); return; }
    const _sachat = e.target.closest('[data-sa-session]');
    if (_sachat) {
      e.preventDefault();
      const _sid = _sachat.dataset.saSession;
      /* 历史会话列表点击 = 直接回到主对话页载入该会话；
         不再跳去「Super Agent 配置」页。 */
      try { closeSheet(); } catch (_) {}
      try { closeDrawer(); } catch (_) {}
      setTimeout(function () {
        try { loadSaHistory(_sid); } catch (_) {}
      }, 80);
      return;
    }
    const open = e.target.closest('[data-open]');
    if (open) { e.preventDefault(); openDetail(open.dataset.open); return; }
    const arc = e.target.closest('[data-archive]');
    if (arc) { e.preventDefault(); openArchive(arc.dataset.archive); return; }
    const ds = e.target.closest('[data-dsh-session]');
    if (ds) { e.preventDefault(); openDshSession(ds.dataset.dshSession).catch(function(){}); return; }
    const hs = e.target.closest('.hist');
    if (hs) {
      const n = hs.dataset.hist;
      if (n) openDetail(n);
      return;
    }
    const ex = e.target.closest('[data-expand]');
    if (ex) {
      e.preventDefault();
      const id = ex.dataset.expand;
      polls[id] = polls[id] || { offset: 0 };
      polls[id].expanded = !polls[id].expanded;
      renderTasks();
      return;
    }
    const del = e.target.closest('[data-del]');
    if (del) {
      e.preventDefault();
      const n = del.dataset.del;
      if (confirm('删除导入的资料「' + n + '」？')) {
        api('/api/library/delete', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: n }),
        }).then(() => loadLocal()).catch(err => alert('删除失败：' + err.message));
      }
      return;
    }
    const loc = e.target.closest('.item[data-local]');
    if (loc) { openLocal(loc.dataset.local); return; }
    const item = e.target.closest('.item[data-name]');
    if (item) {
      if (libExpOn) {                       /* 勾选模式：点条目 = 切勾选（不打开详情） */
        const n = item.dataset.name;
        if (libSel.has(n)) libSel.delete(n); else libSel.add(n);
        item.classList.toggle('on', libSel.has(n));
        expBtnText('#lib-export', true, libSel.size);
        return;
      }
      openDetail(item.dataset.name); return;
    }
    const wt = e.target.closest('[data-wtsel]');
    if (wt) {                               /* 平铺模式：命中条目切勾选 */
      const k = wt.dataset.wtsel;
      if (webSel.has(k)) webSel.delete(k); else webSel.add(k);
      wt.classList.toggle('on', webSel.has(k));
      expBtnText('#web-export', true, webSel.size);
      return;
    }
    const cancel = e.target.closest('[data-cancel]');
    if (cancel) {
      const id = cancel.dataset.cancel;
      await api(`/api/tasks/${id}/cancel`, { method: 'POST' }).catch(() => {});
      pollTask(id);
      return;
    }
    if (e.target.id === 'detail-close' || e.target.id === 'detail') {
      $('#detail').classList.add('hidden');
      setDetailMeta('');
    }
  });

  /* ── Agent 面板：入口（左上角图标）/ 刷新 / 提交 / 消费者 / 知识 ─── */
  const _agentBtn = $('#agent-btn');
  if (_agentBtn) _agentBtn.addEventListener('click', () => {
    openSheet('view-agent');
    loadAgent();
  });
  const _agentRefresh = $('#agent-refresh');
  if (_agentRefresh) _agentRefresh.addEventListener('click', refreshAgentAll);
  const _apBtn = $('#agent-autopilot-btn');
  if (_apBtn) _apBtn.addEventListener('click', async () => {
    const _cg0 = (dshGuardStatus && dshGuardStatus.chief_guardian) || null;
    const _chiefOn0 = _cg0 ? _cg0.enabled !== false : true;
    const enable = !(dshGuardOn && _chiefOn0);
    _apBtn.disabled = true;
    try {
      // ★ 开关只改 enabled，不再硬编码 interval：巡检间隔统一在「DSH 配置」里维护。
      const r = await api('/api/dsh/guard', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({enabled: enable})
      });
      dshGuardStatus = r || null;
      dshGuardOn = !!(r && r.enabled);
      const ivMin = Math.max(1, Math.round(Number((r && r.interval) || 600) / 60));
      if (enable) {
        try { await newDshCurrentConversation('Super Agent守护', {silent: true}); }
        catch (ne) { agentLogAction('Super Agent守护会话', '创建失败：' + ne.message, false); }
      }
      agentRenderAutopilot();
      refreshDshLibraries();
      const _cg = (r && r.chief_guardian) || null;
      const _chiefText = _cg
        ? ('；SA 总守护：' + (_cg.online ? '运行中' : (_cg.enabled ? '启动中' : '已停')))
        : '';
      const msg = $('#agent-msg');
      if (msg) msg.textContent = enable
        ? ('Super Agent守护已开启：按 ' + ivMin + ' 分钟周期巡检，DSH 执行；安全提案自动修复，高风险留人工' + _chiefText)
        : ('Super Agent守护已关闭' + _chiefText);
      agentLogAction('Super Agent守护', enable
        ? ('已开启（' + ivMin + ' 分钟巡检 + 安全提案自动修复 + SA总守护）')
        : ('已关闭（含 SA总守护）' + _chiefText), true);
    } catch (e) {
      const msg = $('#agent-msg');
      if (msg) msg.textContent = 'Super Agent守护切换失败：' + e.message;
      agentLogAction('Super Agent守护', '失败：' + e.message, false);
    } finally {
      _apBtn.disabled = false;
    }
  });
  const _v2Prefer = $('#pareto-prefer');
  if (_v2Prefer) _v2Prefer.addEventListener('change', async function () {
    const st = document.querySelector('#v2-auto-status');
    if (st) st.textContent = '偏好已切换；正在刷新预览…';
    try {
      const pa = await api('/api/schedule/pareto?prefer=' + encodeURIComponent(_v2Prefer.value || 'balanced'));
      agentPareto = pa || agentPareto;
      agentRenderV2();
      if (st) st.textContent = '偏好已切换；点“应用最优”才会写入';
    } catch (e) {
      if (st) st.textContent = '偏好已切换；预览刷新失败';
    }
  });
  const _v2Apply = document.querySelector('#v2-auto-apply');
  if (_v2Apply) _v2Apply.addEventListener('click', async function () {
    const st = document.querySelector('#v2-auto-status');
    const m = document.querySelector('#agent-msg');
    const prefer = (_v2Prefer && _v2Prefer.value) || 'balanced';
    _v2Apply.disabled = true;
    if (st) st.textContent = '评估中…';
    if (m) m.textContent = '正在评估 V2 策略（仅点击后执行）…';
    try {
      const r = await api('/api/schedule/v2/auto-apply', {method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({prefer: prefer})});
      if (r.ok) {
        const c = r.chosen || {};
        if (st) st.textContent = '已应用：' + (c.name || '') + ' / ' + (c.template || '');
        if (m) m.textContent = '已写入 V2 策略：' + (c.name || '') +
          '（score ' + String(c.auto_score || 0) + '）' +
          (r.note ? ' · ' + r.note : '');
      } else {
        if (st) st.textContent = '应用失败';
        if (m) m.textContent = '应用失败：' + (r.error || '');
      }
      await loadAgent();
    } catch (e) {
      if (st) st.textContent = '应用失败';
      if (m) m.textContent = '应用失败：' + e.message;
    } finally {
      _v2Apply.disabled = false;
    }
  });
  function bootV2Auto() {
    if (v2AutoBooted) return;
    v2AutoBooted = true;
    setTimeout(function () {
      const sel = document.querySelector('#pareto-prefer');
      if (sel) sel.dispatchEvent(new Event('change'));
    }, 700);
  }
  const _agentNew = $('#agent-new');
  if (_agentNew) _agentNew.addEventListener('click', () => autoAgent('task'));
  const _agentAuto = $('#agent-auto');
  if (_agentAuto) _agentAuto.addEventListener('click', () => autoAgent('full'));
  const _dshPill = $('#pill-dsh');
  if (_dshPill) _dshPill.addEventListener('click', async () => {
    if (dshMode) { toggleDshMode(false, true); return; }
    saveModeView();
    if (dgtfAgentMode) setDgtfAgentMode(false);
    toggleDshMode(true, true);
    const cid = await runningDshConversationId();
    if (cid) resumeDshChat(cid).catch(function () {});
  });
  const _dgtfPill = $('#pill-dgtf-agent');
  if (_dgtfPill) _dgtfPill.addEventListener('click', async () => {
    if (dgtfAgentMode) { setDgtfAgentMode(false); return; }
    saveModeView();
    if (dshMode) toggleDshMode(false, true);
    setDgtfAgentMode(true);
    try {
      const us = await api('/api/super_agent/unified/status');
      const latest = (us && us.latest) || null;
      if (latest && ["running", "queued"].indexOf(String(latest.status || "")) >= 0) {
        if (!(await openRunningUnifiedConversation(latest))) {
          /* 无运行视图可打开时保持当前页面，等发送再切 */
        }
      }
    } catch (_) {}
  });
  const _dshNew = $('#dsh-new-session');
  if (_dshNew) _dshNew.addEventListener('click', () => {
    dshSession = ''; dshCurrent = null;
    dshConversationId = null; dshConversation = null;
    try { localStorage.removeItem(DSH_CONV_KEY); } catch (_) {}
    stopDshConvPoll(); setDshHistoryOpen(false);
    const log = document.querySelector('#runlog-body');
    if (log) log.innerHTML = '<div class="rl-lane rl-boot"><div class="rl-lane-head">DeepSeek Harness Agent · 新会话</div><div class="rl-line"><span class="rl-txt">DSH 会话已重置；Meta-DGTF 会话与当前内容保留。</span></div></div>';
    document.body.classList.add('stage-run'); document.body.classList.remove('stage-empty');
    const rl = document.querySelector('#runlog'); if (rl) rl.classList.remove('hidden');
  });
  document.querySelectorAll('[data-agent-tab]').forEach(function (b) {
    b.addEventListener('click', function () {
      const idx = Number(b.dataset.agentTab || 0);
      document.querySelectorAll('[data-agent-tab]').forEach(function (x) { x.classList.toggle('on', x === b); });
      const secs = document.querySelectorAll('#view-agent .agent-grid .agent-sec');
      secs.forEach(function (s, i) { s.classList.toggle('agent-tab-hidden', i !== idx); });
      if (idx === 7) refreshV2Panel();
      if (idx === 10) agentLoadSafb();
      /* 懒加载补位：该标签页需要的组如果还没被拉过，就补一次。
         agentLoadedScope === null 表示做过全量刷新，什么都不用补。 */
      (function () {
        const ns = agentTabScope(idx);
        const covered = (agentLoadedScope === null) ||
          ns.every(function (g) { return agentLoadedScope.indexOf(g) >= 0; });
        if (!covered) loadAgent(ns);
      })();
    });
  });
  (function () {
    const secs = document.querySelectorAll('#view-agent .agent-grid .agent-sec');
    secs.forEach(function (s, i) { s.classList.toggle('agent-tab-hidden', i !== 0); });
  })();
  const _propFilter = $('#prop-filter');
  if (_propFilter) _propFilter.addEventListener('change', function () {
    propFilter = String(_propFilter.value || 'active');
    propLimit = 20;
    agentRenderProps();
  });
  const _propSearch = $('#prop-search');
  if (_propSearch) {
    let _pt = null;
    _propSearch.addEventListener('input', function () {
      clearTimeout(_pt);
      _pt = setTimeout(function () {
        propQuery = String(_propSearch.value || '');
        propLimit = 20;
        agentRenderProps();
      }, 180);
    });
  }
  const _propBox = $('#agent-proposals');
  if (_propBox) _propBox.addEventListener('click', async (e) => {
    const expand = e.target.closest('[data-prop-expand]');
    if (expand) {
      const id = String(expand.dataset.propExpand || '');
      if (id) {
        propExpanded[id] = !propExpanded[id];
        agentRenderProps();
      }
      return;
    }
    const more = e.target.closest('[data-prop-more]');
    if (more) {
      propLimit += 20;
      agentRenderProps();
      return;
    }
    const openItem = e.target.closest('[data-prop-open]');
    if (openItem && !e.target.closest('button')) {
      const p = (agentProps || []).find(x => x.id === openItem.dataset.propOpen);
      if (p) analyzeProposalInDsh(p, 'open');
      return;
    }
    const rb = e.target.closest('[data-prop-rollback]');
    if (rb) {
      const id = rb.dataset.propRollback;
      if (!window.confirm('回退提案 ' + id + ' 的修复？会执行 git revert。')) return;
      const m = document.querySelector('#agent-msg');
      if (m) m.textContent = '正在回退提案 ' + id + '…';
      try {
        const r = await api('/api/dsh/proposals/' + encodeURIComponent(id) + '/rollback',
          {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
        if (m) m.textContent = '提案 ' + id + '：' + ((r.proposal || {}).status || '已回退');
        loadAgent(); loadGitStatus();
      } catch (err) { if (m) m.textContent = '回退失败：' + err.message; }
      return;
    }
    const ac = e.target.closest('[data-acceptance]');
    if (ac) {
      const prop = (agentProps || []).find(x => x.id === ac.dataset.acceptance);
      if (prop) showAcceptanceInDgtf(prop);
      return;
    }
    const ro = e.target.closest('[data-prop-reopen]');
    if (ro) {
      try {
        await api('/api/dsh/proposals/' + encodeURIComponent(ro.dataset.propReopen) + '/reopen',
          {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
        agentLogAction('重新打开提案', ro.dataset.propReopen, true);
        loadAgent();
      } catch (err) { alert('重新打开失败：' + err.message); agentLogAction('重新打开提案', '失败：' + err.message, false); }
      return;
    }
    const rj = e.target.closest('[data-prop-reject]');
    if (rj) {
      const reason = '用户选择不修复（DSH接管，Agent面板不弹输入框）';
      try {
        await api('/api/dsh/proposals/' + encodeURIComponent(rj.dataset.propReject) + '/resolve',
          {method:'POST',headers:{'Content-Type':'application/json'},
           body: JSON.stringify({action:'reject', reason: reason})});
        agentLogAction('不修复提案', rj.dataset.propReject + ' · ' + String(reason || '').slice(0,80), true);
        loadAgent();
      } catch (err) { alert('关闭提案失败：' + err.message); agentLogAction('不修复提案', '失败：' + err.message, false); }
      return;
    }
    const sup = e.target.closest('[data-prop-superseded]');
    if (sup) {
      if (!confirm('标记为“已另行处理”？原提案会关闭，但保留记录；不会自动修复。')) return;
      try {
        await api('/api/dsh/proposals/' + encodeURIComponent(sup.dataset.propSuperseded) + '/resolve',
          {method:'POST',headers:{'Content-Type':'application/json'},
           body: JSON.stringify({action:'superseded', reason:'用户已另行处理/让AI自定义修复',
                                 conversation_id: dshConversationId || ''})});
        agentLogAction('提案已另行处理', sup.dataset.propSuperseded, true);
        loadAgent();
      } catch (err) { alert('关闭提案失败：' + err.message); agentLogAction('提案已另行处理', '失败：' + err.message, false); }
      return;
    }
    const sp = e.target.closest('[data-prop-split]');
    if (sp) {
      const p = (agentProps || []).find(x => x.id === sp.dataset.propSplit);
      if (p) analyzeProposalInDsh(p, 'split');
      return;
    }
    const pl = e.target.closest('[data-prop-plan]');
    if (pl) {
      const pid = pl.dataset.propPlan;
      try {
        await dshDispatchAction('补充提案方案',
          '请为Meta-DGTF修复提案 ' + pid + ' 补充具体可执行方案（涉及文件、步骤、验证方式），'
          + '并写入提案库；Agent面板不再弹输入框。');
      } catch (err) {
        agentLogAction('补充提案方案', '失败：' + err.message, false);
      }
      return;
    }
    const cf = e.target.closest('[data-prop-confirm]');
    if (cf) {
      const cid = cf.dataset.propConfirm;
      try {
        const r = await api('/api/dsh/proposals/' + encodeURIComponent(cid) + '/confirm',
          {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
        const m0 = document.querySelector('#agent-msg');
        if (m0) m0.textContent = '提案 ' + cid + ' 已确认，等待 DSH 自动修复';
        agentLogAction('确认提案', cid, true);
        loadAgent();
      } catch (err) {
        const m0 = document.querySelector('#agent-msg');
        if (m0) m0.textContent = '确认失败：' + err.message;
        agentLogAction('确认提案', '失败：' + err.message, false);
      }
      return;
    }
    const ok = e.target.closest('[data-prop-approve]');
    const auto = e.target.closest('[data-prop-auto]');
    if (!ok && !auto) return;
    const id = (ok || auto).dataset.propApprove || (ok || auto).dataset.propAuto;
    const mode = ok ? 'user' : 'dsh_auto';
    const _perm = dshPermission();
    if (!_perm) return;
    const prop = (agentProps || []).find(x => x.id === id) || {};
    const title = (prop.task || {}).title || id;
    showAutoDsh('修复提案 · ' + id, [
      {type:'text', text:'提案：' + title},
      {type:'text', text:'方案：' + String(prop.plan || '').slice(0, 800)},
      {type:'text', text:'执行方式：' + (mode === 'dsh_auto' ? 'DSH 自动代理' : '我确认')}
    ], 'running');
    let final = null, errMsg = '';
    try {
      await streamPost('/api/dsh/proposals/' + encodeURIComponent(id) + '/approve/stream',
        {mode: mode, permission: _perm}, function (m) {
          if (!dshCurrent) return;
          if (m.type === 'event' && m.event) dshCurrent.events.push(m.event);
          else if (m.type === 'result') final = m.result;
          else if (m.type === 'error') errMsg = m.error || '审批流失败';
          renderDshView();
        });
      if (!final) throw new Error(errMsg || '没有返回结果');
      const res = final.result || {};
      if (res.gate) dshCurrent.events.push({type:'text', text:'fast_gate：' + (res.gate.ok ? 'PASS' : 'FAIL')});
      if (res.repair) dshCurrent.events.push({type:'text', text:'提交：' + (res.repair.committed ? (res.repair.commit || '已提交') : ('未提交：' + (res.repair.why || res.repair.error || '')))});
      dshCurrent.events.push({type:'text', text:'提案状态：' + ((final.proposal || {}).status || '')});
      dshCurrent.status = ((final.proposal || {}).status === 'applied') ? 'done' : 'error';
      dshCurrent.question = '修复提案 · ' + id + ' · ' + ((final.proposal || {}).status || '');
      renderDshView();
      setRunBtn('send');
      loadAgent(); loadGitStatus();
    } catch (err) {
      if (dshCurrent) {
        dshCurrent.events.push({type:'text', text:'执行失败：' + err.message});
        dshCurrent.status = 'error';
        renderDshView();
      }
    }
  });
  const _ghOpen = $('#gh-open');
  if (_ghOpen) _ghOpen.addEventListener('click', openGithubDesktop);
  const _ghCommit = $('#gh-commit');
  if (_ghCommit) _ghCommit.addEventListener('click', commitGithub);
  const _ghAuto = $('#gh-auto');
  if (_ghAuto) _ghAuto.addEventListener('click', () => autoAgent('proposal'));
  const _dshArtList = $('#agent-dsh-art');
  if (_dshArtList) _dshArtList.addEventListener('click', async (e) => {
    const _as = e.target.closest('[data-art-session]');
    if (_as) {
      e.stopPropagation();
      try { await resumeDshChat(_as.dataset.artSession); } catch (err) { const m = document.querySelector('#agent-msg'); if (m) m.textContent = '打开关联会话失败：' + err.message; }
      return;
    }
    const it = e.target.closest('[data-dsh-art]');
    if (!it) return;
    try { await openDshArtifact(it.dataset.dshArt); }
    catch (err) { const m = document.querySelector('#agent-msg'); if (m) m.textContent = '打开产物失败：' + err.message; }
  });
  const _detailBody = $('#detail-body');
  if (_detailBody) _detailBody.addEventListener('click', async (e) => {
    const f = e.target.closest('[data-dsh-file]');
    if (!f) return;
    await openDshFile(f.dataset.dshFile);
  });
  const _dshList = $('#agent-dsh');
  if (_dshList) _dshList.addEventListener('click', async (e) => {
    const it = e.target.closest('[data-dsh-session]');
    if (!it) return;
    try {
      const r = await api('/api/dsh/sessions/' + encodeURIComponent(it.dataset.dshSession));
      dshSession = r.id || '';
      dshCurrent = { question: r.task || '', session: dshSession,
        events: (r.events || []).concat(r.text ? [{type:'text', text:r.text}] : []),
        status: r.ok ? 'done' : 'error' };
      closeSheet(); toggleDshMode(true); renderDshView();
    } catch (err) { const m = document.querySelector('#agent-msg'); if (m) m.textContent = '回溯失败：' + err.message; }
  });
  const _agentRun = $('#agent-run');
  if (_agentRun) _agentRun.addEventListener('click', () => autoAgent('consumer'));
  const _agentKnowledge = $('#agent-knowledge-btn');
  if (_agentKnowledge) _agentKnowledge.addEventListener('click', () => refreshAgentKnowledge('refresh'));
  const _agentKnSearch = $('#agent-kn-search');
  if (_agentKnSearch) _agentKnSearch.addEventListener('click', () => refreshAgentKnowledge('query'));
  const _agentKnDedupe = $('#agent-kn-dedupe');
  if (_agentKnDedupe) _agentKnDedupe.addEventListener('click', dedupeAgentKnowledge);
  const _agentKnQ = $('#agent-kn-q');
  if (_agentKnQ) _agentKnQ.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); refreshAgentKnowledge('query'); }
  });
  const _agentTitle = $('#agent-title');
  if (_agentTitle) _agentTitle.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); submitAgentTask(); }
  });

  /* ── 运行日志诊断：入口 / 刷新 / 复制 / 下载 / 关闭（全部 addEventListener，CSP 友好）── */
  const _diagRefresh = $('#diag-refresh');
  if (_diagRefresh) _diagRefresh.addEventListener('click', loadDiag);
  const _diagCopy = $('#diag-copy');
  if (_diagCopy) _diagCopy.addEventListener('click', copyDiag);
  const _diagDownload = $('#diag-download');
  if (_diagDownload) _diagDownload.addEventListener('click', downloadDiag);
  const _diagClose = $('#diag-close');
  if (_diagClose) _diagClose.addEventListener('click', closeDiag);
  const _diagX = $('#diag-x');
  if (_diagX) _diagX.addEventListener('click', closeDiag);
  const _diagSel = $('#diag-name');
  if (_diagSel) _diagSel.addEventListener('change', loadDiag);
  const _diagOverlay = $('#diag-overlay');
  if (_diagOverlay) _diagOverlay.addEventListener('click', function (e) {
    if (e.target === _diagOverlay) closeDiag();
  });

  initDshAgent();

  // ★ 深链：?panel=view-agent 可直接打开面板（便于截图/联调）。
  try {
    const _panel = new URLSearchParams(location.search).get('panel');
    if (_panel) { openSheet(_panel); if (_panel === 'view-agent') { loadAgent(); } }
    const _advg = new URLSearchParams(location.search).get('advgroup');
    if (_advg) setTimeout(function () { try { openAdvGroup(_advg); } catch (_) {} }, 900);
    const _tab = new URLSearchParams(location.search).get('tab');
    if (_tab !== null) { const _tb = document.querySelector('[data-agent-tab="' + _tab + '"]'); if (_tb) _tb.click(); }
    const _svUrl = new URLSearchParams(location.search);
    if (_svUrl.get('sa_viz')) {
      setTimeout(function () {
        try {
          openSheet('sa-viz');
          const _vt = _svUrl.get('viz_tab');
          if (_vt) switchSaVizTab(_vt);
        } catch (_) {}
      }, 900);
    }
    if (new URLSearchParams(location.search).get('dsh') === '1') toggleDshMode(true);
    const _dc = new URLSearchParams(location.search).get('dsh_conv');
    if (_dc) {
      toggleDshMode(true);
      dshConversationId = _dc;
      try { localStorage.setItem(DSH_CONV_KEY, _dc); } catch (_) {}
      loadDshConversation();
      startDshConvPoll();
    }
    if (new URLSearchParams(location.search).get('drawer') === '1') openDrawer();
    const _dt = new URLSearchParams(location.search).get('dsh_task');
    if (_dt) { toggleDshMode(true); const _ta = document.querySelector('#question');
      if (_ta) _ta.value = ''; setTimeout(() => startDshCurrentRun(_dt), 500); }
  } catch (_) { /* 忽略 */ }

  // 键盘优先：⌘/Ctrl+Enter 提交 · / 聚焦搜索 · Esc 关闭浮层
  document.addEventListener('keydown', e => {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      const _tg = (e.target && e.target.id === 'question');
      if (_tg) return;              /* 输入框内 Ctrl/Cmd+Enter = 换行 */
      e.preventDefault(); startRun(); return;
    }
    const tag = (e.target.tagName || '');
    if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(tag)) {
      e.preventDefault();
      $('#lib-q').focus();          // 产物库常驻可见，不用再切标签
      return;
    }
    if (e.key === 'Escape') {
      const _shotOv = document.getElementById('shot-overlay');
      if (_shotOv) { _shotClose(); return; }
      /* ★ 一次只关**最上层那一个还开着的**（按层级从上到下试），不要一口气全关。
         顺序：下拉菜单 → 详情浮层 → 搜索浮层 → 全屏面板 → 抽屉。 */
      if (document.querySelector('.dd-menu.show')) { closeDDs(); return; }
      const _det = $('#detail');
      if (_det && !_det.classList.contains('hidden')) {
        _det.classList.add('hidden'); return;
      }
      const _dgo = $('#diag-overlay');
      if (_dgo && !_dgo.classList.contains('hidden')) { closeDiag(); return; }
      const _sov = $('#search-overlay');
      if (_sov && !_sov.classList.contains('hidden')) { closeSearch(); return; }
      const _aov = $('#agent-overlay');
      if (_aov && !_aov.classList.contains('hidden')) { closeAgentDialog(); return; }
      const _dov = $('#dsh-overlay');
      if (_dov && !_dov.classList.contains('hidden')) { closeDshAgent(); return; }
      const _sh = $('#sheet');
      if (_sh && !_sh.classList.contains('hidden')) { closeSheet(); return; }
      closeDrawer();
      return;
    }
  });
  window.addEventListener('resize', centerHomeHero);
  requestAnimationFrame(centerHomeHero);
  setTimeout(resumeLastAutoJobNotice, 1200);
  window.addEventListener('load', centerHomeHero);
  // P2：未捕获请求错误统一落到面板短提示，避免只在控制台报错。
  window.addEventListener('unhandledrejection', function (ev) {
    try {
      var m = (ev && ev.reason && (ev.reason.message || ev.reason)) || '请求失败';
      advToast(String(m).slice(0, 160), 'error');
    } catch (e) { /* 面板未就绪时忽略 */ }
  });
}

let __dgtfLoadedVersion = '';

async function checkAppVersion(silent) {
  const btn = document.getElementById('btn-new-version');
  const hint = document.getElementById('app-version-hint');
  if (!btn) return null;
  try {
    const r = await api('/api/app/version');
    if (!r || !r.ok) return null;
    // 总守护自动进入新版本后：检测到服务端 current 已变化，自动刷新一次页面。
    if (!__dgtfLoadedVersion && r.current) __dgtfLoadedVersion = r.current;
    if (r.current && __dgtfLoadedVersion
        && r.current !== __dgtfLoadedVersion) {
      try {
        localStorage.removeItem('dgtf_version_ack');
        if (r.build_stamp) {
          sessionStorage.setItem('dgtf_auto_reload_stamp', r.build_stamp);
        }
      } catch (_) {}
      location.reload();
      return null;
    }
    // 仅前端缓存变化：同一 build_stamp 自动刷新一次，之后隐藏提示，避免循环。
    if (r.available && r.frontend_changed && !r.backend_changed
        && r.current && __dgtfLoadedVersion === r.current
        && r.build_stamp) {
      let _seen = '';
      try {
        _seen = sessionStorage.getItem('dgtf_auto_reload_stamp') || '';
      } catch (_) {}
      if (_seen !== r.build_stamp) {
        try {
          sessionStorage.setItem('dgtf_auto_reload_stamp', r.build_stamp);
        } catch (_) {}
        location.reload();
        return null;
      }
      btn.hidden = true;
      btn.classList.remove('has-new');
      if (hint) { hint.hidden = true; hint.textContent = ''; }
      return null;
    }
    try {
      const _ack = localStorage.getItem('dgtf_version_ack') || '';
      if (r.available && r.build_stamp && _ack === r.build_stamp) r.available = false;
    } catch (_) { /* localStorage 不可用时仍按后端判断 */ }
    if (r.available) {
      btn.hidden = false;
      btn.classList.add('has-new');
      btn.textContent = '进入新版本';
      const _kind = r.backend_changed ? '含后端改动，点击后自动重启服务再载入' : '仅前端缓存变化，点击后直接载入';
      const _tip = '发现新版本 ' + (r.latest || '') + '：' + _kind;
      btn.setAttribute('aria-label', _tip);
      btn.setAttribute('data-tip', _tip);
      if (hint) { hint.hidden = true; hint.textContent = ''; }
      btn.setAttribute('data-latest', r.latest || '');
      btn.setAttribute('data-url', r.url || '/');
      btn.setAttribute('data-backend', r.backend_changed ? '1' : '0');
      btn.setAttribute('data-build', r.build_stamp || '');
      if (!silent) alert('发现新版本 ' + r.latest + '，点击「进入新版本」载入。');
    } else {
      btn.hidden = true;
      btn.classList.remove('has-new');
      btn.textContent = '进入新版本';
      const _tip = '已是最新版本：' + (r.current || '');
      btn.setAttribute('aria-label', _tip);
      btn.setAttribute('data-tip', _tip);
      if (hint) { hint.hidden = true; hint.textContent = ''; }
      btn.setAttribute('data-latest', '');
      btn.setAttribute('data-url', r.url || '/');
      btn.setAttribute('data-backend', '0');
      btn.setAttribute('data-build', r.build_stamp || '');
      if (!silent) alert('已是最新版本：' + (r.current || ''));
    }
    return r;
  } catch (_) { return null; }
}

async function enterNewVersion() {
  const btn = document.getElementById('btn-new-version');
  if (!btn) return;
  // 使用上次版本检查缓存的可用版本；不要在这里重新检查并隐藏按钮，
  // 否则点击瞬间 checkAppVersion 可能把按钮设为 hidden，用户会看到入口消失。
  let latest = btn.getAttribute('data-latest') || '';
  let url = btn.getAttribute('data-url') || '/';
  let needRestart = btn.getAttribute('data-backend') === '1';
  if (!latest) {
    const r = await checkAppVersion(true);
    if (!r || !r.available) {
      alert('已是最新版本' + (r && r.current ? '：' + r.current : ''));
      return;
    }
    latest = r.latest || '';
    url = r.url || '/';
    needRestart = !!r.backend_changed;
  }
  const _msg = needRestart
    ? '发现新版本 ' + latest + '（含后端改动），载入并重启服务？'
    : '发现新前端缓存，载入新页面？';
  if (!confirm(_msg)) return;
  btn.hidden = false;
  btn.disabled = true;
  btn.textContent = '正在进入新版本…';
  let restarted = false;
  if (needRestart) {
    try {
      const q = await api('/api/app/restart', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}'
      });
      if (q && q.busy) {
        btn.disabled = false;
        btn.textContent = '进入新版本';
        alert('有 ' + (q.active || 0) + ' 个任务运行中，暂不重启；请等任务结束或取消后再试。');
        return;
      }
      restarted = !!(q && q.ok);
    } catch (_) { restarted = false; }
    alert(restarted ? '服务重启中，稍后自动载入新版本…' : '服务重启请求失败，仅载入新缓存页面。');
  } else {
    alert('载入新缓存页面…');
  }
  window.__skipShutdown = true;
  try { localStorage.setItem('dgtf_version_ack', btn.getAttribute('data-build') || ''); } catch (_) {}
  if (!restarted) {
    setTimeout(function () { location.replace(url || '/'); }, 300);
    return;
  }
  btn.textContent = '等待服务恢复…';
  await waitForAppRestart(url || '/');
}

async function waitForAppRestart(url) {
  const btn = document.getElementById('btn-new-version');
  const deadline = Date.now() + 90000;
  while (Date.now() < deadline) {
    try {
      const r = await fetch('/api/health', { cache: 'no-store' });
      if (r && r.ok) { location.replace(url || '/'); return; }
    } catch (_) { /* 服务重启中 */ }
    await new Promise(function (res) { setTimeout(res, 800); });
  }
  if (btn) { btn.disabled = false; btn.textContent = '进入新版本'; }
  alert('服务重启超时，请稍后手动刷新页面。');
}

document.addEventListener('DOMContentLoaded', function () {
  const btn = document.getElementById('btn-new-version');
  if (btn) btn.addEventListener('click', enterNewVersion);
  setTimeout(function () { checkAppVersion(true); }, 1600);
  setInterval(function () {
    try { checkAppVersion(true); } catch (_) { /* 版本轮询失败忽略 */ }
  }, 30000);
});

document.addEventListener('click', async function (e) {
  const b = e.target && e.target.closest ? e.target.closest('.readout-refresh') : null;
  if (!b) return;
  b.disabled = true;
  try { await loadLatestReadout(); } finally { b.disabled = false; }
});


let _signoffData = { pending: [], signed: [], final_acceptance: {} };
let _signoffView = 'pending';
let _signoffSelected = '';
let _signoffSignedSelected = '';
let _signoffSearch = '';
let _signoffLabelFilter = 'all';

function _sid(x) { return String(x || '').replace(/'/g, ''); }
function _sigEsc(x) { return esc(String(x || '')); }
function _sigAuto(x) {
  const v = (x && x.external_validation) || {};
  if (!v || !v.status) return '未记录';
  return String(v.status) + ' / ' + String(v.authority || '-') + ' / human_required=' + String(v.human_signoff_required);
}

function _sigItemsHtml(x) {
  const items = (x && x.items) || [];
  if (!items.length) return '';
  let h = '<div class="signoff-auto"><h4>逐题问题与答案摘要</h4>';
  items.forEach(function (it, i) {
    h += '<div style="border-top:1px solid rgba(255,255,255,.10);padding:8px 0">'
      + '<p><b>Q' + (i + 1) + '：</b>' + _sigEsc(it.question || '') + '</p>'
      + '<p><b>答案摘要：</b>' + _sigEsc(it.answer_excerpt || '（空）') + '</p>'
      + '<p class="signoff-hint">参考答案：' + _sigEsc(it.reference || '-')
      + '　严格通过：' + _sigEsc(String(it.strict_pass))
      + (it.source_url ? ('　来源：<a href="' + _sigEsc(it.source_url) + '" target="_blank" rel="noopener">' + _sigEsc(it.source_url) + '</a>') : '') + '</p></div>';
  });
  return h + '</div>';
}

function _sigAutoHtml(x) {
  const mods = (x && x.external_validation_modules) || null;
  if (mods) {
    const r = mods.rules || {};
    const a = mods.ai || {};
    const b = mods.benchmark || {};
    let h = '<div class="signoff-auto"><h4>外部验证综合详情</h4>'
      + (function(){const g=((x.external_validation||{}).guardian||{});const se=g.self_eval||{};return g.status ? ('<p><b>DSH Agent 总验证</b>：' + _sigEsc(g.status) + '　自评：' + _sigEsc(se.label||'-') + (se.reason ? ('　' + _sigEsc(se.reason)) : '') + (g.reason ? ('　评语：' + _sigEsc(g.reason)) : '') + '</p>') : '';})()
      + '<p><b>规则</b>：' + _sigEsc(r.status || '未记录') + '　权威：' + _sigEsc(r.authority || '-')
      + '　需人类签署：' + _sigEsc(String(r.human_signoff_required)) + '</p>'
      + '<p><b>AI 双评</b>：' + _sigEsc(a.status || '未记录') + '　权威：' + _sigEsc(a.authority || '-')
      + '　DSH：' + _sigEsc((((a.ai || {}).dsh) || {}).label || (((a.ai || {}).dsh) || '-')) + '　Qwen：' + _sigEsc((((a.ai || {}).qwen) || {}).label || (((a.ai || {}).qwen) || '-')) + '</p>'
      + '<p><b>外部基准</b>：' + _sigEsc(b.status || '未记录') + '　结论：' + _sigEsc(b.verdict || '-')
      + '　来源：' + _sigEsc(b.source || '-') + '</p>'
      + (function(){const bb=((x.external_validation||{}).benchmark)||{};return bb.name?('<p><b>基准汇总</b>：'+_sigEsc(String(bb.name))+'　题数：'+_sigEsc(String(bb.n))+'　参考答案存在：'+_sigEsc(String(bb.pass))+'　严格通过：'+_sigEsc(String(bb.strict_pass))+'</p>'):'';})();
    if (r.note) h += '<p class="signoff-hint">' + _sigEsc(r.note) + '</p>';
    if (a.note) h += '<p class="signoff-hint">AI：' + _sigEsc(a.note) + '</p>';
    if (b.note) h += '<p class="signoff-hint">基准：' + _sigEsc(b.note) + '</p>';
    h += '<p><b>综合评语</b>：' + _sigEsc(_sigOverallComment(x)) + '</p>';
    return h + '</div>';
  }
  const v = (x && x.external_validation) || {};
  if (!v || !v.status) return '<p class="signoff-hint">自动验证：未记录</p>';
  const d = v.deterministic || {};
  const ai = v.ai || {};
  let h = '<div class="signoff-auto"><h4>自动验证详情</h4>'
    + '<p>状态：<b>' + _sigEsc(v.status) + '</b>　权威：' + _sigEsc(v.authority || '-')
    + '　需人类签署：' + _sigEsc(String(v.human_signoff_required)) + '</p>'
    + '<p>答案存在：' + _sigEsc(String(d.answer_present))
    + '　答案字数：' + _sigEsc(d.answer_chars)
    + '　证据数：' + _sigEsc(d.evidence_n)
    + '　已声明不确定性：' + _sigEsc(String(d.uncertainty_declared)) + '</p>';
  if (ai.dsh || ai.qwen) {
    h += '<p>AI 双评：DSH=' + _sigEsc(ai.dsh || '-') + '　Qwen=' + _sigEsc(ai.qwen || '-') + '</p>';
  }
  if (v.note) h += '<p class="signoff-hint">' + _sigEsc(v.note) + '</p>';
  h += '<p><b>综合评语</b>：' + _sigEsc(_sigOverallComment(x)) + '</p>';
  return h + '</div>';
}

function _sigOverallComment(x) {
  const mods = (x && x.external_validation_modules) || {};
  const r = mods.rules || {};
  const a = mods.ai || {};
  const b = mods.benchmark || {};
  const label = String((x && x.label) || '');
  let c = '针对问题「' + String((x && x.question) || '').slice(0, 50) + '」，'
    + '答案摘要「' + String((x && x.answer_excerpt) || '（空）').slice(0, 50) + '」。'
    + '规则=' + String(r.status || '未记录')
    + '；AI=' + String(a.status || '未记录')
    + '；基准=' + String(b.status || '未记录');
  if (label) c += '；人类签署=' + label;
  if (label === 'solved') return c + '。人类已签署为解决，作为最终权威。';
  if (label === 'partial') return c + '。人类签署为部分解决，仍需补充。';
  if (label === 'unsolved') return c + '。人类签署为未解决，需要继续优化。';
  if (label === 'rejected') return c + '。人类拒绝该产物。';
  return c + '。尚未人类签署；自动结果不是外部真值。';
}

function backSignoff() { _signoffView = 'home'; _signoffSelected = ''; _signoffSignedSelected = ''; renderSignoff(); }
function openSignoffLib(kind) { _signoffView = (kind === 'signed') ? 'signed' : 'pending'; _signoffSelected = ''; _signoffSignedSelected = ''; renderSignoff(); }
function selectSignoff(id) {
  const rid = String(id || '');
  const row = (_signoffData.pending || []).find(function (x) { return String(x.run_id || '') === rid; });
  const det = document.querySelector('#detail');
  if (!det || !row) return;
  _signoffSelected = rid;
  const title = document.querySelector('#detail-title');
  if (title) title.textContent = '待签署 · ' + rid + ' · ' + String(row.question || '');
  const body = document.querySelector('#detail-body');
  if (body) body.innerHTML = '<h3>待签署产物</h3>'
    + '<p>问题：' + _sigEsc(row.question || '') + '</p>'
    + '<p>答案摘要：' + _sigEsc(row.answer_excerpt || '（空）') + '</p>'
    + _sigAnswerHtml(row)
    + _sigHierarchyHtml(row)
    + _sigAutoHtml(row)
    + _sigItemsHtml(row)
    + '<p><label>签署人 <input id="signoff-reviewer-page" placeholder="姓名/标识"></label></p>'
    + '<p><label>签署密码 <input id="signoff-password-page" type="password" placeholder="首次签署将创建人类私钥"></label></p>'
    + '<p><label>结论 <select id="signoff-label-page">'
    + '<option value="solved">solved</option><option value="partial">partial</option>'
    + '<option value="unsolved">unsolved</option><option value="rejected">rejected</option>'
    + '</select></label></p>'
    + '<p><label>备注 <textarea id="signoff-comment-page" rows="3" placeholder="可选"></textarea></label></p>'
    + '<p><button data-sig-action="submit-page">确认签署（人类最高权威）</button>'
    + ' <button data-sig-action="hw-register">注册硬件密钥</button>'
    + ' <button data-sig-action="hw-verify">验证硬件密钥</button></p>'
    + '<p id="signoff-hw-status" class="signoff-hint"></p>'
    + '<p id="signoff-msg-page" class="signoff-hint"></p>';
  det.classList.remove('hidden');
  renderSignoff();
}

const _hwTokens = {};

function _b64uToBuf(s) {
  s = String(s || '');
  const pad = '='.repeat((4 - s.length % 4) % 4);
  const b = atob((s + pad).replace(/-/g, '+').replace(/_/g, '/'));
  const u = new Uint8Array(b.length);
  for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
  return u.buffer;
}
function _bufToB64u(buf) {
  const b = new Uint8Array(buf || []);
  let s = '';
  for (let i = 0; i < b.length; i++) s += String.fromCharCode(b[i]);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function _webauthnPublicKey(pk) {
  const src = pk || {};
  const o = { challenge: _b64uToBuf(src.challenge) };
  if (src.rp) o.rp = { id: src.rp.id, name: src.rp.name || 'DGTF' };
  if (src.user) o.user = { id: _b64uToBuf(src.user.id), name: src.user.name,
                           displayName: src.user.display_name || src.user.name };
  if (src.pub_key_cred_params) o.pubKeyCredParams = src.pub_key_cred_params;
  if (src.timeout != null) o.timeout = src.timeout;
  if (src.exclude_credentials) o.excludeCredentials = src.exclude_credentials.map(c => ({ type: 'public-key', id: _b64uToBuf(c.id) }));
  if (src.allow_credentials) o.allowCredentials = src.allow_credentials.map(c => ({ type: 'public-key', id: _b64uToBuf(c.id) }));
  if (src.rp_id) o.rpId = src.rp_id;
  if (src.user_verification) o.userVerification = src.user_verification;
  if (src.authenticator_selection) {
    const a = src.authenticator_selection;
    o.authenticatorSelection = { residentKey: a.resident_key, requireResidentKey: a.require_resident_key,
                                 userVerification: a.user_verification };
    if (a.authenticator_attachment) o.authenticatorSelection.authenticatorAttachment = a.authenticator_attachment;
  }
  if (src.attestation) o.attestation = src.attestation;
  return o;
}
function _webauthnCredential(cred, attestation) {
  const r = cred.response || {};
  const out = { id: cred.id, rawId: _bufToB64u(cred.rawId), type: cred.type,
                clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {} };
  if (attestation) {
    out.response = { clientDataJSON: _bufToB64u(r.clientDataJSON),
                     attestationObject: _bufToB64u(r.attestationObject),
                     transports: r.getTransports ? r.getTransports() : [] };
  } else {
    out.response = { clientDataJSON: _bufToB64u(r.clientDataJSON),
                     authenticatorData: _bufToB64u(r.authenticatorData),
                     signature: _bufToB64u(r.signature),
                     userHandle: r.userHandle ? _bufToB64u(r.userHandle) : null };
  }
  return out;
}
async function _hwReviewer() {
  let r = (document.querySelector('#signoff-reviewer-page') || {}).value || '';
  if (!r) r = prompt('签署人') || '';
  return r.trim();
}
async function registerHardware() {
  const status = document.querySelector('#signoff-hw-status');
  try {
    const reviewer = await _hwReviewer();
    if (!reviewer) throw new Error('先填写签署人');
    const b = await api('/api/webauthn/register/begin', { method: 'POST', body: JSON.stringify({ reviewer }) });
    if (!b || !b.ok) throw new Error((b && b.error) || 'begin failed');
    const cred = await navigator.credentials.create({ publicKey: _webauthnPublicKey(b.options.public_key) });
    const c = await api('/api/webauthn/register/complete', { method: 'POST',
      body: JSON.stringify({ reviewer, response: _webauthnCredential(cred, true) }) });
    if (!c || !c.ok) throw new Error((c && c.error) || 'register failed');
    if (status) status.textContent = '硬件密钥已注册：' + reviewer;
  } catch (e) {
    if (status) status.textContent = '注册失败：' + (e && e.message || e);
  }
}
async function verifyHardware() {
  const status = document.querySelector('#signoff-hw-status');
  try {
    const reviewer = await _hwReviewer();
    if (!reviewer) throw new Error('先填写签署人');
    const b = await api('/api/webauthn/auth/begin', { method: 'POST', body: JSON.stringify({ reviewer }) });
    if (!b || !b.ok) throw new Error((b && b.error) || 'begin failed');
    const cred = await navigator.credentials.get({ publicKey: _webauthnPublicKey(b.options.public_key) });
    const c = await api('/api/webauthn/auth/complete', { method: 'POST',
      body: JSON.stringify({ reviewer, response: _webauthnCredential(cred, false) }) });
    if (!c || !c.ok) throw new Error((c && c.error) || 'verify failed');
    _hwTokens[reviewer] = c.hardware_token;
    if (status) status.textContent = '硬件密钥验证通过：' + reviewer;
  } catch (e) {
    if (status) status.textContent = '验证失败：' + (e && e.message || e);
  }
}
function _umMsg(t) {
  const m = document.querySelector('#users-msg');
  if (m) m.textContent = t || '';
}
async function showUsers() {
  const body = document.querySelector('#detail-body');
  const det = document.querySelector('#detail');
  const title = document.querySelector('#detail-title');
  try {
    const d = await api('/api/users');
    if (!d || !d.ok) throw new Error((d && d.error) || 'load failed');
    if (title) title.textContent = '用户管理';
    if (body) {
      let h = '<div class="um-panel">';
      h += '<div class="um-enforce"><span>reviewer 强制注册：<b>' + (d.enforce ? '开' : '关') + '</b></span>'
        + '<button data-sig-action="user-enforce" data-enforce="' + (d.enforce ? '0' : '1') + '">'
        + (d.enforce ? '关闭 enforce' : '开启 enforce') + '</button></div>';
      h += '<div class="um-add"><input id="um-new-id" placeholder="用户 id">'
        + '<input id="um-new-display" placeholder="显示名">'
        + '<input id="um-new-roles" placeholder="角色，如 reviewer,admin" value="reviewer">'
        + '<button data-sig-action="user-add-submit">添加用户</button></div>';
      h += '<div id="users-msg" class="signoff-hint"></div>';
      for (const u of (d.users || [])) {
        const uid = _sigEsc(String(u.id || ''));
        const active = !!u.active;
        h += '<div class="um-user" data-user-id="' + uid + '">'
          + '<div class="um-main"><b>' + uid + '</b> <span>' + _sigEsc(u.display || '') + '</span> '
          + '<span class="um-state ' + (active ? 'on' : 'off') + '">' + (active ? 'active' : 'disabled') + '</span></div>'
          + '<div class="um-roles"><input class="um-role-input" value="' + _sigEsc((u.roles || []).join(',')) + '">'
          + '<button data-sig-action="user-save-roles" data-user-id="' + uid + '">保存角色</button>'
          + '<button data-sig-action="user-toggle-active" data-user-id="' + uid + '" data-active="' + (active ? '0' : '1') + '">'
          + (active ? '停用' : '启用') + '</button>'
          + '<button class="danger" data-sig-action="user-delete" data-user-id="' + uid + '">删除</button></div>'
          + '</div>';
      }
      h += '</div>';
      body.innerHTML = h;
    }
    if (det) det.classList.remove('hidden');
  } catch (e) {
    if (body) body.textContent = '加载失败：' + (e && e.message || e);
    if (det) det.classList.remove('hidden');
  }
}
async function addLocalUserFromForm() {
  const id = (document.querySelector('#um-new-id') || {}).value || '';
  const display = (document.querySelector('#um-new-display') || {}).value || '';
  const roles = (document.querySelector('#um-new-roles') || {}).value || 'reviewer';
  if (!String(id).trim()) { _umMsg('请填写用户 id'); return; }
  const r = await api('/api/users/add', { method: 'POST', body: JSON.stringify({
    id: String(id).trim(), display: String(display).trim(),
    roles: String(roles).split(',').map(s => s.trim()).filter(Boolean) }) });
  if (!r || !r.ok) { _umMsg('添加失败：' + ((r && r.error) || 'unknown')); return; }
  await showUsers();
}
async function userToggleActive(id, active) {
  const r = await api('/api/users/update', { method: 'POST', body: JSON.stringify({ id: id, active: !!active }) });
  if (!r || !r.ok) { _umMsg('操作失败：' + ((r && r.error) || 'unknown')); return; }
  await showUsers();
}
async function userSaveRoles(id, el) {
  const row = el && el.closest ? el.closest('.um-user') : null;
  const inp = row ? row.querySelector('.um-role-input') : null;
  const roles = String((inp && inp.value) || '').split(',').map(s => s.trim()).filter(Boolean);
  const r = await api('/api/users/update', { method: 'POST', body: JSON.stringify({ id: id, roles: roles }) });
  if (!r || !r.ok) { _umMsg('保存失败：' + ((r && r.error) || 'unknown')); return; }
  await showUsers();
}
async function userDelete(id) {
  if (!confirm('删除用户 ' + id + '？')) return;
  const r = await api('/api/users/delete', { method: 'POST', body: JSON.stringify({ id: id }) });
  if (!r || !r.ok) { _umMsg('删除失败：' + ((r && r.error) || 'unknown')); return; }
  await showUsers();
}
async function userToggleEnforce(next) {
  const r = await api('/api/users/enforce', { method: 'POST', body: JSON.stringify({ enforce: !!next }) });
  if (!r || !r.ok) { _umMsg('切换失败：' + ((r && r.error) || 'unknown')); return; }
  await showUsers();
}
async function submitSignoffPage() {
  const msg = document.querySelector('#signoff-msg-page');
  if (!_signoffSelected) { if (msg) msg.textContent = '没有选中的待签署请求'; return; }
  const reviewer = (document.querySelector('#signoff-reviewer-page') || {}).value || '';
  const password = (document.querySelector('#signoff-password-page') || {}).value || '';
  const label = (document.querySelector('#signoff-label-page') || {}).value || '';
  const comment = (document.querySelector('#signoff-comment-page') || {}).value || '';
  if (!reviewer.trim()) { if (msg) msg.textContent = '请填写签署人'; return; }
  try {
    const j = await api('/api/signoff/sign', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: _signoffSelected, reviewer: reviewer, password: password, label: label, comment: comment, hardware_token: (_hwTokens[reviewer] || '') }) });
    if (!j || !j.ok) throw new Error((j && j.error) || '签署失败');
    const det = document.querySelector('#detail');
    if (det) det.classList.add('hidden');
    _signoffSelected = ''; _signoffView = 'pending';
    await loadSignoff();
  } catch (e) {
    if (msg) msg.textContent = '签署失败：' + String(e && e.message || e);
  }
}
function selectSigned(id) {
  const rid = String(id || '');
  const row = (_signoffData.signed || []).find(function (x) { return String(x.run_id || '') === rid; });
  const det = document.querySelector('#detail');
  if (!det || !row) return;
  _signoffSignedSelected = rid;
  const title = document.querySelector('#detail-title');
  if (title) title.textContent = '已签署 · ' + rid + ' · ' + String(row.question || '');
  const body = document.querySelector('#detail-body');
  const auto = _sigAutoHtml(row);
  const traceHtml = row.artifact_trace ? ('<div class="signoff-auto"><h4>产物追溯</h4>'
    + '<p>run_id：' + _sigEsc(row.artifact_trace.run_id || row.run_id || '') + '</p>'
    + '<p>md sha256：' + _sigEsc(row.artifact_trace.md_sha256 || '-') + '</p>'
    + '<p>packed sha256：' + _sigEsc(row.artifact_trace.packed_sha256 || '-') + '</p>'
    + '<p>record_hash：' + _sigEsc(row.record_hash || '-') + '</p>'
    + '<p>prev_hash：' + _sigEsc(row.prev_hash || '-') + '</p>'
    + '<p>answer_sha：' + _sigEsc(row.answer_sha || '-') + '</p>'
    + '<p>签名：' + _sigEsc((row.signature || {}).alg || '未签名')
    + ' / ' + _sigEsc((row.signature || {}).key_id || '-') + '</p>'
    + '<p>签名类型：' + ((row.signature || {}).alg === 'ed25519-human' ? 'human-signed' : 'app-signed（旧本机签名）') + '</p></div>') : '';
  const sigHtml = '<div class="signoff-auto"><h4>签名与账本验证</h4>'
    + '<p>签名：' + _sigEsc((row.signature || {}).alg || '未签名') + '　key_id：' + _sigEsc((row.signature || {}).key_id || '-')
    + '　签名类型：' + (((row.signature || {}).alg === 'ed25519-human') ? 'human-signed' : 'app-signed（旧本机签名）') + '</p>'
    + '<p>record_hash：' + _sigEsc(row.record_hash || '-') + '</p>'
    + '<p>prev_hash：' + _sigEsc(row.prev_hash || '-') + '</p>'
    + '<p>answer_sha：' + _sigEsc(row.answer_sha || '-') + '</p></div>';
  const tsHtml = (row.trusted_timestamp && row.trusted_timestamp.provider) ? ('<div class="signoff-auto"><h4>可信时间戳</h4>'
    + '<p>状态：' + _sigEsc(row.trusted_timestamp.status || '-') + '　provider：' + _sigEsc(row.trusted_timestamp.provider || '-') + '</p>'
    + '<p>时间：' + _sigEsc(row.trusted_timestamp.timestamp_utc || '-') + '</p>'
    + '<p class="signoff-hint">' + _sigEsc(row.trusted_timestamp.note || '') + '</p></div>') : '';
  if (body) body.innerHTML = '<h3>已签署产物</h3>'
    + '<p>run_id：' + _sigEsc(row.run_id || '') + '</p>'
    + '<p>问题：' + _sigEsc(row.question || '') + '</p>'
    + '<p>答案摘要：' + _sigEsc(row.answer_excerpt || '（空）') + '</p>'
    + _sigAnswerHtml(row)
    + _sigHierarchyHtml(row)
    + _sigHistoricalHint(row)
    + auto
    + _sigItemsHtml(row)
    + '<div class="signoff-auto"><h4>综合评语</h4><p>' + _sigEsc(_sigOverallComment(row)) + '</p></div>'
    + traceHtml
    + sigHtml
    + _sigHumanEffectiveHtml(row)
    + tsHtml
    + '<p>人类结论：<b>' + _sigEsc(row.label || '') + '</b></p>'
    + '<p>签署人：' + _sigEsc(row.reviewer || '') + '　时间：' + _sigEsc(row.signed_at || '') + '</p>'
    + '<p>备注：' + _sigEsc(row.comment || '无') + '</p>'
    + '<p>权威：human_signoff（最高）</p>';
  det.classList.remove('hidden');
  renderSignoff();
}

function _sigHistoricalHint(x) {
  const a = (x && x.annotation) || {};
  if (a.note) return '<p class="signoff-hint">历史注解：' + _sigEsc(String(a.note)) + '</p>';
  if (x && !x.answer_hierarchy) return '<p class="signoff-hint">历史记录：未包含分层答案/新字段；签名不可改写，仅只读展示。</p>';
  return '';
}

function _sigFinalAcceptanceHtml(f) {
  if (!f || !f.schema) return '';
  const gate = f.gate || {};
  const pkg = f.package || {};
  return '<div class="signoff-auto" style="border:1px solid #6a5acd;margin-bottom:10px">'
    + '<h4>最终验收包 · ' + _sigEsc(String(f.status || '-')) + '</h4>'
    + '<p>门禁：' + _sigEsc(String(gate.pass || '-')) + '/' + _sigEsc(String(gate.fail || '-'))
    + '　待签：' + _sigEsc(String((f.pending || []).length))
    + '　已签：' + _sigEsc(String(f.signed_n || 0)) + '</p>'
    + '<p>私有包 sha256：' + _sigEsc(String(pkg.sha256 || '-')) + '</p>'
    + '<p class="signoff-hint">请在下方待签库选择产物；签署记录会绑定此验收包哈希。</p></div>';
}

function _sigHumanEffectiveHtml(row) {
  if (!row || !row.label) return '';
  const table = {solved: 'human_verified', partial: 'human_partial',
                 unsolved: 'human_unsolved', rejected: 'human_rejected'};
  const eff = row.human_quality || table[String(row.label)] || 'human_signed';
  const ready = (row.human_ready === true || String(row.label) === 'solved') ? 'true' : 'false';
  const machine = (row.answer_quality || ((row.answer_summary || {}).answer_quality) || 'unverified');
  const machineReady = ((row.answer_summary || {}).answer_ready === true) ? 'true' : 'false';
  return '<div class="signoff-auto" style="border:1px solid #6a5acd"><h4>人类签署权威结论</h4>'
    + '<p>人类结论：<b>' + _sigEsc(String(row.label)) + '</b>　有效质量：<b>' + _sigEsc(eff)
    + '</b>　有效 ready：<b>' + ready + '</b></p>'
    + '<p class="signoff-hint">机器签署前质量：' + _sigEsc(machine) + ' / ready=' + machineReady
    + '；人类签署为最高权威，已由人类结论覆盖，不修改原始机器字段。</p></div>';
}

function _sigMeta(x) {
  const a = (x && x.answer_summary) || {};
  return {
    source: String((x && x.answer_source) || a.answer_source || ''),
    status: String((x && x.answer_status) || a.answer_status || ''),
    quality: String((x && x.answer_quality) || a.answer_quality || ''),
    ready: a.answer_ready,
    contract: (x && x.answer_contract) || a.answer_contract || {}
  };
}

function _sigAnswerHtml(x) {
  const m = _sigMeta(x);
  const c = m.contract || {};
  let h = '<div class="signoff-auto"><h4>答案来源与状态</h4>'
    + '<p>来源：<b>' + _sigEsc(m.source || '未记录') + '</b>　状态：' + _sigEsc(m.status || '-')
    + '　质量：' + _sigEsc(m.quality || '-') + '　ready：' + _sigEsc((m.ready === undefined || m.ready === null) ? '-' : String(m.ready)) + '</p>';
  if (c.tension || c.residual_risk || c.falsifier) {
    h += '<p><b>保留张力：</b>' + _sigEsc(c.tension || '-') + '</p>'
      + '<p><b>残余风险：</b>' + _sigEsc(c.residual_risk || '-') + '</p>'
      + '<p><b>证伪条件：</b>' + _sigEsc(c.falsifier || '-') + '</p>';
  }
  return h + '</div>';
}

function _sigHierarchyHtml(x) {
  const ah = (x && x.answer_hierarchy) || {};
  if (!ah.schema) return '';
  const sl = ah.sublayers || {};
  let rows = '';
  Object.keys(sl).forEach(function (k) {
    const v = sl[k] || {};
    rows += '<tr><td>' + _sigEsc(k) + '</td><td>' + _sigEsc(String(v.status || '-')) + '</td><td>'
      + _sigEsc(String((v.answer || '').length)) + '</td><td>'
      + _sigEsc(JSON.stringify(v.counts || {})) + '</td></tr>';
  });
  const ra = ah.route_answer || {};
  const ca = ah.convergence_answer || {};
  const sa = ah.stop_answer || {};
  const trace = (ah.trace || []).slice(0, 8).map(function (e) {
    return '<li>#' + _sigEsc(String(e.seq || '')) + ' [' + _sigEsc(String(e.layer || 'route'))
      + '] ' + _sigEsc(String(e.action || '')) + (e.why ? (' — ' + _sigEsc(String(e.why))) : '') + '</li>';
  }).join('');
  return '<div class="signoff-auto"><h4>分层答案 / 过程轨迹</h4>'
    + '<p>子目标信号：' + _sigEsc(String(ah.subgoal_signal || '-')) + '　轨迹事件：' + _sigEsc(String(ah.trace_n || 0)) + ' 条</p>'
    + '<table style="width:100%;margin-top:4px;border-collapse:collapse"><thead><tr><th>子层</th><th>状态</th><th>快照字数</th><th>计数</th></tr></thead><tbody>'
    + rows + '</tbody></table>'
    + '<p>路线答案：' + _sigEsc(String(ra.status || '-')) + '　route=' + _sigEsc(String(ra.route || '-')) + '　source=' + _sigEsc(String(ra.answer_source || '-')) + '</p>'
    + (Object.keys(ca).length ? ('<p>收敛答案：' + _sigEsc(String(ca.status || '-')) + '　ready=' + _sigEsc(String(ca.answer_ready)) + '</p>') : '')
    + (Object.keys(sa).length ? ('<p>停止答案：' + _sigEsc(String(sa.status || '-')) + '　source=' + _sigEsc(String(sa.answer_source || '-')) + '</p>') : '')
    + (trace ? ('<ul>' + trace + '</ul>') : '')
    + '</div>';
}

function _sigSummaryHtml(pending, signed) {
  const counts = { solved: 0, partial: 0, unsolved: 0, rejected: 0 };
  (signed || []).forEach(function (x) {
    const l = String(x.label || '');
    if (counts[l] !== undefined) counts[l] += 1;
  });
  const latest = (signed || [])[0] || {};
  return '<div class="signoff-auto"><h4>签署库概况</h4>'
    + '<p>待签署：<b>' + (pending || []).length + '</b>　已签署：<b>' + (signed || []).length + '</b></p>'
    + '<p>人类结论：solved ' + counts.solved + '　partial ' + counts.partial
    + '　unsolved ' + counts.unsolved + '　rejected ' + counts.rejected + '</p>'
    + '<p>最近签署：' + _sigEsc(String(latest.run_id || '-')) + '　结论：' + _sigEsc(String(latest.label || '-'))
    + '　签署人：' + _sigEsc(String(latest.reviewer || '-')) + '　时间：' + _sigEsc(String(latest.signed_at || '-')) + '</p></div>';
}

function _sigMatch(x, isSigned) {
  const q = String(_signoffSearch || '').trim().toLowerCase();
  if (q) {
    const hay = [x.run_id, x.question, x.reviewer, x.comment, x.label,
                 x.answer_source, (x.external_validation || {}).status].join(' ').toLowerCase();
    if (hay.indexOf(q) < 0) return false;
  }
  if (isSigned && _signoffLabelFilter !== 'all' && String(x.label || '') !== _signoffLabelFilter) return false;
  return true;
}

function _sigFiltered(list, isSigned) {
  const rows = (list || []).filter(function (x) { return _sigMatch(x, isSigned); });
  if (isSigned) rows.sort(function (a, b) { return String(b.signed_at || '').localeCompare(String(a.signed_at || '')); });
  return rows;
}

function renderSignoff() {
  const box = document.querySelector('#signoff-body');
  if (!box) return;
  ['pending','signed'].forEach(function (k) {
    const el = document.querySelector('#signoff-tab-' + k);
    if (el) el.classList.toggle('active', k === _signoffView);
  });
  const pendingAll = _signoffData.pending || [];
  const signedAll = _signoffData.signed || [];
  const pc = document.querySelector('#signoff-pending-count');
  const sc = document.querySelector('#signoff-signed-count');
  if (pc) pc.textContent = String(pendingAll.length);
  if (sc) sc.textContent = String(signedAll.length);
  let h = _sigFinalAcceptanceHtml(_signoffData.final_acceptance) + _sigSummaryHtml(pendingAll, signedAll);
  h += '<div class="searchbar tight" style="margin:10px 0">'
    + '<input id="signoff-search" placeholder="筛选 run_id / 问题 / 签署人 / 备注（回车）" value="' + _sigEsc(_signoffSearch) + '" style="min-width:280px">'
    + '<select id="signoff-label-filter">'
    + ['all','solved','partial','unsolved','rejected'].map(function (v) {
        return '<option value="' + v + '"' + (_signoffLabelFilter === v ? ' selected' : '') + '>'
          + (v === 'all' ? '全部结论' : v) + '</option>';
      }).join('')
    + '</select>'
    + '<button class="ghost" data-sig-action="clear-filter">清除筛选</button>'
    + '</div>';
  if (_signoffView === 'signed') {
    const signed = _sigFiltered(signedAll, true);
    if (!signedAll.length) {
      box.innerHTML = h + '<p class="signoff-hint">暂无已签署产物。</p>';
      return;
    }
    if (!signed.length) {
      box.innerHTML = h + '<p class="signoff-hint">没有匹配当前筛选的已签署产物。</p>';
      return;
    }
    h += '<h3>已签署产物库（' + signed.length + '/' + signedAll.length + '）</h3>';
    for (const x of signed) {
      const rid = String(x.run_id || '');
      const lab = String(x.label || '');
      const badge = lab ? (' <span class="sig-label sig-' + _sigEsc(lab) + '">' + _sigEsc(lab) + '</span>') : '';
      const meta = _sigMeta(x);
      h += '<p><button data-sig-action="signed" data-run-id="' + _sigEsc(rid) + '">'
        + (rid === _signoffSignedSelected ? '● ' : '') + _sigEsc(rid + ' · ' + String(x.question || '').slice(0, 48))
        + badge + '</button><br><span class="signoff-hint">签署人：' + _sigEsc(x.reviewer || '-')
        + '　时间：' + _sigEsc(x.signed_at || '-') + '　来源：' + _sigEsc(meta.source || '-')
        + '</span></p>';
    }
    const row = signedAll.find(function (x) { return String(x.run_id || '') === _signoffSignedSelected; }) || null;
    if (row) {
      const sig = row.signature || {};
      const ts = row.trusted_timestamp || {};
      const tr = row.artifact_trace || {};
      h += '<hr><h3>已签署详情 · ' + _sigEsc(String(row.run_id || '')) + '</h3>'
        + '<p><b>问题：</b>' + _sigEsc(String(row.question || '')) + '</p>'
        + '<p><b>答案摘要：</b>' + _sigEsc(row.answer_excerpt || '（空）') + '</p>'
        + _sigAnswerHtml(row)
        + _sigAutoHtml(row)
        + _sigHierarchyHtml(row)
        + _sigHistoricalHint(row)
        + _sigItemsHtml(row)
        + '<div class="signoff-auto"><h4>综合评语</h4><p>' + _sigEsc(_sigOverallComment(row)) + '</p></div>'
        + '<div class="signoff-auto"><h4>人类结论与签署</h4>'
        + '<p>结论：<b>' + _sigEsc(String(row.label || '')) + '</b>　签署人：' + _sigEsc(String(row.reviewer || ''))
        + '　时间：' + _sigEsc(String(row.signed_at || '')) + '</p>'
        + '<p>备注：' + _sigEsc(row.comment || '无') + '</p>'
        + '<p>权威：human_signoff（最高）</p></div>'
        + '<div class="signoff-auto"><h4>签名与账本验证</h4>'
        + '<p>签名算法：' + _sigEsc(sig.alg || '-') + '　key_id：' + _sigEsc(sig.key_id || '-')
        + '　签名类型：' + (sig.alg === 'ed25519-human' ? 'human-signed' : 'app-signed（旧本机签名）') + '</p>'
        + '<p>record_hash：' + _sigEsc(row.record_hash || '-') + '</p>'
        + '<p>prev_hash：' + _sigEsc(row.prev_hash || '-') + '</p>'
        + '<p>答案指纹：' + _sigEsc(row.answer_sha || '-') + '</p>'
        + (row.final_acceptance_packet_sha ? ('<p>最终验收包：' + _sigEsc(row.final_acceptance_packet_sha) + '</p>') : '')
        + '</div>'
        + '<div class="signoff-auto"><h4>产物追溯</h4>'
        + '<p>md sha256：' + _sigEsc(tr.md_sha256 || '-') + '</p>'
        + '<p>packed sha256：' + _sigEsc(tr.packed_sha256 || '-') + '</p>'
        + '<p>engine：' + _sigEsc(tr.engine_version || '-') + '　git：' + _sigEsc(tr.git_sha || '-') + '</p>'
        + '</div>'
        + ((ts.provider || ts.status) ? ('<div class="signoff-auto"><h4>可信时间戳</h4>'
        + '<p>状态：' + _sigEsc(ts.status || '-') + '　provider：' + _sigEsc(ts.provider || '-') + '</p>'
        + '<p>时间：' + _sigEsc(ts.timestamp_utc || '-') + '</p>'
        + '<p class="signoff-hint">' + _sigEsc(ts.note || '') + '</p></div>') : '');
    } else {
      h += '<p class="signoff-hint">点开上方一个已签署产物查看详情。</p>';
    }
    box.innerHTML = h;
    return;
  }
  const pending = _sigFiltered(pendingAll, false);
  if (!pendingAll.length) {
    box.innerHTML = h + '<p class="signoff-hint">暂无待签署产物。</p>';
    return;
  }
  if (!pending.length) {
    box.innerHTML = h + '<p class="signoff-hint">没有匹配当前筛选的待签署产物。</p>';
    return;
  }
  h += '<h3>待签署产物库（' + pending.length + '/' + pendingAll.length + '）</h3>';
  for (const x of pending) {
    const rid = String(x.run_id || '');
    const ev = (x.external_validation || {}).status || '未记录';
    h += '<p><button data-sig-action="select" data-run-id="' + _sigEsc(rid) + '">'
      + (rid === _signoffSelected ? '● ' : '') + _sigEsc(rid + ' · ' + String(x.question || '').slice(0, 48))
      + '</button><br><span class="signoff-hint">外部验证：' + _sigEsc(ev)
      + '　答案：' + _sigEsc(String((x.answer_excerpt || '').length)) + ' 字'
      + '　来源：' + _sigEsc(_sigMeta(x).source || '-') + '</span></p>';
  }
  const req = pendingAll.find(function (x) { return String(x.run_id || '') === _signoffSelected; }) || null;
  if (req) {
    h += '<hr><h3>签署：' + _sigEsc(String(req.run_id || '')) + ' · ' + _sigEsc(String(req.question || '')) + '</h3>'
      + '<p><b>问题：</b>' + _sigEsc(String(req.question || '')) + '</p>'
      + '<p><b>答案摘要：</b>' + _sigEsc(req.answer_excerpt || '（空）') + '</p>'
      + _sigAnswerHtml(req)
      + _sigAutoHtml(req)
      + _sigHierarchyHtml(req)
      + _sigItemsHtml(req)
      + '<p>答案指纹：' + _sigEsc(req.answer_sha || '-') + '</p>'
      + (req.final_acceptance_packet_sha ? ('<p class="signoff-hint">绑定最终验收包：' + _sigEsc(req.final_acceptance_packet_sha) + '</p>') : '')
      + '<div class="signoff-auto"><h4>人类签署</h4>'
      + '<p><label>签署人 <input id="signoff-reviewer" placeholder="姓名/标识"></label></p>'
      + '<p><label>签署密码 <input id="signoff-password" type="password" placeholder="首次签署将创建人类私钥"></label></p>'
      + '<p><label>结论 <select id="signoff-label">'
      + '<option value="solved">solved</option><option value="partial">partial</option>'
      + '<option value="unsolved">unsolved</option><option value="rejected">rejected</option>'
      + '</select></label></p>'
      + '<p><label>备注 <textarea id="signoff-comment" rows="3" placeholder="可选"></textarea></label></p>'
      + '<p><button data-sig-action="submit">确认签署（人类最高权威）</button></p>'
      + '<p id="signoff-msg" style="opacity:.75"></p></div>';
  } else {
    h += '<p class="signoff-hint">点开上方一个待签署产物，进入签署流程。</p>';
  }
  box.innerHTML = h;
}

async function loadSignoff() {
  const box = document.querySelector('#signoff-body');
  if (!box) return;
  box.innerHTML = '<p>读取中…</p>';
  try {
    const j = await api('/api/signoff/pending');
    _signoffData.pending = (j && j.pending) || [];
    _signoffData.signed = (j && j.signed) || [];
    _signoffData.final_acceptance = (j && j.final_acceptance) || {};
    renderSignoff();
  } catch (e) {
    box.innerHTML = '<p>读取失败：' + _sigEsc(e && e.message || e) + '</p>';
  }
}

async function submitSignoff() {
  const msg = document.querySelector('#signoff-msg');
  if (!_signoffSelected) { if (msg) msg.textContent = '没有选中的待签署请求'; return; }
  const reviewer = (document.querySelector('#signoff-reviewer') || {}).value || '';
  const password = (document.querySelector('#signoff-password') || {}).value || '';
  const label = (document.querySelector('#signoff-label') || {}).value || '';
  const comment = (document.querySelector('#signoff-comment') || {}).value || '';
  if (!reviewer.trim()) { if (msg) msg.textContent = '请填写签署人'; return; }
  try {
    const j = await api('/api/signoff/sign', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: _signoffSelected, reviewer: reviewer, password: password, label: label, comment: comment, hardware_token: (_hwTokens[reviewer] || '') }) });
    if (!j || !j.ok) throw new Error((j && j.error) || '签署失败');
    _signoffSelected = ''; _signoffView = 'pending';
    await loadSignoff();
  } catch (e) {
    if (msg) msg.textContent = '签署失败：' + String(e && e.message || e);
  }
}

document.addEventListener('click', function (e) {
  const b = e.target && e.target.closest ? e.target.closest('[data-sig-action]') : null;
  if (!b) return;
  const a = b.getAttribute('data-sig-action');
  if (a === 'lib-pending') openSignoffLib('pending');
  else if (a === 'lib-signed') openSignoffLib('signed');
  else if (a === 'refresh') loadSignoff();
  else if (a === 'hw-register') registerHardware();
  else if (a === 'hw-verify') verifyHardware();
  else if (a === 'users') showUsers();
  else if (a === 'user-add-submit') addLocalUserFromForm();
  else if (a === 'user-enforce') userToggleEnforce(b.getAttribute('data-enforce') === '1');
  else if (a === 'user-toggle-active') userToggleActive(b.getAttribute('data-user-id') || '', b.getAttribute('data-active') === '1');
  else if (a === 'user-save-roles') userSaveRoles(b.getAttribute('data-user-id') || '', b);
  else if (a === 'user-delete') userDelete(b.getAttribute('data-user-id') || '');
  else if (a === 'select') selectSignoff(b.getAttribute('data-run-id') || '');
  else if (a === 'signed') selectSigned(b.getAttribute('data-run-id') || '');
  else if (a === 'submit') submitSignoff();
  else if (a === 'submit-page') submitSignoffPage();
  else if (a === 'clear-filter') { _signoffSearch = ''; _signoffLabelFilter = 'all'; renderSignoff(); }
});

document.addEventListener('change', function (e) {
  const t = e.target;
  if (!t || !t.id) return;
  if (t.id === 'signoff-search') { _signoffSearch = String(t.value || ''); renderSignoff(); }
  else if (t.id === 'signoff-label-filter') { _signoffLabelFilter = String(t.value || 'all'); renderSignoff(); }
});

document.addEventListener('keydown', function (e) {
  const t = e.target;
  if (!t || t.id !== 'signoff-search') return;
  if (e.key === 'Enter') {
    e.preventDefault();
    _signoffSearch = String(t.value || '');
    renderSignoff();
  }
});



let _extData = null;
let _extCfg = null;
let _extEditSection = '';
let _extLibs = {};
let _extDetail = null;
let _guardianFilterStatus = 'all';
let _guardianFilterRunner = 'all';
let _extFilterStatus = 'all';
let _extFilterHuman = 'all';
let _extSaveMsg = '';

function _extBool(v) { return v ? '开' : '关'; }

function _extCardsHtml() {
  const c = _extCfg || {};
  const r = c.rules || {};
  const a = c.ai || {};
  const b = c.benchmark || {};
  const btn = function (sec) {
    return '<button class="ghost" data-ext-action="edit" data-section="' + sec + '">设置</button>';
  };
  return '<div class="signoff-auto"><h4>规则验证 ' + btn('rules') + '</h4>'
    + '<p>启用：' + _extBool(r.enabled) + '　要求答案：' + _extBool(r.require_answer)
    + '　要求证据：' + _extBool(r.require_evidence) + '　要求不确定性：' + _extBool(r.require_uncertainty) + '</p></div>'
    + '<div class="signoff-auto"><h4>AI 双评 ' + btn('ai') + '</h4>'
    + '<p>启用：' + _extBool(a.enabled) + '　评审：' + esc(String((a.reviewers || []).join(' + ') || '-'))
    + '　样本数：' + esc(String(a.sample_size || 10)) + '</p></div>'
    + '<div class="signoff-auto"><h4>外部基准 ' + btn('benchmark') + '</h4>'
    + '<p>启用：' + _extBool(b.enabled) + '　最少记录：' + esc(String(b.min_records || 0))
    + '　来源：' + esc(String(b.source || '-')) + '</p></div>'
    + '<div class="signoff-auto"><h4>DSH Agent 总验证 ' + btn('guardian') + '</h4>'
    + '<p>启用：' + _extBool((c.guardian || {}).enabled) + '　模型：' + esc(String((c.guardian || {}).model || '-'))
    + '　要求自评：' + _extBool((c.guardian || {}).require_self_eval)
    + '　仅pass待签：' + _extBool((c.guardian || {}).require_pass_for_signoff) + '</p></div>';
}

function _extEditorHtml() {
  const c = _extCfg || {};
  if (!_extEditSection) return '';
  const _names = { rules: '规则验证', ai: 'AI 双评', benchmark: '外部基准', guardian: 'DSH Agent 总验证' };
  let f = '<div class="signoff-auto"><h4>' + esc(_names[_extEditSection] || _extEditSection)
    + ' <span class="signoff-hint">· 点击即应用</span></h4><div class="ext-options">';
  if (_extEditSection === 'rules') {
    const r = c.rules || {};
    f += '<label><input type="checkbox" data-ext-field="rules.enabled" ' + (r.enabled ? 'checked' : '') + '> 启用规则</label>'
      + '<label><input type="checkbox" data-ext-field="rules.require_answer" ' + (r.require_answer ? 'checked' : '') + '> 要求答案</label>'
      + '<label><input type="checkbox" data-ext-field="rules.require_evidence" ' + (r.require_evidence ? 'checked' : '') + '> 要求证据</label>'
      + '<label><input type="checkbox" data-ext-field="rules.require_uncertainty" ' + (r.require_uncertainty ? 'checked' : '') + '> 要求不确定性</label>';
  } else if (_extEditSection === 'ai') {
    const a = c.ai || {};
    const rev = a.reviewers || [];
    f += '<label><input type="checkbox" data-ext-field="ai.enabled" ' + (a.enabled ? 'checked' : '') + '> 启用 AI 双评</label>'
      + '<label><input type="checkbox" data-ext-field="ai.dsh" ' + (rev.indexOf('dsh') >= 0 ? 'checked' : '') + '> DSH</label>'
      + '<label><input type="checkbox" data-ext-field="ai.qwen" ' + (rev.indexOf('qwen') >= 0 ? 'checked' : '') + '> Qwen</label>'
      + '<label>样本数 <input id="ext-ai-sample" type="number" min="1" max="100" data-ext-field="ai.sample_size" value="' + esc(String(a.sample_size || 10)) + '"></label>';
  } else if (_extEditSection === 'benchmark') {
    const b = c.benchmark || {};
    const src = String(b.source || 'external:GSM8K-public-mini-v1');
    const _opts = [['external:GSM8K-public-mini-v1','GSM8K 公开题（external）'],['ai-proxy','AI 双评代理（ai-proxy）'],['external:custom','自定义外部来源']];
    f += '<label><input type="checkbox" data-ext-field="benchmark.enabled" ' + (b.enabled ? 'checked' : '') + '> 启用外部基准</label>'
      + '<label>最少记录 <input id="ext-b-min" type="number" min="0" data-ext-field="benchmark.min_records" value="' + esc(String(b.min_records || 0)) + '"></label>'
      + '<label>来源 <select id="ext-b-source" data-ext-field="benchmark.source">'
      + _opts.map(function(o){return '<option value="'+esc(o[0])+'"'+(o[0]===src?' selected':'')+'>'+esc(o[1])+'</option>';}).join('')
      + '</select></label>';
  } else {
    const g = c.guardian || {};
    f += '<label><input type="checkbox" data-ext-field="guardian.enabled" ' + (g.enabled ? 'checked' : '') + '> 启用总验证</label>'
      + '<label>模型 <input type="text" data-ext-field="guardian.model" value="' + esc(String(g.model || 'deepseek-chat')) + '"></label>'
      + '<label>执行器 <select data-ext-field="guardian.runner"><option value="app-dsh-headless"'+(g.runner==='app-dsh-headless'?' selected':'')+'>App DSH headless</option><option value="model"'+(g.runner==='model'?' selected':'')+'>DSH 模型直调</option></select></label>'
      + '<label><input type="checkbox" data-ext-field="guardian.require_self_eval" ' + (g.require_self_eval ? 'checked' : '') + '> 要求产物自评</label>'
      + '<label><input type="checkbox" data-ext-field="guardian.require_pass_for_signoff" ' + (g.require_pass_for_signoff ? 'checked' : '') + '> 仅 pass 进入待签署</label>'
      + '<label>超时秒 <input type="number" min="10" max="180" data-ext-field="guardian.timeout_sec" value="' + esc(String(g.timeout_sec || 120)) + '"></label>';
  }
  f += '</div></div>';
  f += '<p><button class="ghost" data-ext-action="save" data-section="' + esc(_extEditSection) + '">保存配置</button>'
    + ' <span class="signoff-hint" id="ext-save-msg">' + esc(_extSaveMsg || '') + '</span></p>';
  return f;
}

function _extDetailHtml(rows) {
  let h = '<hr><h3>自动验证明细</h3>';
  if (!rows.length) return h + '<p class="signoff-hint">暂无自动验证记录。</p>';
  for (const r of rows) {
    h += '<p><b>' + esc(String(r.case_id || '')) + '</b>'
      + '　模式：' + esc(String(r.mode || ''))
      + '　状态：' + esc(String(r.status || ''))
      + '　权威：' + esc(String(r.authority || '')) + '</p>';
  }
  return h;
}

function _extResultsFor(sec) {
  const lib = (_extLibs || {})[sec] || {};
  const rows = (lib.results || []).slice();
  return rows.sort(function (a, b) {
    const ta = Date.parse(a.ingested_at || a.time || '') || Number(a.mtime || 0) * 1000;
    const tb = Date.parse(b.ingested_at || b.time || '') || Number(b.mtime || 0) * 1000;
    return tb - ta;
  });
}

function _extDetailHtml() {
  if (!_extDetail) return '';
  const sec = _extDetail.module;
  const rows = _extResultsFor(sec);
  const rec = rows[_extDetail.index];
  if (!rec) return '';
  let h = '<div class="signoff-auto"><h4>明细详情</h4>';
  if (sec === 'benchmark') {
    h += '<p>问题：' + esc(String(rec.question || '')) + '</p>'
      + '<p>结论：<b>' + esc(String(rec.verdict || '')) + '</b></p>'
      + '<p>来源：' + esc(String(rec.source || '')) + '</p>'
      + '<p>模式：' + esc(String(rec.mode || '')) + '　case：' + esc(String(rec.case_id || '')) + '</p>';
  } else {
    h += '<p>case_id：' + esc(String(rec.case_id || '')) + '</p>'
      + '<p>模式：' + esc(String(rec.mode || '')) + '</p>'
      + '<p>状态：' + esc(String(rec.status || '')) + '　权威：' + esc(String(rec.authority || '')) + '</p>'
      + '<p>规则状态：' + esc(String(rec.deterministic_status || '-')) + '　需人类签署：' + esc(String(rec.human_required)) + '</p>'
      + '<p>DSH：' + esc(String((rec.ai || {}).dsh || '-')) + '　Qwen：' + esc(String((rec.ai || {}).qwen || '-')) + '</p>';
  }
  h += '<p><button class="ghost" data-ext-action="detail-back">← 返回明细</button></p></div>';
  return h;
}

function _guardianHumanText(r) {
  const h = (r && r.human_signoff) || {};
  if (h.status === 'signed') return '已签 ' + String(h.label || '');
  if (h.status === 'pending') return '待签署';
  return '未签署';
}

function _guardianAllRows() {
  return _extResultsFor('guardian');
}

function _guardianRows() {
  let rows = _guardianAllRows();
  if (_guardianFilterStatus !== 'all') rows = rows.filter(function (r) { return String(r.status || '') === _guardianFilterStatus; });
  if (_guardianFilterRunner !== 'all') rows = rows.filter(function (r) { return String(r.runner || 'model') === _guardianFilterRunner; });
  return rows;
}

function _guardianStatsHtml(all) {
  const n = all.length;
  const c = { pass: 0, partial: 0, fail: 0 };
  let app = 0, fallback = 0, signed = 0;
  all.forEach(function (r) {
    const st = String(r.status || '');
    if (c[st] !== undefined) c[st] += 1;
    if (String(r.runner || 'model') === 'app-dsh-headless') app += 1;
    if (String(r.runner || '') === 'model-fallback') fallback += 1;
    if (((r.human_signoff || {}).status || '') === 'signed') signed += 1;
  });
  return '<div class="signoff-auto" style="margin:8px 0"><h4>DSH Agent 总验证库概况</h4>'
    + '<p>总数：' + n + '　pass：' + c.pass + '　partial：' + c.partial + '　fail：' + c.fail + '</p>'
    + '<p>App DSH headless：' + app + '　模型回退：' + fallback + '　已人类签署：' + signed + '</p></div>';
}

function _guardianSectionHtml() {
  const all = _guardianAllRows();
  const rows = _guardianRows();
  let h = '<hr><h3>DSH Agent 总验证库</h3>' + _guardianStatsHtml(all);
  h += '<div class="ext-options"><label>状态 <select id="guardian-filter-status">'
    + '<option value="all">全部</option>'
    + '<option value="pass"' + (_guardianFilterStatus === 'pass' ? ' selected' : '') + '>pass</option>'
    + '<option value="partial"' + (_guardianFilterStatus === 'partial' ? ' selected' : '') + '>partial</option>'
    + '<option value="fail"' + (_guardianFilterStatus === 'fail' ? ' selected' : '') + '>fail</option>'
    + '</select></label>'
    + '<label>执行器 <select id="guardian-filter-runner">'
    + '<option value="all">全部</option>'
    + '<option value="app-dsh-headless"' + (_guardianFilterRunner === 'app-dsh-headless' ? ' selected' : '') + '>App DSH headless</option>'
    + '<option value="model-fallback"' + (_guardianFilterRunner === 'model-fallback' ? ' selected' : '') + '>模型回退</option>'
    + '<option value="model"' + (_guardianFilterRunner === 'model' ? ' selected' : '') + '>模型直调</option>'
    + '</select></label>'
    + '<button type="button" class="ghost" data-ext-action="guardian-export">导出总验证库 JSON</button></div>';
  if (!rows.length) return h + '<p class="signoff-hint">当前筛选无记录。</p>';
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    const se = r.self_eval || {};
    const runner = String(r.runner || 'model');
    const runnerText = runner === 'app-dsh-headless' ? 'App DSH' : (runner === 'model-fallback' ? '模型回退' : '模型直调');
    const label = String(r.run_id || r.case_id || '') + ' · ' + String(r.status || '')
      + ' / 自评 ' + String(se.label || '未记录')
      + ' · ' + runnerText
      + ' · 人类：' + _guardianHumanText(r);
    const when = r.ingested_at || r.completed_at || r.time || '';
    h += '<p><button class="ghost" data-ext-action="detail" data-module="guardian" data-run-id="'
      + esc(String(r.run_id || '')) + '">' + esc(label) + '</button>'
      + (when ? (' <span class="signoff-hint">入库 ' + esc(String(when)) + '</span>') : '') + '</p>';
  }
  return h;
}

function _extHumanText(r) { return _guardianHumanText(r); }

function _extValue(r, sec) {
  return String(sec === 'benchmark' ? (r.verdict || '') : (r.status || ''));
}

function _extModuleFiltered(sec) {
  let rows = _extResultsFor(sec);
  if (_extFilterStatus !== 'all') rows = rows.filter(function (r) { return _extValue(r, sec) === _extFilterStatus; });
  if (_extFilterHuman !== 'all') rows = rows.filter(function (r) {
    const st = String(((r.human_signoff || {}).status) || 'none');
    return _extFilterHuman === 'signed' ? st === 'signed' : (st !== 'signed');
  });
  return rows;
}

function _extModuleStatsHtml(sec, all) {
  const c = {};
  let strict = 0, signed = 0, app = 0;
  all.forEach(function (r) {
    const v = _extValue(r, sec) || '未记录';
    c[v] = (c[v] || 0) + 1;
    if (sec === 'benchmark' && r.strict_pass) strict += 1;
    if (((r.human_signoff || {}).status || '') === 'signed') signed += 1;
    if (String(r.runner || '') === 'app-dsh-headless') app += 1;
  });
  const counts = Object.keys(c).sort().map(function (k) { return k + '：' + c[k]; }).join('　');
  return '<div class="signoff-auto" style="margin:8px 0"><h4>' + esc({ rules: '规则验证库概况', ai: 'AI 双评库概况', benchmark: '外部基准库概况' }[sec] || '库概况') + '</h4>'
    + '<p>总数：' + all.length + '　' + esc(counts || '暂无记录') + '</p>'
    + (sec === 'benchmark' ? ('<p>严格通过：' + strict + '</p>') : '')
    + '<p>已人类签署：' + signed + (sec === 'ai' ? ('　App DSH runner：' + app) : '') + '</p></div>';
}

function _extModuleSectionHtml(sec) {
  const all = _extResultsFor(sec);
  const rows = _extModuleFiltered(sec);
  const title = { rules: '规则验证库', ai: 'AI 双评库', benchmark: '外部基准库' }[sec] || '验证库';
  let h = '<hr><h3>' + title + '</h3>' + _extModuleStatsHtml(sec, all);
  h += '<div class="ext-options"><label>状态 <select id="ext-filter-status">'
    + ['all','pass','partial','fail','solved','unsolved','ready','unverified','not_matched'].map(function (v) {
        return '<option value="' + v + '"' + (_extFilterStatus === v ? ' selected' : '') + '>' + (v === 'all' ? '全部' : v) + '</option>';
      }).join('')
    + '</select></label>'
    + '<label>人类签署 <select id="ext-filter-human">'
    + '<option value="all"' + (_extFilterHuman === 'all' ? ' selected' : '') + '>全部</option>'
    + '<option value="signed"' + (_extFilterHuman === 'signed' ? ' selected' : '') + '>已签署</option>'
    + '<option value="unsigned"' + (_extFilterHuman === 'unsigned' ? ' selected' : '') + '>未签署</option>'
    + '</select></label>'
    + '<button type="button" class="ghost" data-ext-action="module-export" data-module="' + esc(sec) + '">导出库 JSON</button></div>';
  if (!rows.length) return h + '<p class="signoff-hint">当前筛选无记录。</p>';
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    const val = _extValue(r, sec) || '未记录';
    const key = String(r.run_id || r.case_id || '');
    const label = key + ' · ' + String(r.question || '').slice(0, 34) + ' / ' + val
      + (sec === 'benchmark' ? (' · strict=' + String(r.strict_pass)) : '')
      + (sec === 'ai' ? (' · DSH=' + String(((r.dsh || {}).label) || '-') + ' Qwen=' + String(((r.qwen || {}).label) || '-')) : '')
      + ' · 人类：' + _extHumanText(r);
    const when = r.ingested_at || r.completed_at || r.time || '';
    const src = String(r.source_url || '');
    const srcLink = /^https?:\/\//.test(src) ? (' <a href="' + esc(src) + '" target="_blank" rel="noopener">来源</a>') : '';
    h += '<p><button class="ghost" data-ext-action="detail" data-module="' + esc(sec) + '" data-index="' + i + '" data-run-id="' + esc(key) + '">' + esc(label) + '</button>'
      + (when ? (' <span class="signoff-hint">入库 ' + esc(String(when)) + '</span>') : '') + srcLink + '</p>';
  }
  return h;
}

function _extSectionResultsHtml() {
  const sec = _extEditSection || 'rules';
  const lib = (_extLibs || {})[sec] || {};
  if (sec === 'guardian') return _guardianSectionHtml();
  return _extModuleSectionHtml(sec);
  let h = '<hr><h3>' + title + '</h3>';
  if (sec === 'benchmark') {
    const sum = lib.summary || {};
    h += '<p>status：' + esc(String(sum.status || '未记录')) + '　valid：' + esc(String(sum.valid))
      + '　记录数：' + esc(String(sum.n || 0)) + '　来源：' + esc(String(sum.source || '-')) + '</p>';
  } else if (sec === 'guardian') {
    const sum = lib.summary || {};
    h += '<p>权威：' + esc(String(sum.authority || 'dsh_agent_guardian'))
      + '　记录数：' + esc(String(sum.n || 0))
      + '　最新：' + esc(String(((lib.results || [])[0] || {}).status || '-')) + '</p>';
  }
  const rows = _extResultsFor(sec);
  if (!rows.length) return h + '<p class="signoff-hint">暂无记录。</p>';
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    const _se = (r.self_eval || {}).label || '未记录';
    const label = (sec === 'guardian')
      ? (String(r.run_id || r.case_id || '') + ' · ' + String(r.status || '') + ' / 自评 ' + _se)
      : (String(r.case_id || '') + ' · ' + String(r.question || '').slice(0, 40)
        + (sec === 'benchmark' ? (' / ' + String(r.verdict || '')) : (' / ' + String(r.mode || ''))));
    const when = r.ingested_at || r.completed_at || r.time || '';
    const src = String(r.source_url || '');
    const srcLink = /^https?:\/\//.test(src) ? (' <a href="' + esc(src) + '" target="_blank" rel="noopener">来源</a>') : '';
    h += '<p><button class="ghost" data-ext-action="detail" data-module="' + sec + '" data-index="' + i + '">' + esc(label) + '</button>'
      + (when ? (' <span class="signoff-hint">入库 ' + esc(when) + '</span>') : '') + srcLink + '</p>';
  }
  return h;
}

function renderExternalValidation() {
  const box = document.querySelector('#external-body');
  if (!box) return;
  const j = _extData || {};
  if (!_extEditSection) _extEditSection = 'rules';
  ['rules','ai','benchmark','guardian'].forEach(function (k) {
    const el = document.querySelector('#ext-tab-' + k);
    if (el) el.classList.toggle('active', k === _extEditSection);
  });
  const rows = _extResultsFor(_extEditSection);
  const name = { rules: '规则验证', ai: 'AI 双评', benchmark: '外部基准', guardian: 'DSH Agent 总验证' }[_extEditSection] || _extEditSection;
  try {
    const t = document.querySelector('#sheet-title');
    if (t) t.textContent = '外部验证 · ' + name;
    const d = document.querySelector('#external-desc');
    if (d) d.textContent = '当前库记录：' + rows.length
      + ' · 权威顺序：human_signoff > external_benchmark > ai_dual_review > deterministic_rubric';
  } catch (_) { /* 头部不在时忽略 */ }
  const _g = (_extData && _extData.guardian) || {};
  const _gl = _g.latest || {};
  const _guardianHtml = (_extEditSection !== 'guardian') ? '' : ('<div class="signoff-auto" style="margin:8px 0">'
    + '<h4>DSH Agent 总验证</h4>'
    + '<p>状态：<b>' + esc(String(_gl.status || '未记录')) + '</b>'
    + '　权威：' + esc(String(_gl.authority || 'dsh_agent_guardian'))
    + '　时间：' + esc(String(_gl.completed_at || '-')) + '</p>'
    + (_gl.run_id ? ('<p>run_id：' + esc(String(_gl.run_id)) + '　执行器：' + esc(String(_gl.runner || 'model'))) : '')
    + (function(){const se=_gl.self_eval||{};return se.label ? ('<p>产物自评：<b>' + esc(String(se.label)) + '</b>' + (se.reason ? ('　' + esc(String(se.reason))) : '') + '</p>') : '';})()
    + (_gl.reason ? ('<p>评语：' + esc(String(_gl.reason)) + '</p>') : '')
    + '<p class="signoff-hint">总验证检查规则验证 / AI 双评 / 外部基准；只有总验证完成后才自动进入人类签署。</p></div>');
  const _benchNotice = (_extEditSection === 'benchmark')
    ? ('<div class="signoff-auto" style="margin:8px 0">'
       + '<p class="signoff-hint">外部验证自动完成；结果自动进入「人类签署」待签署库。外部基准不是最终真值，人类签署为最高权威。</p></div>')
    : '';
  box.innerHTML = _guardianHtml + _extEditorHtml() + _benchNotice + _extSectionResultsHtml();
}

async function loadExternalValidation() {
  const box = document.querySelector('#external-body');
  if (!box) return;
  box.innerHTML = '<p class="signoff-hint">读取中…</p>';
  try {
    const j = await api('/api/external/validation');
    if (!j || !j.ok) throw new Error((j && j.error) || '读取失败');
    _extData = j;
    const c = await api('/api/external/config');
    _extCfg = (c && c.config) || {};
    _extLibs = {};
    for (const m of ['rules','ai','benchmark','guardian']) {
      const x = await api('/api/external/module/' + m);
      _extLibs[m] = (x && x.lib) || {};
    }
    _extDetail = null;
    renderExternalValidation();
  } catch (e) {
    box.innerHTML = '<p class="signoff-hint">读取失败：' + esc(String(e && e.message || e)) + '</p>';
  }
}

function openExternalEditor(sec) {
  _extEditSection = String(sec || '');
  _extFilterStatus = 'all'; _extFilterHuman = 'all';
  _extDetail = null;
  renderExternalValidation();
}

function _extOverallComment(sec, rec) {
  const q = String(rec.question || '').slice(0, 50);
  const a = String(rec.answer_excerpt || '（空）').slice(0, 50);
  const base = '针对问题「' + q + '」，答案摘要「' + a + '」。';
  if (sec === 'guardian') {
    const se = rec.self_eval || {};
    return base + 'DSH Agent 总验证 ' + String(rec.status || '未记录') + '，自评 ' + String(se.label || '未记录')
      + '。总验证检查规则、AI双评、外部基准的一致性；人类签署保留最终决定。';
  }
  if (sec === 'benchmark') {
    return base + '基准判定为 ' + String(rec.verdict || '未判定') + '；来源 ' + String(rec.source || '未记录')
      + '。AI 代理基准不是外部真值，仅作自动参考。';
  }
  const st = String(rec.status || '未记录');
  const auth = String(rec.authority || '未记录');
  if (sec === 'rules') {
    return base + '规则验证状态 ' + st + '，权威 ' + auth
      + '。规则层只检查答案/证据/不确定性是否存在，不等同于答案正确。';
  }
  return base + 'AI 双评状态 ' + st + '，权威 ' + auth
    + '；DSH=' + String((rec.ai || {}).dsh || '-') + '，Qwen=' + String((rec.ai || {}).qwen || '-')
    + '。AI 双评为代理评审，不是外部真值。';
}

function showExternalDetail(module, index, runId) {
  const sec = String(module || '');
  const _all = _extResultsFor(sec);
  let rec = runId
    ? _all.find(function (x) { return String(x.run_id || x.case_id || '') === String(runId); })
    : _all[Number(index)];
  const det = document.querySelector('#detail');
  if (!det || !rec) return;
  const title = document.querySelector('#detail-title');
  const meta = document.querySelector('#detail-meta');
  const body = document.querySelector('#detail-body');
  const moduleName = { rules: '规则验证', ai: 'AI 双评', benchmark: '外部基准', guardian: 'DSH Agent 总验证' }[sec] || sec;
  if (title) title.textContent = '外部验证 · ' + moduleName + ' 明细';
  if (meta) meta.textContent = '记录 ' + (Number(index) + 1) + ' / ' + _extResultsFor(sec).length;
  let h = '<h3>' + _sigEsc(moduleName) + '</h3>'
    + '<p>问题：' + _sigEsc(rec.question || '') + '</p>'
    + '<p>答案摘要：' + _sigEsc(rec.answer_excerpt || '（空）') + '</p>';
  if (sec === 'guardian') {
    const _se = rec.self_eval || {};
    h += '<p>run_id：' + _sigEsc(rec.run_id || '-') + '　时间：' + _sigEsc(rec.completed_at || '-') + '</p>'
      + '<p>总验证：<b>' + _sigEsc(rec.status || '') + '</b>　权威：' + _sigEsc(rec.authority || '') + '</p>'
      + '<p>产物自评：<b>' + _sigEsc(_se.label || '未记录（历史记录）') + '</b>　' + _sigEsc(_se.reason || '') + '</p>'
      + '<p>执行器：' + _sigEsc(rec.runner || 'model') + '　会话：' + _sigEsc(rec.agent_session_id || '-') + '　人类：' + _sigEsc(_guardianHumanText(rec)) + '</p>'
      + '<p>规则：' + _sigEsc(rec.rules || '-') + '　AI：' + _sigEsc(rec.ai || '-') + '　外部基准：' + _sigEsc(rec.benchmark || '-') + '</p>'
      + '<p>总评语：' + _sigEsc(rec.reason || '') + '</p>';
  } else if (sec === 'benchmark') {
    const _su = String(rec.source_url || '');
    h += '<p>问题：' + _sigEsc(rec.question || '') + '</p>'
      + '<p>结论：<b>' + _sigEsc(rec.verdict || '') + '</b>　人类：' + _sigEsc(_extHumanText(rec)) + '</p>'
      + '<p>来源：' + _sigEsc(rec.source || '') + (rec.ingested_at ? ('　入库：' + _sigEsc(rec.ingested_at)) : '') + '</p>'
      + (_su && /^https?:\/\//.test(_su) ? ('<p>外部来源：<a href="' + _sigEsc(_su) + '" target="_blank" rel="noopener">' + _sigEsc(_su) + '</a></p>') : '')
      + '<p>参考答案：' + _sigEsc(rec.reference || '-') + '　严格通过：' + _sigEsc(String(rec.strict_pass)) + '</p>'
      + '<p>模式：' + _sigEsc(rec.mode || '') + '　case：' + _sigEsc(rec.case_id || '') + '</p>';
  } else {
    h += '<p>case_id：' + _sigEsc(rec.case_id || '') + '</p>'
      + '<p>模式：' + _sigEsc(rec.mode || '') + '</p>'
      + '<p>状态：' + _sigEsc(rec.status || '') + '　权威：' + _sigEsc(rec.authority || '') + '</p>'
      + '<p>规则状态：' + _sigEsc(rec.deterministic_status || '-') + '　需人类签署：' + _sigEsc(String(rec.human_required)) + '　人类：' + _sigEsc(_extHumanText(rec)) + '</p>'
      + '<p>DSH：' + _sigEsc((rec.ai || {}).dsh || '-') + '　Qwen：' + _sigEsc((rec.ai || {}).qwen || '-') + '</p>';
  }
  h += '<div class="signoff-auto"><h4>综合评语</h4><p>' + _sigEsc(_extOverallComment(sec, rec)) + '</p></div>';
  if (body) body.innerHTML = h;
  det.classList.remove('hidden');
}

function openExternalEditor(sec) {
  _extEditSection = String(sec || '');
  renderExternalValidation();
}

async function saveExternalConfig(sec) {
  const cfg = { rules: {}, ai: {}, benchmark: {}, guardian: {} };
  const rev = [];
  document.querySelectorAll('[data-ext-field]').forEach(function (el) {
    const parts = String(el.getAttribute('data-ext-field') || '').split('.');
    if (parts.length !== 2) return;
    const secName = parts[0], key = parts[1];
    if (secName === 'ai' && (key === 'dsh' || key === 'qwen')) {
      if (el.checked) rev.push(key);
      return;
    }
    if (el.type === 'checkbox') cfg[secName][key] = !!el.checked;
    else if (el.type === 'number') cfg[secName][key] = Number(el.value || 0);
    else cfg[secName][key] = String(el.value || '');
  });
  cfg.ai.reviewers = rev;
  const payload = {};
  payload[sec] = cfg[sec];
  try {
    const j = await api('/api/external/config', { method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload) });
    if (!j || !j.ok) throw new Error((j && j.error) || '保存失败');
    _extEditSection = sec;
    _extSaveMsg = '已保存 ' + new Date().toLocaleTimeString();
    await loadExternalValidation();
  } catch (e) {
    const box = document.querySelector('#external-body');
    if (box) box.innerHTML = '<p class="signoff-hint">保存失败：' + _sigEsc(e && e.message || e) + '</p>';
  }
}

document.addEventListener('change', function (e) {
  const el = e.target && e.target.closest ? e.target.closest('[data-ext-field]') : null;
  if (!el) return;
  saveExternalConfig(_extEditSection);
});

document.addEventListener('click', function (e) {
  const b = e.target && e.target.closest ? e.target.closest('[data-ext-action]') : null;
  if (!b) return;
  const a = b.getAttribute('data-ext-action');
  if (a === 'refresh') loadExternalValidation();
  else if (a === 'edit') openExternalEditor(b.getAttribute('data-section') || '');
  else if (a === 'save') saveExternalConfig(b.getAttribute('data-section') || _extEditSection);
  else if (a === 'cancel') { _extEditSection = ''; renderExternalValidation(); }
  else if (a === 'detail') { showExternalDetail(b.getAttribute('data-module') || '', b.getAttribute('data-index') || 0, b.getAttribute('data-run-id') || ''); }
  else if (a === 'detail-back') { _extDetail = null; renderExternalValidation(); }
  else if (a === 'guardian-export' || a === 'module-export') {
    const _sec = b.getAttribute('data-module') || 'guardian';
    const lib = (_extLibs || {})[_sec] || {};
    const blob = new Blob([JSON.stringify(lib, null, 2)], { type: 'application/json' });
    const u = URL.createObjectURL(blob); const a2 = document.createElement('a');
    a2.href = u; a2.download = 'dgtf_' + _sec + '_library.json';
    document.body.appendChild(a2); a2.click(); a2.remove();
    setTimeout(function () { URL.revokeObjectURL(u); }, 1000);
  }
});

document.addEventListener('change', function (e) {
  const id = e.target && e.target.id;
  if (id === 'guardian-filter-status') { _guardianFilterStatus = e.target.value || 'all'; renderExternalValidation(); }
  else if (id === 'guardian-filter-runner') { _guardianFilterRunner = e.target.value || 'all'; renderExternalValidation(); }
  else if (id === 'ext-filter-status') { _extFilterStatus = e.target.value || 'all'; renderExternalValidation(); }
  else if (id === 'ext-filter-human') { _extFilterHuman = e.target.value || 'all'; renderExternalValidation(); }
});

/* 不在 pagehide/beforeunload 自动停服务，避免“自己断掉”。
   停止服务请运行 scripts/stop_app.ps1。 */
function _setPowerMenu(open) {
  const m = document.querySelector('#power-menu');
  if (m) m.classList.toggle('hidden', !open);
}
function _currentToken() {
  try { return new URLSearchParams(location.search).get('t') || ''; } catch (_) { return ''; }
}
async function shutdownFromPower() {
  if (!confirm('确认关机？将停止 App 和 LAN TSA，并尝试关闭本标签页。')) return;
  _setPowerMenu(false);
  try {
    await api('/api/app/shutdown', { method: 'POST', body: JSON.stringify({ reason: 'power-shutdown' }) });
  } catch (_) {}
  setTimeout(function () {
    try { window.close(); } catch (_) {}
    if (!window.closed) {
      document.body.innerHTML = '<div style="padding:40px;color:#ddd;background:#111;height:100vh">服务已关闭。浏览器不允许脚本关闭未由脚本打开的标签页，请手动关闭本标签。</div>';
    }
  }, 800);
}
async function restartFromPower() {
  if (!confirm('确认重启？当前标签页会自动重新加载。')) return;
  _setPowerMenu(false);
  try {
    await api('/api/app/restart', { method: 'POST', body: JSON.stringify({ reason: 'power-restart' }) });
  } catch (e) {
    alert('重启请求失败：' + (e && e.message || e));
    return;
  }
  const token = _currentToken();
  const deadline = Date.now() + 120000;
  const poll = function () {
    fetch('/api/health?t=' + encodeURIComponent(token), { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.ok) { location.reload(); return; }
        throw new Error('not ready');
      })
      .catch(function () {
        if (Date.now() < deadline) setTimeout(poll, 1000);
        else alert('重启超时，请用快捷方式重新打开。');
      });
  };
  setTimeout(poll, 1000);
}
document.addEventListener('click', function (e) {
  const menu = document.querySelector('#power-menu');
  const btn = e.target && e.target.closest ? e.target.closest('#close-service-btn') : null;
  if (btn) { e.preventDefault(); _setPowerMenu(menu && menu.classList.contains('hidden')); return; }
  const act = e.target && e.target.closest ? e.target.closest('[data-power-action]') : null;
  if (act) {
    e.preventDefault();
    if (act.getAttribute('data-power-action') === 'shutdown') shutdownFromPower();
    else if (act.getAttribute('data-power-action') === 'restart') restartFromPower();
    return;
  }
  if (menu && !menu.classList.contains('hidden') && !menu.contains(e.target)) _setPowerMenu(false);
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') _setPowerMenu(false);
});
document.addEventListener('DOMContentLoaded', function () {
  try {
    ensureCsrf().catch(function () {});
    if (new URLSearchParams(location.search).has('e2e')) return;
    ensureCsrf().then(function (t) {
      return fetch('/api/app/cancel-shutdown', {
        method: 'POST', keepalive: true,
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': t },
        body: '{}'
      });
    }).catch(function () {});
  } catch (_) {}
});
document.addEventListener('DOMContentLoaded', init);

/* 历史会话选择器独立预热（不依赖 init 是否提前退出） */
function warmSessionPickersNow() {
  try { if (document.querySelector('#sa-history-select')) loadSaHistoryOptions(); } catch (_) {}
  try { if (document.querySelector('#dsh-history-select')) loadDshChats(); } catch (_) {}
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', warmSessionPickersNow);
} else {
  warmSessionPickersNow();
}
/* ── Super Agent 调度台实时显示 ───────────────────────── */
let _saUnifiedKey = "";
let _saPinnedId = "";
let _saPinnedChild = "";
function _saRenderChildren(children, sources, pending, failed) {
  const grid = document.getElementById("sa-child-grid");
  if (!grid) return;
  grid.textContent = "";
  const answers = {};
  (sources || []).forEach(function (x) {
    if (x && x.session && x.answer) answers[String(x.session)] = String(x.answer);
  });
  const done = new Set(Object.keys(answers));
  const rows = (children && children.length) ? children : [];
  if (!rows.length) {
    const s = document.createElement("span");
    s.className = "sa-child muted"; s.textContent = "无已登记子会话";
    grid.appendChild(s); return;
  }
  rows.forEach(function (c) {
    const name = String((c && (c.name || c.session_id)) || "");
    const el = document.createElement("span");
    el.className = "sa-child";
    const dot = document.createElement("span");
    dot.className = "sa-child-dot";
    el.appendChild(dot);
    let label = "空闲";
    if (pending > 0) { el.classList.add("running"); label = "执行中"; }
    else if (failed) { el.classList.add("error"); label = "失败"; }
    else if (done.has(name)) { el.classList.add("done"); label = "完成"; }
    el.appendChild(document.createTextNode(name + " · " + label));
    if (answers[name]) {
      el.style.cursor = "pointer";
      el.title = "点击查看 " + name + " 的独立输出";
      if (name === _saPinnedChild) el.classList.add("selected");
      el.addEventListener("click", function () {
        _saPinnedChild = name; _saPinnedId = ""; _saUnifiedKey = "";
        pollSuperAgentUnified();
      });
    }
    grid.appendChild(el);
  });
}
function _saRenderLive(live, pending) {
  const el = document.getElementById("sa-child-live");
  if (!el) return "";
  const rows = (live || []).filter(function (x) { return x && (x.text || x.running); });
  if (!rows.length) {
    el.textContent = pending ? "子会话实时输出：等待首个 token…" : "子会话实时输出：—";
    return "";
  }
  el.textContent = "子会话实时输出：" + rows.map(function (x) {
    let body = String(x.text || "").replace(/\s+/g, " ").slice(0, 80);
    if (x.running && String(x.role || "") !== "assistant") body = "等待输出…";
    return String(x.name || "子") + (x.running ? "·执行中" : "·完成") + "：" + body;
  }).join("  |  ");
  return rows.map(function (x) { return String(x.text || "").slice(-40); }).join("|");
}
function _saRenderPlanProgress(lastRow) {
  const el = document.getElementById("sa-plan-pipeline");
  if (!el) return "";
  const plan = (lastRow && lastRow.plan) || {};
  const steps = plan.steps || [];
  if (!steps.length) { el.textContent = ""; return ""; }
  const labels = {govern: "治理", dispatch_parallel: "派发", collect: "收集",
    unify: "统一", learn: "学习", restore_main: "恢复"};
  let idx = Number(plan.step_index || 0);
  if (String(lastRow.status || "") === "done") idx = steps.length;
  el.textContent = "";
  steps.forEach(function (name, i) {
    const s = document.createElement("span");
    s.className = "sa-plan-step";
    if (i < idx) s.classList.add("done");
    else if (i === idx && idx < steps.length) s.classList.add("active");
    s.textContent = labels[name] || name;
    el.appendChild(s);
  });
  return steps.join(",") + "|" + idx + "|" + String(lastRow.status || "");
}
function _saRenderPolicy(d) {
  const el = document.getElementById("sa-policy");
  if (!el) return "";
  const p = (d && d.policy) || {};
  const txt = "策略：并行 " + String(p.max_children || 3) + " 子会话"
    + " · 超时 " + String(p.child_timeout_s || 120) + "s"
    + " · 重试 " + String(p.max_retries || 2)
    + (p.restore_main ? " · 主会话恢复" : "")
    + " · " + String(p.executor || "dsh-multi-child-session");
  el.textContent = txt;
  return txt;
}
function _saRenderGovernance(e) {
  const el = document.getElementById("sa-governance");
  if (!el) return "";
  const gov = (e && e.governance) || {};
  const dsh = (e && e.dsh) || {};
  const errs = (e && e.turn_errors) || [];
  const acc = (e && e.acceptance) || {};
  const txt = "治理：" + String(gov.policy || gov.reason || "待命")
    + " · 执行器 " + String(gov.executor || "—")
    + " · DSH " + String(dsh.mode || "—")
    + " · 错误 " + String(errs.length || 0)
    + (acc.four_party ? " · 四者闭环 ✓" : "");
  el.textContent = txt;
  return txt;
}
function _saRenderRoles(e) {
  const el = document.getElementById("sa-roles");
  if (!el) return "";
  const acc = (e && e.acceptance) || {};
  const eng = (e && e.engine) || {};
  const gov = (e && e.governance) || {};
  const lea = (e && e.learning) || {};
  const dsh = (e && e.dsh) || {};
  const vals = [
    ["引擎", !!(eng.answer || acc.engine), eng.status || ""],
    ["治理", !!(gov.executor || acc.four_party), gov.reason || gov.policy || ""],
    ["App", !!(acc.app_evidence || (e && e.app && e.app.latest_file)), "证据"],
    ["DSH", !!(acc.dsh_executed || dsh.executed), dsh.mode || ""],
    ["学习", !!(acc.super_agent_learning || lea.recorded), lea.category || ""]
  ];
  const chips = el.querySelectorAll(".sa-role");
  let sig = "";
  vals.forEach(function (v, i) {
    const c = chips[i];
    if (!c) return;
    c.classList.toggle("ok", !!v[1]);
    c.classList.toggle("no", !v[1]);
    c.title = String(v[2] || "");
    sig += (v[1] ? "1" : "0");
  });
  return sig;
}
function _saFmtClock(ts) {
  const n = Number(ts || 0);
  if (!n) return "";
  const d = new Date(n * 1000);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
function _saRenderHistory(rows) {
  const el = document.getElementById("sa-task-history");
  if (!el) return "";
  el.textContent = "";
  const recent = (rows || []).slice(-5).reverse();
  if (!recent.length) {
    const s = document.createElement("span");
    s.className = "muted"; s.textContent = "暂无任务";
    el.appendChild(s); return "";
  }
  recent.forEach(function (row) {
    const status = String((row && row.status) || "pending");
    const line = document.createElement("div");
    line.className = "sa-history-row " + (status === "done" ? "done"
      : (status === "failed" ? "failed" : "running"));
    if (String(row.id || "") === _saPinnedId) line.classList.add("selected");
    line.style.cursor = "pointer";
    line.title = "点击查看该任务输出";
    line.addEventListener("click", function () {
      _saPinnedId = String(row.id || "");
      _saPinnedChild = "";
      _saUnifiedKey = "";
      pollSuperAgentUnified();
    });
    const dot = document.createElement("span"); dot.className = "sa-history-dot";
    const id = document.createElement("span"); id.className = "sa-history-id";
    id.textContent = String((row && row.id) || "").replace("dshq-", "");
    const msg = document.createElement("span"); msg.className = "sa-history-msg";
    const text = String((row && (row.answer || row.task || row.error)) || "");
    msg.textContent = (status === "done" ? "完成 · " : (status === "failed" ? "失败 · " : "运行中 · "))
      + text.replace(/\s+/g, " ").slice(0, 90);
    const tm = document.createElement("span"); tm.className = "sa-history-time";
    tm.textContent = row && row.elapsed_s ? (row.elapsed_s + "s")
      : _saFmtClock(row && (row.finished_at || row.started_at || row.created));
    line.appendChild(dot); line.appendChild(id); line.appendChild(msg); line.appendChild(tm);
    el.appendChild(line);
  });
  return recent.map(function (x) { return String((x && x.id) || "") + ":" + String((x && x.status) || ""); }).join("|");
}
function _saRenderHome(d) {
  const chip = document.getElementById("home-sa-state");
  const last = document.getElementById("home-sa-last");
  const grid = document.getElementById("home-sa-children");
  if (!chip || !last || !grid) return "";
  const pending = Number((d && d.pending) || 0);
  const latest = (d && d.latest) || {};
  const u = latest.super_agent_unified || {};
  const qrows = (d && d.queue) || [];
  let qlast = null;
  for (let i = qrows.length - 1; i >= 0; i--) {
    if (qrows[i] && qrows[i].answer) { qlast = qrows[i]; break; }
  }
  const failed = qrows.length && String(qrows[qrows.length - 1].status) === "failed";
  const st = pending ? "running" : (failed ? "failed"
    : (latest.acceptance ? "done" : "idle"));
  chip.className = "sa-chip " + st;
  chip.textContent = st === "running" ? "运行中" : (st === "failed" ? "需重试"
    : (st === "done" ? "已完成" : "待命"));
  const ans = String((qlast && qlast.answer) || u.unified_answer
    || latest.final_answer || "—").replace(/\s+/g, " ").slice(0, 120);
  last.textContent = "最近：" + ans;
  const sources = u.sources || [];
  const done = new Set(sources.map(function (x) { return String((x && x.session) || ""); }));
  grid.textContent = "";
  ((d && d.children) || []).forEach(function (c) {
    const name = String((c && (c.name || c.session_id)) || "");
    const el = document.createElement("span");
    el.className = "home-sa-child " + (pending ? "running" : (done.has(name) ? "done" : ""));
    el.textContent = name + (done.has(name) ? " · 完成" : (pending ? " · 执行中" : ""));
    grid.appendChild(el);
  });
  return st + "|" + ans;
}
async function pollSuperAgentUnified() {
  const txt = document.getElementById("super-agent-unified-text");
  const src = document.getElementById("super-agent-unified-sources");
  const chip = document.getElementById("sa-state-chip");
  const meta = document.getElementById("sa-console-meta");
  if (!txt) return;
  if (document.visibilityState === "hidden") return;
  if (window._saUnifiedBusy) return;
  window._saUnifiedBusy = true;
  try {
    const d = await api("/api/agent/closed_loop/state");
    const pending = Number((d && d.pending) || 0);
    const qrows0 = (d && d.queue) || [];
    const lastRow = qrows0.length ? (qrows0[qrows0.length - 1] || {}) : {};
    const failed = String(lastRow.status || "") === "failed";
    const st = pending ? "running" : (failed ? "failed" : ((d && d.state) || "idle"));
    const e = (d && d.latest) || {};
    const u = e.super_agent_unified || {};
    let ans = String(u.unified_answer || e.final_answer
      || (e.engine || {}).answer || "").trim();
    let qAns = "";
    let qId = "";
    const qrows = (d && d.queue) || [];
    for (let i = qrows.length - 1; i >= 0; i--) {
      const row = qrows[i] || {};
      if (row.status === "done" && row.answer
          && String(row.answer).indexOf("Super Agent 统一输出") === 0) {
        qAns = String(row.answer); qId = String(row.id || ""); break;
      }
    }
    if (qAns) ans = qAns;
    let pinnedRow = null;
    if (_saPinnedId) {
      pinnedRow = qrows.find(function (x) { return String(x.id || "") === _saPinnedId; }) || null;
      if (pinnedRow && (pinnedRow.answer || pinnedRow.error)) {
        ans = String(pinnedRow.answer || pinnedRow.error || "");
        qId = String(pinnedRow.id || qId);
      } else if (!pinnedRow) {
        _saPinnedId = "";
      }
    }
    let pinnedChild = null;
    if (_saPinnedChild) {
      pinnedChild = (u.sources || []).find(function (x) {
        return String((x && x.session) || "") === _saPinnedChild;
      }) || null;
      if (pinnedChild && pinnedChild.answer) {
        ans = String(pinnedChild.answer);
      } else {
        _saPinnedChild = "";
        pinnedChild = null;
      }
    }
    const latestBtn = document.getElementById("sa-latest-btn");
    if (latestBtn) latestBtn.classList.toggle("hidden", !(_saPinnedId || _saPinnedChild));
    if (chip) {
      chip.className = "sa-chip " + st;
      chip.textContent = st === "running" ? "运行中"
        : (st === "failed" ? "需重试" : (st === "done" ? "已完成" : "空闲"));
    }
    const retry = document.getElementById("sa-retry-btn");
    if (retry) {
      retry.classList.toggle("hidden", !failed);
      if (failed && lastRow.task) retry.dataset.task = String(lastRow.task);
    }
    let runElapsed = Number(lastRow.elapsed_s || 0);
    if (pending && lastRow.started_at) {
      runElapsed = Math.max(0, Math.round(Date.now() / 1000 - Number(lastRow.started_at)));
    }
    const feed = document.getElementById("super-agent-unified-feed");
    if (feed) feed.classList.toggle("running", st === "running");
    if (meta) {
      const base = String(((d && d.dsh) || {}).base || "");
      let mt = (base ? base.replace(/^https?:\/\//, "") : "DSH —")
        + " · 队列 " + pending;
      if (runElapsed) mt += " · " + runElapsed + "s";
      const _steps = (lastRow.plan && lastRow.plan.steps) || [];
      if (_steps.length) {
        const _idx = Number(lastRow.plan.step_index || 0);
        mt += " · plan " + (_idx > 0 ? (_idx + "/" + _steps.length) : (_steps.length + "步"));
      }
      if (_saPinnedId) mt = "历史 · " + mt;
      if (_saPinnedChild) mt = _saPinnedChild + " · 独立输出 · " + mt;
      if (failed && lastRow.error) mt += " · " + String(lastRow.error).slice(0, 45);
      else if (e.run_id) mt += " · " + String(e.run_id).slice(0, 22);
      meta.textContent = mt;
    }
    _saRenderChildren((d && d.children) || [], u.sources || [], pending, failed);
    const rolesKey = _saRenderRoles(e);
    const govKey = _saRenderGovernance(e);
    const policyKey = _saRenderPolicy(d);
    let planRow = null;
    for (let _i = qrows.length - 1; _i >= 0; _i--) {
      const _p = qrows[_i] && qrows[_i].plan;
      if (_p && (_p.steps || []).length) { planRow = qrows[_i]; break; }
    }
    const planProgressKey = _saRenderPlanProgress(planRow);
    const homeKey = _saRenderHome(d);
    const liveKey = _saRenderLive((d && d.live) || [], pending);
    const histKey = _saRenderHistory(qrows);
    const srcNames = ((u.sources || []).map(function (x) { return x.session; })
      .filter(Boolean).join(" / ")) || ((e.dsh || {}).session_label || "");
    const key = String(e.run_id || "") + "|" + ans + "|" + pending + "|" + qId + "|" + st + "|" + liveKey + "|" + runElapsed + "|" + histKey + "|" + rolesKey + "|" + govKey + "|" + policyKey + "|" + planProgressKey + "|" + homeKey + "|" + _saPinnedId + "|" + _saPinnedChild;
    if (key === _saUnifiedKey) return;
    _saUnifiedKey = key;
    txt.textContent = ans || "暂无统一输出";
    src.textContent = (qId ? "queue=" + qId : (e.run_id ? "run=" + e.run_id : "—"))
      + (srcNames ? " · 来源：" + srcNames : "")
      + " · " + String((e.dsh || {}).mode || "");
  } catch (e) {
    txt.textContent = "调度台读取失败：" + String(e.message || e).slice(0, 120);
  } finally {
    window._saUnifiedBusy = false;
  }
}
async function loadLocalJobs() {
  const box = document.getElementById("sa-local-jobs");
  if (!box) return;
  try {
    const r = await api("/api/agent/local/jobs");
    const _lim = document.getElementById("sa-jobs-limit");
    if (_lim && r && r.max_concurrent != null) {
      _lim.textContent = "并发上限 " + String(r.max_concurrent);
      const _ci = document.getElementById("sa-concurrency-input");
      if (_ci && document.activeElement !== _ci) {
        _ci.value = String(r.max_concurrent);
      }
    }
    const jobs = (r && r.jobs) || [];
    if (!jobs.length) {
      box.innerHTML = '<span class="muted">暂无运行中任务</span>';
      return;
    }
    box.innerHTML = jobs.map(function (j) {
      const p = j.progress || {};
      const meta = '本地 ' + esc(String(j.local_session_id || ''))
        + ' · DSH ' + esc(String(j.dsh_session_id || '').slice(0, 12))
        + (j.status === 'queued' ? (' · 排队中 · 第 ' + esc(String(j.queue_position || 1)) + ' 位') : '')
        + (p.elapsed_s != null ? (' · 已运行 ' + esc(String(p.elapsed_s)) + 's') : '')
        + (p.messages != null ? (' · 消息 ' + esc(String(p.messages)) + ' 条') : '');
      return '<div class="sa-local-job"><div class="sa-local-job-task">'
        + esc(String(j.task || '')) + '</div><div class="sa-local-job-meta">' + meta + '</div>'
        + '<button class="ghost sa-local-job-cancel" data-sid="'
        + esc(String(j.local_session_id || '')) + '">取消</button></div>';
    }).join('');
    box.querySelectorAll('.sa-local-job-cancel').forEach(function (b) {
      b.addEventListener('click', async function () {
        b.disabled = true;
        try {
          await api('/api/agent/local/chat/cancel', {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({local_session_id: b.dataset.sid}),
            timeout_ms: 30000});
        } catch (_) {}
        loadLocalJobs();
      });
    });
  } catch (_) {}
}
async function loadSuperAgentArchitecture() {
  const box = document.getElementById("sa-architecture");
  if (!box) return;
  try {
    const r = await api("/api/agent/orchestration/architecture");
    const a = (r && r.architecture) || {};
    const layers = Array.isArray(a.layers) ? a.layers : null;
    const pipe = a.pipeline || ["治理决策", "子会话并行执行", "收集结果",
      "统一输出", "学习回写", "恢复主会话"];
    box.textContent = "";
    if (layers && layers.length) {
      layers.forEach(function (x, i) {
        if (i) {
          const arrow = document.createElement("span");
          arrow.className = "sa-arch-arrow"; arrow.textContent = "→";
          box.appendChild(arrow);
        }
        const node = document.createElement("span");
        node.className = "sa-arch-node";
        node.textContent = String((x && x.id) || i) + " "
          + String((x && x.title) || "");
        if (x && x.module) node.title = String(x.module) + " · "
          + String(x.contract || "");
        box.appendChild(node);
      });
    } else {
      pipe.forEach(function (name, i) {
        if (i) {
          const arrow = document.createElement("span");
          arrow.className = "sa-arch-arrow"; arrow.textContent = "→";
          box.appendChild(arrow);
        }
        const node = document.createElement("span");
        node.className = "sa-arch-node"; node.textContent = name;
        box.appendChild(node);
      });
    }
    const meta = document.createElement("div");
    meta.className = "sa-arch-meta";
    meta.textContent = "引擎 " + String((a.engines || a.backends || []).join(" / "))
      + " · " + String(((a.policy || {}).mode) || "")
      + (layers && layers.length ? (" · " + layers.length + " 层") : "");
    box.appendChild(meta);
    try {
      const st = await api("/api/super_agent/unified/status");
      const latest = (st && st.latest) || {};
      const arch = latest.arch || {};
      const ext = arch.external || {};
      const rid = String(arch.run_id || latest.id || "");
      if (rid) {
        const line = document.createElement("div");
        line.className = "sa-arch-meta";
        line.textContent = "外部验证：" + String(ext.status || "unverified")
          + " · 最近 run " + rid.slice(0, 22)
          + (arch.legacy ? " · 旧链信封" : "");
        box.appendChild(line);
        const _nat = arch.native || {};
        if (_nat && _nat.control_plane) {
          const _nl = document.createElement("div");
          _nl.className = "sa-arch-meta";
          const _fr = _nat.frames || {};
          const _sched = _nat.schedule_trace || {};
          _nl.textContent = "DGTF native：" + String(_nat.control_plane)
            + " · 帧栈 " + (_fr.root_done ? "root_done" : (String(_fr.depth || 0) + " 层"))
            + (_sched.quality != null ? (" · 调度质量 " + String(_sched.quality)) : "")
            + (_nat.status ? (" · " + String(_nat.status)) : "");
          box.appendChild(_nl);
        }
        const _orch = arch.orchestration || {};
        if (_orch && _orch.plan && (_orch.plan.nodes || []).length) {
          const _on = document.createElement("div");
          _on.className = "sa-arch-meta";
          const _pn = _orch.plan.nodes || [];
          const _eng = _pn.map(function (n) { return String(n.engine || "-"); });
          const _failed = (_orch.failed || []).length;
          const _skipped = (_orch.skipped || []).length;
          _on.textContent = "编排：" + String(_orch.mode || "shadow")
            + " · " + _pn.length + " 节点 [" + _eng.join(" -> ") + "]"
            + (_failed ? (" · 失败 " + _failed) : "")
            + (_skipped ? (" · 跳过 " + _skipped) : "");
          box.appendChild(_on);
        }
        if ((arch.publication || {}).published) {
          const bar = document.createElement("div");
          bar.className = "sa-arch-meta";
          [["pass", "签署通过"], ["partial", "部分通过"], ["fail", "不通过"]]
            .forEach(function (pair) {
              const b = document.createElement("button");
              b.className = "ghost";
              b.style.cssText = "font-size:10px;padding:1px 8px;margin-right:6px";
              b.textContent = pair[1];
              b.onclick = async function () {
                b.disabled = true;
                try {
                  await api("/api/super_agent/arch/signoff", {
                    method: "POST",
                    headers: {"Content-Type": "application/json"},
                    body: JSON.stringify({run_id: rid, label: pair[0],
                                          note: "架构卡人工签署"}),
                    timeout_ms: 30000});
                } catch (_) {}
                loadSuperAgentArchitecture();
              };
              bar.appendChild(b);
            });
          box.appendChild(bar);
        }
      }
    } catch (_) {}
  } catch (e) {
    box.textContent = "架构读取失败：" + String(e.message || e).slice(0, 100);
  }
}
let _saControlLastId = "";
let _saControlActionDone = "";
let _saControlRecoverId = "";
function _saCtrlText(v) {
  return String(v == null ? "" : v);
}
function _saControlRender(run) {
  const st = document.getElementById("sa-unified-status");
  const tl = document.getElementById("sa-unified-timeline");
  const lab = document.getElementById("sa-unified-mode-label");
  if (!st || !tl) return;
  const health = document.getElementById("sa-unified-health");
  if (health) {
    const c = (run && run.components) || {};
    health.textContent = "组件：App " + (c.app ? "✓" : "✕")
      + " · DSH " + (c.dsh ? "✓" : "✕")
      + " · 子会话 " + _saCtrlText(c.children || 0)
      + " · 本地模型 " + (c.local_model ? "✓" : "✕")
      + " · App守护 " + (c.app_supervisor ? "✓" : "✕");
  }
  if (!run) { st.textContent = "暂无任务"; tl.textContent = ""; return; }
  const kind = String(run.kind || "");
  const status = String(run.status || "idle");
  const mode = String(run.mode || "auto");
  if (lab) lab.textContent = kind === "team" ? "团队并行调度"
    : (kind === "app_action" ? "App 接管" : "本地 / DSH 统一会话");
  let text = "";
  if (kind === "app_action") {
    text = "接管结果：" + _saCtrlText(run.final || "已执行 App 操作");
  } else if (kind === "v2") {
    const lanes = (run.activation || []).map(function (x) {
      return _saCtrlText((x && x.name) || x);
    }).join(" / ");
    text = "V2 主执行链 · " + status
      + (lanes ? ("\nLanes：" + lanes) : "")
      + (run.elapsed_s != null ? ("\n耗时 " + run.elapsed_s + "s") : "");
    if (run.final) text += "\n\n" + _saCtrlText(run.final);
  } else if (kind === "team") {
    text = "团队并行任务 · " + status
      + (run.queue_id ? (" · " + run.queue_id) : "")
      + "\n" + _saCtrlText(run.final || "已派发，等待子会话执行");
    if (Array.isArray(run.sources) && run.sources.length) {
      text += "\n子会话：" + run.sources.map(function (s) {
        return _saCtrlText((s && (s.session || s.name)) || "?")
          + (s && s.answer ? "·完成" : "");
      }).join(" / ");
    }
  } else {
    const p = run.progress || {};
    text = "统一会话 · " + (status === "running" ? "执行中"
      : (status === "queued" ? "排队中" : (status === "done" ? "完成" : status)))
      + "\n本地会话：" + _saCtrlText(run.local_session_id || "—")
      + " · DSH：" + _saCtrlText(String(run.dsh_session_id || "").slice(0, 18));
    if (status === "queued" || (run.queued && status === "running")) {
      text += "\n排队位置：" + _saCtrlText(run.position || (run.entry || {}).queue_position || 1);
    } else if (p.waiting_slot && status === "running") {
      text += "\n等待执行槽位…";
    } else if (p.elapsed_s != null) {
      text += "\n已运行 " + _saCtrlText(p.elapsed_s) + "s · 消息 "
        + _saCtrlText(p.messages || 0) + " 条";
    }
    if (run.final) text += "\n\n" + _saCtrlText(run.final);
  }
  const _dyn = [];
  if (run.profile) _dyn.push("profile=" + _saCtrlText(run.profile));
  if (run.permission) _dyn.push("permission=" + _saCtrlText(run.permission));
  if (run.task_class) _dyn.push("class=" + _saCtrlText(run.task_class));
  if (run.route_trace_id) _dyn.push("route=" + _saCtrlText(run.route_trace_id));
  if (run.trace_id) _dyn.push("action=" + _saCtrlText(run.trace_id));
  if (run.planned_backend) {
    _dyn.push("plan=" + _saCtrlText(run.planned_backend)
      + (run.effective_backend ? ("→actual=" + _saCtrlText(run.effective_backend)) : ""));
  }
  if (run.fast_path) _dyn.push("fast");
  if (_dyn.length) text += "\n动态：" + _dyn.join(" · ");
  try {
    const _evs = Array.isArray(run.evidence) ? run.evidence : [];
    const _w = _evs.find(function (e) {
      return e && e.tool === "write_file" && e.ok;
    });
    if (_w) {
      text += "\n写入校验：" + _saCtrlText(_w.path)
        + " · " + _saCtrlText(_w.bytes) + "B"
        + (_w.sha256 ? (" · sha256 " + String(_w.sha256).slice(0, 12)) : "");
    }
    const _sd = _evs.find(function (e) {
      return e && e.type === "source_delivery";
    });
    if (_sd) {
      text += "\n源码交付：" + _saCtrlText(_sd.branch || "")
        + " · " + String(_sd.commit || "").slice(0, 12)
        + (_sd.merged ? " · 已合并" : " · 待合并")
        + (_sd.ok === false ? (" · " + _saCtrlText(_sd.error || "失败")) : "");
    }
  } catch (_) {}
  st.textContent = text;
  const steps = Array.isArray(run.steps) ? run.steps : [];
  tl.innerHTML = steps.length ? steps.map(function (s) {
    const t = String((s && s.type) || "step");
    const detail = t === "tool" ? ("工具：" + _saCtrlText(s.name || "?"))
      : (t === "result" ? ("结果：" + (s.ok ? "成功" : "失败")) : t);
    return '<div class="sa-unified-step">#' + _saCtrlText((s && s.seq) || "")
      + " · " + esc(detail) + "</div>";
  }).join("") : "";
  const fl = run.four_loop || {};
  if (fl && Object.keys(fl).length) {
    const acc = fl.acceptance || {};
    const learn = fl.learning || {};
    tl.innerHTML += '<div class="sa-unified-step">四闭环 · 验收 '
      + (acc.four_party ? "四方通过" : "未完成")
      + " · 学习 " + (learn.recorded ? "已回写" : "未回写")
      + " · DSH " + (fl.dsh && fl.dsh.executed ? "已执行" : "未执行") + "</div>";
  }
  if (status === "done" && run.final) {
    tl.innerHTML += '<div class="sa-unified-final">' + esc(_saCtrlText(run.final)) + "</div>";
  }
}
const _SA_TL_SOURCE = {unified: "统一", local: "本地", dsh: "DSH", dsh_child: "子会话", team: "团队", four_loop: "四闭环", scheduler: "调度", app: "App"};
let _saTimelineEvents = [];
const _SA_TL_TYPE = {task: "任务", thinking: "思考", tool: "工具", command: "命令", result: "结果", output: "输出", status: "状态", session: "会话", scheduler: "调度", step: "步骤"};
function _saRenderTimeline(events, targetId, summaryId) {
  const tl = document.getElementById(targetId || "sa-unified-timeline");
  const sum = document.getElementById(summaryId || "sa-unified-summary");
  const filterEl = targetId ? null : document.getElementById("sa-unified-filter");
  if (!tl) return;
  if (Array.isArray(events)) _saTimelineEvents = events;
  const all = Array.isArray(_saTimelineEvents) ? _saTimelineEvents : [];
  const filter = String((filterEl && filterEl.value) || "all");
  const shown = filter === "all" ? all : all.filter(function (e) {
    return String(e.source || "") === filter;
  });
  if (sum && all.length) {
    const bySrc = {};
    all.forEach(function (e) {
      const k = _SA_TL_SOURCE[e.source] || e.source || "?";
      bySrc[k] = (bySrc[k] || 0) + 1;
    });
    sum.textContent = "共 " + all.length + " 条 · 显示 " + shown.length
      + " · " + Object.keys(bySrc).map(function (k) {
        return k + " " + bySrc[k];
      }).join(" · ");
  } else if (sum) {
    sum.textContent = "—";
  }
  if (!shown.length) {
    tl.innerHTML = '<div class="sa-unified-step">'
      + (all.length ? "当前来源暂无事件。" : "暂无汇聚过程；提交任务后会显示所有会话的思考、工具、命令和输出。")
      + "</div>";
    return;
  }
  tl.innerHTML = shown.map(function (e) {
    const src = _SA_TL_SOURCE[e.source] || e.source || "?";
    const typ = _SA_TL_TYPE[e.type] || e.type || "step";
    const head = '<span class="sa-tl-src">' + esc(src) + "</span>"
      + '<span class="sa-tl-type">' + esc(typ) + "</span>"
      + (e.status ? '<span class="sa-tl-status">' + esc(e.status) + "</span>" : "")
      + (e.session ? '<span class="sa-tl-session">' + esc(String(e.session).slice(0, 24)) + "</span>" : "");
    const title = e.title ? '<div class="sa-tl-title">' + esc(e.title) + "</div>" : "";
    const detail = e.detail ? '<div class="sa-tl-detail">' + esc(e.detail) + "</div>" : "";
    return '<div class="sa-unified-event sa-tl-' + esc(e.type || "step") + '">'
      + '<div class="sa-tl-head">' + head + "</div>" + title + detail + "</div>";
  }).join("");
}
function _saProcGroupOf(e) {
  const t = String((e && e.type) || "");
  if (t === "thinking") return "thinking";
  if (t === "tool") return "tool";
  if (t === "command") return "command";
  return "runtime";
}
function _saProcEventHtml(e) {
  const src = _SA_TL_SOURCE[e.source] || e.source || "?";
  const typ = _SA_TL_TYPE[e.type] || e.type || "step";
  const head = '<span class="sa-tl-src">' + esc(src) + "</span>"
    + '<span class="sa-tl-type">' + esc(typ) + "</span>"
    + (e.status ? '<span class="sa-tl-status">' + esc(e.status) + "</span>" : "")
    + (e.session ? '<span class="sa-tl-session">' + esc(String(e.session).slice(0, 24)) + "</span>" : "");
  const title = e.title ? '<div class="sa-tl-title">' + esc(e.title) + "</div>" : "";
  const detail = e.detail ? '<div class="sa-tl-detail">' + esc(e.detail) + "</div>" : "";
  return '<div class="sa-proc-ev"><div class="sa-tl-head">' + head + "</div>" + title + detail + "</div>";
}
function _saRenderDshStyleTimeline(events, targetId) {
  const box = document.getElementById(targetId || "sa-home-process");
  if (!box) return;
  const all = Array.isArray(events) ? events : [];
  const cats = [
    {key: "thinking", title: "思考过程", sub: "DSH 折叠卡"},
    {key: "tool", title: "工具调用", sub: "DSH 工具折叠卡"},
    {key: "command", title: "命令", sub: "DSH 工具卡"}
  ];
  const buckets = {thinking: [], tool: [], command: []};
  const others = [];
  all.forEach(function (e, i) {
    const typ = String(e.type || "");
    if (typ === "task") return;
    if (typ === "output" && e.source === "unified") return;
    if (typ === "result") buckets.tool.push(e);
    else if (buckets[typ]) buckets[typ].push(e);
    else others.push(e);
  });
  const _meta = function (e) {
    const src = _SA_TL_SOURCE[e.source] || e.source || "?";
    return '<div class="sa-dsh-ev-meta">' + esc(src)
      + (e.session ? (" · " + esc(String(e.session).slice(0, 22))) : "")
      + (e.status ? (" · " + esc(e.status)) : "") + "</div>";
  };
  const _card = function (e, i) {
    const typ = String(e.type || "");
    let ev = null;
    if (typ === "thinking") {
      ev = {type: "thinking", text: String(e.detail || e.title || "")};
    } else if (typ === "tool") {
      ev = {type: "tool_call", tool: String(e.title || "tool").replace(/^工具：/, ""),
            input: {description: String(e.detail || "")}};
    } else if (typ === "result") {
      ev = {type: "tool_result", status: (e.status === "error" ? "error" : "ok"),
            result: String(e.detail || e.title || "")};
    } else if (typ === "command") {
      ev = {type: "tool_call", tool: "命令",
            input: {description: String(e.title || "") + "\n" + String(e.detail || "")}};
    } else if (typ === "output") {
      ev = {type: "text", text: String(e.detail || e.title || "")};
    }
    if (!ev) {
      const line = String(e.title || e.detail || typ || "");
      return line ? ('<div class="rl-summary">' + esc(line) + "</div>") : "";
    }
    ev.seq = i + 1;
    return dshEventHtml(ev, i + 1);
  };
  const parts = [];
  cats.forEach(function (c) {
    const items = buckets[c.key] || [];
    if (!items.length) return;
    parts.push('<details class="sa-proc-group sa-dsh-group sa-grp-' + c.key + '">'
      + '<summary><span class="sa-proc-title">' + c.title + "</span>"
      + '<span class="sa-dsh-group-sub">' + c.sub + "</span>"
      + '<span class="sa-proc-count">' + items.length + " 条</span></summary>"
      + '<div class="sa-proc-body">' + items.map(_card).join("") + "</div>"
      + "</details>");
  });
  // ★ 通用步骤组：dispatch_plan/dispatch_attempt 等非 DSH 事件原来落进 others
  //   却从不渲染 ⇒ 过程区空白。这里统一渲染，保证 Super Agent 调度过程可见。
  if (others.length) {
    parts.push('<details class="sa-proc-group sa-dsh-group sa-grp-step" open>'
      + '<summary><span class="sa-proc-title">调度过程</span>'
      + '<span class="sa-dsh-group-sub">Super Agent 步骤</span>'
      + '<span class="sa-proc-count">' + others.length + " 条</span></summary>"
      + '<div class="sa-proc-body">' + others.map(function (e, i) {
          var typ = String(e.type || "step");
          var mark = e.ok === false ? "✗" : (e.ok === true ? "✓" : "·");
          return '<div class="rl-summary">' + esc(mark + " " + typ + " · "
                 + String(e.title || e.detail || "")) + "</div>";
        }).join("") + "</div></details>");
  }

  box.innerHTML = parts.length ? parts.join("") : "";
}
function _saRenderGroupedTimeline(events, targetId, summaryId) {
  const box = document.getElementById(targetId || "sa-home-process");
  const sum = document.getElementById(summaryId || "sa-home-events-summary");
  if (!box) return;
  const all = Array.isArray(events) ? events : [];
  const groups = {thinking: [], tool: [], command: [], runtime: []};
  all.forEach(function (e) {
    groups[_saProcGroupOf(e)].push(e);
  });
  const labels = {thinking: "思考过程", tool: "工具调用", command: "命令", runtime: "运行输出"};
  const parts = [];
  ["thinking", "tool", "command", "runtime"].forEach(function (k) {
    const items = groups[k];
    if (!items.length) return;
    parts.push('<details class="sa-proc-group sa-proc-' + k + '">'
      + '<summary><span class="sa-proc-title">' + labels[k] + "</span>"
      + '<span class="sa-proc-count">' + items.length + " 条</span></summary>"
      + '<div class="sa-proc-body">' + items.map(_saProcEventHtml).join("") + "</div>"
      + "</details>");
  });
  box.innerHTML = parts.length ? parts.join("")
    : '<div class="sa-proc-empty">' + (all.length
      ? "暂无可分组过程。" : "等待执行过程…") + "</div>";
  if (sum) {
    const counts = ["thinking", "tool", "command", "runtime"]
      .map(function (k) { return labels[k] + " " + groups[k].length; })
      .join(" · ");
    sum.textContent = "共 " + all.length + " 条 · " + counts;
  }
}
function _saControlExecuteAction(run) {
  if (!run || run.kind !== "app_action" || !run.action) return;
  if (_saControlActionDone === String(run.id || "")) return;
  _saControlActionDone = String(run.id || "");
  const a = run.action || {};
  try {
    if (a.name === "open_sheet" && a.target && typeof openSheet === "function") {
      openSheet(String(a.target));
    } else if (a.name === "close_sheet") {
      try { closeSheet(); } catch (_) {}
    } else if (a.name === "app_read") {
      api(String(a.path || ""), {method: "GET", timeout_ms: 20000}).then(function (r) {
        const st = document.getElementById("sa-unified-status");
        if (st) st.textContent = "读取完成：" + String(a.path || "");
        _saShowOpResult("app_read " + String(a.path || ""), r);
      }).catch(function (e) {
        const st = document.getElementById("sa-unified-status");
        if (st) st.textContent = "读取失败：" + String(e).slice(0, 200);
      });
    } else if (a.name === "app_operation") {
      const _op = String(a.operation || "");
      const _args = a.args || {};
      if (a.confirm && !run.skipConfirm) {
        _saRequestApproval(run, run.index || 0, a);
        return;
      }
      if (_op === "refresh_all") {
        const _rb = document.getElementById("agent-refresh");
        if (_rb) _rb.click();
      } else if (a.path) {
        const _opt = {method: String(a.method || "GET"), timeout_ms: 30000};
        if (_opt.method !== "GET") {
          _opt.headers = {"Content-Type": "application/json"};
          _opt.body = JSON.stringify(_args);
        }
        api(String(a.path), _opt).then(function (r) {
          const st = document.getElementById("sa-unified-status");
          if (st) st.textContent = "App 操作完成：" + _op;
          _saShowOpResult(_op, r);
        }).catch(function (e) {
          const st = document.getElementById("sa-unified-status");
          if (st) st.textContent = "App 操作失败：" + _op + " · " + String(e).slice(0, 200);
        });
      }
    } else if (a.name === "refresh_all") {
      const b = document.getElementById("agent-refresh");
      if (b) b.click();
    } else if (a.name === "goal_pause" || a.name === "goal_resume") {
      api("/api/agent/goal/control", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({action: a.name === "goal_pause" ? "pause" : "resume"}),
        timeout_ms: 60000
      }).then(function (r) {
        const st = document.getElementById("sa-unified-status");
        if (st && r && r.ok) {
          st.textContent = "目标已" + (a.name === "goal_pause" ? "暂停" : "恢复")
            + "：" + String(((r.dsh_goal || {}).phase) || "");
        }
      }).catch(function () {});
    }
  } catch (_) {}
}
function _saControlAck(traceId, index, ok, approved) {
  try {
    const _body = {trace_id: String(traceId || ""),
                   index: Number(index || 0), ok: !!ok,
                   source: "frontend"};
    if (approved !== undefined) _body.approved = !!approved;
    api("/api/sa/action/ack", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(_body),
      timeout_ms: 8000
    }).catch(function () {});
  } catch (_) {}
}
function _saOpSummary(op, d) {
  d = d || {};
  try {
    if (op === "backup_list" && d.backups) {
      const xs = d.backups || [];
      const top = xs[0] ? (xs[0].name + " · " + Math.round((xs[0].bytes || 0) / 1024) + "KB") : "无";
      return "备份 " + xs.length + " 个 · 最新：" + top;
    }
    if (op === "read_sessions" && d.sessions) return "会话 " + d.sessions.length + " 个";
    if (op === "read_outputs" && d.items) return "产物 " + d.items.length + " 个";
    if (op === "cache_stats" && d.llm) {
      return "LLM 缓存 · calls " + (d.llm.calls || 0) + " · hit " + (d.llm.hit || 0)
        + " · miss " + (d.llm.miss || 0);
    }
    if (op.indexOf("app_read ") === 0) {
      const keys = Object.keys(d || {});
      return "只读返回 " + keys.length + " 个字段" + (keys.length ? "：" + keys.slice(0, 6).join(" / ") : "");
    }
    if (op === "app_version") return "当前版本 " + String(d.current || d.version || "");
    if (d.ok === true) return "操作成功";
    if (d.error) return "失败：" + String(d.error).slice(0, 120);
  } catch (_) {}
  return "";
}
function _saShowOpResult(title, data) {
  const box = document.getElementById("sa-op-result");
  const t = document.getElementById("sa-op-result-title");
  const b = document.getElementById("sa-op-result-body");
  const s = document.getElementById("sa-op-result-summary");
  if (!box || !b) return;
  if (t) t.textContent = "App 操作结果 · " + String(title || "");
  if (s) s.textContent = _saOpSummary(String(title || ""), data);
  try { b.textContent = JSON.stringify(data || {}, null, 2).slice(0, 12000); }
  catch (_) { b.textContent = String(data || "").slice(0, 4000); }
  box.style.display = "block";
}
window._saPendingApproval = null;
function _saRequestApproval(run, index, action) {
  window._saPendingApproval = {run: run || {}, index: Number(index || 0),
                               action: action || {}};
  const box = document.getElementById("sa-approval");
  const det = document.getElementById("sa-approval-action");
  const msg = document.getElementById("sa-approval-msg");
  if (msg) msg.textContent = "";
  if (det) det.textContent = JSON.stringify(action || {}, null, 2).slice(0, 3000);
  if (box) box.style.display = "flex";
}
function _saHideApproval() {
  const box = document.getElementById("sa-approval");
  if (box) box.style.display = "none";
}
function _saApprovalDecision(approved) {
  const p = window._saPendingApproval;
  if (!p) return;
  const msg = document.getElementById("sa-approval-msg");
  const approver = String((document.getElementById("sa-approval-approver") || {}).value || "").trim();
  const role = String((document.getElementById("sa-approval-role") || {}).value || "").trim();
  const reason = String((document.getElementById("sa-approval-reason") || {}).value || "").trim();
  if (approved && !approver) { if (msg) msg.textContent = "请填写审批人"; return; }
  if (msg) msg.textContent = "提交中…";
  api("/api/sa/action/approve", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({trace_id: String((p.run && p.run.trace_id) || ""),
                          index: p.index, approver: approver, role: role,
                          approved: !!approved, reason: reason}),
    timeout_ms: 15000
  }).then(function (r) {
    if (!r || !r.ok) {
      if (msg) msg.textContent = "审批失败：" + String((r && r.error) || "unknown");
      return;
    }
    _saHideApproval();
    window._saPendingApproval = null;
    const st = document.getElementById("sa-unified-status");
    if (approved) {
      if (st) st.textContent = "高风险操作已批准：" + String((p.action || {}).label || "");
      _saControlExecuteAction({kind: "app_action", action: p.action,
                               trace_id: (p.run || {}).trace_id || "",
                               index: p.index, skipConfirm: true});
      _saControlAck((p.run || {}).trace_id || "", p.index, true, true);
    } else {
      if (st) st.textContent = "高风险操作已拒绝：" + String((p.action || {}).label || "");
      _saControlAck((p.run || {}).trace_id || "", p.index, false, false);
    }
  }).catch(function (e) {
    if (msg) msg.textContent = "审批请求失败：" + String(e).slice(0, 180);
  });
}
window.__saApprovalsLast = [];
async function loadSaApprovals() {
  const box = document.getElementById("sa-approvals-list");
  if (!box) return;
  try {
    const f = (document.getElementById("sa-approvals-filter") || {}).value || "";
    const d = await api("/api/sa/action/approvals?limit=30&status=" + encodeURIComponent(f));
    const rows = (d && d.approvals) || [];
    window.__saApprovalsLast = rows;
    if (!rows.length) {
      box.innerHTML = '<span class="muted">暂无审批记录</span>';
      return;
    }
    box.innerHTML = rows.map(function (r) {
      const a = (r.approvals || [])[0] || {};
      const cls = r.approved ? "sa-ok" : "sa-bad";
      return '<div class="sa-history-row ' + cls + '" style="padding:6px 0;border-bottom:1px solid rgba(148,163,184,.12)">'
        + '<div style="font-family:var(--f-mono,monospace);font-size:11px">'
        + esc(String(r.trace_id || "")) + ' · ' + esc(String(r.task || "").slice(0, 60)) + '</div>'
        + '<div style="font-size:11px;color:' + (r.approved ? '#34d399' : '#f87171') + '">'
        + (r.approved ? '批准' : '拒绝') + ' · '
        + esc(String(a.approver || "")) + ' / ' + esc(String(a.role || ""))
        + ' · ' + esc(String(a.reason || "").slice(0, 80)) + '</div></div>';
    }).join("");
  } catch (e) {
    box.innerHTML = '<span class="muted">审批历史加载失败：' + esc(String(e).slice(0, 120)) + '</span>';
  }
}
async function loadBackendCircuit() {
  const box = document.getElementById("sa-circuit-dump");
  if (!box) return;
  try {
    const d = await api("/api/sa/backends/circuit");
    const circ = (d && d.circuit && d.circuit.backends) || {};
    const stats = (d && d.stats) || {};
    const rows = Object.keys(circ).map(function (k) {
      const x = circ[k] || {};
      return k + " · " + (x.state || "") + " · n=" + (x.n || 0)
        + " · success=" + (x.success || 0) + " · strikes=" + (x.strikes || 0);
    });
    const backends = Object.keys(stats).filter(function (k) {
      return k.indexOf("backend|") === 0;
    }).map(function (k) { return k; });
    box.textContent = (rows.length ? rows.join("\n") : "当前无开启熔断")
      + (backends.length ? "\n\n" + backends.join("\n") : "");
  } catch (e) {
    box.textContent = "熔断状态加载失败：" + String(e).slice(0, 120);
  }
}
async function resetSaCircuit() {
  if (!window.confirm("解除全部后端熔断？下一轮会重新尝试这些后端。")) return;
  try {
    const r = await api("/api/sa/backends/circuit/reset", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({}), timeout_ms: 15000
    });
    const st = document.getElementById("sa-unified-status");
    if (st) st.textContent = (r && r.ok) ? "已解除全部熔断" : "解除失败";
    loadBackendCircuit();
    loadSaDiagnostics();
  } catch (e) {
    const st = document.getElementById("sa-unified-status");
    if (st) st.textContent = "解除熔断失败：" + String(e).slice(0, 160);
  }
}
async function loadSaDeliveries() {
  const box = document.getElementById("sa-delivery-dump");
  if (!box) return;
  try {
    const d = await api("/api/super_agent/source/deliveries?limit=8");
    const rows = (d && d.deliveries) || [];
    window.__saDeliveryRows = rows;
    if (!rows.length) { box.textContent = "暂无源码交付记录"; return; }
    box.textContent = rows.map(function (r) {
      return "id=" + String(r.id || "")
        + " · branch=" + String((r.worktree || {}).branch || "")
        + " · commit=" + String(r.commit_hash || "").slice(0, 12)
        + " · " + (r.merged ? "已合并" : "待合并")
        + " · tests=" + (r.tests_ok ? "ok" : "fail")
        + " · files=" + ((r.files || []).join(",") || "-")
        + (r.error ? (" · error=" + String(r.error)) : "");
    }).join("\n");
    const pend = rows.find(function (r) { return !r.merged && r.tests_ok; });
    const inp = document.getElementById("sa-delivery-id");
    if (inp && !inp.value && pend) inp.value = String(pend.id || "");
  } catch (e) {
    box.textContent = "交付列表加载失败：" + String(e).slice(0, 160);
  }
}
async function mergeSaDelivery() {
  const inp = document.getElementById("sa-delivery-id");
  const box = document.getElementById("sa-delivery-dump");
  const id = String((inp && inp.value) || "").trim();
  if (!id) { if (box) box.textContent = "请填写交付 id"; return; }
  if (!window.confirm("合并交付 " + id + " 到当前分支？")) return;
  try {
    const r = await api("/api/super_agent/source/merge", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        id: id, confirm: "MERGE",
        approver: String((document.getElementById("sa-delivery-approver") || {}).value || ""),
        role: String((document.getElementById("sa-delivery-role") || {}).value || "")
      }), timeout_ms: 120000
    });
    if (box) box.textContent = (r && r.ok)
      ? ("已合并：" + id) : ("合并失败：" + String((r && r.error) || "unknown"));
    loadSaDeliveries();
  } catch (e) {
    if (box) box.textContent = "合并失败：" + String(e).slice(0, 200);
  }
}
async function showSaDeliveryDetail() {
  const inp = document.getElementById("sa-delivery-id");
  const box = document.getElementById("sa-delivery-detail-dump");
  if (!box) return;
  const id = String((inp && inp.value) || "").trim();
  let rows = window.__saDeliveryRows || [];
  if (!rows.length) {
    try {
      const d = await api("/api/super_agent/source/deliveries?limit=8");
      rows = (d && d.deliveries) || [];
      window.__saDeliveryRows = rows;
    } catch (_) { rows = []; }
  }
  const r = rows.find(function (x) { return String(x.id || "") === id; })
    || rows[0];
  if (!r) { box.textContent = "没有可查看的交付记录"; return; }
  const lines = [];
  lines.push("id=" + String(r.id || ""));
  lines.push("branch=" + String((r.worktree || {}).branch || ""));
  lines.push("commit=" + String(r.commit_hash || ""));
  lines.push("status=" + (r.merged ? "已合并" : "待合并")
    + " · tests=" + (r.tests_ok ? "ok" : "fail"));
  lines.push("files=" + ((r.files || []).join(", ") || "-"));
  if (r.error) lines.push("error=" + String(r.error));
  if (r.diff) lines.push("----- diff -----\n" + String(r.diff).slice(0, 4000));
  const tests = Array.isArray(r.tests) ? r.tests : [];
  tests.forEach(function (t, i) {
    lines.push("----- test " + (i + 1) + " ok=" + !!t.ok
      + " -----\n" + String((t.argv || []).join(" "))
      + "\n" + String(t.output || "").slice(0, 1200));
  });
  box.textContent = lines.join("\n");
}
async function loadLongTasks() {
  const box = document.getElementById("sa-long-dump");
  if (!box) return;
  try {
    const d = await api("/api/super_agent/long/tasks?limit=20");
    const rows = (d && d.tasks) || [];
    window.__saLongRows = rows;
    if (!rows.length) { box.textContent = "暂无待续跑长任务"; return; }
    box.textContent = rows.map(function (r) {
      return "id=" + String(r.id || "")
        + " · " + String(r.next || 0) + "/" + String(r.total || 0)
        + " · " + String(r.task || "").slice(0, 120);
    }).join("\n");
    const inp = document.getElementById("sa-long-id");
    if (inp && !inp.value && rows[0]) inp.value = String(rows[0].id || "");
  } catch (e) {
    box.textContent = "长任务列表加载失败：" + String(e).slice(0, 160);
  }
}
async function resumeLongTask() {
  const inp = document.getElementById("sa-long-id");
  const box = document.getElementById("sa-long-dump");
  const id = String((inp && inp.value) || "").trim();
  const _NL = String.fromCharCode(10);
  if (!id) { if (box) box.textContent = "请填写长任务状态 id"; return; }
  if (box) box.textContent = "续跑已提交：" + id;
  try {
    const r = await api("/api/super_agent/unified/run", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        task: "长任务续跑 " + id + " 确认执行",
        mode: "auto", async: true, dispatch: true,
        permission: "danger-full-access"
      }), timeout_ms: 30000
    });
    const run = (r && r.run) || {};
    const rid = String(run.id || "");
    let cur = run;
    const deadline = Date.now() + 300000;
    while (rid && Date.now() < deadline) {
      await new Promise(function (res) { setTimeout(res, 1000); });
      try {
        const st = await api("/api/super_agent/unified/status?run_id="
          + encodeURIComponent(rid), {timeout_ms: 15000});
        const latest = (st && st.latest) || {};
        if (String(latest.id || "") === rid) cur = latest;
      } catch (_) {}
      const status = String(cur.status || "running");
      if (box) {
        box.textContent = "续跑 " + id + " · " + status
          + (cur.elapsed_s != null ? (" · " + cur.elapsed_s + "s") : "")
          + _NL + _NL + String(cur.final || "");
      }
      if (["done", "error", "timeout", "interrupted", "canceled"]
          .indexOf(status) >= 0) break;
    }
  } catch (e) {
    if (box) box.textContent = "续跑失败：" + String(e).slice(0, 200);
  }
}
async function loadSaTrace() {
  const inp = document.getElementById("sa-trace-id");
  const box = document.getElementById("sa-trace-dump");
  if (!box) return;
  const tid = String((inp && inp.value) || "").trim();
  if (!tid) { box.textContent = "请输入 trace_id"; return; }
  try {
    const d = await api("/api/sa/action/trace?trace_id=" + encodeURIComponent(tid));
    const t = (d && d.trace) || {};
    box.textContent = JSON.stringify(t, null, 2).slice(0, 20000);
  } catch (e) {
    box.textContent = "trace 读取失败：" + String(e).slice(0, 160);
  }
}
async function loadSaDiagnostics() {
  const box = document.getElementById("sa-dyn-dump");
  if (!box) return;
  try {
    const d = await api("/api/super_agent/diagnostics/live");
    const circ = d.circuit || {};
    const bst = d.backend_stats || {};
    const route = d.latest_route || {};
    const lines = [];
    lines.push("profile=" + String(d.profile || "")
      + " · permission=" + String(d.permission || ""));
    lines.push("circuit=" + (Object.keys(circ).length
      ? Object.keys(circ).map(function (k) {
          return k + ":" + (circ[k] || {}).state; }).join(" / ")
      : "none"));
    lines.push("route.selected=" + String(route.selected || "")
      + " · candidates=" + ((route.candidates || []).join(",") || "-"));
    lines.push("backend_stats=" + Object.keys(bst).map(function (k) {
      const v = bst[k] || {};
      return k.replace("backend|", "") + " " + (v.n || 0)
        + "/" + (v.ok || 0);
    }).join(" | "));
    box.textContent = lines.join("\n");
  } catch (e) {
    box.textContent = "动态诊断失败：" + String(e).slice(0, 120);
  }
}
async function loadDshReuse() {
  const box = document.getElementById("sa-dsh-dump");
  if (!box) return;
  try {
    const d = await api("/api/super_agent/dsh/reuse");
    const m = d.reuse_matrix || [];
    const cnt = function (st) {
      return m.filter(function (x) { return x.status === st; }).length;
    };
    const imported = d.imported_skills || [];
    const _prof = d.profile;
    const _profText = (typeof _prof === "string") ? _prof
      : (_prof && (_prof.id || _prof.name)) ? String(_prof.id || _prof.name)
      : (_prof && _prof.root) ? String(_prof.root).replace(/\\/g, "/").split("/").filter(Boolean).pop()
      : "";
    const _skillText = imported.map(function (x) {
      return (typeof x === "string") ? x : String((x && (x.name || x.id)) || "");
    }).filter(Boolean);
    box.textContent = "profile=" + _profText
      + " · packages=" + Number(d.package_count || 0)
      + " · imported_skills=" + Number(d.imported_skill_count || 0)
      + "\nmatrix: implemented=" + cnt("implemented")
      + " partial=" + cnt("partial")
      + " planned=" + cnt("planned")
      + "\nnext: " + ((d.next_actions || []).slice(0, 3).join(" | "))
      + "\nskills: " + _skillText.slice(0, 8).join(", ");
  } catch (e) {
    box.textContent = "DSH 复用加载失败：" + String(e).slice(0, 120);
  }
}
function _saExportApprovals() {
  try {
    const blob = new Blob([JSON.stringify(window.__saApprovalsLast || [], null, 2)],
                          {type: "application/json"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "sa_approvals_" + Date.now() + ".json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 1000);
  } catch (_) {}
}
function _saInitApproval() {
  const ok = document.getElementById("sa-approval-ok");
  const no = document.getElementById("sa-approval-reject");
  if (ok) ok.addEventListener("click", function () { _saApprovalDecision(true); });
  if (no) no.addEventListener("click", function () { _saApprovalDecision(false); });
  const ar = document.getElementById("sa-approvals-refresh");
  if (ar) ar.addEventListener("click", function () { loadSaApprovals(); });
  const af = document.getElementById("sa-approvals-filter");
  if (af) af.addEventListener("change", function () { loadSaApprovals(); });
  const ae = document.getElementById("sa-approvals-export");
  if (ae) ae.addEventListener("click", function () { _saExportApprovals(); });
  const cr = document.getElementById("sa-circuit-refresh");
  if (cr) cr.addEventListener("click", function () { loadBackendCircuit(); });
  const crs = document.getElementById("sa-circuit-reset");
  if (crs) crs.addEventListener("click", function () { resetSaCircuit(); });
  const _dr = document.getElementById("sa-dsh-refresh");
  if (_dr) _dr.addEventListener("click", function () { loadDshReuse(); });
  const _dy = document.getElementById("sa-dyn-refresh");
  if (_dy) _dy.addEventListener("click", function () { loadSaDiagnostics(); });
  const _tl = document.getElementById("sa-trace-load");
  if (_tl) _tl.addEventListener("click", function () { loadSaTrace(); });
  const _dlr = document.getElementById("sa-delivery-refresh");
  if (_dlr) _dlr.addEventListener("click", function () { loadSaDeliveries(); });
  const _dlm = document.getElementById("sa-delivery-merge");
  if (_dlm) _dlm.addEventListener("click", function () { mergeSaDelivery(); });
  const _dld = document.getElementById("sa-delivery-detail");
  if (_dld) _dld.addEventListener("click", function () { showSaDeliveryDetail(); });
  const _llr = document.getElementById("sa-long-refresh");
  if (_llr) _llr.addEventListener("click", function () { loadLongTasks(); });
  const _lls = document.getElementById("sa-long-resume");
  if (_lls) _lls.addEventListener("click", function () { resumeLongTask(); });
  const _llo = document.getElementById("sa-long-open");
  if (_llo) _llo.addEventListener("click", function () {
    const inp = document.getElementById("sa-long-id");
    const lid = String((inp && inp.value) || "").trim();
    const tok = new URLSearchParams(location.search).get("t") || "";
    window.open("/long_task.html?t=" + encodeURIComponent(tok)
      + "&id=" + encodeURIComponent(lid), "_blank");
  });
  const close = document.getElementById("sa-op-result-close");
  if (close) close.addEventListener("click", function () {
    const b = document.getElementById("sa-op-result");
    if (b) b.style.display = "none";
  });
}
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", function () {
    try { _saInitApproval(); } catch (_) {}
  });
} else {
  try { _saInitApproval(); } catch (_) {}
}
async function pollSuperAgentControl() {
  try {
    const pair = await Promise.all([
      api("/api/super_agent/unified/status"),
      api("/api/super_agent/unified/timeline").catch(function () { return {}; })
    ]);
    const r = pair[0] || {};
    const t = pair[1] || {};
    const run = (r && r.latest) || null;
    if (run) {
      _saControlLastId = String(run.id || "");
      _saControlRender(run);
      _saControlExecuteAction(run);
      if (run.needs_recovery && _saControlRecoverId !== String(run.id || "")) {
        _saControlRecoverId = String(run.id || "");
        const stEl = document.getElementById("sa-unified-status");
        if (stEl) stEl.textContent = "检测到中断，正在自愈恢复…\n" + stEl.textContent;
        try {
          const rr = await api("/api/super_agent/unified/recover", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({}), timeout_ms: 60000});
          const next = (rr && rr.run) || run;
          _saControlRender(next);
          setTimeout(pollSuperAgentControl, 1500);
        } catch (_) {}
      }
    }
    if (Array.isArray(t.events)) _saRenderTimeline(t.events);
  } catch (_) {}
}
async function startSuperAgentControl() {
  const inp = document.getElementById("sa-unified-input");
  const modeEl = document.getElementById("sa-unified-mode");
  const msg = document.getElementById("sa-unified-msg");
  const btn = document.getElementById("sa-unified-send");
  const priorityEl = document.getElementById("sa-unified-priority");
  const task = String((inp && inp.value) || "").trim();
  if (!task) { if (msg) msg.textContent = "先输入任务"; return; }
  if (btn) btn.disabled = true;
  if (msg) msg.textContent = "正在恢复目标并调度…";
  await ensureGoalActiveForMessage(task);
  try {
    const r = await api("/api/super_agent/unified/run", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({task: task,
        mode: String((modeEl && modeEl.value) || "auto"),
        priority: Number((priorityEl && priorityEl.value) || 5),
        local_session_id: String(dgtfAgentSession || "")}),
      timeout_ms: 60000});
    if (!r || !r.ok) throw new Error((r && r.error) || "Super Agent 失败");
    const run = r.run || {};
    if (msg) msg.textContent = "已提交 · " + _saCtrlText(run.kind || "");
    if (inp) inp.value = "";
    _saControlRender(run);
    _saControlExecuteAction(run);
    pollSuperAgentControl();
  } catch (e) {
    if (msg) msg.textContent = "Super Agent 失败：" + String(e.message || e).slice(0, 100);
  } finally { if (btn) btn.disabled = false; }
}
function initSuperAgentUnified() {
  const _ucDefault = document.getElementById("sa-unified-default-view");
  if (_ucDefault && !_ucDefault.dataset.bound) {
    _ucDefault.dataset.bound = "1";
    const _syncDefaultLabel = function () {
      let _on = false;
      try {
        _on = localStorage.getItem("dgtf_default_view") === "unified"
          && localStorage.getItem("dgtf_default_view_user") === "1";
      } catch (_) {}
      _ucDefault.textContent = _on ? "默认会话视图：开" : "设为默认会话视图";
    };
    _syncDefaultLabel();
    _ucDefault.addEventListener("click", function () {
      let _on = false;
      try {
        _on = localStorage.getItem("dgtf_default_view") === "unified"
          && localStorage.getItem("dgtf_default_view_user") === "1";
      } catch (_) {}
      try {
        if (_on) {
          localStorage.removeItem("dgtf_default_view");
          localStorage.removeItem("dgtf_default_view_user");
        } else {
          localStorage.setItem("dgtf_default_view", "unified");
          localStorage.setItem("dgtf_default_view_user", "1");
        }
      } catch (_) {}
      _syncDefaultLabel();
    });
  }
  const _ucHeal = document.getElementById("sa-unified-heal");
  if (_ucHeal && !_ucHeal.dataset.bound) {
    _ucHeal.dataset.bound = "1";
    _ucHeal.addEventListener("click", async function () {
      const st = document.getElementById("sa-unified-status");
      if (st) st.textContent = "自检修复中…";
      try {
        const r = await api("/api/super_agent/unified/heal", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({}), timeout_ms: 60000});
        const acts = (r && r.actions) || [];
        if (st) st.textContent = "自检修复完成：" + acts.join(" / ");
        pollSuperAgentControl();
      } catch (e) {
        if (st) st.textContent = "自检修复失败：" + String(e.message || e).slice(0, 100);
      }
    });
  }
  const _ucCancel = document.getElementById("sa-unified-cancel");
  if (_ucCancel && !_ucCancel.dataset.bound) {
    _ucCancel.dataset.bound = "1";
    _ucCancel.addEventListener("click", async function () {
      const msg = document.getElementById("sa-unified-msg");
      if (msg) msg.textContent = "取消中…";
      try {
        const r = await api("/api/super_agent/unified/cancel", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({}), timeout_ms: 60000});
        if (msg) msg.textContent = r && r.ok ? "已取消当前统一任务"
          : ("取消失败：" + String((r && r.error) || ""));
        pollSuperAgentControl();
      } catch (e) {
        if (msg) msg.textContent = "取消失败：" + String(e.message || e).slice(0, 100);
      }
    });
  }
  const _ucRetry = document.getElementById("sa-unified-retry");
  if (_ucRetry && !_ucRetry.dataset.bound) {
    _ucRetry.dataset.bound = "1";
    _ucRetry.addEventListener("click", async function () {
      const msg = document.getElementById("sa-unified-msg");
      if (msg) msg.textContent = "重新提交中…";
      try {
        const r = await api("/api/super_agent/unified/retry", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({}), timeout_ms: 60000});
        if (msg) msg.textContent = r && r.ok ? "已重新提交统一任务"
          : ("重试失败：" + String((r && r.error) || ""));
        pollSuperAgentControl();
      } catch (e) {
        if (msg) msg.textContent = "重试失败：" + String(e.message || e).slice(0, 100);
      }
    });
  }
  const _ucFilter = document.getElementById("sa-unified-filter");
  if (_ucFilter && !_ucFilter.dataset.bound) {
    _ucFilter.dataset.bound = "1";
    _ucFilter.addEventListener("change", function () {
      _saRenderTimeline();
    });
  }
  /* ★ 2026-11-18：统一总控区块已收进配置页的隐藏区（无入口），
     它的 1.5s 控制轮询保持不启动，避免白跑。 */
  const dispatchBtn = document.getElementById("sa-task-dispatch");
  const dispatchInput = document.getElementById("sa-task-input");
  if (dispatchBtn && dispatchInput && !dispatchBtn.dataset.bound) {
    dispatchBtn.dataset.bound = "1";
    const doDispatch = async function () {
      const task = String(dispatchInput.value || "").trim();
      if (!task) return;
      const msg = document.getElementById("sa-dispatch-msg");
      dispatchBtn.disabled = true;
      if (msg) msg.textContent = "派发中…";
      try {
        const r = await api("/api/agent/closed_loop/queue", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ task: task })
        });
        const qid = (r && r.request && r.request.id) || "";
        if (msg) msg.textContent = qid ? ("已入队 " + qid) : "已入队";
        dispatchInput.value = "";
        _saUnifiedKey = "";
        pollSuperAgentUnified();
      } catch (e) {
        if (msg) msg.textContent = "派发失败：" + String(e.message || e).slice(0, 80);
      } finally {
        dispatchBtn.disabled = false;
      }
    };
    dispatchBtn.addEventListener("click", doDispatch);
    dispatchInput.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") { ev.preventDefault(); doDispatch(); }
    });
  }
  const planBtn = document.getElementById("sa-plan-preview");
  const planInput = document.getElementById("sa-task-input");
  if (planBtn && planInput && !planBtn.dataset.bound) {
    planBtn.dataset.bound = "1";
    planBtn.addEventListener("click", async function () {
      const msg = document.getElementById("sa-dispatch-msg");
      const task = String(planInput.value || "").trim();
      if (!task) { if (msg) msg.textContent = "先输入任务"; return; }
      try {
        const r = await api("/api/agent/orchestration/plan?task=" + encodeURIComponent(task));
        const p = (r && r.plan) || {};
        if (msg) msg.textContent = "计划：" + ((p.children || []).length)
          + " 子会话 · " + ((p.steps || []).join(" → "));
      } catch (e) {
        if (msg) msg.textContent = "预览失败：" + String(e.message || e).slice(0, 80);
      }
    });
  }
  const homeOpen = document.getElementById("home-sa-open");
  if (homeOpen && !homeOpen.dataset.bound) {
    homeOpen.dataset.bound = "1";
    homeOpen.addEventListener("click", function () {
      if (typeof openSheet === "function") openSheet("view-agent-config");
    });
  }
  const status = document.getElementById("app-live-status");
  if (status && !status.dataset.bound) {
    status.dataset.bound = "1";
    status.addEventListener("click", function () {
      if (typeof openSheet === "function") openSheet("view-agent-config");
    });
  }
  const latestBtn = document.getElementById("sa-latest-btn");
  if (latestBtn && !latestBtn.dataset.bound) {
    latestBtn.dataset.bound = "1";
    latestBtn.addEventListener("click", function () {
      _saPinnedId = ""; _saPinnedChild = ""; _saUnifiedKey = ""; pollSuperAgentUnified();
    });
  }
  const retry = document.getElementById("sa-retry-btn");
  if (retry && !retry.dataset.bound) {
    retry.dataset.bound = "1";
    retry.addEventListener("click", async function () {
      const task = String(retry.dataset.task || "");
      if (!task) return;
      retry.disabled = true;
      try {
        await api("/api/agent/closed_loop/queue", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ task: task })
        });
      } catch (_) {}
      retry.disabled = false;
      _saUnifiedKey = "";
      pollSuperAgentUnified();
    });
  }
  const _capp = document.getElementById("sa-concurrency-apply");
  if (_capp && !_capp.dataset.bound) {
    _capp.dataset.bound = "1";
    _capp.addEventListener("click", async function () {
      const _ci = document.getElementById("sa-concurrency-input");
      const _v = _ci ? parseInt(_ci.value, 10) : 2;
      try {
        const r = await api("/api/agent/local/config", {
          method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({max_concurrent: _v}), timeout_ms: 20000});
        const _lim = document.getElementById("sa-jobs-limit");
        if (_lim) _lim.textContent = r && r.ok
          ? ("并发上限 " + String(r.max_concurrent))
          : ("设置失败：" + String((r && r.error) || ""));
        if (typeof loadLocalJobs === "function") loadLocalJobs();
      } catch (e) {
        const _lim = document.getElementById("sa-jobs-limit");
        if (_lim) _lim.textContent = "设置失败";
      }
    });
  }
  /* ★ 2026-11-18 效率：统一总控 / 本地任务 / 架构都已收进配置页的隐藏区，
     不再常驻轮询。只有对应区块真的可见时才发请求；本地并发显示只在配置页刷新。 */
  const _saConsoleVisible = function () {
    const el = document.getElementById('super-agent-unified-feed');
    return !!(el && el.offsetParent) && document.visibilityState !== 'hidden';
  };
  if (_saConsoleVisible()) {
    pollSuperAgentUnified();
    setInterval(function () { if (_saConsoleVisible()) pollSuperAgentUnified(); }, 1500);
  }
  setInterval(function () {
    if (document.visibilityState === 'hidden') return;
    if (!document.querySelector('#view-agent-config.active')) return;
    loadLocalJobs();
  }, 10000);
}
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initSuperAgentUnified);
} else {
  initSuperAgentUnified();
}

/* 进入会话视图（stage-run）时启动一次实时镜像；不周期重建。 */
function startDshLiveWhenPossible() {
  if (window.__saUnifiedActive) return;
  if (!document.body.classList.contains("stage-run")) return;
  if (document.body.classList.contains("stage-empty")) return;
  if (document.body.classList.contains("panel-open")) return;
  const _sheet = document.getElementById("sheet");
  if (_sheet && !_sheet.classList.contains("hidden")) return;
  if (typeof dshCurrent !== "undefined" && dshCurrent && dshCurrent.live) {
    try { if (!dshViewPollTimer) startDshViewPoll(); } catch (_) {}
    return;
  }
  try { openDshCurrentLiveView(); } catch (_) {}
}
try {
  const _dshBodyObserver = new MutationObserver(function () {
    if (document.body.classList.contains("stage-run")) {
      setTimeout(startDshLiveWhenPossible, 350);
    }
  });
  _dshBodyObserver.observe(document.body, {attributes: true, attributeFilter: ["class"]});
} catch (_) {}
setTimeout(startDshLiveWhenPossible, 2200);
document.addEventListener("visibilitychange", function () {
  if (document.visibilityState === "hidden") return;
  try { pollSuperAgentUnified(); } catch (_) {}
  try {
    if (typeof dshCurrent !== "undefined" && dshCurrent && dshCurrent.live) {
      if (!dshViewPollTimer) startDshViewPoll();
    }
  } catch (_) {}
});





async function loadHumanConfirmations() {
  const box = document.querySelector('#sa-human-confirm-box');
  const stats = document.querySelector('#sa-human-confirm-stats');
  if (!box) return;
  const opener = document.querySelector('#sa-human-confirm-open');
  if (opener && !opener.dataset.bound) {
    opener.dataset.bound = '1';
    opener.addEventListener('click', function () {
      const m = document.querySelector('#sa-human-confirm-modal');
      if (m) m.style.display = 'flex';
    });
  }
  const closer = document.querySelector('#sa-human-confirm-close');
  if (closer && !closer.dataset.bound) {
    closer.dataset.bound = '1';
    closer.addEventListener('click', function () {
      const m = document.querySelector('#sa-human-confirm-modal');
      if (m) m.style.display = 'none';
    });
  }
  try {
    const r = await api('/api/super_agent/human_confirmations');
    if (!r || !r.ok) throw new Error((r && r.error) || 'load failed');
    const items = r.items || {};
    const keys = Object.keys(items);
    box.textContent = '';
    let doneN = 0;
    keys.forEach(function (key) {
      const it = items[key] || {};
      const row = document.createElement('div');
      row.className = 'sa-cadf-q';
      row.style.margin = '4px 0';
      const lab = document.createElement('label');
      lab.style.display = 'flex';
      lab.style.gap = '6px';
      lab.style.alignItems = 'flex-start';
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = !!it.done;
      cb.dataset.hcKey = key;
      const span = document.createElement('span');
      span.textContent = (it.label || key) + ' — ' + (it.detail || '');
      if (cb.checked) doneN += 1;
      lab.appendChild(cb);
      lab.appendChild(span);
      row.appendChild(lab);
      const note = document.createElement('input');
      note.type = 'text';
      note.placeholder = '备注（可选）';
      note.value = it.note || '';
      note.dataset.hcNote = key;
      note.style.marginLeft = '22px';
      note.style.width = 'calc(100% - 22px)';
      note.style.marginTop = '3px';
      row.appendChild(note);
      box.appendChild(row);
    });
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'ghost';
    btn.textContent = '保存确认状态';
    btn.addEventListener('click', saveHumanConfirmations);
    box.appendChild(btn);
    if (stats) stats.textContent = doneN + '/' + keys.length + ' 已确认';
  } catch (e) {
    box.textContent = '确认项加载失败：' + String(e && e.message || e).slice(0, 120);
  }
}

async function saveHumanConfirmations() {
  const box = document.querySelector('#sa-human-confirm-box');
  if (!box) return;
  const items = {};
  box.querySelectorAll('input[data-hc-key]').forEach(function (cb) {
    const key = cb.dataset.hcKey;
    const note = box.querySelector('input[data-hc-note="' + key + '"]');
    items[key] = {done: !!cb.checked, note: note ? note.value : ''};
  });
  try {
    const r = await api('/api/super_agent/human_confirmations', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({items: items})
    });
    if (!r || !r.ok) throw new Error((r && r.error) || 'save failed');
    await loadHumanConfirmations();
  } catch (e) {
    const stats = document.querySelector('#sa-human-confirm-stats');
    if (stats) stats.textContent = '保存失败：' + String(e && e.message || e).slice(0, 80);
  }
}

/* ── 自主任务（autonomy loop）与配置摘要 ───────────────────────────── */
(() => {
  const STATUS_CN = {
    idle: '空闲', running: '运行中', waiting: '等待环境', paused: '已暂停',
    done: '已完成', blocked: '已阻塞'
  };
  const REASON_CN = {
    budget_steps: '步数预算用尽', goal_done: '目标达成', failures: '连续失败',
    no_progress: '连续无进展', env_unavailable: '环境长期不可用',
    manual_stop: '手动停止', manual: '手动暂停', stale_restart: '陈旧状态接管'
  };

  let saPlanMissionId = '';

  function fmtMission(s) {
    s = s || {};
    const _planPending = s.plan_only && s.plan_output
      && String(s.plan_status || 'pending') === 'pending'
      && (s.status === 'done' || s.status === 'blocked');
    saPlanMissionId = _planPending ? s.mission_id : '';
    const _apBtn = document.querySelector('#sa-mission-approve-plan');
    if (_apBtn) {
      _apBtn.style.display = _planPending ? '' : 'none';
      _apBtn.disabled = !_planPending;
    }
    const _rjBtn = document.querySelector('#sa-mission-reject-plan');
    if (_rjBtn) {
      _rjBtn.style.display = _planPending ? '' : 'none';
      _rjBtn.disabled = !_planPending;
    }
    const st = String(s.status || 'idle');
    const chip = document.querySelector('#sa-mission-chip');
    if (chip) {
      chip.textContent = STATUS_CN[st] || st;
      chip.className = 'sa-chip ' + (st === 'running' || st === 'waiting' ? 'running'
        : st === 'done' ? 'done' : st === 'blocked' ? 'blocked'
        : st === 'paused' ? 'paused' : 'idle');
    }
    const meta = document.querySelector('#sa-mission-meta');
    if (meta) {
      const parts = [];
      if (s.step !== undefined && s.budget_steps !== undefined) parts.push('步 ' + s.step + '/' + s.budget_steps);
      if (s.goal_rounds) {
        const gr = s.goal_rounds;
        parts.push('Round ' + (gr.rounds_started || 0) + '/' + (gr.max_goal_rounds || 0)
          + (gr.activation === 'disarmed' ? ' · 待恢复' : ''));
      }
      if (s.plan_only) parts.push('Plan Mode（只读）');
      if (s.stop_reason) parts.push(REASON_CN[s.stop_reason] || s.stop_reason);
      if (s.failures) parts.push('失败 ' + s.failures);
      meta.textContent = parts.join(' · ') || '未开始';
    }
    const log = document.querySelector('#sa-mission-log');
    if (log && s.mission_id) {
      const lines = [];
      lines.push('任务 ' + s.mission_id + '：' + (s.goal || '(无目标)'));
      lines.push('状态 ' + (STATUS_CN[st] || st) + '，已执行 ' + (s.step || 0) + ' 步');
      if (s.plan_only && s.plan_output) {
        lines.push('计划（只读生成，待批准）：\n' + String(s.plan_output).slice(0, 3000));
        lines.push('计划状态：' + ({pending: '待批准', approved: '已批准', rejected: '已拒绝'}[s.plan_status] || (s.plan_status || '待批准')));
      }
      if (s.last_note) lines.push('最近一步：' + s.last_note);
      log.textContent = lines.join('\n');
    }
  }

  const escM = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => (
    {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  function renderMissionList(missions) {
    const box = document.querySelector('#sa-mission-list');
    if (!box) return;
    const rows = (missions || []).slice(0, 6);
    if (!rows.length) { box.innerHTML = ''; return; }
    box.innerHTML = rows.map((m) => {
      const st = String(m.status || '');
      const cls = (st === 'running' || st === 'waiting') ? 'running'
        : st === 'done' ? 'done' : st === 'blocked' ? 'blocked'
        : st === 'paused' ? 'paused' : 'idle';
      const acts = [];
      if (st === 'running' || st === 'waiting') acts.push('<button class="ghost" data-act="pause">暂停</button>');
      if (st === 'paused') acts.push('<button class="ghost" data-act="resume">恢复</button>');
      if (st !== 'done' && st !== 'blocked') acts.push('<button class="ghost" data-act="stop">停止</button>');
      return '<div class="sa-mission-item" data-mid="' + escM(m.mission_id) + '">'
        + '<span class="sa-chip ' + cls + '">' + escM(STATUS_CN[st] || st) + '</span>'
        + '<span class="sa-mission-goal">' + escM(m.goal || '') + '</span>'
        + '<span class="muted">' + (m.step || 0) + '/' + (m.budget_steps || 0) + '</span>'
        + acts.join('') + '</div>';
    }).join('');
    box.querySelectorAll('button[data-act]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = btn.closest('.sa-mission-item');
        missionAction(btn.getAttribute('data-act'),
          {mission_id: item ? item.getAttribute('data-mid') : ''});
      });
    });
  }

  async function loadPendingPlans() {
    const box = document.querySelector('#sa-plan-recovery');
    if (!box) return;
    try {
      const r = await api('/api/super_agent/plans?limit=10');
      const rows = ((r && r.plans) || []).filter(function (x) {
        return String(x.plan_status || '') === 'pending' && x.plan_output;
      });
      box.textContent = rows.length ? '待批计划：' : '待批计划：无';
      rows.slice(0, 3).forEach(function (x) {
        const item = document.createElement('span');
        item.style.cssText = 'display:inline-flex;gap:4px;align-items:center;margin-left:6px';
        const label = document.createElement('span');
        label.textContent = (x.goal || x.mission_id || '').slice(0, 28);
        item.appendChild(label);
        const ap = document.createElement('button');
        ap.className = 'ghost';
        ap.textContent = '批准';
        ap.onclick = function () {
          if (!confirm('用该计划启动执行？将以读写工作区权限运行。')) return;
          missionAction('approve_plan', {mission_id: x.mission_id,
            allow_write: true, max_steps: 3}).then(function () {
            missionFetch(); loadPendingPlans();
          });
        };
        const rj = document.createElement('button');
        rj.className = 'ghost';
        rj.textContent = '拒绝';
        rj.onclick = function () {
          if (!confirm('拒绝该计划？')) return;
          missionAction('reject_plan', {mission_id: x.mission_id,
            reason: 'user_rejected'}).then(function () {
            missionFetch(); loadPendingPlans();
          });
        };
        item.appendChild(ap);
        item.appendChild(rj);
        box.appendChild(item);
      });
    } catch (_) {
      box.textContent = '待批计划：读取失败';
    }
  }

  async function missionFetch() {
    try {
      const r = await api('/api/agent/mission');
      if (r && r.state) fmtMission(r.state);
      if (r && r.missions) renderMissionList(r.missions);
      return r;
    } catch (e) { return null; }
  }

  async function missionAction(action, body) {
    const log = document.querySelector('#sa-mission-log');
    try {
      const payload = Object.assign({action: action}, body || {});
      const r = await api('/api/agent/mission', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
      });
      if (r && r.state) fmtMission(r.state);
      if (r && r.ok === false && log) {
        log.textContent = '操作失败：' + (r.error || r.note || '未知原因');
      }
      return r;
    } catch (e) {
      if (log) log.textContent = '操作失败：' + String(e && e.message || e).slice(0, 160);
      return null;
    }
  }

  function initMission() {
    const start = document.querySelector('#sa-mission-start');
    if (!start) return;
    start.addEventListener('click', () => {
      const goal = (document.querySelector('#sa-mission-goal') || {}).value || '';
      const steps = parseInt((document.querySelector('#sa-mission-steps') || {}).value || '3', 10);
      const dry = !!(document.querySelector('#sa-mission-dry') || {}).checked;
      if (!goal.trim()) {
        const log = document.querySelector('#sa-mission-log');
        if (log) log.textContent = '先写目标：一句话说清要它自己做完什么。';
        return;
      }
      const actionsRaw = ((document.querySelector('#sa-mission-actions') || {}).value || '').trim();
      let actions = [];
      if (actionsRaw) {
        try {
          actions = JSON.parse(actionsRaw);
          if (!Array.isArray(actions)) throw new Error('必须是数组');
        } catch (e) {
          const logE = document.querySelector('#sa-mission-log');
          if (logE) logE.textContent = '动作清单不是合法 JSON 数组：' + String(e.message || e).slice(0, 120);
          return;
        }
        if (!goal.trim()) {
          const logG = document.querySelector('#sa-mission-log');
          if (logG) logG.textContent = '动作清单需要一个目标名（随便写一句也行）。';
          return;
        }
      }
      const perm = ((document.querySelector('#sa-mission-perm') || {}).value) || 'read-only';
      const allowW = !!(document.querySelector('#sa-mission-allow-write') || {}).checked;
      if (perm === 'workspace-write' && !allowW) {
        const log0 = document.querySelector('#sa-mission-log');
        if (log0) log0.textContent = '写权限需要先勾选「确认写」——它会真的改工作区。';
        return;
      }
      const rec = !!(document.querySelector('#sa-mission-recurring') || {}).checked;
      const intervalMin = parseInt((document.querySelector('#sa-mission-interval') || {}).value || '30', 10);
      const cap = parseInt((document.querySelector('#sa-mission-cap') || {}).value || '0', 10);
      const maxRounds = parseInt((document.querySelector('#sa-mission-rounds') || {}).value || '256', 10);
      const planOnly = !!(document.querySelector('#sa-mission-plan') || {}).checked;
      const approvalAsk = !!(document.querySelector('#sa-mission-approval') || {}).checked;
      missionAction('start', {goal: goal.trim(), max_steps: steps, dry_run: dry,
        plan_only: planOnly,
        approval_mode: approvalAsk ? 'ask' : 'never',
        max_goal_rounds: maxRounds,
        recurring: rec, interval_s: rec ? intervalMin * 60 : 0,
        daily_cap: rec ? cap : 0, permission: perm, allow_write: allowW,
        actions: actions});
    });
    const bind = (sel, act) => {
      const el = document.querySelector(sel);
      if (el) el.addEventListener('click', () => missionAction(act));
    };
    const _tplSel = document.querySelector('#sa-mission-tpl');
    const _tplCache = {items: []};
    async function loadTemplates() {
      try {
        const r = await api('/api/agent/mission', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'templates'})});
        _tplCache.items = (r && r.items) || [];
        if (!_tplSel) return;
        const cur = _tplSel.value;
        _tplSel.innerHTML = '<option value="">模板…</option>' + _tplCache.items.map((t2) =>
          '<option value="' + escM(t2.name) + '">' + escM((t2.title || t2.name))
          + (t2.builtin ? '' : ' *') + '</option>').join('');
        _tplSel.value = cur;
      } catch (e) { /* 模板列表失败不影响主流程 */ }
    }
    if (_tplSel) loadTemplates();
    const _tplLoad = document.querySelector('#sa-mission-tpl-load');
    if (_tplLoad) _tplLoad.addEventListener('click', () => {
      const name = _tplSel ? _tplSel.value : '';
      const row = _tplCache.items.find((x) => x.name === name);
      if (!row) return;
      const ta = document.querySelector('#sa-mission-actions');
      if (ta) ta.value = JSON.stringify(row.actions || [], null, 2);
      const permSel = document.querySelector('#sa-mission-perm');
      if (permSel && row.permission) permSel.value = row.permission;
      const aw = document.querySelector('#sa-mission-allow-write');
      if (aw && row.allow_write) aw.checked = true;
      const gi = document.querySelector('#sa-mission-goal');
      if (gi && !String(gi.value || '').trim() && row.title) gi.value = row.title;
      const out = document.querySelector('#sa-mission-preview-out');
      if (out) out.textContent = '已载入模板「' + (row.title || row.name) + '」，点「预览」看会改什么';
    });
    const _tplSave = document.querySelector('#sa-mission-tpl-save');
    if (_tplSave) _tplSave.addEventListener('click', async () => {
      const out = document.querySelector('#sa-mission-preview-out');
      const name = ((document.querySelector('#sa-mission-tpl-name') || {}).value || '').trim();
      let acts = [];
      try {
        acts = JSON.parse(((document.querySelector('#sa-mission-actions') || {}).value || '[]').trim() || '[]');
      } catch (e) { if (out) out.textContent = 'JSON 解析失败'; return; }
      if (!name) { if (out) out.textContent = '先填模板名'; return; }
      try {
        const r = await api('/api/agent/mission', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'save_template', name: name,
            actions: acts,
            permission: ((document.querySelector('#sa-mission-perm') || {}).value) || 'read-only',
            allow_write: !!(document.querySelector('#sa-mission-allow-write') || {}).checked})});
        if (out) out.textContent = (r && r.ok) ? '已保存模板「' + name + '」' : ('保存失败：' + ((r && r.error) || ''));
        await loadTemplates();
      } catch (e) { if (out) out.textContent = '保存失败：' + String(e.message || e).slice(0, 80); }
    });
    const pv = document.querySelector('#sa-mission-preview');
    if (pv) pv.addEventListener('click', async () => {
      const out = document.querySelector('#sa-mission-preview-out');
      let acts = [];
      try {
        acts = JSON.parse(((document.querySelector('#sa-mission-actions') || {}).value || '[]').trim() || '[]');
      } catch (e) {
        if (out) out.textContent = 'JSON 解析失败：' + String(e.message || e).slice(0, 80);
        return;
      }
      try {
        const r = await api('/api/agent/mission', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'preview', actions: acts})});
        const items = (r && r.items) || [];
        if (out) {
          out.textContent = items.length
            ? (r.ok ? '可执行：' : '有问题：') + items.map((x) => x.op + ' ' + x.path + ' → ' + (x.ok ? x.effect : x.why)).join('；')
            : '没有动作';
        }
      } catch (e) {
        if (out) out.textContent = '预览失败：' + String(e.message || e).slice(0, 100);
      }
    });
    bind('#sa-mission-pause', 'pause');
    bind('#sa-mission-resume', 'resume');
    bind('#sa-mission-stop', 'stop');
    const apBtn = document.querySelector('#sa-mission-approve-plan');
    if (apBtn) {
      apBtn.addEventListener('click', function () {
        if (!saPlanMissionId) return;
        if (!confirm('用当前计划启动执行？将以读写工作区权限运行，并实际修改文件。')) return;
        const steps = parseInt((document.querySelector('#sa-mission-steps') || {}).value || '3', 10);
        missionAction('approve_plan', {mission_id: saPlanMissionId,
          allow_write: true, max_steps: steps});
      });
    }
    const rjBtn = document.querySelector('#sa-mission-reject-plan');
    if (rjBtn) {
      rjBtn.addEventListener('click', function () {
        if (!saPlanMissionId) return;
        if (!confirm('拒绝当前计划？不会启动执行。')) return;
        missionAction('reject_plan', {mission_id: saPlanMissionId,
          reason: 'user_rejected'});
      });
    }
    const rf = document.querySelector('#sa-mission-refresh');
    if (rf) rf.addEventListener('click', missionFetch);
    /* ★ 2026-11-18 效率：自主任务区块已隐藏，只有它可见时才轮询。 */
    const _missionSec = document.querySelector('#sa-mission-sec');
    const _missionVisible = function () {
      return !!(_missionSec && _missionSec.offsetParent)
        && document.visibilityState !== 'hidden';
    };
    if (_missionVisible()) missionFetch();
    if (_missionVisible()) loadPendingPlans();
    setInterval(function () {
      if (_missionVisible()) {
        missionFetch();
        loadPendingPlans();
      }
    }, 5000);
  }

  /* ── 配置摘要 + 预设档位 ── */
  const PRESETS = {
    quick:    {steps: 3,  tools: 3,  tokens: 20000,  wall: 120, rounds: 1, outer: 0},
    standard: {steps: 8,  tools: 6,  tokens: 80000,  wall: 300, rounds: 1, outer: 0},
    deep:     {steps: 16, tools: 10, tokens: 200000, wall: 900, rounds: 3, outer: 2}
  };

  function setVal(sel, v) {
    const el = document.querySelector(sel);
    if (el) el.value = String(v);
  }

  function refreshConfigSummary() {
    const bar = document.querySelector('#sa-config-summary');
    if (!bar) return;
    const val = (sel) => {
      const el = document.querySelector(sel);
      return el ? String(el.value || '').trim() : '';
    };
    const backend = val('#dgtf-agent-backend') || '—';
    const perm = val('#dgtf-agent-permission') || '—';
    const steps = val('#dgtf-agent-max-steps') || '—';
    const tools = val('#dgtf-agent-tool-steps') || '—';
    const tokens = parseInt(val('#dgtf-agent-max-tokens') || '0', 10);
    const wall = val('#dgtf-agent-max-wall') || '—';
    const model = val('#dgtf-agent-model') || '—';
    const remoteEl = document.querySelector('#dgtf-agent-remote-enabled');
    const remote = !!(remoteEl && remoteEl.checked);
    const tokTxt = tokens >= 1000 ? Math.round(tokens / 1000) + 'k' : String(tokens);
    const danger = (perm === 'danger-full-access') || remote;

    const chip = document.querySelector('#sa-sum-mode');
    if (chip) {
      chip.textContent = danger ? '注意' : '当前';
      chip.className = 'sa-chip ' + (danger ? 'blocked' : 'idle');
    }
    const txt = document.querySelector('#sa-sum-text');
    if (txt) {
      txt.textContent = backend + ' · 权限 ' + perm + ' · 步数 ' + steps + '+' + tools
        + ' · token ' + tokTxt + ' · 墙钟 ' + wall + 's · 模型 ' + model
        + ' · 远程 ' + (remote ? '开' : '关')
        + (danger ? '（危险：完全访问或远程已开）' : '');
    }
    bar.classList.toggle('danger', danger);
  }

  /* 供 fillDgtfAgentConfig() 在回填/保存后刷新摘要（IIFE 内函数，挂 window 暴露）。 */
  window.__saRefreshConfigSummary = refreshConfigSummary;

  function initConfigSummary() {
    const bar = document.querySelector('#sa-config-summary');
    if (!bar) return;
    ['#dgtf-agent-backend', '#dgtf-agent-permission', '#dgtf-agent-max-steps',
     '#dgtf-agent-tool-steps', '#dgtf-agent-max-tokens', '#dgtf-agent-max-wall',
     '#dgtf-agent-model', '#dgtf-agent-remote-enabled'].forEach((sel) => {
      const el = document.querySelector(sel);
      if (!el) return;
      el.addEventListener('change', refreshConfigSummary);
      el.addEventListener('input', refreshConfigSummary);
    });
    bar.querySelectorAll('[data-sa-preset]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const p = PRESETS[btn.getAttribute('data-sa-preset')];
        if (!p) return;
        setVal('#dgtf-agent-max-steps', p.steps);
        setVal('#dgtf-agent-tool-steps', p.tools);
        setVal('#dgtf-agent-max-tokens', p.tokens);
        setVal('#dgtf-agent-max-wall', p.wall);
        setVal('#dgtf-agent-rounds', p.rounds);
        setVal('#dgtf-agent-outer-rounds', p.outer);
        refreshConfigSummary();
        const msg = $('#dgtf-agent-config-msg');
        if (msg) msg.textContent = '已套用「' + btn.textContent.trim() + '」档，点「保存配置」生效';
      });
    });
    refreshConfigSummary();
  }

  function boot() {
    initMission();
    initConfigSummary();
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);

  // 后端状态：App 启动时已后台探测 WorkBuddy 登录态，这里只读取展示。
  function initBackendStates() {
    const el = document.getElementById("sa-backend-state-text");
    if (!el) return;
    const load = function () {
      try {
        api("/api/agent/backends").then(function (r) {
          if (!r || !r.ok) { el.textContent = "后端状态：读取失败"; return; }
          const all = r.backends || [];
          const n = all.filter(function (b) { return b && b.available; }).length;
          const w = r.workbuddy_login || {};
          const ws = !w.at ? "未探测"
            : (w.ok ? "已登录" : "未登录（" + String(w.why || "").slice(0, 48) + "）");
          el.textContent = "后端状态：可用 " + n + "/" + all.length
            + " · WorkBuddy " + ws;
        }).catch(function () { el.textContent = "后端状态：读取失败"; });
      } catch (_) { el.textContent = "后端状态：读取失败"; }
    };
    const btn = document.getElementById("sa-backend-refresh");
    if (btn) btn.addEventListener("click", function () {
      el.textContent = "后端状态：正在重新探测 WorkBuddy 登录态…";
      try {
        api("/api/agent/backends/refresh").then(load).catch(load);
      } catch (_) { load(); }
    });
    load();
    window.setInterval(load, 60000);
  }
  document.addEventListener("DOMContentLoaded", initBackendStates);
  } else {
    boot();
  }
})();

  /* 合并后：配置页的"去自主任务"直接切到 Agent 面板 */
  const _goalGoto = document.querySelector('#dgtf-agent-goal-goto');
  if (_goalGoto) _goalGoto.addEventListener('click', () => {
    if (typeof openSheet === 'function') openSheet('view-agent');
    const card = document.querySelector('#sa-mission-sec');
    if (card && card.scrollIntoView) card.scrollIntoView({block: 'nearest'});
  });

/* ══ 轻量 toast（语音/图片等即时反馈用）═════════════════════════════
   ★ 原先代码里 `window.__saToast` 只在调用处出现、**从未定义** ⇒ 所有提示
     都是空操作，用户点朗读/录音完全没反馈，看起来就是"用不了"。
     这里补上真实现：右下角浮层，3s 自动消失，不依赖任何第三方库。 */
(function () {
  if (window.__saToast) return;
  var box = null;
  function ensureBox() {
    if (box && document.body.contains(box)) return box;
    box = document.createElement('div');
    box.id = 'sa-toast-box';
    box.setAttribute('role', 'status');
    box.style.cssText = 'position:fixed;right:18px;bottom:86px;z-index:99999;' +
      'display:flex;flex-direction:column;gap:8px;align-items:flex-end;' +
      'pointer-events:none;max-width:70vw';
    document.body.appendChild(box);
    return box;
  }
  window.__saToast = function (msg, kind) {
    try {
      var host = ensureBox();
      var el = document.createElement('div');
      var bg = kind === 'err' ? 'rgba(185,28,28,.94)'
        : (kind === 'ok' ? 'rgba(22,101,52,.94)' : 'rgba(17,24,39,.92)');
      el.style.cssText = 'background:' + bg + ';color:#fff;padding:9px 14px;' +
        'border-radius:9px;font-size:13px;line-height:1.5;box-shadow:0 6px 20px rgba(0,0,0,.22);' +
        'max-width:100%;word-break:break-word;opacity:0;transform:translateY(6px);' +
        'transition:opacity .18s,transform .18s';
      el.textContent = String(msg || '');
      host.appendChild(el);
      requestAnimationFrame(function () {
        el.style.opacity = '1'; el.style.transform = 'translateY(0)';
      });
      setTimeout(function () {
        el.style.opacity = '0'; el.style.transform = 'translateY(6px)';
        setTimeout(function () { try { el.remove(); } catch (_) {} }, 220);
      }, kind === 'err' ? 5200 : 3200);
    } catch (_) {
      try { console.log('[saToast]', msg); } catch (__) {}
    }
  };
})();

/* ══════════════════════════════════════════════════════════════════════
   会话库面板（2026-11-17）
   背景：会话库实有 9821 条，但入口只是一个 <select> 且硬顶 50 条 ⇒
   99.5% 的会话不可达。本面板提供 搜索 / 分页 / 置顶 / 重命名 / 删除，
   「载入」直接复用既有 loadSaHistory(sid)，不另造一套加载路径。
   ══════════════════════════════════════════════════════════════════════ */
const saSess = { offset: 0, limit: 30, q: "", items: [], total: 0,
                 hasMore: false, loading: false };

function saSessEsc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}

function saSessAgo(ts) {
  if (!ts) return "";
  const d = Date.now() / 1000 - ts;
  if (d < 60) return "刚刚";
  if (d < 3600) return Math.floor(d / 60) + " 分钟前";
  if (d < 86400) return Math.floor(d / 3600) + " 小时前";
  if (d < 86400 * 30) return Math.floor(d / 86400) + " 天前";
  const dt = new Date(ts * 1000);
  return (dt.getMonth() + 1) + "/" + dt.getDate();
}

function saSessGroup(ts) {
  if (!ts) return "更早";
  const now = new Date();
  const d = new Date(ts * 1000);
  const sameDay = d.toDateString() === now.toDateString();
  if (sameDay) return "今天";
  const y = new Date(now.getTime() - 86400000);
  if (d.toDateString() === y.toDateString()) return "昨天";
  if ((now - d) / 86400000 < 7) return "本周";
  return "更早";
}

function saSessRender() {
  const box = document.getElementById("sa-sess-list");
  const cnt = document.getElementById("sa-sess-count");
  const more = document.getElementById("sa-sess-more");
  if (!box) return;
  if (cnt) cnt.textContent = saSess.total ? ("共 " + saSess.total + " 个") : "";
  if (more) more.style.display = saSess.hasMore ? "" : "none";
  if (!saSess.items.length) {
    box.innerHTML = '<div style="padding:20px;text-align:center;font-size:12px;color:#6B7280">'
      + (saSess.q ? "没有匹配的会话" : "暂无会话") + "</div>";
    return;
  }
  const S = {
    group: "font-size:10.5px;color:#9CA3AF;padding:10px 6px 4px;letter-spacing:.05em",
    item: "padding:8px 9px;border-radius:9px;margin-bottom:2px",
    row1: "display:flex;align-items:baseline;gap:6px",
    pin: "font-size:10px;color:#B45309;flex:0 0 auto",
    title: "flex:1 1 auto;min-width:0;font-size:12.5px;font-weight:500;color:#111827;overflow:hidden;text-overflow:ellipsis;white-space:nowrap",
    meta: "flex:0 0 auto;font-size:10.5px;color:#9CA3AF;white-space:nowrap",
    prev: "font-size:11px;color:#6B7280;margin-top:3px;line-height:1.5;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical",
    acts: "display:flex;gap:5px;margin-top:6px",
    btn: "font-size:10.5px;padding:1px 8px;border:0;background:rgba(0,0,0,.055);border-radius:6px;color:#374151;cursor:pointer"
  };
  let html = "", lastG = "";
  saSess.items.forEach(function (x) {
    const g = saSessGroup(x.updated_at);
    if (g !== lastG) { html += '<div style="' + S.group + '">' + saSessEsc(g) + "</div>"; lastG = g; }
    const bg = x.pinned ? "background:rgba(94,106,210,.06);" : "";
    html += '<div class="sa-sess-item" data-sid="' + saSessEsc(x.sid) + '" style="' + S.item + bg + '">'
      + '<div style="' + S.row1 + '">'
      + (x.pinned ? '<span style="' + S.pin + '">★</span>' : "")
      + '<span style="' + S.title + '">' + saSessEsc(x.title || x.sid) + "</span>"
      + '<span style="' + S.meta + '">' + (x.n || 0) + " 轮 · " + saSessEsc(saSessAgo(x.updated_at)) + "</span>"
      + "</div>"
      + (x.preview ? '<div style="' + S.prev + '">' + saSessEsc(x.preview) + "</div>" : "")
      + '<div style="font-size:10px;color:#9CA3AF;margin-top:2px;font-family:var(--f-mono)">RUN ID：'
      + saSessEsc(x.run_id || '—') + '　会话 ID：' + saSessEsc(x.sid) + "</div>"
      + '<div style="' + S.acts + '">'
      + '<button data-act="load" style="' + S.btn + '">载入</button>'
      + '<button data-act="pin" style="' + S.btn + '">' + (x.pinned ? "取消置顶" : "置顶") + "</button>"
      + '<button data-act="rename" style="' + S.btn + '">重命名</button>'
      + '<button data-act="del" style="' + S.btn + '">删除</button>'
      + "</div></div>";
  });
  box.innerHTML = html;
}

async function saSessLoad(reset) {
  if (saSess.loading) return;
  saSess.loading = true;
  if (reset) { saSess.offset = 0; saSess.items = []; }
  const box = document.getElementById("sa-sess-list");
  if (box && reset) box.innerHTML = '<div style="padding:14px;font-size:12px;color:#6B7280">载入中…</div>';
  try {
    const r = await api("/api/sa/sessions?offset=" + saSess.offset
      + "&limit=" + saSess.limit + "&q=" + encodeURIComponent(saSess.q || ""));
    const items = (r && r.items) || [];
    saSess.items = reset ? items : saSess.items.concat(items);
    saSess.total = Number((r && r.total) || 0) || saSess.items.length;
    saSess.hasMore = !!(r && r.has_more);
    saSess.offset = saSess.items.length;
  } catch (e) {
    const msg = "会话库读取失败：" + String(e.message || e).slice(0, 80);
    if (window.__saToast) window.__saToast(msg, "err");
    const bx = document.getElementById("sa-sess-list");
    if (bx) bx.innerHTML = '<div style="padding:16px;font-size:12px;color:#B91C1C">'
      + saSessEsc(msg) + "</div>";
  } finally {
    saSess.loading = false;
    saSessRender();
  }
}

function saSessOpen(open) {
  const mask = document.getElementById("sa-sess-mask");
  const panel = document.getElementById("sa-sess-panel");
  if (!mask || !panel) return;
  if (open) {
    mask.classList.remove("hidden");
    panel.classList.remove("hidden");
    saSessLoad(true);
  } else {
    mask.classList.add("hidden");
    panel.classList.add("hidden");
  }
}

async function saSessAct(sid, act) {
  try {
    if (act === "load") {
      saSessOpen(false);
      if (typeof loadSaHistory === "function") loadSaHistory(sid);
      return;
    }
    if (act === "rename") {
      const cur = (saSess.items.find(function (x) { return x.sid === sid; }) || {}).title || "";
      const nv = window.prompt("重命名会话", cur);
      if (nv == null) return;
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "rename", title: nv }) });
      window.__saToast && window.__saToast("已重命名", "ok");
      saSessLoad(true);
      return;
    }
    if (act === "pin") {
      const it = saSess.items.find(function (x) { return x.sid === sid; }) || {};
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "pin", pinned: it.pinned ? 0 : 1 }) });
      saSessLoad(true);
      return;
    }
    if (act === "del") {
      if (!window.confirm("删除这个会话？可在数据库里恢复（软删除）。")) return;
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "delete" }) });
      window.__saToast && window.__saToast("已删除", "ok");
      saSessLoad(true);
    }
  } catch (e) {
    window.__saToast && window.__saToast("操作失败：" + String(e.message || e).slice(0, 70), "err");
  }
}

/* 事件委托：面板是后插入的，用 document 捕获避免绑定时机问题 */
document.addEventListener("click", function (e) {
  const tgt = e.target;
  if (!tgt || !tgt.closest) return;
  if (tgt.closest("#sa-sess-close") || tgt.closest("#sa-sess-mask")) {
    e.preventDefault(); saSessOpen(false); return;
  }
  if (tgt.closest("#sa-sess-more")) {
    e.preventDefault();
    if (saSess.hasMore) saSessLoad(false);
    return;
  }
  const b = tgt.closest(".sa-sess-acts button");
  if (b) {
    e.preventDefault();
    const item = b.closest(".sa-sess-item");
    const sid = item && item.getAttribute("data-sid");
    if (sid) saSessAct(sid, b.getAttribute("data-act"));
  }
}, true);

let __saSessTimer = null;
document.addEventListener("input", function (e) {
  if (!e.target || e.target.id !== "sa-sess-q") return;
  const v = String(e.target.value || "");
  clearTimeout(__saSessTimer);
  __saSessTimer = setTimeout(function () { saSess.q = v.trim(); saSessLoad(true); }, 320);
}, true);

/* 会话库：跳转独立页面。★ 必须用外部脚本绑定 —— 页面 CSP 为 script-src 'self'，
   内联 onclick / javascript: URL 都会被拦（这正是上一版点了没反应的原因）。 */
document.addEventListener("click", function (e) {
  const a = e.target && e.target.closest && e.target.closest("#sa-sess-open");
  if (!a) return;
  e.preventDefault();
  const tk = new URLSearchParams(location.search).get("t") || "";
  location.href = "/sessions" + (tk ? "?t=" + encodeURIComponent(tk) : "");
}, true);

/* ═══ Super Agent 面板 · 会话/产物 两个 tab 的增强（2026-11-17）═══
   在原有 agentRenderDsh / agentRenderDshArt 基础上增量：
   会话 tab 加 搜索 / 加载更多 / 置顶·重命名·删除；产物 tab 加 名称过滤。
   数据源换成 /api/sa/sessions（分页，覆盖全部 9821 条），后端已就绪。 */
const _saTab = { offset: 0, limit: 50, q: "", total: 0, hasMore: false, busy: false };

async function _saTabLoad(reset) {
  if (_saTab.busy) return;
  _saTab.busy = true;
  if (reset) { _saTab.offset = 0; }
  try {
    const r = await api("/api/sa/sessions?offset=" + _saTab.offset
      + "&limit=" + _saTab.limit + "&q=" + encodeURIComponent(_saTab.q || ""));
    const items = (r && r.items) || [];
    _saTab.total = Number((r && r.total) || 0);
    _saTab.hasMore = !!(r && r.has_more);
    _saTab.offset = (reset ? 0 : _saTab.offset) + items.length;
    const mapped = items.map(function (x) {
      return { id: x.sid, last_task: x.last_task, title: x.title,
               n: x.n, updated_at: x.updated_at, pinned: x.pinned,
               status: x.status || "done" };
    });
    agentSaSessions = reset ? mapped : (agentSaSessions || []).concat(mapped);
    if (typeof agentRenderDsh === "function") agentRenderDsh();
    const more = document.getElementById("agent-sess-more");
    if (more) more.textContent = _saTab.hasMore
      ? ("加载更多（" + (agentSaSessions || []).length + "/" + _saTab.total + "）")
      : ("已全部 " + (agentSaSessions || []).length + " 条");
  } catch (e) {
    if (window.__saToast) window.__saToast("会话加载失败：" + String(e.message || e).slice(0, 60), "err");
  } finally {
    _saTab.busy = false;
  }
}

async function _saTabAct(sid, act) {
  try {
    if (act === "rename") {
      const cur = ((agentSaSessions || []).find(function (x) { return x.id === sid; }) || {}).title || "";
      const nv = window.prompt("重命名会话", cur);
      if (nv == null) return;
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "rename", title: nv }) });
    } else if (act === "pin") {
      const it = (agentSaSessions || []).find(function (x) { return x.id === sid; }) || {};
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "pin", pinned: it.pinned ? 0 : 1 }) });
    } else if (act === "del") {
      if (!window.confirm("删除这个会话？（软删除，可从数据库恢复）")) return;
      await api("/api/sa/sessions/meta", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sid: sid, action: "delete" }) });
    } else { return; }
    _saTabLoad(true);
  } catch (e) {
    if (window.__saToast) window.__saToast("操作失败：" + String(e.message || e).slice(0, 70), "err");
  }
}

let __saTabTimer = null;
document.addEventListener("input", function (e) {
  const el = e.target;
  if (!el || !el.id) return;
  if (el.id === "agent-sess-q") {
    clearTimeout(__saTabTimer);
    __saTabTimer = setTimeout(function () { _saTab.q = el.value.trim(); _saTabLoad(true); }, 320);
  } else if (el.id === "agent-art-q") {
    if (typeof agentRenderDshArt === "function") agentRenderDshArt();
  }
}, true);

document.addEventListener("click", function (e) {
  const el = e.target;
  if (!el || !el.closest) return;
  const more = el.closest("#agent-sess-more");
  if (more) { e.preventDefault(); _saTabLoad(false); return; }
  const b2 = el.closest("[data-sa-act]");
  if (b2) {
    e.preventDefault();
    e.stopPropagation();
    const sid = b2.getAttribute("data-sid");
    const act = b2.getAttribute("data-sa-act");
    if (sid && act) _saTabAct(sid, act);
  }
}, true);

/* ═══ 会话下拉浮层（2026-11-17）═══
   原生 <select> 的宽度由最长 option 决定，永远比"载入历史会话"这几个字宽，
   而且长标题看不全。这里改成 button + 可搜索浮层；select 保留为隐藏的值容器。 */
function _saHistRenderList() {
  const box = document.getElementById("sa-hist-list");
  if (!box) return;
  const qEl = document.getElementById("sa-hist-q");
  const qRaw = String((qEl && qEl.value) || "").trim();
  const q = qRaw.toLowerCase();
  const showTestEl = document.getElementById("sa-hist-showtest");
  const showTest = !!(showTestEl && showTestEl.checked);
  // ★ 有搜索词就查后台全库（本地只有 149 条，覆盖不到 9821 条历史）
  if (qRaw.length >= 2) {
    _saHistSearchRemote(qRaw, showTest);
    return;
  }
  if (saHistoryRows === null) {
    box.innerHTML = '<div class="sa-hist-empty">正在载入历史会话…</div>';
    return;
  }
  let rows = (saHistoryRows || []);
  // 默认隐藏自检/测试会话（约 14%），否则真实对话会被淹没
  if (!showTest) rows = rows.filter(function (x) { return !x.is_test; });
  rows = rows.filter(function (x) {
    if (!q) return true;
    const s = String((x.title || x.last_task || x.id || "")).toLowerCase();
    return s.indexOf(q) >= 0;
  });
  if (!rows.length) {
    box.innerHTML = '<div class="sa-hist-empty">'
      + (q ? "没有匹配的会话" : "暂无历史会话") + "</div>";
    return;
  }
  box.innerHTML = rows.map(function (x) {
    const kind = x.kind === "dsh" ? "dsh" : "sa";
    const val = kind + ":" + String(x.id || "");
    const title = String(x.title || x.last_task || x.id || "");
    const n = Number(x.n || x.turns || 0);
    const running = String(x.status || "") === "running" || !!x.running;
    return '<div class="sa-hist-item" data-v="' + esc(val) + '">'
      + '<span class="sa-hist-dot' + (running ? " run" : "") + '" title="'
      + (running ? "进行中" : "已完成") + '"></span>'
      + '<span class="sa-hist-kind k-' + kind + '">' + (kind === "dsh" ? "DSH" : "SA") + "</span>"
      + (x.is_test ? '<span class="sa-hist-test">测试</span>' : "")
      + '<span class="sa-hist-t">' + esc(title) + "</span>"
      + '<span class="sa-hist-n">' + (n ? n + " 轮" : "") + "</span></div>";
  }).join("");
}

function _saHistPosition() {
  const pop = document.getElementById("sa-hist-pop");
  const btn = document.getElementById("sa-hist-btn");
  if (!pop || !btn || pop.classList.contains("hidden")) return;
  const r = btn.getBoundingClientRect();
  const vw = window.innerWidth || 1280;
  const vh = window.innerHeight || 800;
  const w = Math.min(360, vw - 24);
  let left = Math.min(Math.max(12, r.right - w), vw - w - 12);
  const top = Math.max(12, r.bottom + 8);
  const h = Math.min(Math.round(vh * 0.52), Math.max(220, vh - top - 12));
  pop.style.position = "fixed";
  pop.style.left = left + "px";
  pop.style.top = top + "px";
  pop.style.right = "auto";
  pop.style.bottom = "auto";
  pop.style.width = w + "px";
  pop.style.height = h + "px";
}

function _saHistOpen(open) {
  const pop = document.getElementById("sa-hist-pop");
  const btn = document.getElementById("sa-hist-btn");
  if (!pop) return;
  if (open) {
    /* 侧边抽屉必须脱离带 transform 的头部容器，否则 position:fixed
       会被祖先的 transform 当成包含块，弹层被压成头部一条窄带。 */
    if (pop.parentElement !== document.body) document.body.appendChild(pop);
    pop.classList.remove("hidden");
    _saHistPosition();
    if (!saHistoryRows || !saHistoryRows.length) {
      try { loadSaHistoryOptions(); } catch (_) {}
    }
    _saHistRenderList();
    const qEl = document.getElementById("sa-hist-q");
    if (qEl) { qEl.value = ""; }
    if (btn) {
      btn.classList.add("on");
      btn.setAttribute("aria-expanded", "true");
    }
  } else {
    pop.classList.add("hidden");
    if (btn) {
      btn.classList.remove("on");
      btn.setAttribute("aria-expanded", "false");
    }
  }
}

if (!window.__saHistPositionBound) {
  window.__saHistPositionBound = true;
  window.addEventListener("resize", function () {
    try { _saHistPosition(); } catch (_) {}
  });
  document.addEventListener("scroll", function () {
    try { _saHistPosition(); } catch (_) {}
  }, true);
}

document.addEventListener("keydown", function (e) {
  const pop = document.getElementById("sa-hist-pop");
  if (!pop || pop.classList.contains("hidden")) return;
  if (e.key === "Escape") {
    e.preventDefault();
    _saHistOpen(false);
    return;
  }
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && e.key !== "Enter") return;
  const items = Array.prototype.slice.call(pop.querySelectorAll(".sa-hist-item"));
  if (!items.length) return;
  const q = document.getElementById("sa-hist-q");
  const btn = document.getElementById("sa-hist-btn");
  const focusInside = (e.target === q || e.target === pop || e.target === btn
    || (e.target && e.target.closest && e.target.closest("#sa-hist-pop"))
    || document.activeElement === btn
    || (pop.contains(document.activeElement)));
  if (!focusInside && e.target !== document.body) return;
  e.preventDefault();
  let idx = items.findIndex(function (x) { return x.classList.contains("on"); });
  if (e.key === "Enter") {
    if (idx < 0) idx = 0;
    items[idx].click();
    return;
  }
  idx = e.key === "ArrowDown"
    ? (idx < 0 ? 0 : (idx + 1) % items.length)
    : (idx <= 0 ? items.length - 1 : idx - 1);
  items.forEach(function (x) { x.classList.remove("on"); });
  items[idx].classList.add("on");
  try { items[idx].scrollIntoView({block: "nearest"}); } catch (_) {}
});
document.addEventListener("mouseover", function (e) {
  const it = e.target && e.target.closest && e.target.closest(".sa-hist-item");
  if (!it) return;
  const pop = document.getElementById("sa-hist-pop");
  if (!pop) return;
  pop.querySelectorAll(".sa-hist-item.on").forEach(function (x) {
    x.classList.remove("on");
  });
  it.classList.add("on");
});
document.addEventListener("click", function (e) {
  const el = e.target;
  if (!el || !el.closest) return;
  if (el.closest("#sa-hist-close")) { e.preventDefault(); _saHistOpen(false); return; }
  if (el.closest("#sa-hist-btn")) {
    e.preventDefault();
    const pop = document.getElementById("sa-hist-pop");
    _saHistOpen(!!(pop && pop.classList.contains("hidden")));
    return;
  }
  const item = el.closest(".sa-hist-item");
  if (item) {
    e.preventDefault();
    const v = item.getAttribute("data-v") || "";
    _saHistOpen(false);
    try {
      const sel = document.getElementById("sa-history-select");
      if (sel) sel.value = v;
      _saHistPick(v);
    } catch (_) {}
    return;
  }
  // 点空白处收起
  if (el.closest("#sa-hist-btn") || el.closest("#sa-hist-pop")
      || el.closest("#sa-history-wrap")) return;
  _saHistOpen(false);
}, true);

document.addEventListener("input", function (e) {
  if (e.target && (e.target.id === "sa-hist-q" || e.target.id === "sa-hist-showtest")) {
    _saHistRenderList();
  }
}, true);

document.addEventListener("keydown", function (e) {
  if (e.key === "Escape") _saHistOpen(false);
}, true);

/* ═══ 徽章失败态 = 重试入口（2026-11-17）═══
   用户要求：完成徽章在失败时变成「重试」，点一下能重新加载会话或继续任务。
   做法：不给徽章换元素，只挂/摘 click 与 class，避免影响现有 rl-badge 的样式体系。 */
function _saBindRetryBadge(badge) {
  const el = badge || document.getElementById("rl-badge");
  if (!el) return;
  const st = String(el.textContent || "");
  const failed = /失败|错误|中断|终止|error/i.test(st);
  if (failed) {
    el.classList.add("badge-retry");
    el.setAttribute("role", "button");
    el.setAttribute("tabindex", "0");
    el.title = "本次执行失败，点击重试（沿用同一会话继续）";
    el.onclick = function (e) {
      e.preventDefault();
      _saRetryCurrent();
    };
    el.onkeydown = function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); _saRetryCurrent(); }
    };
  } else {
    el.classList.remove("badge-retry");
    el.removeAttribute("role");
    el.removeAttribute("tabindex");
    el.onclick = null;
    el.onkeydown = null;
  }
}

/* 重试：优先点现有的「重试」按钮（它已带 run_id 与全部上下文），
   没有就退回「加载历史消息」重画。 */
function _saRetryCurrent() {
  try {
    const rb = document.getElementById("rl-retry");
    if (rb && !rb.classList.contains("hidden") && !rb.disabled) { rb.click(); return; }
    const eb = document.getElementById("rl-earlier");
    if (eb && typeof eb.onclick === "function") { eb.click(); return; }
    if (typeof saRenderHome === "function") saRenderHome();
  } catch (_) {}
}

/* 后台全库搜索（防抖 300ms）。
   背景：抽屉里的 saHistoryRows 只有 ~149 条（/api/super_agent/sessions 的上限），
   而会话库有 9821 条 —— 不查后台就永远找不到旧会话。 */
let __saHistSearchTimer = null;
let __saHistSeq = 0;
function _saHistSearchRemote(q, showTest) {
  const box = document.getElementById("sa-hist-list");
  if (box) box.innerHTML = '<div class="sa-hist-empty">搜索中…</div>';
  clearTimeout(__saHistSearchTimer);
  const seq = ++__saHistSeq;
  __saHistSearchTimer = setTimeout(async function () {
    try {
      const r = await api("/api/sa/sessions?offset=0&limit=60&q=" + encodeURIComponent(q));
      if (seq !== __saHistSeq) return;   // 迟到的结果丢弃
      let items = (r && r.items) || [];
      if (!showTest) items = items.filter(function (x) { return !x.is_test; });
      // 活跃在前：运行中 > 置顶 > 最近更新
      items.sort(function (a, b) {
        const ra = String(a.status || "") === "running" ? 1 : 0;
        const rb = String(b.status || "") === "running" ? 1 : 0;
        if (ra !== rb) return rb - ra;
        const pa = a.pinned ? 1 : 0, pb = b.pinned ? 1 : 0;
        if (pa !== pb) return pb - pa;
        return Number(b.updated_at || 0) - Number(a.updated_at || 0);
      });
      if (!box) return;
      const total = Number((r && r.total) || items.length);
      if (!items.length) {
        box.innerHTML = '<div class="sa-hist-empty">没有匹配的会话</div>';
        return;
      }
      box.innerHTML = items.map(function (x) {
        const running = String(x.status || "") === "running";
        const n = Number(x.n || 0);
        return '<div class="sa-hist-item" data-v="sa:' + esc(x.sid || "") + '">'
          + '<span class="sa-hist-dot' + (running ? " run" : "") + '" title="'
          + (running ? "进行中" : "已完成") + '"></span>'
          + '<span class="sa-hist-kind k-sa">SA</span>'
          + (x.is_test ? '<span class="sa-hist-test">测试</span>' : "")
          + '<span class="sa-hist-t">' + esc(x.title || x.last_task || x.sid || "") + "</span>"
          + '<span class="sa-hist-n">' + (n ? n + " 轮" : "") + "</span></div>";
      }).join("")
        + '<div class="sa-hist-more">显示前 ' + items.length + " 条（共匹配 "
        + total + " 条），继续输入可缩小范围</div>";
    } catch (e) {
      if (box) box.innerHTML = '<div class="sa-hist-empty">搜索失败：'
        + esc(String(e.message || e).slice(0, 60)) + "</div>";
    }
  }, 300);
}



/* ── 自主循环控制面 ─────────────────────────────── */
(function () {
  const chr_n = String.fromCharCode(10);
  const $sec = () => document.getElementById('sa-autonomy-sec');
  const $state = () => document.getElementById('sa-autonomy-state');
  const $goals = () => document.getElementById('sa-autonomy-goals');
  async function refreshAutonomyPanel() {
    if (!$sec()) return;
    try {
      const d = await api('/api/autonomy/status');
      const g = await api('/api/autonomy/goals?slim=1');
      const st = d.running ? '运行中' : (d.state || 'idle');
      const c = d.goals || {};
      if ($state()) {
        $state().textContent = '状态：' + st + ' · 待办 ' + (c.pending || 0)
          + ' · 完成 ' + (c.done || 0) + ' · 失败 ' + (c.failed || 0)
          + ' · 待答 ' + (d.human_pending || 0)
          + ' · 待批 ' + (d.approvals_pending || 0);
      }
      const rows = (g.goals || []).slice().sort(function (a, b) {
        const rank = { active: 0, pending: 1, done: 2, failed: 3 };
        return (rank[a.status] || 9) - (rank[b.status] || 9);
      }).slice(0, 8).map(function (x) {
        return '[' + x.status + '] ' + (x.title || x.id || '');
      });
      let statsTxt = '';
      try {
        const modes = ((d.orchestration_stats || {}).modes || []).slice(0, 3);
        if (modes.length) {
          statsTxt = '\n\n运行时统计：' + modes.map(function (m) {
            return (m.mode || '?') + ' n=' + (m.n || 0)
              + ' ok=' + (m.ok || 0) + ' fail=' + (m.fail || 0)
              + ' avg=' + Math.round(Number(m.avg_ms || 0)) + 'ms';
          }).join(' · ');
        }
      } catch (e) {}
      if ($goals()) {
        $goals().textContent = (rows.length ? rows.join('\n')
          : '暂无目标；点「启动自主」或调用 API 添加。') + statsTxt;
      }
    } catch (e) {
      if ($state()) $state().textContent = '状态：读取失败';
      if ($goals()) $goals().textContent = String(e.message || e).slice(0, 160);
    }
  }
  async function autonomyPost(action, extra) {
    const body = Object.assign({ action: action }, extra || {});
    try {
      await api('/api/autonomy/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      await refreshAutonomyPanel();
    } catch (e) {
      if ($goals()) $goals().textContent = '操作失败：' + String(e.message || e).slice(0, 160);
    }
  }
  function wire() {
    const start = document.getElementById('sa-autonomy-start');
    const stop = document.getElementById('sa-autonomy-stop');
    const once = document.getElementById('sa-autonomy-once');
    const refresh = document.getElementById('sa-autonomy-refresh');
    if (start) start.addEventListener('click', function () {
      autonomyPost('start', { steps: 20, interval: 15, review: true, self_modify: false });
    });
    if (stop) stop.addEventListener('click', function () { autonomyPost('stop'); });
    if (once) once.addEventListener('click', function () { autonomyPost('run_once'); });
    if (refresh) refresh.addEventListener('click', refreshAutonomyPanel);
    const human = document.getElementById('sa-autonomy-human');
    const appr = document.getElementById('sa-autonomy-approval');
    const ob = document.getElementById('sa-autonomy-outbox');
    if (human) human.addEventListener('click', async function () {
      try {
        const r = await api('/api/autonomy/human');
        const q = (r.pending || [])[0];
        if (!q) { alert('没有待答问题'); return; }
        const ans = prompt(q.question || '请回答', '');
        if (ans === null || !String(ans).trim()) return;
        await api('/api/autonomy/', {method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'answer_question',
                                qid: q.qid, answer: String(ans)})});
        await refreshAutonomyPanel();
      } catch (e) { alert('待答读取失败：' + String(e.message || e).slice(0, 120)); }
    });
    if (appr) appr.addEventListener('click', async function () {
      try {
        const r = await api('/api/autonomy/approvals');
        const a = (r.pending || [])[0];
        if (!a) { alert('没有待批审项'); return; }
        const ok = confirm('审批：' + (a.goal_title || a.goal_id) + chr_n + (a.reason || '') + chr_n + '批准？');
        await api('/api/autonomy/', {method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({action: 'decide_approval',
                                approval_id: a.approval_id, approve: ok})});
        await refreshAutonomyPanel();
      } catch (e) { alert('审批读取失败：' + String(e.message || e).slice(0, 120)); }
    });
    if (ob) ob.addEventListener('click', function () { openSheet('view-outbox'); });
    refreshAutonomyPanel();
    setInterval(function () {
      const va = document.querySelector('#view-agent.active');
      if (va) refreshAutonomyPanel();
    }, 5000);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', wire);
  } else {
    wire();
  }
})();

/* ── 全局命令面板（Ctrl+K）──────────────────────────────────────
   统一入口：页面跳转 + SA可视化动作 + 常用操作；键盘可完全操作。 */
(function initCommandPalette() {
  'use strict';
  let items = [], filtered = [], index = 0, opened = false, prevFocus = null;
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }
  function buildItems() {
    const out = [];
    out.push({label: '打开 SA可视化', kind: '页面', keywords: 'sa viz 可视化 全局',
      run: function () { openSheet('sa-viz'); }});
    out.push({label: 'SA可视化 · 质量与治理', kind: '页面', keywords: 'sa viz quality 质量 治理',
      run: function () {
        openSheet('sa-viz');
        setTimeout(function () { switchSaVizTab('quality'); }, 280);
      }});
    out.push({label: 'SA可视化 · 资源与交付', kind: '页面', keywords: 'sa viz resources 资源 交付',
      run: function () {
        openSheet('sa-viz');
        setTimeout(function () { switchSaVizTab('resources'); }, 280);
      }});
    out.push({label: '打开 Super Agent 配置', kind: '页面', keywords: 'super agent config 配置',
      run: function () { openSheet('view-agent-config'); }});
    document.querySelectorAll('#drawer .nav-btn[data-sheet]').forEach(function (b) {
      const sheet = b.getAttribute('data-sheet');
      const label = (b.querySelector('.nb-name') || {}).textContent
        || sheet;
      out.push({label: '打开：' + String(label).trim(), kind: '页面',
        keywords: sheet + ' ' + (b.getAttribute('data-tip') || ''),
        run: function () { openSheet(sheet); }});
    });
    out.push({label: '打开面板抽屉', kind: '操作', keywords: 'drawer 侧栏 面板',
      run: function () { openDrawer(); }});
    out.push({label: '查看快捷键帮助', kind: '操作', keywords: 'help shortcut 快捷键 ?',
      run: function () { if (window.openShortcutHelp) window.openShortcutHelp(); }});
    out.push({label: '聚焦对话输入框', kind: '操作', keywords: 'focus 输入框 对话 alt+j',
      run: function () {
        const q = document.querySelector('#question');
        if (q) q.focus();
      }});
    out.push({label: '关闭当前面板', kind: '操作', keywords: 'close sheet 面板',
      run: function () { closeSheet(); }});
    out.push({label: '新建对话', kind: '操作', keywords: 'new chat 新对话',
      run: function () { const b = document.querySelector('#newchat-btn'); if (b) b.click(); }});
    out.push({label: '刷新全部库', kind: '操作', keywords: 'agent refresh 刷新',
      run: function () { const b = document.querySelector('#agent-refresh'); if (b) b.click(); }});
    out.push({label: '刷新 SA可视化', kind: '操作', keywords: 'sa viz refresh 刷新',
      run: function () { openSheet('sa-viz'); setTimeout(function () { loadSaViz(true); }, 280); }});
    out.push({label: '暂停 / 恢复 SA可视化自动刷新', kind: '操作', keywords: 'sa viz auto 暂停 恢复 刷新',
      run: function () { openSheet('sa-viz'); setTimeout(function () {
        const b = document.querySelector('#sa-viz-auto'); if (b) b.click(); }, 280); }});
    out.push({label: '导出 SA可视化快照', kind: '操作', keywords: 'sa viz export 导出 json',
      run: function () { exportSaVizSnapshot(); }});
    out.push({label: '复制 SA可视化深链', kind: '操作', keywords: 'sa viz link 复制 深链',
      run: function () { copySaVizLink(); }});
    return out;
  }
  function render() {
    const list = document.querySelector('#cmd-list');
    if (!list) return;
    const q = String((document.querySelector('#cmd-input') || {}).value || '')
      .trim().toLowerCase();
    filtered = items.filter(function (x) {
      if (!q) return true;
      return (x.label + ' ' + x.kind + ' ' + (x.keywords || ''))
        .toLowerCase().indexOf(q) >= 0;
    });
    if (index >= filtered.length) index = Math.max(0, filtered.length - 1);
    if (!filtered.length) {
      list.innerHTML = '<div class="cmd-empty">无匹配页面或操作</div>';
      return;
    }
    list.innerHTML = filtered.map(function (x, i) {
      return '<div class="cmd-item ' + (i === index ? 'on' : '')
        + '" data-cmd-index="' + i + '" role="option" aria-selected="'
        + (i === index ? 'true' : 'false') + '"><span class="cmd-label">'
        + esc(x.label) + '</span><span class="cmd-kind">' + esc(x.kind)
        + '</span></div>';
    }).join('');
  }
  function close() {
    const p = document.querySelector('#cmd-palette');
    if (!p) return;
    p.classList.add('hidden');
    opened = false;
    if (prevFocus && prevFocus.isConnected) {
      try { prevFocus.focus({preventScroll: true}); } catch (_) {}
    }
    prevFocus = null;
  }
  function open() {
    const p = document.querySelector('#cmd-palette');
    const input = document.querySelector('#cmd-input');
    if (!p || !input) return;
    prevFocus = document.activeElement;
    items = buildItems();
    filtered = items;
    index = 0;
    input.value = '';
    render();
    p.classList.remove('hidden');
    opened = true;
    setTimeout(function () { try { input.focus(); } catch (_) {} }, 0);
  }
  function execute() {
    const x = filtered[index];
    if (!x) return;
    close();
    try { x.run(); } catch (_) {}
  }
  function init() {
    const p = document.querySelector('#cmd-palette');
    const input = document.querySelector('#cmd-input');
    const list = document.querySelector('#cmd-list');
    if (!p || !input || !list) return;
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && String(e.key).toLowerCase() === 'k') {
        e.preventDefault();
        if (opened) close(); else open();
        return;
      }
      if (!opened) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (!filtered.length) return;
        index = (index + (e.key === 'ArrowDown' ? 1 : -1) + filtered.length)
          % filtered.length;
        render();
        return;
      }
      if (e.key === 'Enter') { e.preventDefault(); execute(); }
    }, true);
    input.addEventListener('input', function () { index = 0; render(); });
    list.addEventListener('click', function (e) {
      const row = e.target.closest('[data-cmd-index]');
      if (!row) return;
      index = Number(row.getAttribute('data-cmd-index')) || 0;
      execute();
    });
    p.addEventListener('click', function (e) {
      if (e.target && e.target.getAttribute('data-cmd-close')) close();
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ── 对话快捷命令：输入框以 / 开头触发 ─────────────────────────── */
(function initSlashCommands() {
  'use strict';
  const COMMANDS = [
    {cmd: '/sa', desc: '打开 SA可视化', run: function () { openSheet('sa-viz'); }},
    {cmd: '/quality', desc: 'SA可视化 · 质量与治理', run: function () {
      openSheet('sa-viz'); setTimeout(function () { switchSaVizTab('quality'); }, 260);
    }},
    {cmd: '/palette', desc: '打开全局命令面板', run: function () {
      document.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', ctrlKey: true, bubbles: true}));
    }},
    {cmd: '/new', desc: '新建对话', run: function () {
      const b = document.querySelector('#newchat-btn'); if (b) b.click();
    }},
    {cmd: '/drawer', desc: '打开面板抽屉', run: function () { openDrawer(); }},
    {cmd: '/refresh', desc: '刷新全部库', run: function () {
      const b = document.querySelector('#agent-refresh'); if (b) b.click();
    }},
    {cmd: '/copy', desc: '复制最近回复', run: function () {
      const body = document.querySelector('#runlog-body');
      const txt = String(body ? body.innerText : '').trim();
      if (!txt) { if (window.__saToast) window.__saToast('暂无可复制回复'); return; }
      copySlashText(txt);
    }},
    {cmd: '/stop', desc: '停止当前运行', run: function () {
      const b = document.querySelector('#run-btn');
      if (b && b.classList.contains('stop')) b.click();
      else if (window.__saToast) window.__saToast('当前没有运行中的任务');
    }},
    {cmd: '/tts', desc: '朗读最近回复', run: function () {
      const b = document.querySelector('#sa-tts-btn'); if (b) b.click();
    }},
    {cmd: '/help', desc: '打开快捷键帮助', run: function () {
      if (window.openShortcutHelp) window.openShortcutHelp();
      else document.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', ctrlKey: true, bubbles: true}));
    }},
    {cmd: '/clear', desc: '清空当前输入', run: function () {
      const q = document.querySelector('#question');
      if (q) { q.value = ''; q.style.height = ''; }
    }},
  ];
  let list = [], index = 0, hintEl = null, input = null;
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }
  function copySlashText(txt) {
    let ok = false;
    try {
      if (window.__saCopySync && window.__saCopySync(txt)) {
        if (window.__saToast) window.__saToast('最近回复已复制');
        return;
      }
      if (navigator.clipboard) {
        navigator.clipboard.writeText(txt).then(function () {
          if (window.__saToast) window.__saToast('最近回复已复制');
        }).catch(function () {});
        ok = true;
      }
    } catch (_) { ok = false; }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = txt; ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        document.execCommand('copy'); ta.remove();
        if (window.__saToast) window.__saToast('最近回复已复制');
      } catch (_) {}
    }
  }
  function render() {
    if (!hintEl) return;
    hintEl.innerHTML = list.length ? list.map(function (x, i) {
      return '<div class="slash-item ' + (i === index ? 'on' : '')
        + '" data-slash-index="' + i + '"><b>' + esc(x.cmd)
        + '</b><span>' + esc(x.desc) + '</span></div>';
    }).join('') : '<div class="slash-empty">无匹配命令</div>';
    hintEl.classList.toggle('hidden', false);
  }
  function hide() {
    if (hintEl) hintEl.classList.add('hidden');
  }
  function apply() {
    if (!input) return;
    const v = String(input.value || '');
    if (!v.startsWith('/') || v.indexOf('\n') >= 0) { hide(); return; }
    const q = v.split(/\s+/)[0].toLowerCase();
    list = COMMANDS.filter(function (x) {
      return !q || x.cmd.indexOf(q) === 0 || x.desc.indexOf(v.slice(1)) >= 0;
    });
    index = 0;
    render();
  }
  function execute(x) {
    if (!x) return;
    hide();
    if (input) { input.value = ''; input.style.height = ''; }
    try { x.run(); } catch (_) {}
  }
  function onKey(e) {
    if (!input) return;
    const v = String(input.value || '');
    if (!v.startsWith('/')) return;
    if (e.key === 'Escape') {
      e.preventDefault(); e.stopImmediatePropagation();
      input.value = ''; hide();
      return;
    }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!list.length) return;
      e.preventDefault(); e.stopImmediatePropagation();
      index = (index + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length;
      render();
      return;
    }
    if (e.key === 'Tab') {
      if (!list.length) return;
      e.preventDefault(); e.stopImmediatePropagation();
      input.value = list[index].cmd + ' ';
      return;
    }
    if (e.key !== 'Enter') return;
    e.preventDefault(); e.stopImmediatePropagation();
    const exact = COMMANDS.filter(function (x) {
      return x.cmd === v.trim().toLowerCase();
    })[0];
    if (exact) { execute(exact); return; }
    if (list.length) {
      input.value = list[index].cmd + ' ';
      apply();
      return;
    }
    if (window.__saToast) window.__saToast('未知命令：' + v.trim());
  }
  function init() {
    input = document.querySelector('#question');
    hintEl = document.querySelector('#slash-hints');
    if (!input || !hintEl) return;
    input.addEventListener('input', apply);
    input.addEventListener('keydown', onKey, true);
    hintEl.addEventListener('mousedown', function (e) { e.preventDefault(); });
    hintEl.addEventListener('click', function (e) {
      const row = e.target.closest('[data-slash-index]');
      if (!row) return;
      const x = list[Number(row.getAttribute('data-slash-index')) || 0];
      execute(x);
    });
    document.addEventListener('click', function (e) {
      if (hintEl.classList.contains('hidden')) return;
      if (e.target && (e.target === input || hintEl.contains(e.target))) return;
      hide();
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ── 对话内查找（Ctrl+F）：高亮匹配 + 上/下跳转 ─────────────── */
(function initConversationFind() {
  'use strict';
  const SKIP = new Set(['SCRIPT', 'STYLE', 'BUTTON', 'INPUT', 'TEXTAREA',
    'SELECT', 'OPTION', 'MARK']);
  let bar = null, input = null, countEl = null, body = null;
  let marks = [], cur = 0, timer = null, prevFocus = null;
  function escRe(s) {
    return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }
  function clearMarks() {
    marks.forEach(function (m) {
      const parent = m.parentNode;
      if (!parent) return;
      parent.replaceChild(document.createTextNode(m.textContent || ''), m);
      parent.normalize();
    });
    marks = []; cur = 0;
  }
  function collectTextNodes(root) {
    const out = [];
    if (!root) return out;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        const p = n.parentElement;
        if (!p || !n.nodeValue || !n.nodeValue.trim()) {
          return NodeFilter.FILTER_REJECT;
        }
        if (SKIP.has(p.tagName)) return NodeFilter.FILTER_REJECT;
        if (p.closest('button, textarea, input, select, [contenteditable="true"], .sa-main-actions')) {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    let n;
    while ((n = walker.nextNode())) out.push(n);
    return out;
  }
  function highlight(q) {
    clearMarks();
    if (!body || !q) { updateCount(); return; }
    const re = new RegExp(escRe(q), 'gi');
    const nodes = collectTextNodes(body);
    nodes.forEach(function (node) {
      const text = node.nodeValue || '';
      if (!text || text.toLowerCase().indexOf(q.toLowerCase()) < 0) return;
      const frag = document.createDocumentFragment();
      let last = 0, m;
      re.lastIndex = 0;
      while ((m = re.exec(text)) !== null) {
        if (m.index > last) {
          frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        }
        const mark = document.createElement('mark');
        mark.className = 'rl-find-hit';
        mark.textContent = m[0];
        frag.appendChild(mark);
        last = m.index + m[0].length;
        if (!m[0].length) re.lastIndex++;
      }
      if (last < text.length) {
        frag.appendChild(document.createTextNode(text.slice(last)));
      }
      if (node.parentNode) node.parentNode.replaceChild(frag, node);
    });
    marks = Array.prototype.slice.call(body.querySelectorAll('mark.rl-find-hit'));
    cur = 0;
    updateCount();
  }
  function updateCount() {
    if (!countEl) return;
    countEl.textContent = (marks.length ? (cur + 1) : 0) + '/' + marks.length;
    marks.forEach(function (m, i) {
      m.classList.toggle('rl-find-cur', i === cur);
    });
    if (marks[cur]) {
      try { marks[cur].scrollIntoView({block: 'center', behavior: 'smooth'}); } catch (_) {}
    }
  }
  function move(dir) {
    if (!marks.length) return;
    cur = (cur + dir + marks.length) % marks.length;
    updateCount();
  }
  function open() {
    if (!bar) return;
    prevFocus = document.activeElement;
    bar.classList.remove('hidden');
    if (input) {
      input.focus();
      input.select();
      if (input.value.trim()) highlight(input.value.trim());
    }
  }
  function close() {
    if (!bar) return;
    bar.classList.add('hidden');
    clearMarks();
    if (prevFocus && prevFocus.isConnected) {
      try { prevFocus.focus({preventScroll: true}); } catch (_) {}
    }
    prevFocus = null;
  }
  function init() {
    bar = document.querySelector('#rl-find');
    input = document.querySelector('#rl-find-q');
    countEl = document.querySelector('#rl-find-count');
    body = document.querySelector('#runlog-body');
    if (!bar || !input || !body) return;
    input.addEventListener('input', function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        highlight(String(input.value || '').trim());
      }, 140);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { e.preventDefault(); close(); }
      else if (e.key === 'Enter') {
        e.preventDefault();
        move(e.shiftKey ? -1 : 1);
      }
    });
    document.querySelector('#rl-find-prev').addEventListener('click', function () { move(-1); });
    document.querySelector('#rl-find-next').addEventListener('click', function () { move(1); });
    document.querySelector('#rl-find-close').addEventListener('click', close);
    document.addEventListener('keydown', function (e) {
      if ((e.ctrlKey || e.metaKey) && String(e.key).toLowerCase() === 'f') {
        e.preventDefault();
        open();
      } else if (e.key === 'Escape' && !bar.classList.contains('hidden')) {
        close();
      }
    }, true);
    document.addEventListener('click', function (e) {
      if (bar.classList.contains('hidden')) return;
      if (e.target && (e.target === input || bar.contains(e.target))) return;
      close();
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ── 快捷键帮助（?）：整个 APP 的键盘交互一览 ────────────────── */
(function initShortcutHelp() {
  'use strict';
  const GROUPS = [
    ['全局', [
      ['Ctrl / Cmd + K', '打开命令面板'],
      ['?', '打开快捷键帮助'],
      ['Esc', '关闭弹层 / 停止运行'],
      ['Ctrl / Cmd + F', '在当前对话中查找'],
      ['Alt + J', '聚焦对话输入框'],
      ['Tab / Shift+Tab', '弹层内循环焦点'],
    ]],
    ['对话', [
      ['Enter', '发送问题'],
      ['Shift + Enter', '换行'],
      ['↑（空输入）', '召回上一问题'],
      ['Alt + ↑ / Alt + ↓', '上一个 / 下一个对话轮次'],
      ['/', '对话快捷命令'],
      ['Ctrl + Enter', 'DSH 输入发送'],
      ['复制代码按钮', '复制消息中的代码块'],
    ]],
    ['对话命令', [
      ['/sa', '打开 SA可视化'],
      ['/quality', '质量与治理'],
      ['/copy', '复制最近回复'],
      ['/stop', '停止当前运行'],
      ['/tts', '朗读最近回复'],
      ['/new', '新建对话'],
      ['/help', '本帮助'],
    ]],
    ['SA可视化', [
      ['↑ / ↓ / Enter', '选择并打开任务/计划/审批/工作流/团队详情'],
      ['← / → / Home / End', '切换分区页签'],
      ['点击 KPI / 雷达轴', '跳转对应页签'],
      ['Ctrl / Cmd + F', '（全局）查找当前对话'],
    ]],
  ];
  let box = null, list = null, opened = false, prevFocus = null;
  function render() {
    if (!list) return;
    list.innerHTML = GROUPS.map(function (g) {
      return '<div class="shortcut-group">' + esc(g[0]) + '</div>'
        + g[1].map(function (r) {
          return '<div class="shortcut-row"><span>' + esc(r[1])
            + '</span><kbd>' + esc(r[0]) + '</kbd></div>';
        }).join('');
    }).join('');
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }
  function openHelp() {
    if (!box) return;
    prevFocus = document.activeElement;
    render();
    box.classList.remove('hidden');
    opened = true;
    const c = document.querySelector('#shortcut-close');
    if (c) setTimeout(function () { try { c.focus(); } catch (_) {} }, 0);
  }
  function closeHelp() {
    if (!box) return;
    box.classList.add('hidden');
    opened = false;
    if (prevFocus && prevFocus.isConnected) {
      try { prevFocus.focus({preventScroll: true}); } catch (_) {}
    }
    prevFocus = null;
  }
  function editable(el) {
    if (!el) return false;
    return el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);
  }
  function init() {
    box = document.querySelector('#shortcut-help');
    list = document.querySelector('#shortcut-list');
    if (!box || !list) return;
    const c = document.querySelector('#shortcut-close');
    if (c) c.addEventListener('click', closeHelp);
    box.addEventListener('click', function (e) {
      if (e.target && e.target.getAttribute('data-help-close')) closeHelp();
    });
    document.addEventListener('keydown', function (e) {
      if (opened) {
        if (e.key === 'Escape') { e.preventDefault(); closeHelp(); }
        return;
      }
      if (editable(e.target)) return;
      if (e.key === '?' || (e.key === '/' && e.shiftKey)) {
        e.preventDefault();
        openHelp();
      }
    }, true);
    window.openShortcutHelp = openHelp;
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ── 代码块复制 & 聚焦输入框快捷键 ───────────────────────────── */
(function initExtraInteractions() {
  'use strict';
  /* 同步复制：优先 execCommand，避开 Clipboard 权限提示导致的视口高度抖动。 */
  window.__saCopySync = function (txt) {
    try {
      var ta = document.createElement('textarea');
      ta.value = String(txt == null ? '' : txt);
      ta.setAttribute('readonly', 'readonly');
      ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0;';
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, ta.value.length);
      var ok = document.execCommand('copy');
      ta.remove();
      return !!ok;
    } catch (_) { return false; }
  };
  function copyText(txt, okMsg) {
    let ok = false;
    try {
      if (window.__saCopySync && window.__saCopySync(txt)) {
        if (window.__saToast) window.__saToast(okMsg);
        return;
      }
      if (navigator.clipboard) {
        navigator.clipboard.writeText(txt).then(function () {
          if (window.__saToast) window.__saToast(okMsg);
        }).catch(function () {});
        ok = true;
      }
    } catch (_) { ok = false; }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = txt; ta.style.position = 'fixed'; ta.style.left = '-9999px';
        document.body.appendChild(ta); ta.select();
        document.execCommand('copy'); ta.remove();
        if (window.__saToast) window.__saToast(okMsg);
      } catch (_) {}
    }
  }
  function editable(el) {
    if (!el) return false;
    return el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);
  }
  function init() {
    document.addEventListener('click', function (e) {
      const btn = e.target && e.target.closest
        && e.target.closest('.sa-code-copy');
      if (!btn) return;
      const wrap = btn.closest('.sa-code-wrap');
      const code = wrap && wrap.querySelector('code');
      const txt = String(code ? code.textContent : '');
      if (!txt) return;
      copyText(txt, '代码已复制');
      const old = btn.textContent;
      btn.textContent = '已复制';
      setTimeout(function () { btn.textContent = old; }, 1200);
    });
    document.addEventListener('keydown', function (e) {
      if (e.altKey && !e.ctrlKey && !e.metaKey
          && String(e.key).toLowerCase() === 'j' && !editable(e.target)) {
        const q = document.querySelector('#question');
        if (q) {
          e.preventDefault();
          q.focus();
          try { q.setSelectionRange(q.value.length, q.value.length); } catch (_) {}
        }
      }
    }, true);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* ── 弹层焦点陷阱 & 对话轮次跳转 ─────────────────────────────── */
(function initKeyboardPolish() {
  'use strict';
  /* 鼠标点头部/操作按钮时不抢焦点：避免输入框光晕闪一下，视图看起来抖动。 */
  document.addEventListener('mousedown', function (e) {
    const b = e.target && e.target.closest
      && e.target.closest('#runlog .runlog-head button, #rl-copy-all, #sa-hist-btn, #dsh-follow-btn, #rl-retry, #dgtf-agent-stop, #rl-find button');
    if (b) e.preventDefault();
  }, true);
  const SELECTOR = 'button, input, textarea, select, a[href], [tabindex="0"], [contenteditable="true"]';
  function visible(el) {
    if (!el || el.disabled) return false;
    if (el.closest('.sa-viz-group-hidden')) return false;
    if (el.closest('[aria-hidden="true"]')) return false;
    if (el.closest('.hidden')) return false;
    try { return el.getClientRects().length > 0; } catch (_) { return false; }
  }
  function activeOverlay() {
    const ids = ['#cmd-palette', '#shortcut-help', '#sheet'];
    for (let i = 0; i < ids.length; i++) {
      const x = document.querySelector(ids[i]);
      if (x && !x.classList.contains('hidden')) return x;
    }
    const overlays = document.querySelectorAll('.search-overlay');
    for (let j = 0; j < overlays.length; j++) {
      if (!overlays[j].classList.contains('hidden')) return overlays[j];
    }
    return null;
  }
  function focusables(box) {
    return Array.prototype.slice.call(box.querySelectorAll(SELECTOR))
      .filter(visible);
  }
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Tab') return;
    const ov = activeOverlay();
    if (!ov) return;
    const list = focusables(ov);
    if (!list.length) return;
    const first = list[0], last = list[list.length - 1];
    const active = document.activeElement;
    if (e.shiftKey) {
      if (active === first || !ov.contains(active)) {
        e.preventDefault(); last.focus();
      }
    } else if (active === last || !ov.contains(active)) {
      e.preventDefault(); first.focus();
    }
  }, true);
  let navNodes = [], navIdx = -1;
  function refreshNavNodes() {
    const body = document.querySelector('#runlog-body');
    if (!body) { navNodes = []; return; }
    let nodes = Array.prototype.slice.call(
      body.querySelectorAll('.sa-home-turn')).filter(visible);
    if (!nodes.length) {
      nodes = Array.prototype.slice.call(
        body.querySelectorAll('.rl-lane')).filter(visible);
    }
    navNodes = nodes;
  }
  function jumpTurn(dir) {
    refreshNavNodes();
    if (!navNodes.length) return;
    if (navIdx < 0 || navIdx >= navNodes.length) navIdx = navNodes.length - 1;
    navIdx = Math.max(0, Math.min(navNodes.length - 1, navIdx + dir));
    navNodes.forEach(function (n) { n.classList.remove('sa-nav-current'); });
    const node = navNodes[navIdx];
    node.classList.add('sa-nav-current');
    try { node.scrollIntoView({block: 'center', behavior: 'smooth'}); } catch (_) {}
    setTimeout(function () { node.classList.remove('sa-nav-current'); }, 1600);
  }
  function editable(el) {
    if (!el) return false;
    return el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);
  }
  document.addEventListener('keydown', function (e) {
    if (!e.altKey || e.ctrlKey || e.metaKey) return;
    if (editable(e.target)) return;
    if (e.key === 'ArrowUp') { e.preventDefault(); jumpTurn(-1); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); jumpTurn(1); }
  }, true);
})();

/* ── 会话标题/run id：同步 title 属性，截断时悬停可看全文 ───────── */
(function initConversationTitleTip() {
  'use strict';
  function bind() {
    const q = document.querySelector('#rl-question');
    if (!q || q.__saTitleTip) return;
    q.__saTitleTip = true;
    const sync = function () {
      q.title = String(q.textContent || '').trim();
      q.classList.toggle('long-title', q.title.length > 48);
    };
    try {
      new MutationObserver(sync).observe(q, {childList: true,
        characterData: true, subtree: true});
    } catch (_) {}
    sync();
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bind);
  } else {
    bind();
  }
})();
