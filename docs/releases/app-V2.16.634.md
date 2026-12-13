# App V2.16.634

## 修复：答案卫生门此前零判据

`dgtf_v2/answer_hygiene.py` 里的 `guard()` 是**唯一**能把 `answer_ready` 打掉的机制：

- 模板泄漏（`===WEB-NEED===` 等）
- 危险成功标记（`clean=True` / `4/4 达标` / `过程门 ✅`）
- 自陈换题 / 伪合（6 条正则）
- 自相矛盾（claim 与 conflict 同时出现）

它一旦失灵（常量被改错、正则写坏、`strip_template_leaks` 不生效），后果是
**脏答案被标成 ready 放出去**，而且没有任何判据会报警。之前确实零覆盖。

## 补的判据（10 项，含变异体）

`dgtf_engine/dgtf_v2/tests_answer_hygiene.py`，接进 fast_gate（57 → 58）：

| 项 | 断言的契约 |
|---|---|
| A | 模板泄漏标记被检出 |
| B | 危险成功标记被检出 |
| C | 自陈换题/伪合被检出 |
| D | 自相矛盾（clean=True 同时承认缺口）被检出 |
| E | 干净答案**不**误判 |
| F | `strip_template_leaks` 真去标记、保留正文 |
| G | guard 在模板泄漏时打掉 ready 并留痕 |
| H | guard 在自陈换题时打掉 ready |
| I | guard 在干净答案时**不动** ready（防过度拦截） |
| **J 变异体** | 清空 `MARKERS` ⇒ A 必须不再检出（证明常量真参与判定，不是恒绿） |

I 和 J 是这条判据的重点：I 防"拦得太狠把好答案也毙了"，J 防"判据自己恒绿"。

## 同步

- `tests_acceptance_semantics.py` A5f：57 → 58 + expected 集合
- README / 状态快照 fast_gate 数字

## 证据

- 判据 10/10
- `fast_gate` **58/58**
