# 底层原理深读：host_profile

- 文件：dgtf_super_agent/src/host_profile.py
- 行数：380
- 角色：本机档案：只读采集 OS/硬件/软件/开发环境/目录/DGTF 路径，不采集凭据

## 关键符号

- def _now()
- def _ps_json(script, timeout)
- def _cmd_version(cmd, timeout)
- def _platform_facts()
- def _installed_apps()
- def _startup()
- def _browsers()
- def _dev_tools()
- def _dgtf_facts()
- def collect()
- def summary(profile)
- def load()
- def save(profile)
- def refresh(record)
- def maybe_learn(text)：Explicit learn/refresh intent from chat. Questions do not trigger a scan.
- def answer(text)

## 调用关系

- _now → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _ps_json → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _cmd_version → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _platform_facts → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _installed_apps → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _startup → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _browsers → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _dev_tools → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- _dgtf_facts → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- collect → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- summary → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- load → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- save → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- refresh → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- maybe_learn → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append
- answer → EnumKey, EnumValue, OpenKey, Path, QueryValueEx, _cmd_version, _now, _ps_json, add, append

## 状态与 IO

- dgtf_memory"
- dgtf_memory")}
- 读写信号：Path(、json.dump、json.loads、psutil、socket.、subprocess、winreg、write_text

## 安全/恢复点

- Gate

## 不变量

- 只读采集
- 不采集凭据
- 事实/摘要与证据分离

## 深读问题

- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。