# Super Agent 统一输出验收

时间：2026-11-12 17:06 CST

## 目标

所有子会话结果统一由 Super Agent 汇总输出，而不是把单个子会话回复直接当最终答案。

## 实现

- App 无头队列默认向全部空闲子会话派发任务；
- 依次切换会话视图到子1/子2/子3并执行；
- 汇总各子会话答案；
- Super Agent 统一输出：

      Super Agent 统一输出：
      <最佳答案>

      （汇总来源：子1 / 子2）

- 恢复主会话；
- 写回四者闭环证据。

## 本次结果

    queue_id: dshq-8c267535f836
    task: 请执行只读检查并只回复：统一输出。
    sources: 子1 / 子2
    unified_answer: Super Agent 统一输出：统一输出（汇总来源：子1 / 子2）
    dsh_mode: multi-child-session
    acceptance.four_party: true

App 证据标题：

    run=closed-20261112_170613-5edd2e75 ·
    unified=Super Agent 统一输出：统一输出 · dsh=true · mode=multi-child-session

## 限制

- 子3本次未在超时内返回，未进入统一输出来源；
- 子会话串行执行，整体耗时随子会话数增加；
- 当前还依赖 App 会话视图切换，执行后恢复主会话；
- “通用人工智能”仍是本工程四者闭环验收口径。