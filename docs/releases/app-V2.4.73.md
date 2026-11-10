# App 2.4.73（2026-11-10，PATCH · 主链复核灰度）

## 主题

主链 review_fn 灰度开关 DGTF_MAINCHAIN_REVIEW，默认关闭。

## 改动

- dgtf_v2/review_hook.py：mainchain_review_enabled / maybe_review
- 全链路 v2_engine 增加 review_gray
- App 能力 mainchain_review_gray
- 默认关闭，不改变现有主链行为

## 验证

- tests_review_hook 3 PASS
- fullchain review_gray PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除 hook/展示；缓存串回退 2.4.72。
