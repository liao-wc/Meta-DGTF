(function(){
  "use strict";
  const TOKEN = new URLSearchParams(location.search).get("t") || "";
  const $ = (s) => document.querySelector(s);
  const state = { messages: [], models: [], busy: false, ctrl: null, image: "", csrf: "" };
  const el = {
    log: $("#log"), empty: $("#empty"), input: $("#input"), send: $("#send"),
    stop: $("#stop"), model: $("#model"), effort: $("#effort"), thinking: $("#thinking"),
    stream: $("#stream"), web: $("#web"), readurl: $("#readurl"),
    localtools: $("#localtools"), jsonmode: $("#jsonmode"), image: $("#image"),
    bar: $("#bar"), status: $("#p-status"), pModel: $("#p-model"), pBalance: $("#p-balance"),
    caps: $("#caps"), tools: $("#tools"), hintModel: $("#hint-model"), hintImage: $("#hint-image"),
    clear: $("#clear"),
  };
  function api(path) { return path + (path.includes("?") ? "&" : "?") + "t=" + encodeURIComponent(TOKEN); }
  function postHeaders() { return {"Content-Type":"application/json", "X-CSRF-Token": state.csrf || ""}; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c])); }
  function setStatus(text, cls) { el.status.innerHTML = '<span class="dot" style="background:' + (cls || "#42d392") + '"></span>' + esc(text); }
  function addMessage(role, content, extra) {
    if (el.empty) { el.empty.remove(); el.empty = null; }
    const wrap = document.createElement("div");
    wrap.className = "msg " + role;
    const meta = document.createElement("div"); meta.className = "meta";
    const who = document.createElement("span"); who.textContent = role === "user" ? "你" : "DeepSeek";
    const ts = document.createElement("span"); ts.textContent = new Date().toLocaleTimeString("zh-CN", {hour12:false});
    meta.append(who, ts); wrap.appendChild(meta);
    if (extra && extra.reasoning) {
      const r = document.createElement("details"); r.className = "reasoning"; r.open = false;
      const sm = document.createElement("summary"); sm.textContent = "思考过程";
      const rt = document.createElement("div"); rt.textContent = extra.reasoning;
      r.append(sm, rt); wrap.appendChild(r); extra._reasoningEl = rt;
    }
    const body = document.createElement("div"); body.className = "content"; body.textContent = content || "";
    wrap.appendChild(body); el.log.appendChild(wrap); el.log.scrollTop = el.log.scrollHeight;
    return { wrap, body, extra };
  }
  function appendText(ref, text) { ref.body.textContent += text; ref.wrap.scrollIntoView({block:"end"}); }
  function appendReason(ref, text) {
    if (!ref.extra) ref.extra = {};
    if (!ref.extra._reasoningEl) {
      const r = document.createElement("details"); r.className = "reasoning"; r.open = true;
      const sm = document.createElement("summary"); sm.textContent = "思考过程";
      const rt = document.createElement("div"); r.append(sm, rt); ref.wrap.appendChild(r); ref.extra._reasoningEl = rt;
    }
    ref.extra._reasoningEl.textContent += text;
  }
  function setUsage(ref, usage) {
    if (!usage || !Object.keys(usage).length) return;
    const u = document.createElement("div"); u.className = "usage";
    const parts = [];
    if (usage.prompt_tokens != null) parts.push("输入 " + usage.prompt_tokens);
    if (usage.completion_tokens != null) parts.push("输出 " + usage.completion_tokens);
    if (usage.total_tokens != null) parts.push("总计 " + usage.total_tokens);
    if (usage.server_tool_use) {
      const s = usage.server_tool_use;
      if (s.tool_search) parts.push("搜索 " + s.tool_search);
      if (s.tool_fetch) parts.push("抓取 " + s.tool_fetch);
    }
    u.textContent = parts.join(" · "); ref.wrap.appendChild(u);
  }
  function setTools(ref, rounds) {
    if (!rounds || !rounds.length) return;
    const d = document.createElement("div"); d.className = "tools";
    d.textContent = "工具调用：" + rounds.map(r => r.name).join(" → ");
    ref.wrap.appendChild(d);
  }
  async function loadStatus() {
    try {
      try {
        const cr = await fetch(api("/api/csrf"), {cache:"no-store"});
        const cd = await cr.json(); state.csrf = cd.csrf || "";
      } catch (_) {}
      const r = await fetch(api("/api/deepseek/status"), {cache:"no-store"});
      const d = await r.json();
      if (!d.ok) { setStatus(d.error || "未配置", "#ff6b6b"); return; }
      state.models = d.models || [];
      el.model.innerHTML = state.models.map(m =>
        '<option value="' + esc(m.id) + '">' + esc(m.name) + " · " + esc(m.id) + '</option>').join("");
      el.model.value = "deepseek-flash";
      const bal = d.balance || {};
      const b = (bal.balance_infos || [])[0] || {};
      el.pBalance.textContent = b.total_balance != null ? ("¥" + b.total_balance + " " + (b.currency || "")) : "不可用";
      const m = state.models.find(x => x.id === el.model.value) || state.models[0] || {};
      el.pModel.textContent = m.id || "-";
      el.hintModel.textContent = m.id === "deepseek-v4-pro" ? "V4-Pro：纯文本，思考+工具" : "V4.1-Flash：文本+图片，思考+工具+联网";
      const caps = m.capabilities || {};
      el.caps.innerHTML = Object.entries(caps).map(([k,v]) =>
        "<span>" + esc(k) + " " + (v ? "✓" : "—") + "</span>").join("");
      if (d.server_tools) {
        el.tools.textContent = "服务端：" + d.server_tools.map(x => x.label).join(" / ") +
          "；本地函数：" + (d.local_tools || []).length + " 个";
      }
      setStatus("在线", "#42d392");
    } catch (e) { setStatus("连接失败", "#ff6b6b"); }
  }
  function readOptions() {
    return {
      model: el.model.value || "deepseek-flash",
      thinking: el.thinking.checked,
      effort: el.effort.value || "high",
      stream: el.stream.checked,
      web_search: el.web.checked,
      read_url: el.readurl.checked,
      local_tools: el.localtools.checked,
      json_mode: el.jsonmode.checked,
      image_data_url: state.image || "",
    };
  }
  function setBusy(b) {
    state.busy = b; el.send.disabled = b; el.stop.disabled = !b;
  }
  async function send() {
    const text = el.input.value.trim();
    if (!text || state.busy) return;
    el.input.value = "";
    addMessage("user", text, state.image ? {reasoning:""} : null);
    state.messages.push({role:"user", content:text});
    const opt = readOptions();
    const useStream = opt.stream && !opt.local_tools && !opt.json_mode && !opt.image_data_url;
    setBusy(true);
    try {
      if (useStream) await streamChat(opt);
      else await normalChat(opt);
    } catch (e) {
      addMessage("assistant", "请求失败：" + (e && e.message ? e.message : e));
    } finally { setBusy(false); }
  }
  async function normalChat(opt) {
    const controller = new AbortController(); state.ctrl = controller;
    const r = await fetch(api("/api/deepseek/chat"), {
      method:"POST", headers:postHeaders(),
      body: JSON.stringify({messages:state.messages, model:opt.model, thinking:opt.thinking,
        effort:opt.effort, web_search:opt.web_search, read_url:opt.read_url,
        local_tools:opt.local_tools, json_mode:opt.json_mode, image_data_url:opt.image_data_url}),
      signal: controller.signal});
    const d = await r.json();
    if (!d.ok) { addMessage("assistant", "API 错误：" + (d.error || "未知错误")); return; }
    const ref = addMessage("assistant", d.content || "", {reasoning:d.reasoning_content || ""});
    setTools(ref, d.rounds); setUsage(ref, d.usage);
    state.messages.push({role:"assistant", content:d.content || ""});
    if (d.image_data_url) state.image = "";
  }
  async function streamChat(opt) {
    const controller = new AbortController(); state.ctrl = controller;
    const res = await fetch(api("/api/deepseek/chat_stream"), {
      method:"POST", headers:postHeaders(),
      body: JSON.stringify({messages:state.messages, model:opt.model, thinking:opt.thinking,
        effort:opt.effort, web_search:opt.web_search, read_url:opt.read_url}),
      signal: controller.signal});
    if (!res.ok) { addMessage("assistant", "流式请求失败 HTTP " + res.status); return; }
    const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
    const ref = addMessage("assistant", "", {reasoning:""});
    let content = ""; let usage = {};
    while (true) {
      const {done, value} = await reader.read(); if (done) break;
      buf += dec.decode(value, {stream:true});
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, i).trim(); buf = buf.slice(i + 2);
        if (!raw.startsWith("data:")) continue;
        const body = raw.slice(5).trim();
        if (body === "[DONE]") continue;
        let ev; try { ev = JSON.parse(body); } catch (_) { continue; }
        if (ev.type === "chunk") {
          if (ev.reasoning_content) appendReason(ref, ev.reasoning_content);
          if (ev.content) { content += ev.content; appendText(ref, ev.content); }
          if (ev.usage && Object.keys(ev.usage).length) usage = ev.usage;
        } else if (ev.type === "error") {
          addMessage("assistant", "流式错误：" + (ev.error || "未知"));
        }
      }
    }
    setUsage(ref, usage);
    if (!content) ref.body.textContent = "（无文本输出）";
    state.messages.push({role:"assistant", content:content});
  }
  el.send.addEventListener("click", send);
  el.stop.addEventListener("click", () => { if (state.ctrl) state.ctrl.abort(); });
  el.input.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(); } });
  el.clear.addEventListener("click", () => { state.messages = []; el.log.innerHTML = '<div class="empty">对话已清空</div>'; el.empty = $(".empty"); });
  el.model.addEventListener("change", () => {
    const m = state.models.find(x => x.id === el.model.value) || {};
    el.pModel.textContent = m.id || "-";
    el.hintModel.textContent = m.id === "deepseek-v4-pro" ? "V4-Pro：纯文本，思考+工具" : "V4.1-Flash：文本+图片，思考+工具+联网";
    el.caps.innerHTML = Object.entries(m.capabilities || {}).map(([k,v]) => "<span>" + esc(k) + " " + (v ? "✓" : "—") + "</span>").join("");
  });
  el.image.addEventListener("change", () => {
    const f = el.image.files && el.image.files[0]; if (!f) { state.image = ""; el.hintImage.textContent = ""; return; }
    if (f.size > 8 * 1024 * 1024) { alert("图片太大（>8MB）"); el.image.value = ""; return; }
    const rd = new FileReader();
    rd.onload = () => { state.image = String(rd.result || ""); el.hintImage.textContent = "已附加图片 · 流式将关闭"; };
    rd.readAsDataURL(f);
  });
  // preserve token on back link
  const back = $("#back"); if (back && TOKEN) back.href = "/?t=" + encodeURIComponent(TOKEN);
  loadStatus();
})();