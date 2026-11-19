const TOK = new URLSearchParams(location.search).get("t") || "";
const URL_ID = new URLSearchParams(location.search).get("id") || "";
const NL = String.fromCharCode(10);
let _csrf = "";
async function getCsrf() {
  if (_csrf) return _csrf;
  const r = await fetch("/api/csrf?t=" + encodeURIComponent(TOK));
  const d = await r.json();
  _csrf = String((d && d.csrf) || "");
  return _csrf;
}
async function api(path, opts) {
  opts = opts || {};
  if (String(opts.method || "GET").toUpperCase() === "POST") {
    const c = await getCsrf();
    const h = Object.assign({}, opts.headers || {});
    h["X-CSRF-Token"] = c;
    opts.headers = h;
  }
  const sep = path.indexOf("?") >= 0 ? "&" : "?";
  const r = await fetch(path + sep + "t=" + encodeURIComponent(TOK), opts);
  return await r.json();
}
function setOut(text) { document.getElementById("out").textContent = String(text || ""); }
function setStatus(text) { document.getElementById("status").textContent = String(text || ""); }
async function loadTasks() {
  try {
    const d = await api("/api/super_agent/long/tasks?limit=20");
    const rows = (d && d.tasks) || [];
    const list = document.getElementById("list");
    if (!rows.length) { list.textContent = "暂无待续跑长任务"; return; }
    list.textContent = rows.map(function (r) {
      return "id=" + String(r.id || "") + " · " + String(r.next || 0)
        + "/" + String(r.total || 0) + " · "
        + String(r.task || "").slice(0, 160);
    }).join(NL);
    const inp = document.getElementById("id");
    if (URL_ID) inp.value = URL_ID;
    else if (!inp.value && rows[0]) inp.value = String(rows[0].id || "");
  } catch (e) {
    document.getElementById("list").textContent = "列表加载失败：" + String(e).slice(0, 160);
  }
}
async function resume() {
  const id = String(document.getElementById("id").value || "").trim();
  if (!id) { setOut("请填写长任务 id"); return; }
  setStatus("续跑中 " + id);
  setOut("续跑已提交：" + id);
  try {
    const r = await api("/api/super_agent/unified/run", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        task: "长任务续跑 " + id + " 确认执行",
        mode: "auto", async: true, dispatch: true,
        permission: "danger-full-access"
      })
    });
    const run = (r && r.run) || {};
    const rid = String(run.id || "");
    if (!rid) {
      setStatus("提交失败");
      setOut("续跑提交失败：" + String((r && r.error) || "no run"));
      return;
    }
    let cur = run;
    const deadline = Date.now() + 300000;
    while (rid && Date.now() < deadline) {
      await new Promise(function (res) { setTimeout(res, 1000); });
      try {
        const st = await api("/api/super_agent/unified/status?run_id="
          + encodeURIComponent(rid));
        const latest = (st && st.latest) || {};
        if (String(latest.id || "") === rid) cur = latest;
      } catch (_) {}
      let status = String(cur.status || "running");
      let pline = "";
      let pstatus = "";
      let pfinal = "";
      let pgStep = 0;
      let pgTotal = 0;
      try {
        const pr = await api("/api/super_agent/long/progress?id="
          + encodeURIComponent(id));
        const pg = (pr && pr.progress) || null;
        if (pg) {
          pstatus = String(pg.status || "");
          pgStep = Number(pg.step || 0);
          pgTotal = Number(pg.total || 0);
          const plines = pg.lines || [];
          pfinal = plines.length ? String(plines[plines.length - 1] || "") : "";
          pline = "step " + String(pg.step || 0) + "/" + String(pg.total || 0)
            + " · " + String(pg.op || "") + " · " + pstatus
            + NL + plines.slice(-10).join(NL);
        }
      } catch (_) {}
      if (pstatus === "done" || pstatus === "failed") status = pstatus;
      let finalText = String(cur.final || "") || pfinal;
      if (pstatus === "done") {
        finalText = "长任务完成：" + String(pgStep || 0) + "/"
          + String(pgTotal || 0) + " 步完成";
      } else if (pstatus === "failed") {
        finalText = "长任务失败";
      } else if (pstatus === "canceled") {
        finalText = "长任务已取消";
      }
      setStatus("续跑 " + id + " · " + status);
      setOut("续跑 " + id + " · " + status + NL + pline + NL + NL + finalText);
      if (pstatus === "done" || pstatus === "failed") break;
      if (["done", "error", "timeout", "interrupted", "canceled"]
          .indexOf(status) >= 0) break;
    }
    loadTasks();
  } catch (e) {
    setOut("续跑失败：" + String(e).slice(0, 200));
  }
}
async function cancelTask() {
  const id = String(document.getElementById("id").value || "").trim();
  if (!id) { setOut("请填写长任务 id"); return; }
  try {
    const r = await api("/api/super_agent/long/cancel", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id: id})
    });
    setOut("取消已请求：" + id + (r && r.ok ? "" : (" · " + String((r && r.error) || ""))));
    setStatus("取消中 " + id);
    for (let i = 0; i < 90; i++) {
      await new Promise(function (res) { setTimeout(res, 1000); });
      const pr = await api("/api/super_agent/long/progress?id="
        + encodeURIComponent(id));
      const pg = (pr && pr.progress) || null;
      if (!pg) continue;
      const st = String(pg.status || "");
      setStatus("取消中 " + id + " · " + st);
      setOut("取消中：" + id + NL + "step " + String(pg.step || 0)
        + "/" + String(pg.total || 0) + " · " + st + NL
        + (pg.lines || []).slice(-8).join(NL));
      if (st === "canceled") {
        setStatus("已取消 " + id);
        setOut("长任务已取消：" + id + NL + "step " + String(pg.step || 0)
          + "/" + String(pg.total || 0) + NL
          + (pg.lines || []).slice(-8).join(NL));
        break;
      }
      if (st === "done" || st === "failed") break;
    }
  } catch (e) {
    setOut("取消失败：" + String(e).slice(0, 200));
  }
}
document.getElementById("refresh").addEventListener("click", function () { loadTasks(); });
document.getElementById("resume").addEventListener("click", function () { resume(); });
document.getElementById("cancel").addEventListener("click", function () { cancelTask(); });
loadTasks();