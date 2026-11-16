# App V2.11.269 发布说明

日期：2026-11-16
主题：动作模板库（内置三模板 + 自定义 + 占位符）

## 解决什么

动作清单是 JSON，每次手写既重复又容易写错路径。常用序列（写探针、追加备忘、清 tmp）
应该存下来复用，且能先预览再执行。

## 内置模板

| 名称 | 作用 |
|---|---|
| `tmp_probe` | 写 `tmp/sim_write_probe.txt`（带时间戳） |
| `note_append` | 往 `dgtf_memory/notes/autonomy.md` 追加一行时间戳备忘 |
| `tmp_cleanup` | 把探针文件软删进 trash |

自定义模板存 `dgtf_memory/autonomy/templates.json`，可覆盖同名内置；**内置不可删**（只能覆盖）。

## 占位符

`{{now}}`、`{{date}}`、`{{mission_id}}`、`{{goal}}` —— 只做字符串替换，不 eval。

## 接口与界面

- `POST /api/agent/mission`：`templates` / `save_template` / `delete_template` / `preview_template`；
  `start` 支持 `template=<name>`（展开成 actions，并沿用模板的 permission 与 allow_write）；
- UI：模板下拉 + 「载入」+「存为模板」；载入后仍是可编辑的 JSON，可先「预览」再执行。

## 实测

```
templates: tmp_probe / note_append / tmp_cleanup
start(template=tmp_probe)  → True
trash 内容: SIM_WRITE_OK 2026-11-16 18:28:39
start(template=tmp_cleanup) → True，探针已移除
```

## 判据

单测 30/30（内置存在、自定义存取删、内置拒删、占位替换、模板展开后通过动作校验）；`fast_gate` 32/0。
