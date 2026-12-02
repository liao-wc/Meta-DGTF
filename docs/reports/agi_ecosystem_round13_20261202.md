# AGI 生态闭环 · 第 13 轮：依赖采用门

## 新增

- 依赖提案：
  - 查询 npm registry latest/license/repository/deprecated；
  - 生成 dependency gate；
  - 不自动安装；
- 确认依赖：
  - 人类 `确认依赖 <gate>`；
  - 写入 package.json 的 dependencies；
  - 下一次交付 install 阶段安装；
- 不自动修改 package.json。

## 实机验证

```text
npm react：19.3.1 / MIT / deprecated=false
test_dependency_gate PASS
dependency_gates 7 passed
```

## 安全边界

- 未确认前不改 package.json；
- 许可证/废弃状态展示给人类；
- 外部云/不可逆动作仍人工。