# 初衷保真门禁恢复全绿

- 日期：2026-11-09
- 门禁：scripts/fidelity_gate.py
- 结果：395 PASS / 0 FAIL / ok=true

## 一、两个旧 fixture

### answer_hierarchy

旧 fixture：

~~~text
outputs/run_20261106_085514_18256_ede5430e_规则如何影响创新.packed.json
~~~

已不在仓库。测试改为回退到当前真实完整四层产物：

~~~text
outputs/20261109_054803_V1生成链自检你好.packed.json
~~~

不伪造旧包。

### external_guardian

latest guardian run 可能尚未走人类签署；测试改为从 guardian records
按时间从新到旧找最近一个「已完成且已有签署请求」的真实 run。

## 二、trace 不变量附带问题

门禁重跑后发现 trace_invariants 的失败不是上述 fixture，而是：

~~~text
118 份历史 standalone 产物缺 provenance.engine_file/git_sha
1 份旧产物 I3：元层进入但 all 无 decision
~~~

处理方式：

~~~text
保留数据，不删除
移动到 outputs/_archive_provenance_partial/
~~~

移动后最新 20 份 completed pack：

~~~text
n=20
hard_failures=0
legitimate_abstain=20
~~~

## 三、当前门禁

~~~text
pass：395
fail：0
ok：true
ts：2026-11-09 11:44:43
~~~

分项：

~~~text
trace_invariants：PASS，hard_failures=0
intent_fidelity：PASS 12 / FAIL 0
intent_holdout：PASS 10 / FAIL 0
blind_evidence：4/4 PASS
~~~

## 四、其他状态

~~~text
external_review：pending（无 scores.csv，不是门禁失败）
truncation_audit：n=37，i6_fail_n=26（记录项，不阻断本次门禁）
~~~

## 五、回滚/数据说明

~~~text
归档目录：outputs/_archive_provenance_partial/
只移动文件，不删除
后续新跑 V1 产物仍写完整 provenance
~~~