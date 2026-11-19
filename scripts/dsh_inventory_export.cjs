// 只读导出 DSH 已安装包与技能清单；用于 SA 复用盘点（不修改 DSH）。
// 用法：ELECTRON_RUN_AS_NODE=1 "DeepSeek Harness.exe" scripts/dsh_inventory_export.cjs <out.json>
const fs = require("fs");
const path = require("path");

const outPath = process.argv[2] || "dgtf_super_agent/docs/dsh_capability_snapshot.json";
const dshRoot = process.env.DSH_INSTALL_ROOT ||
  "C:/Users/18432/AppData/Local/Programs/DeepSeek Harness";
const asarDsh = path.join(dshRoot, "resources", "app.asar", "dsh");
const pkgRoot = path.join(asarDsh, "node_modules", "@deepseek-ai");
const profileRoot = process.env.DSH_PROFILE_ROOT ||
  "C:/Users/18432/.dsh/profiles/desktop";

function readJson(p, fallback = null) {
  try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch (_) { return fallback; }
}

function readText(p, max = 200000) {
  try { return fs.readFileSync(p, "utf8").slice(0, max); } catch (_) { return ""; }
}

function frontMatter(text) {
  const out = {};
  const m = String(text || "").match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return out;
  for (const line of m[1].split(/\r?\n/)) {
    const i = line.indexOf(":");
    if (i <= 0) continue;
    const k = line.slice(0, i).trim();
    let v = line.slice(i + 1).trim();
    if ((v.startsWith('"') && v.endsWith('"')) ||
        (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    out[k] = v;
  }
  return out;
}

function walkFiles(dir, depth, out) {
  if (depth > 6 || out.length > 800) return;
  let entries = [];
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch (_) { return; }
  for (const ent of entries) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) walkFiles(p, depth + 1, out);
    else out.push(p);
  }
}

const packages = [];
let pkgDirs = [];
try {
  pkgDirs = fs.readdirSync(pkgRoot, { withFileTypes: true })
    .filter(d => d.isDirectory()).map(d => path.join(pkgRoot, d.name));
} catch (_) {}
for (const d of pkgDirs) {
  const pj = readJson(path.join(d, "package.json"));
  if (!pj) continue;
  packages.push({
    name: String(pj.name || path.basename(d)),
    version: String(pj.version || ""),
    description: String(pj.description || ""),
  });
}
packages.sort((a, b) => a.name.localeCompare(b.name));

const skills = [];
const allFiles = [];
walkFiles(pkgRoot, 0, allFiles);
for (const f of allFiles) {
  if (path.basename(f) !== "SKILL.md") continue;
  const text = readText(f, 60000);
  const fm = frontMatter(text);
  const pkgRel = path.relative(pkgRoot, f).split(path.sep);
  const pkgName = pkgRel[0] || "";
  skills.push({
    name: String(fm.name || path.basename(path.dirname(f))),
    description: String(fm.description || ""),
    package: pkgName,
    source: path.relative(asarDsh, f).split(path.sep).join("/"),
    bytes: text.length,
  });
}

const profilePatchPath = path.join(profileRoot, "cordis.patch.yml");
const profile = {
  root: profileRoot,
  patch_path: profilePatchPath,
  patch_text: readText(profilePatchPath, 200000),
  package_json: readJson(path.join(profileRoot, "package.json"), {}),
};

function pluginRows(text) {
  const rows = [];
  let cur = null;
  for (const line of String(text || "").split(/\r?\n/)) {
    const idm = line.match(/^\s*-\s+id:\s*([^\s#]+)/);
    if (idm) {
      if (cur) rows.push(cur);
      cur = { id: idm[1], name: "", disabled: false, has_config: false };
      continue;
    }
    if (!cur) continue;
    const nm = line.match(/^\s+name:\s*['"]?([^'"\s]+)['"]?/);
    if (nm && !cur.name) cur.name = nm[1];
    if (/^\s+disabled:\s*true/.test(line)) cur.disabled = true;
    if (/^\s+config:/.test(line)) cur.has_config = true;
  }
  if (cur) rows.push(cur);
  return rows;
}

function sourceOf(kind, p) {
  const text = readText(p, 300000);
  return {
    kind,
    path: path.relative(asarDsh, p).split(path.sep).join("/"),
    bytes: text.length,
    rows: pluginRows(text),
    text,
  };
}

const basePatch = path.join(pkgRoot, "dsh-base", "cordis.patch.yml");
const webPatch = path.join(pkgRoot, "dsh-web-app", "cordis.patch.yml");
const presetsDir = path.join(pkgRoot, "dsh-web-app", "presets");
const presetFiles = [];
try {
  for (const ent of fs.readdirSync(presetsDir, { withFileTypes: true })) {
    if (ent.isFile() && /\.patch\.yml$/.test(ent.name)) {
      presetFiles.push(path.join(presetsDir, ent.name));
    }
  }
} catch (_) {}
presetFiles.sort();

const pluginGraph = {
  bundles: ((profile.package_json || {}).dsh?.profile?.bundles) || [],
  global_sources: [
    sourceOf("base", basePatch),
    sourceOf("web-host", webPatch),
    {
      kind: "profile",
      path: "profile/cordis.patch.yml",
      bytes: profile.patch_text.length,
      rows: pluginRows(profile.patch_text),
      text: profile.patch_text,
    },
  ],
  preset_sources: presetFiles.map(p => sourceOf("agent-preset", p)),
};

const dshPkg = readJson(path.join(asarDsh, "package.json"), {});
const runtimeVersions = readJson(path.join(dshRoot, "resources", "runtime", "versions.json"), {});

const result = {
  schema: "meta_dgtf.dsh_capability_snapshot.v1",
  generated_at: new Date().toISOString(),
  dsh: {
    install_root: dshRoot,
    asar_dsh: asarDsh,
    name: String(dshPkg.name || ""),
    version: String(dshPkg.version || ""),
    runtime_versions: runtimeVersions,
  },
  package_count: packages.length,
  packages,
  bundled_skills: skills,
  plugin_graph: pluginGraph,
  profile,
};
fs.mkdirSync(path.dirname(outPath), { recursive: true });
fs.writeFileSync(outPath, JSON.stringify(result, null, 1) + "\n", "utf8");
console.log(JSON.stringify({
  ok: true, out: outPath, packages: packages.length, skills: skills.length,
  global_plugins: pluginGraph.global_sources.reduce((n, s) => n + s.rows.length, 0),
  preset_files: pluginGraph.preset_sources.length,
  preset_rows: pluginGraph.preset_sources.reduce((n, s) => n + s.rows.length, 0),
}));
