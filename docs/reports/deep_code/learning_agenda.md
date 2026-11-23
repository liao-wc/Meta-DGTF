# 底层原理深读：learning_agenda

- 文件：dgtf_super_agent/src/learning_agenda.py
- 行数：621
- 角色：自主学习：事实/TTL/缺口评分/阶段门控/只读探针/聊天反馈

## 关键符号

- def _now()
- def _today()
- def _load(path, default)
- def _save(path, data)
- def get_scope()
- def set_scope(domains, raw)
- def _scope_labels(ds)
- def _scope_parse(text)
- def maybe_scope(text)
- def maybe_learn(text)
- def get_facts()
- def _put_facts(domain, facts, evidence, confidence)
- def _stale(rec, ttl)
- def _stage_index()
- def _stage_complete(idx, facts)
- def _stage_info(idx)
- def _plan(stage_idx)
- def _probe_hardware()
- def _probe_software()
- def _probe_dev()
- def _dir_facts(p)
- def _probe_files()
- def _probe_services()
- def _probe_processes()
- def _probe_network()
- def _probe_dgtf()
- def _probe_tools()
- def _probe_project()
- def _probe_code_deep()
- def _probe_code()
- def _state()
- def _save_state(d)
- def status()
- def set_enabled(enabled)
- def run_once(force)
- def tick_if_due()

## 调用关系

- _now → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _today → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _load → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _save → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- get_scope → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- set_scope → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _scope_labels → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _scope_parse → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- maybe_scope → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- maybe_learn → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- get_facts → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _put_facts → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _stale → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _stage_index → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _stage_complete → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _stage_info → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _plan → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_hardware → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_software → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_dev → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _dir_facts → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_files → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_services → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_processes → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_network → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_dgtf → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_tools → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_project → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_code_deep → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _probe_code → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _state → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- _save_state → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- status → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- set_enabled → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- run_once → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels
- tick_if_due → Path, _dev_tools, _dir_facts, _load, _now, _plan, _put_facts, _save, _save_state, _scope_labels

## 状态与 IO

- dgtf_memory"
- 读写信号：Path(、json.dump、json.loads、open(、psutil、subprocess、winreg、write_text

## 安全/恢复点

- safety
- stale
- verif

## 不变量

- 自主学习限定只读探针
- 用户范围/阶段为硬边界
- 事实必须带证据/时间/置信度

## 深读问题

- 主调用链如何从入口走到状态写入？
- 它读写哪些持久状态？
- 哪些地方做审批/安全/恢复保护？
- 哪些不变量必须一直成立？
- 它失败时如何回滚或留下证据？

## 验证

- py_compile：PASS
- 边界：只读 AST/静态分析；未执行项目业务代码。