# add 上限保护（2026-11-04）

- LayerScheduler 新增 max_added（默认 2）；
- 超过上限的 add 记为 add_blocked，不进入 dispatch；
- 修复：blocked add 曾仍被 after_layer 返回，引擎可能执行超限层；
- 现在只返回真正新增的层；
- 单测：max_added=1 时 both 后 all 被阻止，dispatch 不得收到 all。
