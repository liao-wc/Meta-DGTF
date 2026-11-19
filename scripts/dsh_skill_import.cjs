// 从本机 DSH 安装包导入可复用 office 技能到 SA 的 agent_skills（只读 DSH，不修改 DSH）。
// 用法：ELECTRON_RUN_AS_NODE=1 "DeepSeek Harness.exe" scripts/dsh_skill_import.cjs [destDir] [--dry-run]
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

const destArg = process.argv[2] || "dgtf_memory/agent_skills";
const dry = process.argv.includes("--dry-run");
const dshRoot = process.env.DSH_INSTALL_ROOT ||
  "C:/Users/18432/AppData/Local/Programs/DeepSeek Harness";
const asarDsh = path.join(dshRoot, "resources", "app.asar", "dsh");
const srcRoot = path.join(asarDsh, "node_modules", "@deepseek-ai", "dsh-skill-office", "assets");
const dshPkg = (() => { try { return JSON.parse(fs.readFileSync(path.join(asarDsh, "package.json"), "utf8")); } catch (_) { return {}; } })();
const DSH_VERSION = String(dshPkg.version || "");

const SKILLS = ["office", "office-docx", "office-pptx", "office-xlsx"];

function adapt(name, text) {
  let s = String(text || "");
  // DSH 的 skill 工具名 → SA 的 read_skill；office_* 在 SA 不存在。
  s = s.replace(/`skill`/g, "`read_skill`");
  s = s.replace("description: Create or edit Office files; inspect Office files and PDFs. Load before rendering, conversion, or recalculation to enable office_render, office_convert, and office_recalculate next step.",
    "description: Create or edit Office files; inspect Office files and PDFs. Use the format-specific skills (office-docx / office-pptx / office-xlsx); DSH-only rendering/conversion tools are not available in Super Agent.");
  s = s.replace(/Use `office_convert` with `format: "docx"`, copy the result into the workspace, then edit the copy\./g,
    "For legacy `.doc`, convert with LibreOffice/`soffice` through `run_shell` when available; copy the result into the workspace, then edit the copy. Otherwise report that conversion is unavailable.");
  s = s.replace(/Use `office_convert` with `format: "xlsx"`, copy the result into the workspace, then edit the copy\./g,
    "For legacy `.xls`, convert with LibreOffice/`soffice` through `run_shell` when available; copy the result into the workspace, then edit the copy. Otherwise report that conversion is unavailable.");
  s = s.replace(/Use `office_convert` with `format: "pptx"`, copy the result into the workspace, then edit the copy\./g,
    "For legacy `.ppt`, convert with LibreOffice/`soffice` through `run_shell` when available; copy the result into the workspace, then edit the copy. Otherwise report that conversion is unavailable.");
  s = s.replace(/Run Python as described in the Python environment section below\./g,
    "Use the `run_python` tool (or `run_shell` with the project Python) to run the scripts.");
  // 清掉所有残留的 DSH 专有 office_* 行：SA 不能调用这些工具，留着会误导模型。
  const lines = s.split(/\r?\n/);
  const cleaned = [];
  let officeNote = false;
  for (const line of lines) {
    if (/office_render|office_convert|office_recalculate/.test(line)) {
      if (!officeNote) {
        cleaned.push("> Super Agent 没有 DSH 的 `office_render` / `office_convert` / `office_recalculate`；需要渲染/转换/重算时，用本地 LibreOffice/`soffice`（`run_shell`）或对应 Python 库；无法验证就明确报告。");
        officeNote = true;
      }
      continue;
    }
    cleaned.push(line
      .replace(/selected Python executable/g, "project Python via `run_python`")
      .replace(/selected Python environment/g, "project Python via `run_python`"));
  }
  s = cleaned.join("\n");
  if (!/DSH 复用来源/.test(s)) {
    s += "\n\n---\n\n> **DSH 复用来源**：本技能来自 DSH `dsh-skill-office`（v" + DSH_VERSION +
      "），已移除 DSH 专有工具名。Super Agent 可用 `list_skills` / `read_skill` / `run_python`。\n";
  }
  return s;
}

const result = { ok: true, dry_run: dry, dsh_version: DSH_VERSION, source: srcRoot, dest: destArg, imported: [] };
for (const name of SKILLS) {
  const src = path.join(srcRoot, name, "SKILL.md");
  let text = "";
  try { text = fs.readFileSync(src, "utf8"); }
  catch (e) { result.ok = false; result.imported.push({ name, error: String(e.message || e) }); continue; }
  const body = adapt(name, text);
  const sha = crypto.createHash("sha256").update(body, "utf8").digest("hex");
  const outDir = path.resolve(destArg, name);
  if (!dry) {
    fs.mkdirSync(outDir, { recursive: true });
    fs.writeFileSync(path.join(outDir, "SKILL.md"), body, "utf8");
    fs.writeFileSync(path.join(outDir, "_dsh_meta.json"), JSON.stringify({
      schema: "meta_dgtf.dsh_skill_import.v1",
      name,
      source_package: "@deepseek-ai/dsh-skill-office",
      source_path: path.relative(asarDsh, src).split(path.sep).join("/"),
      dsh_version: DSH_VERSION,
      imported_at: new Date().toISOString(),
      sha256: sha,
      adaptation: "DSH-only office_* tools and skill-tool wording adapted for SA read_skill/run_python",
    }, null, 1) + "\n", "utf8");
  }
  result.imported.push({ name, bytes: body.length, sha256: sha, out: outDir });
}
if (result.imported.length && !result.ok) result.ok = false;
console.log(JSON.stringify(result, null, 1));
process.exit(result.ok ? 0 : 1);
