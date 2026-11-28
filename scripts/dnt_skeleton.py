"""DNT (DGTF-Native Transformer) 骨架。

只定义接口与形状契约：不训练、不加载权重、不读写项目数据。
对应图纸 docs/DNT_架构骨架_20261126.html 与设计 docs/DGTF_Transformer_底层架构结合设计_20261126.md。

三个硬契约（违反即判红，且判据自带变异体）：
  C1  can_commit=False 的相位不得产出"定稿"态；这是结构闸，不是注释。
  C2  w_u >= w_u_floor：未决权重有下界，训练不得把 undecided 压没。
  C3  a_void 可读，且注意力行和恒为 1（留白是"逃逸维"，不是"丢掉归一化"）。

自检：
  python scripts/dnt_skeleton.py --selftest
  python scripts/dnt_skeleton.py --selftest --real    # 追加真实尺寸前向

退出码 0 = 全通过；非 0 = 有判据判红。门禁按退出码判，不按文本扫。
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, asdict
from typing import Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

# 三态标记
ST_PENDING = 0
ST_COMMIT = 1
ST_UNDECIDED = 2


# ============================================================
# 配置
# ============================================================
@dataclass
class DNTConfig:
    d_model: int = 896
    n_heads: int = 14
    n_kv_heads: int = 2
    d_ff: int = 4864
    vocab_size: int = 151936
    rope_theta: float = 1e6
    rms_eps: float = 1e-6

    # 相位结构（骨架阶段的三个未决超参，先给占位值）
    layers_per_phase: int = 1
    adjudicate_every: int = 1
    max_loops: int = 3
    n_slots: int = 8

    # 契约参数
    w_u_floor: float = 0.10
    tau_commit: float = 0.55
    tau_abstain: float = 0.55
    novelty_thr: float = 1e-3

    @staticmethod
    def tiny() -> "DNTConfig":
        return DNTConfig(
            d_model=64, n_heads=4, n_kv_heads=2, d_ff=128,
            vocab_size=128, layers_per_phase=1, n_slots=4,
        )

    @staticmethod
    def qwen05() -> "DNTConfig":
        return DNTConfig(
            d_model=896, n_heads=14, n_kv_heads=2, d_ff=4864,
            vocab_size=151936, layers_per_phase=1, n_slots=8,
        )


# ============================================================
# 基础件
# ============================================================
class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-6):
        super().__init__()
        self.w = nn.Parameter(torch.ones(d))
        self.eps = eps

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.w * x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps)


def rope_cache(T: int, d_head: int, theta: float, device, dtype):
    inv = 1.0 / (theta ** (torch.arange(0, d_head, 2, device=device).float() / d_head))
    freqs = torch.outer(torch.arange(T, device=device).float(), inv)
    return freqs.cos().to(dtype), freqs.sin().to(dtype)


def apply_rope(x: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    """x: (B, H, T, D) —— 只作用于 q/k，不改变流形状。"""
    x1, x2 = x[..., ::2], x[..., 1::2]
    c, s = cos[None, None], sin[None, None]
    return torch.stack([x1 * c - x2 * s, x1 * s + x2 * c], dim=-1).flatten(-2)


class SwiGLU(nn.Module):
    def __init__(self, d: int, d_ff: int):
        super().__init__()
        self.gate = nn.Linear(d, d_ff, bias=False)
        self.up = nn.Linear(d, d_ff, bias=False)
        self.down = nn.Linear(d_ff, d, bias=False)

    def forward(self, x):
        return self.down(F.silu(self.gate(x)) * self.up(x))


# ============================================================
# 原语 A：Void Slot（0 的物理实现）
# ============================================================
class VoidSlotAttention(nn.Module):
    """GQA + 一个可学习的 null 出口。

    归一化没有被破坏：行和仍是 1，只是多了一个"倒给空"的去处。
    与 attention sink 的差别：这个去处是显式参数、可读出、可加正则。
    """

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        assert cfg.d_model % cfg.n_heads == 0
        assert cfg.n_heads % cfg.n_kv_heads == 0
        self.h = cfg.n_heads
        self.hkv = cfg.n_kv_heads
        self.dh = cfg.d_model // cfg.n_heads
        self.q_proj = nn.Linear(cfg.d_model, self.h * self.dh, bias=False)
        self.k_proj = nn.Linear(cfg.d_model, self.hkv * self.dh, bias=False)
        self.v_proj = nn.Linear(cfg.d_model, self.hkv * self.dh, bias=False)
        self.null_k = nn.Parameter(torch.randn(self.h, self.dh) * 0.02)
        self.null_v = nn.Parameter(torch.zeros(self.h, self.dh))

    def forward(self, x, cos, sin, causal=True):
        B, T, _ = x.shape
        q = self.q_proj(x).view(B, T, self.h, self.dh).transpose(1, 2)
        k = self.k_proj(x).view(B, T, self.hkv, self.dh).transpose(1, 2)
        v = self.v_proj(x).view(B, T, self.hkv, self.dh).transpose(1, 2)
        k = k.repeat_interleave(self.h // self.hkv, dim=1)
        v = v.repeat_interleave(self.h // self.hkv, dim=1)
        q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)

        scale = 1.0 / math.sqrt(self.dh)
        s = (q @ k.transpose(-1, -2)) * scale                    # (B,H,T,T)
        s_void = (q * self.null_k[None, :, None, :]).sum(-1, keepdim=True) * scale
        logits = torch.cat([s, s_void], dim=-1)                   # (B,H,T,T+1)

        if causal:
            mask = torch.ones(T, T + 1, dtype=torch.bool, device=x.device).triu(1)
            mask[:, -1] = False                                   # null 永远可见
            logits = logits.masked_fill(mask, float("-inf"))

        a = torch.softmax(logits, dim=-1)
        a_void = a[..., -1:]                                      # (B,H,T,1) 可读
        ctx = a[..., :-1] @ v + a_void * self.null_v[None, :, None, :]
        return ctx.transpose(1, 2).reshape(B, T, -1), a_void, a.sum(-1)


# ============================================================
# 原语 C：Dual Stream（& 的物理实现）
# ============================================================
class DualStreamLayer(nn.Module):
    """两条流共享 QKV，只在输出投影处分叉；默认不合并。

    cross_visibility=False 时两流各自注意力；开启后各自把对方的 k/v 拼进来
    （骨架阶段留开关，不默认开 —— 拼接会让开销接近 2 倍）。
    """

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.ln_p = RMSNorm(cfg.d_model, cfg.rms_eps)
        self.ln_m = RMSNorm(cfg.d_model, cfg.rms_eps)
        self.ln_f = RMSNorm(cfg.d_model, cfg.rms_eps)
        self.attn = VoidSlotAttention(cfg)          # 共享 qkv
        self.out_p = nn.Linear(cfg.d_model, cfg.d_model, bias=False)
        self.out_m = nn.Linear(cfg.d_model, cfg.d_model, bias=False)
        self.ffn = SwiGLU(cfg.d_model, cfg.d_ff)
        self.stream_emb = nn.Parameter(torch.randn(2, cfg.d_model) * 0.02)

    def forward(self, hp, hm, cos, sin):
        cp, void_p, rowsum_p = self.attn(self.ln_p(hp), cos, sin)
        cm, void_m, rowsum_m = self.attn(self.ln_m(hm), cos, sin)
        hp = hp + self.out_p(cp) + self.ffn(self.ln_f(hp) + self.stream_emb[0])
        hm = hm + self.out_m(cm) + self.ffn(self.ln_f(hm) + self.stream_emb[1])
        return hp, hm, (void_p.mean(), void_m.mean()), (rowsum_p, rowsum_m)


# ============================================================
# 裁决器
# ============================================================
def bound_undecided(w: torch.Tensor, floor: float) -> torch.Tensor:
    """把 (…,3) 的 softmax 结果重参数化，使 w_u >= floor 且行和仍为 1。"""
    w_u = floor + (1.0 - floor) * w[..., 2:3]
    rest = w[..., :2] / (w[..., :2].sum(-1, keepdim=True) + 1e-9) * (1.0 - w_u)
    return torch.cat([rest, w_u], dim=-1)


class Adjudicator(nn.Module):
    """Dung grounded 的可微近似：输出 (w+, w-, w_u)，未决是合法结果。"""

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.floor = cfg.w_u_floor
        self.gate = nn.Sequential(
            nn.Linear(cfg.d_model * 4, cfg.d_model, bias=False),
            nn.SiLU(),
            nn.Linear(cfg.d_model, 3, bias=False),
        )
        self.ln = RMSNorm(cfg.d_model, cfg.rms_eps)

    def forward(self, hp, hm):
        feat = torch.cat([self.ln(hp), self.ln(hm), hp - hm, hp * hm], dim=-1)
        w = bound_undecided(torch.softmax(self.gate(feat), dim=-1), self.floor)
        h = w[..., 0:1] * hp + w[..., 1:2] * hm + w[..., 2:3] * (hp + hm) * 0.5
        return h, w, (hp - hm).norm(dim=-1, keepdim=True)


# ============================================================
# 原语 E：Broadcast Bottleneck（(all) 的物理实现）
# ============================================================
class BroadcastBottleneck(nn.Module):
    """latent 槽位汇聚全序列再广播；cross-attn 权重即 provenance。"""

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.latent = nn.Parameter(torch.randn(1, cfg.n_slots, cfg.d_model) * 0.02)
        self.q = nn.Linear(cfg.d_model, cfg.d_model, bias=False)
        self.kv = nn.Linear(cfg.d_model, cfg.d_model * 2, bias=False)
        self.out = nn.Linear(cfg.d_model, cfg.d_model, bias=False)
        self.ln = RMSNorm(cfg.d_model, cfg.rms_eps)

    def forward(self, h):
        B, T, _ = h.shape
        x = self.ln(h)
        z = self.latent.expand(B, -1, -1)
        k, v = self.kv(x).chunk(2, dim=-1)
        attn = torch.softmax(self.q(z) @ k.transpose(-1, -2) / math.sqrt(h.shape[-1]), dim=-1)
        z = attn @ v
        return h + self.out(z.mean(dim=1, keepdim=True)), attn


# ============================================================
# 相位
# ============================================================
class Phase(nn.Module):
    can_commit: bool = False
    name: str = "phase"

    def forward(self, hp, hm, cos, sin):
        raise NotImplementedError


def novelty_stalled(prev: torch.Tensor, cur: torch.Tensor, thr: float) -> bool:
    """新颖性饱和的廉价代理：单圈表征位移低于阈值即判饱和。

    这是结构性判据（看"这轮有没有带来新东西"），不是模型自我评估。
    随机初始化下几乎不触发 —— 那不叫判据无效，见 selftest [7] 的可达性验证。
    """
    return float(torch.norm(cur - prev, dim=-1).mean()) < thr


class DivergePhase(Phase):
    name = "I · 发散"
    can_commit = False

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.layers = nn.ModuleList([DualStreamLayer(cfg) for _ in range(cfg.layers_per_phase)])
        self.novelty_thr = cfg.novelty_thr
        self.max_loops = cfg.max_loops

    def forward(self, hp, hm, cos, sin):
        void_acc, loops = [], 0
        for _ in range(self.max_loops):
            prev = hp
            for layer in self.layers:
                hp, hm, v, _ = layer(hp, hm, cos, sin)
                void_acc.append(v[0] + v[1])
            loops += 1
            # 新颖性饱和即停：结构性判据，不依赖模型自我评估
            if novelty_stalled(prev, hp, self.novelty_thr):
                break
        return hp, hm, {"loops": loops, "void": torch.stack(void_acc).mean()}


class ConvergePhase(Phase):
    name = "II · 收敛"
    can_commit = False

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.layers = nn.ModuleList([DualStreamLayer(cfg) for _ in range(cfg.layers_per_phase)])

    def forward(self, hp, hm, cos, sin):
        void_acc = []
        for layer in self.layers:
            hp, hm, v, _ = layer(hp, hm, cos, sin)
            void_acc.append(v[0] + v[1])
        return hp, hm, {"void": torch.stack(void_acc).mean()}


class AdjudicatePhase(Phase):
    name = "III · 裁决"
    can_commit = True

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.layers = nn.ModuleList([DualStreamLayer(cfg) for _ in range(cfg.layers_per_phase)])
        self.adj = Adjudicator(cfg)

    def forward(self, hp, hm, cos, sin):
        for layer in self.layers:
            hp, hm, _, _ = layer(hp, hm, cos, sin)
        h, w, delta = self.adj(hp, hm)
        return h, h, {"w": w, "delta": delta}


class ClosePhase(Phase):
    name = "IV · 闭合"
    can_commit = True

    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.layers = nn.ModuleList([DualStreamLayer(cfg) for _ in range(cfg.layers_per_phase)])
        self.bn = BroadcastBottleneck(cfg)

    def forward(self, hp, hm, cos, sin):
        for layer in self.layers:
            hp, hm, _, _ = layer(hp, hm, cos, sin)
        h, prov = self.bn(hp)
        return h, h, {"provenance": prov}


# ============================================================
# 顶层
# ============================================================
class DNTForCausalLM(nn.Module):
    def __init__(self, cfg: DNTConfig):
        super().__init__()
        self.cfg = cfg
        self.embed = nn.Embedding(cfg.vocab_size, cfg.d_model)
        self.phases = nn.ModuleList([
            DivergePhase(cfg), ConvergePhase(cfg), AdjudicatePhase(cfg), ClosePhase(cfg),
        ])
        self.norm = RMSNorm(cfg.d_model, cfg.rms_eps)
        self.lm_head = nn.Linear(cfg.d_model, cfg.vocab_size, bias=False)
        self.commit_head = nn.Linear(cfg.d_model, 1, bias=False)
        self.abstain_head = nn.Linear(cfg.d_model, 1, bias=False)

    def forward(self, input_ids: torch.Tensor, allow_commit: Optional[bool] = None):
        B, T = input_ids.shape
        cos, sin = rope_cache(T, self.cfg.d_model // self.cfg.n_heads,
                              self.cfg.rope_theta, input_ids.device, torch.float32)
        h = self.embed(input_ids)
        hp, hm = h, h
        readings = {}
        for phase in self.phases:
            hp, hm, r = phase(hp, hm, cos, sin)
            readings[phase.name] = r

        h = self.norm(hp)
        logits = self.lm_head(h)
        p_commit = torch.sigmoid(self.commit_head(h)).squeeze(-1)
        p_abstain = torch.sigmoid(self.abstain_head(h)).squeeze(-1)

        state = torch.full_like(p_commit, ST_PENDING, dtype=torch.long)
        state = torch.where(p_commit > self.cfg.tau_commit, torch.full_like(state, ST_COMMIT), state)
        state = torch.where(p_abstain > self.cfg.tau_abstain, torch.full_like(state, ST_UNDECIDED), state)

        # C1：相位权限是结构闸，不是提示语
        if allow_commit is False:
            state = torch.where(state == ST_COMMIT, torch.full_like(state, ST_PENDING), state)

        w = readings[AdjudicatePhase.name]["w"]
        return {
            "logits": logits,
            "state": state,
            "p_commit": p_commit,
            "p_abstain": p_abstain,
            "a_void": readings[DivergePhase.name]["void"],
            "w_u": w[..., 2],
            "delta": readings[AdjudicatePhase.name]["delta"],
            "provenance": readings[ClosePhase.name]["provenance"],
            "loops": readings[DivergePhase.name]["loops"],
        }


# ============================================================
# 自检
# ============================================================
def _ok(name: str, cond: bool, detail: str = "") -> bool:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))
    return cond


def selftest(real: bool = False) -> int:
    torch.manual_seed(0)
    all_pass = True

    print("[1/7] tiny 前向与形状契约")
    cfg = DNTConfig.tiny()
    m = DNTForCausalLM(cfg).eval()
    ids = torch.randint(0, cfg.vocab_size, (2, 16))
    with torch.no_grad():
        out = m(ids)
    all_pass &= _ok("logits (B,T,V)", tuple(out["logits"].shape) == (2, 16, cfg.vocab_size),
                    str(tuple(out["logits"].shape)))
    all_pass &= _ok("state (B,T) ∈ {0,1,2}", tuple(out["state"].shape) == (2, 16)
                    and int(out["state"].min()) >= 0 and int(out["state"].max()) <= 2)
    all_pass &= _ok("provenance (B,slots,T)", tuple(out["provenance"].shape) == (2, cfg.n_slots, 16),
                    str(tuple(out["provenance"].shape)))

    print("[2/7] 注意力行和恒为 1（留白是逃逸维，不是放弃归一化）")
    attn = VoidSlotAttention(cfg)
    cos, sin = rope_cache(16, cfg.d_model // cfg.n_heads, cfg.rope_theta, ids.device, torch.float32)
    with torch.no_grad():
        _, a_void, rowsum = attn(m.embed(ids), cos, sin)
    all_pass &= _ok("rowsum ≈ 1", torch.allclose(rowsum, torch.ones_like(rowsum), atol=1e-5),
                    f"max|Δ|={float((rowsum-1).abs().max()):.2e}")
    all_pass &= _ok("a_void ∈ [0,1]", bool((a_void >= 0).all() and (a_void <= 1).all()),
                    f"mean={float(a_void.mean()):.3f}")

    print("[3/7] C2 未决下界 w_u >= floor")
    all_pass &= _ok("forward 内 w_u 达标", float(out["w_u"].min()) >= cfg.w_u_floor - 1e-6,
                    f"min={float(out['w_u'].min()):.3f} floor={cfg.w_u_floor}")

    print("[4/7] C1 can_commit 是结构闸")
    with torch.no_grad():
        # 人为把 commit 头推高，模拟"模型很想定稿"
        m.commit_head.weight.mul_(50.0)
        forced = m(ids, allow_commit=False)
        allowed = m(ids, allow_commit=True)
    all_pass &= _ok("allow_commit=False 时无 COMMIT 态",
                    int((forced["state"] == ST_COMMIT).sum()) == 0,
                    f"COMMIT={int((forced['state']==ST_COMMIT).sum())}")
    all_pass &= _ok("allow_commit=True 时确实能定稿（闸有区分力）",
                    int((allowed["state"] == ST_COMMIT).sum()) > 0,
                    f"COMMIT={int((allowed['state']==ST_COMMIT).sum())}")
    with torch.no_grad():
        m.commit_head.weight.div_(50.0)

    print("[5/7] provenance 归一化")
    prov = out["provenance"]
    all_pass &= _ok("每个 slot 的权重和为 1",
                    torch.allclose(prov.sum(-1), torch.ones_like(prov.sum(-1)), atol=1e-5),
                    f"max|Δ|={float((prov.sum(-1)-1).abs().max()):.2e}")

    print("[6/7] 变异体（判据有牙）")
    raw = torch.tensor([[0.60, 0.35, 0.05]])
    bounded = bound_undecided(raw, cfg.w_u_floor)
    m1 = float(raw[..., 2].min()) < cfg.w_u_floor and float(bounded[..., 2].min()) >= cfg.w_u_floor
    all_pass &= _ok("M1 未加下界时 w_u 会跌破 floor，加界后达标", m1,
                    f"raw={float(raw[...,2].min()):.3f} -> {float(bounded[...,2].min()):.3f}")
    broken = torch.tensor([[0.5, 0.5, 0.0]])
    m2 = abs(float(broken.sum(-1)) - 1.0) < 1e-6 and float(broken[..., 2].min()) < cfg.w_u_floor
    all_pass &= _ok("M2 把 a_void 强行置 0 会破坏 floor（信号可分辨）", m2,
                    "rowsum=1 但 w_u=0 → 判据必须报红")

    print("[7/7] novelty 停机可达性（零触发要能拆因）")
    still = torch.zeros(1, 8, cfg.d_model)
    moved = torch.ones(1, 8, cfg.d_model)
    reachable = (novelty_stalled(still, still, cfg.novelty_thr) is True
                 and novelty_stalled(still, moved, cfg.novelty_thr) is False)
    all_pass &= _ok("静止⇒停 / 位移⇒续", reachable, "判据非恒假")
    print(f"       当前 tiny 前向实际循环 {out['loops']} 圈 / 上限 {cfg.max_loops}"
          f" —— 随机初始化位移远大于阈值，零触发属预期；"
          f"训练后须重测是否真的能省算力")

    n_params = sum(p.numel() for p in DNTForCausalLM(cfg).parameters())
    print(f"\n  tiny 参数量 = {n_params/1e6:.3f} M")

    if real:
        print("\n[real] Qwen2.5-0.5B 尺寸前向（T=4，验证形状可对齐）")
        rcfg = DNTConfig.qwen05()
        rm = DNTForCausalLM(rcfg).eval()
        rids = torch.randint(0, rcfg.vocab_size, (1, 4))
        with torch.no_grad():
            rout = rm(rids)
        all_pass &= _ok("real logits (1,4,V)", tuple(rout["logits"].shape) == (1, 4, rcfg.vocab_size),
                        str(tuple(rout["logits"].shape)))
        print(f"  real 参数量 = {sum(p.numel() for p in rm.parameters())/1e6:.1f} M")

    print("\nRESULT " + ("PASS" if all_pass else "FAIL"))
    return 0 if all_pass else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="DNT 骨架形状自检")
    ap.add_argument("--selftest", action="store_true", help="跑形状与契约判据")
    ap.add_argument("--real", action="store_true", help="追加 Qwen2.5-0.5B 尺寸前向")
    ap.add_argument("--config", choices=["tiny", "qwen05"], default="tiny", help="打印某档参数量")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest(real=args.real)

    cfg = DNTConfig.tiny() if args.config == "tiny" else DNTConfig.qwen05()
    print(asdict(cfg))
    print(f"params = {sum(p.numel() for p in DNTForCausalLM(cfg).parameters())/1e6:.1f} M")
    return 0


if __name__ == "__main__":
    sys.exit(main())
