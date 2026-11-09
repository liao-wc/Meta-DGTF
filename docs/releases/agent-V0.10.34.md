# Agent V0.10.34（2026-11-10）

## 主题

重复编辑幂等保护。

## 问题

真实写评测中出现 hello-write-eval-v2-v2：模型在文件已替换后再次执行同一 old→new 编辑，new_text 是 old_text 的超串，导致后缀叠加。

## 修复

edit_file 增加幂等保护：

- 若 new_text 已存在于文件
- 且 old_text 仍存在
- 且 new != old
则跳过重复编辑，返回 already_applied / no_change。

## 验证

- Agent 98 PASS
- 重复编辑测试：hello-eval → hello-eval-v2 二次编辑不叠加
- 5 用例真实 v2 质量评测 5/5

## 回滚

按 V0.10.33 tag 回退；幂等保护仅影响重复编辑路径。
