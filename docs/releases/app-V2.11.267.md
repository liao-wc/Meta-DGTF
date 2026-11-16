# App V2.11.267 发布说明

日期：2026-11-16
主题：动作集扩到六件套（write / append / mkdir / edit / copy / delete）

## 为什么

2.11.266 只能写新文件。真实工作里更常用的是**改已有文件**、复制、删掉临时产物。
所以把动作集补齐，同时保持"每条都可校验、都可追溯"。

## 新增三个动作

| 动作 | 规则 | 失败会怎样 |
|---|---|---|
| `edit_file` | `old` 必须在文件里**恰好命中 1 次** | 命中 0 次或多次都拒绝，并把命中数写进结果 |
| `copy_file` | `src` 与 `path` **都要**过白名单 | 越界即拒，不允许把范围外文件复制进来 |
| `delete_file` | **软删除**：移入 `dgtf_memory/trash/<时间戳>_<原名>` | 目标不存在则拒绝；不硬删，可追溯 |

## 实测

```
编辑前: SIM_WRITE_OK
edit start=True      → 编辑后: SIM_WRITE_OK_V2
delete start=True    → 文件消失
trash: dgtf_memory/trash/1794824245_sim_write_probe.txt
```

零 API 调用。

## 判据

- 单测 22/22：`old` 命中 0 次拒绝、命中 2 次拒绝（报 `old 命中 2 次`）、copy 内容一致、
  delete 后原件不存在且 trash 有副本；
- `fast_gate` 32/0。

## 边界

- 仍不支持"跑命令"和"改二进制"；`edit_file` 是字面替换，不做语义理解；
- 软删除的 trash 目录会累积，需要定期清理（可加一个 `trash` 保留天数的后续项）。
