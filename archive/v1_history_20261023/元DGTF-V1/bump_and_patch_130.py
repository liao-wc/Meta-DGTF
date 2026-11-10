#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_130.py — 生成元DGTF v1.21.30，不覆盖源文件。

用法：
  python bump_and_patch_130.py 元DGTF-V1.21.29.py
"""

import re
import sys
import py_compile
from pathlib import Path


def bump_patch(ver: str) -> str:
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    stem = src.stem
    if old_ver in stem:
        new_stem = stem.replace(old_ver, new_ver)
    else:
        new_stem = f"{stem}_v{new_ver}"
    return src.parent / f"{new_stem}{src.suffix}"


PATCHES = []


# ---------- fix-31：重写 DEFAULT_CONFIG ----------
PATCHES.append((
    "fix-31 DEFAULT_CONFIG 重写（加注释 + show_ing / show_manifest）",
    r'''# ============================================================
# 默认配置
# ============================================================
DEFAULT_CONFIG = {
    "api": {
        "key": "",
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        "timeout": 240, "max_retries": 3, "retry_backoff": 1.8,
    },
    "output": {
        "save_dir": "outputs",
        "verbose": True,
        "show_dual_judge": True,
        "self_check": True,
        "plain_speak": False,
        "layer_summary": False,
    },
    # 每个动作可开关
    "actions": {
        "assess_decidability": True,
        "decompose_question": True,
        # 可判定性评估的来源
        #   "pool"      = 默认。双路并行——0 池为主（展开的产物），
        #                 外部评估为辅（提供外部视角）。两路并置。
        #   "external"  = 仅外部评估（不看 0 池）
        #   "pool_only" = 仅 0 池评估（无外部辅助）
        # 若 route 不含 "0"，无论此项为何，都退回 "external"。
        "decidability_source": "pool",
        # 子问题分解的来源（方案 Y：彻底独立）
        #   "pool"     = 默认。从 0 层池产物内部分解。评估结果完全不参与。
        #                若 0 池无产物，退回 "external"。
        #   "external" = 从外部评估走三条路径（原路径）
        # 若 route 不含 "0"，无论此项为何，都退回 "external"。
        "decompose_source": "pool",
        "re_anchor": True,
        "expand_yin": True,
        "expand_yang": True,
        "dual_judge": True,
        "ing": True,
        "he": True,
        "phase_probe": True,
        "manifest": True,
        "self_check": True,
        "plain_speak": False,
        "summarize_views": False,
        "re_evaluate_pool": True,
        "settle_research": True,
    },
    "probe": {
        "min_gain": 0.3,
        "select_n": 3,
    },
    "memory": {
        "channels": ["content", "context", "self"],
        "self_layers": 4,
        "shape_items": 6,
        "shape_chars": 900,
    },
    "spiral": {
        "soft_max": 3,
        "hard_max": 12,
        "stop_similarity": 0.8,
        "stable_need": 2,
        "stable_layers": 3,
        "batch_similarity": 0.6,
        "meta_cover_similarity": 0.6,
        "idle_limit": 2,
        "round_idle_limit": 2,
        # 字面相似度阈值（方案 A：从 0.75 降到 0.55）
        "new_item_similarity": 0.55,
        # overlap coefficient 阈值（方案 B：主判据）
        "new_item_overlap": 0.55,
        # 结构饱和度检查（方案 C，只对研究层触发）
        #   每 structure_saturation_every_n 圈让 LLM 判断本圈新 &
        #   是否引入新的结构维度。若无新维度，本圈视为无新 &。
        "structure_saturation_enabled": True,
        "structure_saturation_every_n": 2,
        "round_window": 2,
        "round_stall_limit": 2,
        "rehash_similarity": 0.6,
        "stall_streak_limit": 2,
        "min_distance_improvement": 0.03,
        "re_eval_every_n": 1,
        "re_eval_recent_k": 10,
        # 每层最少跑 N 圈（拦截早停）
        "min_rounds": {
            "0": 0,
            "1": 2,
            "both": 0,
            "all": 0,
        },
        "per_entry": {
            "all": {"stable_layers": 2},
        },
    },
}''',
    r'''# ============================================================
# 默认配置（v1.21.30 · 所有参数带开关 + 配置建议）
# ============================================================
# 分层说明：
#   actions  —— 逻辑开关（True/False），决定"做不做某一步"
#   output   —— 展示开关（True/False），决定"日志/终端打不打"
#   api      —— API 连接参数
#   probe    —— 探针筛选参数
#   memory   —— 三通道记忆参数
#   spiral   —— 螺旋停止 / 循环判据参数
#
# 使用建议：
#   - 调"要不要做某事" → 改 actions
#   - 调"要不要打印某事" → 改 output
#   - 调"跑多久/多严" → 改 spiral
#   - 环境变量优先级：DGTF_API_KEY > OPENAI_API_KEY > config["api"]["key"]
# ============================================================
DEFAULT_CONFIG = {
    # --------------------------------------------------------
    # API 连接（不建议硬编码 key，用环境变量）
    # --------------------------------------------------------
    "api": {
        # API Key。留空则从环境变量读 DGTF_API_KEY 或 OPENAI_API_KEY。
        # 建议：export DGTF_API_KEY="sk-xxx"（.env 或 shell 里设）
        "key": "",
        # API 端点。默认 DeepSeek。
        # 其他可选：https://api.openai.com/v1
        #           https://api.moonshot.cn/v1（Moonshot）
        "base_url": os.getenv("DGTF_BASE_URL", "https://api.deepseek.com/v1"),
        # 默认 chat 模型。用于大部分 LLM 调用。
        "default_model": os.getenv("DGTF_MODEL", "deepseek-chat"),
        # 推理模型。用于 ing 对撞和 view 显形（需要长链推理）。
        # 建议：deepseek-reasoner / o1-mini / deepseek-chat
        # 若模型不支持推理，会自动降级到 default_model
        "reasoner_model": os.getenv("DGTF_REASONER_MODEL", "deepseek-reasoner"),
        # 单次请求超时（秒）。reasoner 模型输出长，建议 ≥ 180。
        "timeout": 240,
        # 失败重试次数。网络不稳时可加到 5。
        "max_retries": 3,
        # 重试退避基数。第 n 次重试等待 backoff^n 秒。
        # 1.8 → 1.8 / 3.24 / 5.83 秒。别太小，避免被打。
        "retry_backoff": 1.8,
    },

    # --------------------------------------------------------
    # 展示开关（只影响日志/终端显示，不影响逻辑）
    # --------------------------------------------------------
    "output": {
        # 结果保存目录。相对当前工作目录。
        "save_dir": "outputs",
        # 主开关：是否打印详细过程日志。
        # False = 只打印 view 显形和最终摘要（安静模式）
        "verbose": True,
        # 是否打印对偶判断的每条候选细节。
        # 关掉可减少大量输出；调试对偶判断时打开。
        "show_dual_judge": True,
        # ★ v1.21.30 新增：是否在终端完整打印 ing 输出全文。
        # 注意：ing 通常 1000-2000 字，全开会淹没终端。
        # 建议：默认 False；调试对撞质量时临时开。
        "show_ing": False,
        # ★ v1.21.30 新增：是否在终端完整打印 view 显形全文。
        # 注意：view 通常 800-2000 字，全开会淹没终端。
        # 建议：默认 False；想直接读终端时开。
        "show_manifest": False,
        # 是否跑 self-check（对偶判断后回看一遍）。
        # 关闭可省 1 次 LLM 调用/圈；调试质量问题时打开。
        "self_check": True,
        # 兼容旧字段名（layer_summary 等价于 actions.summarize_views）
        "plain_speak": False,
        "layer_summary": False,
    },

    # --------------------------------------------------------
    # 逻辑开关（决定"做不做某一步"）
    # --------------------------------------------------------
    # 所有布尔开关集中在这里。True = 做，False = 跳过。
    # 完整的一次运行 = 这些开关的笛卡尔组合。
    # --------------------------------------------------------
    "actions": {
        # ---- 层间调度 ----
        # 是否做全局可判定性评估。
        "assess_decidability": True,
        # 是否做子问题分解（研究层专用）。
        "decompose_question": True,
        # 评估来源（非布尔，三选一）：
        #   "pool" / "external" / "pool_only"
        "decidability_source": "pool",
        # 分解来源（非布尔，二选一）：
        #   "pool" / "external"
        "decompose_source": "pool",

        # ---- 层内动作（每层每圈依次执行）----
        "re_anchor": True,
        "expand_yin": True,
        "expand_yang": True,
        "dual_judge": True,
        "ing": True,
        "he": True,
        "phase_probe": True,
        "manifest": True,
        "self_check": True,

        # ---- 展示类 ----
        "plain_speak": False,
        "summarize_views": False,

        # ---- 池维护 ----
        "re_evaluate_pool": True,
        "settle_research": True,
    },

    # --------------------------------------------------------
    # 探针筛选参数
    # --------------------------------------------------------
    "probe": {
        "min_gain": 0.3,
        "select_n": 3,
    },

    # --------------------------------------------------------
    # 三通道记忆参数
    # --------------------------------------------------------
    "memory": {
        "channels": ["content", "context", "self"],
        "self_layers": 4,
        "shape_items": 6,
        "shape_chars": 900,
    },

    # --------------------------------------------------------
    # 螺旋停止 / 循环判据
    # --------------------------------------------------------
    "spiral": {
        "soft_max": 3,
        "hard_max": 12,
        "stop_similarity": 0.8,
        "stable_need": 2,
        "stable_layers": 3,
        "batch_similarity": 0.6,
        "meta_cover_similarity": 0.6,
        "idle_limit": 2,
        "round_idle_limit": 2,
        "new_item_similarity": 0.55,
        "new_item_overlap": 0.55,
        "structure_saturation_enabled": True,
        "structure_saturation_every_n": 2,
        "round_window": 2,
        "round_stall_limit": 2,
        "rehash_similarity": 0.6,
        "stall_streak_limit": 2,
        "min_distance_improvement": 0.03,
        "re_eval_every_n": 1,
        "re_eval_recent_k": 10,
        "min_rounds": {
            "0": 0,
            "1": 2,
            "both": 0,
            "all": 0,
        },
        "per_entry": {
            "all": {"stable_layers": 2},
        },
    },
}''',
))


# ---------- fix-32：ing 打印加展示开关 ----------
PATCHES.append((
    "fix-32 ing 输出加 show_ing 开关",
    r'''        # 第 4 步：ing 对撞
        if _action_on(self.config, "ing"):
            try:
                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
            except Exception as e:
                view.add_error("ing", e)
                view.collision = ""
                self.vp(f"   ✗ ing 失败：{e}")
        else:
            view.collision = "（此处未生）"
            self.vp("   🔥 ing 对撞：已关闭")''',
    r'''        # 第 4 步：ing 对撞
        if _action_on(self.config, "ing"):
            try:
                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
                # v1.21.30 [fix-32] show_ing=True 时终端完整打印
                if self.config.get("output", {}).get("show_ing", False):
                    self.vp("")
                    self.vp("┌" + "─" * 58)
                    self.vp("│ 【ing 全文】")
                    self.vp("├" + "─" * 58)
                    for ln in (view.collision or "").splitlines():
                        self.vp("│ " + ln)
                    self.vp("└" + "─" * 58)
            except Exception as e:
                view.add_error("ing", e)
                view.collision = ""
                self.vp(f"   ✗ ing 失败：{e}")
        else:
            view.collision = "（此处未生）"
            self.vp("   🔥 ing 对撞：已关闭")''',
))


# ---------- fix-33：view 显形打印加展示开关 ----------
PATCHES.append((
    "fix-33 view 显形加 show_manifest 开关",
    r'''        # view 生成
        if _action_on(self.config, "manifest"):
            view.manifest = self._manifest(view, inp)
            if view.manifest:
                self.vp(f"   🌕 view 显形 {len(view.manifest)} 字")
        else:
            view.manifest = "（manifest 动作已关闭）"
            self.vp("   🌕 view 生成：已关闭")''',
    r'''        # view 生成
        if _action_on(self.config, "manifest"):
            view.manifest = self._manifest(view, inp)
            if view.manifest:
                self.vp(f"   🌕 view 显形 {len(view.manifest)} 字")
                # v1.21.30 [fix-33] show_manifest=True 时终端完整打印
                if self.config.get("output", {}).get("show_manifest", False):
                    self.vp("")
                    self.vp("┌" + "─" * 58)
                    self.vp("│ 【view 全文】")
                    self.vp("├" + "─" * 58)
                    for ln in view.manifest.splitlines():
                        self.vp("│ " + ln)
                    self.vp("└" + "─" * 58)
        else:
            view.manifest = "（manifest 动作已关闭）"
            self.vp("   🌕 view 生成：已关闭")''',
))


# ---------- fix-34：main() 加命令行参数 ----------
PATCHES.append((
    "fix-34 main() 加 --show-ing / --show-view / --actions-off/on",
    r'''    parser.add_argument("--no-self-check", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()''',
    r'''    parser.add_argument("--no-self-check", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--debug", action="store_true")
    # v1.21.30 [fix-34] 展示 + 动作开关
    parser.add_argument("--show-ing", action="store_true",
                        help="终端完整显示 ing 输出全文")
    parser.add_argument("--show-view", action="store_true",
                        help="终端完整显示 view 显形全文")
    parser.add_argument("--actions-off", default="",
                        help="关闭的动作，逗号分隔。"
                             "例：summarize_views,plain_speak")
    parser.add_argument("--actions-on", default="",
                        help="开启的动作，逗号分隔。"
                             "例：plain_speak,summarize_views")
    args = parser.parse_args()''',
))


PATCHES.append((
    "fix-34b main() 应用展示 + 动作开关",
    r'''    cfg = load_config(args.config)
    if args.quiet:
        cfg["output"]["verbose"] = False
    if args.no_self_check:
        cfg["output"]["self_check"] = False''',
    r'''    cfg = load_config(args.config)
    if args.quiet:
        cfg["output"]["verbose"] = False
    if args.no_self_check:
        cfg["output"]["self_check"] = False
    # v1.21.30 [fix-34] 展示开关
    if args.show_ing:
        cfg["output"]["show_ing"] = True
    if args.show_view:
        cfg["output"]["show_manifest"] = True
    # v1.21.30 [fix-34] 逻辑动作批量控制
    for _name in (args.actions_off or "").split(","):
        _name = _name.strip()
        if _name:
            cfg.setdefault("actions", {})[_name] = False
            print(f"   ✓ 已关闭动作：{_name}")
    for _name in (args.actions_on or "").split(","):
        _name = _name.strip()
        if _name:
            cfg.setdefault("actions", {})[_name] = True
            print(f"   ✓ 已开启动作：{_name}")''',
))


# ---------- fix-35：交互模式加展示开关（修正版）----------
PATCHES.append((
    "fix-35 交互模式加展示开关询问",
    r'''def _ask_config():
    """询问路由/圈数/通道。每项带格式校验，非法则提示重输。"""
    print("\n" + "─" * 60)
    print("配置（直接回车用默认值；Ctrl+C 退出）")
    print("─" * 60)
    route_str = _ask_route()
    if route_str is None:
        return None
    rounds_str = _ask_rounds()
    if rounds_str is None:
        return None
    channels_str = _ask_channels()
    if channels_str is None:
        return None
    return route_str, rounds_str, channels_str''',
    r'''def _ask_display_options(cfg):
    """v1.21.30 [fix-35] 询问展示开关（ing 全文 / view 全文）。

    直接回车=不改；输入 y/n 覆盖 cfg。
    Ctrl+C 返回 None。
    """
    print("\n展示开关（直接回车=保持默认；y/n 覆盖）")
    try:
        ans = input("  终端显示 ing 全文？[y/N]> ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    if ans in ("y", "yes"):
        cfg["output"]["show_ing"] = True
    elif ans in ("n", "no"):
        cfg["output"]["show_ing"] = False
    try:
        ans = input("  终端显示 view 全文？[y/N]> ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    if ans in ("y", "yes"):
        cfg["output"]["show_manifest"] = True
    elif ans in ("n", "no"):
        cfg["output"]["show_manifest"] = False
    return cfg


def _ask_config(cfg=None):
    """询问路由/圈数/通道 + 展示开关。每项带格式校验。"""
    print("\n" + "─" * 60)
    print("配置（直接回车用默认值；Ctrl+C 退出）")
    print("─" * 60)
    route_str = _ask_route()
    if route_str is None:
        return None
    rounds_str = _ask_rounds()
    if rounds_str is None:
        return None
    channels_str = _ask_channels()
    if channels_str is None:
        return None
    # v1.21.30 [fix-35] 展示开关
    if cfg is not None:
        cfg = _ask_display_options(cfg)
        if cfg is None:
            return None
    return route_str, rounds_str, channels_str''',
))


# ---------- fix-35b：_interactive_run 传 cfg（修正版）----------
PATCHES.append((
    "fix-35b _interactive_run 调用 _ask_config 传 cfg",
    r'''        # 问配置
        cfg_result = _ask_config()
        if cfg_result is None:
            print("已取消。")
            return
        route_str, rounds_str, channels_str = cfg_result''',
    r'''        # 问配置
        # v1.21.30 [fix-35] 传入 cfg 以便就地设置展示开关
        cfg_result = _ask_config(cfg)
        if cfg_result is None:
            print("已取消。")
            return
        route_str, rounds_str, channels_str = cfg_result''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.28 的改动（架构重构 · 纯生成器）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动'
        f'（全参数开关 + 展示开关）：\n'
        '\n'
        '  [fix-31] DEFAULT_CONFIG 重写：注释 + show_ing / show_manifest\n'
        '  [fix-32] DGTF.run 里 ing 输出加 show_ing 开关\n'
        '  [fix-33] DGTF.run 里 view 显形加 show_manifest 开关\n'
        '  [fix-34] main() 加 --show-ing / --show-view / --actions-off/on\n'
        '  [fix-35] 交互模式加展示开关询问\n'
        '\n'
        f'v{old_ver} 相对 v1.21.28 的改动（架构重构 · 纯生成器）：'
    )
    patches.append(("版本号 docstring 头部更新", old_header, new_header))

    old_v = f'__version__ = "{old_ver}"'
    new_v = f'__version__ = "{new_ver}"'
    patches.append((f"__version__ {old_ver} → {new_ver}", old_v, new_v))

    return patches


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python bump_and_patch_130.py <源文件>")
        print("例如: python bump_and_patch_130.py 元DGTF-V1.21.29.py")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"✗ 源文件不存在: {src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")

    m = re.search(r'^__version__\s*=\s*["\']([\d.]+)["\']',
                  text, re.MULTILINE)
    if not m:
        print("✗ 未找到 __version__ 定义")
        sys.exit(1)
    old_ver = m.group(1)
    new_ver = bump_patch(old_ver)
    print(f"源文件: {src}")
    print(f"版本:   {old_ver} → {new_ver}")

    dst = new_filename(src, old_ver, new_ver)
    if dst.exists():
        print(f"\n✗ 目标文件已存在: {dst}")
        print("   请删除或重命名后重试（不覆盖任何文件）")
        sys.exit(1)
    print(f"输出:   {dst}")
    print()

    all_patches = make_version_patches(old_ver, new_ver) + PATCHES

    failed = []
    for i, (name, old, new) in enumerate(all_patches, 1):
        n = text.count(old)
        if n == 0:
            failed.append((i, name, "未找到匹配"))
            print(f"✗ [{i:02d}] {name} — 未找到匹配")
            continue
        if n > 1:
            failed.append((i, name, f"匹配 {n} 次（预期 1 次）"))
            print(f"✗ [{i:02d}] {name} — 匹配 {n} 次（预期 1 次）")
            continue
        text = text.replace(old, new, 1)
        print(f"✓ [{i:02d}] {name}")

    if failed:
        print("\n" + "=" * 60)
        print("以下补丁块失败，未写出任何文件：")
        for i, name, reason in failed:
            print(f"  ✗ [{i:02d}] {name}: {reason}")
        print("=" * 60)
        print(f"\n请确认源文件是 元DGTF-V1.21.29 的原始未改动版本。")
        print("源文件保持原样，未做任何写入。")
        sys.exit(1)

    dst.write_text(text, encoding="utf-8")
    print(f"\n已写出新文件: {dst}")

    try:
        py_compile.compile(str(dst), doraise=True)
        print("✓ 语法校验通过")
    except py_compile.PyCompileError as e:
        dst.unlink()
        print(f"\n✗ 语法校验失败，已删除新文件：{e}")
        print("   源文件未受影响。")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f"✅ 完成：{src.name} → {dst.name}")
    print(f"   源文件未被修改")
    print("=" * 60)
    print("\n使用方式：")
    print(f"  # 交互模式（会问展示开关）")
    print(f"  python {dst.name}")
    print()
    print(f"  # 命令行 + 显示 ing 和 view 全文")
    print(f"  python {dst.name} --show-ing --show-view")


if __name__ == "__main__":
    main()