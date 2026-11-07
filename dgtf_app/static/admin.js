const token = new URLSearchParams(location.search).get('t') || '';
const main = document.getElementById('ad-main');
const statusEl = document.getElementById('ad-status');
let csrf = '';
let latest = null;
let activeTab = 'overview';

function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function setStatus(t, bad) { statusEl.textContent = t; statusEl.className = 'ad-status ' + (bad ? 'bad' : ''); }
function q(path) { return path + (path.includes('?') ? '&' : '?') + 't=' + encodeURIComponent(token); }
async function ensureCsrf() {
  if (csrf) return csrf;
  const r = await fetch(q('/api/csrf'), {cache:'no-store'});
  const d = await r.json(); csrf = d.csrf || ''; return csrf;
}
async function api(path, opts) {
  opts = opts || {};
  const method = String(opts.method || 'GET').toUpperCase();
  const headers = Object.assign({'Content-Type':'application/json'}, opts.headers || {});
  if (method !== 'GET') headers['X-CSRF-Token'] = await ensureCsrf();
  const r = await fetch(q(path), {method, headers, body: opts.body, cache:'no-store'});
  const txt = await r.text();
  let d = {}; try { d = txt ? JSON.parse(txt) : {}; } catch (_) { d = {raw: txt}; }
  if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
  return d;
}
function card(k, v, s) { return '<div class="card"><div class="k">' + esc(k) + '</div><div class="v">' + esc(v) + '</div><div class="s">' + esc(s || '') + '</div></div>'; }

