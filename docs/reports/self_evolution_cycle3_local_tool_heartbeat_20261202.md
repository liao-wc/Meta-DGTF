# SA 受控自进化 · Cycle 3：本地工具任务进度心跳

## 缺口（主动进化）

- 内部 fixable gaps=0；仅外部/人工门。
- 主动提升 SA 对话体验：file_summary/code_search/生成保存等本地工具长任务
  过程只有 phase，没有 elapsed 进度。

## 修改

- dgtf_app/server.py 本地工具调用外层加心跳线程：
  每 1.5s 更新 _DIRECT_HEARTBEAT[local_sid]={phase:local_tool,elapsed_s}；
  结束/异常时清理；复用状态端点合并展示。

## 验证

- E2E：code_search 5.3s done，progress 采样 local_tool 0→1.5s；
- 对话评测：36/36 PASS；
- fast_gate：42/42 PASS。

## 回滚证据

- 修改文件：dgtf_app/server.py；
- 发布：App 2.16.373（上一版 2.16.372 的 release 文档可回退）；
- 回滚：git revert 本提交并发布上一版本；不改数据。