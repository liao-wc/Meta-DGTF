# 本地回答 Mission 验收（2026-11-30）

## 新增
```text
只读动作 local_answer：
  目标含“本地回答：<问题>”自动生成；
  调用 LocalHybridBackend（Forge 4B / 35B）；
  失败不静默上云，直接返回错误。
```

## 实测
```text
goal=本地回答：用一句话解释什么是光合作用
max_steps=1，read-only

结果：
  status=done
  step=1
  actions=[{"op":"local_answer","question":"用一句话解释什么是光合作用"}]
  last_output=本地回答（本地混合（Forge 4B））：
              光合作用是绿色植物利用阳光…
```

## 测试
```text
executor 权限测试：6 passed
```