async function refreshOverview() {
  try {
    const d = await api('/api/admin/overview');
    latest = d.overview || {};
    setStatus('在线 · ' + (latest.app ? latest.app.version : ''), false);
    if (activeTab === 'overview') renderOverview();
    if (activeTab === 'users') renderUsers();
    if (activeTab === 'signoff') renderSignoff();
    if (activeTab === 'keys') renderKeys();
    if (activeTab === 'tsa') renderTsa();
    if (activeTab === 'system') renderSystem();
    if (activeTab === 'backups') renderBackups();
  } catch (e) { setStatus('错误：' + e.message, true); }
}
function renderOverview() {
  const a = latest.app || {}, u = latest.users || {}, s = latest.signoff || {}, m = latest.metrics || {};
  let h = '<h2>概览</h2><div class="grid">';
  h += card('App 版本', a.version || '-', 'commit ' + (a.commit || '-'));
  h += card('用户', u.count || 0, 'enforce：' + (u.enforce ? '开' : '关'));
  h += card('待签署', s.pending || 0, 'signed：' + (s.signed || 0));
  h += card('人类密钥', (latest.keys || []).length, '按签署人独立');
  h += '</div><h3>签署标签</h3><div class="row">';
  for (const k of Object.keys(s.labels || {})) h += '<span class="pill">' + esc(k) + '：' + esc(s.labels[k]) + '</span>';
  h += '</div><h3>近期状态</h3><pre>' + esc(JSON.stringify({tsa:latest.tsa, lifecycle:latest.lifecycle, metrics: (m.metrics || null)}, null, 2)) + '</pre>';
  main.innerHTML = h;
}
function renderUsers() {
  const u = latest.users || {};
  let h = '<h2>用户与角色</h2><div class="row"><b>enforce：' + (u.enforce ? '开' : '关') + '</b><button id="ad-enforce" class="' + (u.enforce ? 'danger' : 'primary') + '">' + (u.enforce ? '关闭 enforce' : '开启 enforce') + '</button></div>';
  h += '<div class="row" style="margin:12px 0"><input id="u-id" placeholder="用户 id"><input id="u-display" placeholder="显示名"><input id="u-roles" value="reviewer" placeholder="角色"><button id="u-add" class="primary">添加用户</button></div>';
  h += '<div id="u-msg" class="muted"></div><table><tr><th>ID</th><th>显示名</th><th>角色</th><th>状态</th><th></th></tr>';
  for (const x of (u.users || [])) {
    const id = esc(x.id);
    h += '<tr data-uid="' + id + '"><td><b>' + id + '</b></td><td>' + esc(x.display || '') + '</td><td><input class="u-role" value="' + esc((x.roles || []).join(',')) + '"></td><td>' + (x.active ? '<span class="ok">active</span>' : '<span class="bad">disabled</span>') + '</td><td><button class="u-save">保存角色</button> <button class="u-toggle">' + (x.active ? '停用' : '启用') + '</button> <button class="u-del danger">删除</button></td></tr>';
  }
  h += '</table>';
  main.innerHTML = h;
  document.getElementById('ad-enforce').onclick = async () => { await api('/api/users/enforce', {method:'POST', body: JSON.stringify({enforce: !u.enforce})}); await refreshOverview(); };
  document.getElementById('u-add').onclick = async () => {
    try { await api('/api/users/add', {method:'POST', body: JSON.stringify({id: document.getElementById('u-id').value.trim(), display: document.getElementById('u-display').value.trim(), roles: document.getElementById('u-roles').value.split(',').map(x=>x.trim()).filter(Boolean)})}); await refreshOverview(); } catch (e) { document.getElementById('u-msg').textContent = e.message; }
  };
  for (const tr of main.querySelectorAll('tr[data-uid]')) {
    const uid = tr.getAttribute('data-uid');
    tr.querySelector('.u-save').onclick = async () => { try { await api('/api/users/update', {method:'POST', body: JSON.stringify({id:uid, roles: tr.querySelector('.u-role').value.split(',').map(x=>x.trim()).filter(Boolean)})}); await refreshOverview(); } catch(e) { alert(e.message); } };
    tr.querySelector('.u-toggle').onclick = async () => { try { await api('/api/users/update', {method:'POST', body: JSON.stringify({id:uid, active: !tr.querySelector('.bad')})}); await refreshOverview(); } catch(e) { alert(e.message); } };
    tr.querySelector('.u-del').onclick = async () => { if (!confirm('删除用户 ' + uid + '？')) return; try { await api('/api/users/delete', {method:'POST', body: JSON.stringify({id:uid})}); await refreshOverview(); } catch(e) { alert(e.message); } };
  }
}
function renderSignoff() {
  const s = latest.signoff || {};
  let h = '<h2>签署与账本</h2><div class="grid">' + card('待签署', s.pending || 0, '') + card('已签署', s.signed || 0, '') + card('最后签署', s.last_signed || '-', '') + '</div>';
  h += '<h3>标签分布</h3><pre>' + esc(JSON.stringify(s.labels || {}, null, 2)) + '</pre>';
  main.innerHTML = h;
}
function renderKeys() {
  let h = '<h2>人类密钥</h2><p class="muted">只显示公钥元数据，不显示私钥。</p><table><tr><th>reviewer</th><th>key_id</th><th>文件</th></tr>';
  for (const k of (latest.keys || [])) h += '<tr><td>' + esc(k.reviewer) + '</td><td>' + esc(k.key_id) + '</td><td>' + esc(k.file) + '</td></tr>';
  h += '</table>'; main.innerHTML = h;
}
function renderTsa() { const t = latest.tsa || {}; main.innerHTML = '<h2>时间戳</h2><pre>' + esc(JSON.stringify(t, null, 2)) + '</pre>'; }
async function renderUpdate() {
  main.innerHTML = '<h2>版本更新</h2><button id="up-check" class="primary">检查远端更新</button><div id="up-out" style="margin-top:12px"></div>';
  document.getElementById('up-check').onclick = async () => {
    try { const d = await api('/api/app/update-check'); document.getElementById('up-out').innerHTML = '<pre>' + esc(JSON.stringify(d, null, 2)) + '</pre>'; } catch(e) { document.getElementById('up-out').textContent = e.message; }
  };
}
function renderBackups() {
  const bs = latest.backups || [];
  let h = '<h2>备份</h2><div class="row"><input id="bk-pw" type="password" placeholder="备份密码（至少6位）"><button id="bk-create" class="primary">创建加密备份</button></div><div id="bk-msg" class="muted"></div><h3>备份文件</h3><table><tr><th>文件</th><th>大小</th></tr>';
  for (const b of bs) h += '<tr><td>' + esc(b.name) + '</td><td>' + esc(Math.round((b.bytes||0)/1024)) + ' KB</td></tr>';
  h += '</table>'; main.innerHTML = h;
  document.getElementById('bk-create').onclick = async () => { try { const d = await api('/api/admin/backup', {method:'POST', body: JSON.stringify({password: document.getElementById('bk-pw').value})}); document.getElementById('bk-msg').textContent = '已创建：' + d.path; await refreshOverview(); } catch(e) { document.getElementById('bk-msg').textContent = e.message; } };
}
function renderSystem() {
  const l = latest.lifecycle || {}, m = latest.metrics || {};
  main.innerHTML = '<h2>系统与诊断</h2><h3>生命周期</h3><pre>' + esc(JSON.stringify(l, null, 2)) + '</pre><h3>指标</h3><pre>' + esc(JSON.stringify(m.metrics || {}, null, 2)) + '</pre>';
}
function switchTab(tab) {
  activeTab = tab;
  for (const b of document.querySelectorAll('.ad-nav [data-tab]')) b.classList.toggle('active', b.getAttribute('data-tab') === tab);
  if (!latest) { refreshOverview(); return; }
  if (tab === 'overview') renderOverview(); else if (tab === 'users') renderUsers(); else if (tab === 'signoff') renderSignoff(); else if (tab === 'keys') renderKeys(); else if (tab === 'tsa') renderTsa(); else if (tab === 'update') renderUpdate(); else if (tab === 'backups') renderBackups(); else if (tab === 'system') renderSystem();
}
for (const b of document.querySelectorAll('.ad-nav [data-tab]')) b.onclick = () => switchTab(b.getAttribute('data-tab'));
if (!token) { setStatus('缺少访问口令', true); main.innerHTML = '<p class="err">请通过 App 内的“管理台”入口打开。</p>'; }
else { refreshOverview(); setInterval(refreshOverview, 15000); }
