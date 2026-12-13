# App V2.16.636

## 修复：DSH 未运行时 `/api/dsh/current/status` 返回 500

### 怎么发现的

不是猜的。核对证据新鲜度时发现 `docs/ui_audit_latest.json` 是 **ok=False**（5.6 小时前），
而 `fast_gate` 当时 PASS 59 —— 一层绿、一层红。打开红因：

```
SEVERE: /api/dsh/current/status - 500 (Internal Server Error)
```

浏览器 console 记 SEVERE ⇒ `ui_audit` 的「无浏览器 SEVERE 错误」判红。

### 根因（已实测复现）

```
_dsh_current_web_base() = ''            ← DSH 未运行，探测为空
→ 继续拼 base + "/api/session/list"
→ ValueError: unknown url type: '/api/session/list'
→ 该消息不含 timeout / dsh_rpc_busy
→ 走到 _dsh_current_rpc 末尾的裸 raise
→ status 端点 except 里认不出，返回 500
```

**「没起」被当成了「坏了」。** 2026-11-30 那次修复只覆盖了「忙」（`dsh_rpc_busy`），
没覆盖「未运行」。

### 修法

`_dsh_current_rpc` 里，`base` 为空时直接抛可降级信号：

```python
if not base:
    raise RuntimeError("dsh_rpc_busy: DSH 未运行（web base 探测为空）")
```

复用既有 `dsh_rpc_busy` 通道 ⇒ status 端点的降级分支自动接管，返回 200 + `degraded`，
下一跳轮询在 DSH 起来后自愈。消息里写明真实原因（留痕，不冒充"忙"）。

**对没有降级分支的其它 DSH 端点**：行为不变（仍 500/502），只是错误消息从
"unknown url type" 变成"DSH 未运行"——净改善，不引入回归。

### 判据（4 项，接进 fast_gate 59 → 60）

`scripts/tests_dsh_unavailable.py`：

| 项 | 断言 |
|---|---|
| A | DSH 未运行时抛 `RuntimeError`（**不是** `ValueError`） |
| B | 消息含 `dsh_rpc_busy`（status 的降级条件能认出） |
| C | 含 busy 的消息被降级条件认出 |
| **C2 变异体** | 旧形态 `unknown url type` 消息**不**被认出（证明有区分力） |

DSH 正在运行时 A/B 转 SKIP —— 服务型判据正确跳过，不冒充通过。

### 同步

`tests_acceptance_semantics.py` A5f：59 → 60 + expected 集合；README / 状态快照数字。

## 证据

- 判据 4/4
- `fast_gate` **60/60**

## 遗留

`fast_gate` 是零服务门禁，**不覆盖 ui_audit**（它要真起 App + 浏览器）。所以"门禁绿、
UI 审计红"这种分层矛盾仍可能再出现。这次靠人工核对证据新鲜度发现，尚未自动化。
