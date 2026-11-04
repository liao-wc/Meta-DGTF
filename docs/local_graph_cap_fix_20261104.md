# 本地 graph cache 长度上限修复（2026-11-04）

> 修复：prompt 截到 2048 时，prompt+max_new+2 可能 =3074 > graph cache 3072，
> 旧版 graph 直接 RuntimeError，再回慢路径 ⇒ 慢路径超时 503。

## 修复

- service.py 在 graph 路径把 max_new 收到 cache 内：
  `_gmax = min(max_new, max(1, 3072 - L - 2))`；
- 慢路径仍保留原 max_new；
- 最多少生成 2 token（L=2048、max_new=1024 时变 1022）。

## 验证（本地真实）

- tiny prompt：ok，1.23s；
- 长 prompt 1085 tokens / 1024 max：ok，graph=True，1.81s；
- 1885 tokens / 1024 max：ok，graph=True，2.16s；
- **2048 tokens / 1024 max**：ok，graph=True，gen_tokens=1022，36.16s；
- 未再出现 503 / “prompt+max_new 超出 graph cache”。

## 边界

- 本地 0.5B 质量仍低，不等于答案质量提升；
- 36s 长生成仍慢，生产应压 max_new/走短路径；
- 未做 App/引擎完整质量 A/B。
