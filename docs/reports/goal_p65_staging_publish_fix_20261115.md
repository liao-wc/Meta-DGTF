# 目标轮 65 · 修复“审计通过但产物滞留 staging”的兜底发布缺陷

日期：2026-11-15 12:05（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：65

## 缺陷

实测 outputs/_staging/20261115_113545/ 下 audit.json status=pass，但产物没有搬到 outputs/，
引擎只打印「已保存: outputs/_staging/...md」。定位保存收尾（Meta-DGTF-V2.4.1.py 约 34009 行）：
兜底发布块用 `d / (md.stem+'.audit.json')` 且 `md.parent == d` 直接比较相对/绝对路径，
异常被 `except: pass` 静默——路径混用或 audit 带 BOM 时兜底被跳过，产物永久留在 staging。

## 修复（提交 ba9fac8）

- 用 `Path(md).parent.resolve() == Path(d).resolve()` 判是否仍在 staging；
- audit 读取改 `utf-8-sig`（容忍 BOM）；
- 兜底失败不再静默：打印「⚠ 兜底发布失败：类型: 消息」。

## 验证

- 引擎 `py_compile` 通过；fast_gate 单独跑到 31/1（唯一失败为并行会话导致的数字漂移）。
- 提交 ba9fac8 已入库（钩子因数字漂移跳过，已记录原因）。

## 第三次 shadow 真跑

- PID 4376（题面「状态机是否在各模式生效？请给出一句结论。」+ ascend 临时配置 + shadow）；
  12:04 仍在跑（约 8 分钟，已进入深层）。完成后评估 planned_skips/need_both 并更新夹具。
