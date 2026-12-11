# Meta-DGTF App V2.16.629

## 发现

`dgtf_engine/sa/arch/kernel.py` 的 `engine_path()` 硬编码：

```
dgtf_engine/sa/v2_port/engine/Meta-DGTF-V2.4.1.py
```

而主引擎已经是 **V2.4.6**。SA 的 `kernel_engine` 通过 subprocess 执行这个快照，
也就是说它跑的是**落后 5 个版本**的引擎——V2.4.2～V2.4.6 的修复它一个都拿不到。

`status()` 只报 `engine: engine/Meta-DGTF-V2.4.1.py`，没人会注意这是漂移。
`port_info.py` 说 V2.4.1、`v2_port/__init__.py` 注释说 V2.2.0——三处口径还不一致。

## 为什么没直接换

两个 `engine_bridge` 接口完全一致（同样三个函数、同样行号），主引擎也自己
处理了 `sys.path`，技术上可以指过去。但**换执行路径是需要用户确认的行为改动**
——SA 的 11 层架构依赖 v2_port 的契约稳定性，不能在这轮迭代里顺手换。

## 本版做的（低风险、高价值）

只让漂移**显式化**，不改执行路径。

`kernel.status()` 新增三个读数：

```json
{
  "engine": "engine/Meta-DGTF-V2.4.1.py",
  "engine_version": "2.4.1",
  "production_engine_version": "2.4.6",
  "engine_stale": true
}
```

`_production_engine_version()` 扫主引擎目录取**最高版本**，用数字元组比较
（不用字符串序，避免 22.9.0 > 22.23.4 那类错误）。

按记忆红线「陈旧要显式告警」——不静默、不假装同步。

## 待用户决策

是否把 SA kernel 切到主引擎 V2.4.6？两条路：

1. **切**：SA 拿到全部新修复，但需回归 11 层架构契约
2. **保持快照**：契约稳，但永远落后；可改成"每次发版同步副本"的流程

这版只提供数据，不替用户做选择。
