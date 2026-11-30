# Meta-DGTF App V2.16.203

## 小SA 模块物理合并

- 新增 dgtf_super_agent/src/xiaosa.py：
  自我状态、Mission 执行、受控自我迭代统一为一个模块。
- 旧 self_kernel.py 变为兼容 shim，所有旧导入继续可用。
- 新增 GET /api/xiaosa/status：一次返回身份/自我状态/Mission/迭代。
- /api/self/status 内部切到 xiaosa，旧契约保持。
- 小SA 面板自我状态改用 /api/xiaosa/status。
- 自我修改映射从 self_kernel.py 指向 xiaosa.py。
