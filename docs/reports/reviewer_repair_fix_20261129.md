# Reviewer 修复类语义误判修复（2026-11-29）

## 问题

```text
修复目标 action 已成功（file_patch ok、文件已改、pytest 通过），
但模型评审以“证据未体现探针本身被修复”判 failed。
```

## 修复

```text
Reviewer 增加确定性规则（在模型评审之前）：
  目标含 修复/修补/修好
  + 证据有 file_patch/write_run/file_write 且 ok
  + verifier.ok = true
→ 直接 approve，source=deterministic
   reason=repair_patch_verified
```

## 验证

```text
test_repair_patch_verified PASS
受控修复探针2：
  goal 修复探针2 → done，attempts 1
  文件 assertEqual(3, 3)
```

## 意义

```text
reviewer 不再因为标题里的比喻词/无关 git diff 误杀真实修复。
```