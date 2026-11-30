# App 2.16.179 本地混合预热验收（2026-11-30）

## 优化前
```text
首次普通问答（光合作用）：约 25.4s
```

## 优化后
```text
App 启动后台预热 local_hybrid；
首次普通问答：10.1s
  backend=local_hybrid
  local_hybrid ok=3497ms
  答案正确，无云调用
```

## 自检
```text
App selftest：618 PASS / 0 FAIL
App：2.16.179
warnings：[]
```