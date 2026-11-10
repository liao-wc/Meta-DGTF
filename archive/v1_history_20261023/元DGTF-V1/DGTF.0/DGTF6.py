import os
import sys
import json
import time
import argparse
from datetime import datetime
from pathlib import Path

import openai

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


# ============================================
# 默认配置（若没有yaml，用这个）
# ============================================
DEFAULT_CONFIG = {
    "api": {"key": "sk-98a0241bc7bb4f2dab8d7309c665994f", "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat", "timeout": 90},
    "context": {"enabled": False, "dir": "context", "top_k": 3, "max_chars_per_doc": 3000},
    "web_search": {"enabled": False, "provider": "", "api_key": "", "max_results": 5},
    "phases": {
        "phase_0": {
            "temperature": 1.3, "max_tokens": 800,
            "system": ("你处于【0态·潜能发散】。请自由联想、提出疯狂假设、罗列多个对立可能性。"
                       "语气可以跳跃，可以自问自答，可以突然反转。禁止下结论。"
                       "如果用户提供了【上轮遗留矛盾】，请优先围绕这些矛盾发散。")
        },
        "evidence": {
            "temperature": 0.5, "max_tokens": 900,
            "system": ("你处于【证据态】。请罗列与问题相关的已知事实、数据、研究、案例，"
                       "并明确标注哪些不确定、哪些是估计值。禁止编造具体数字。")
        },
        "phase_1": {
            "temperature": 0.2, "max_tokens": 800,
            "system": ("你处于【1态·结构收敛】。基于证据给出最确定的单一结论。"
                       "若证据不足，请明确说出。禁止模棱两可。")
        },
        "phase_ing": {
            "temperature": 0.75, "max_tokens": 1600,
            "system": ("你处于【ing态·张力融合】。按五步输出：诊断分歧、极端判断、"
                       "反转条件、融合方案、保留张力。第五步要区分可消解矛盾与永久性张力。")
        },
    },
    "tension_detector": {
        "enabled": True, "temperature": 0.3, "max_tokens": 700,
        "system": ("你是张力检测器。识别矛盾并分类为可消解/永久性，"
                   '输出JSON：{"resolvable":[],"permanent":[]}')
    },
    "recursion": {"enabled": True, "max_rounds": 3},
    "output": {"save_dir": "outputs", "verbose": True, "save_tension_log": True},
}


# ============================================
# 外部事实库（简易关键词检索）
# ============================================
class ContextStore:
    def __init__(self, cfg):
        self.cfg = cfg
        self.docs = []
        if cfg.get("enabled"):
            self._load()

    def _load(self):
        d = Path(self.cfg["dir"])
        if not d.exists():
            print(f"⚠️ 上下文目录不存在: {d}")
            return
        for p in d.glob("**/*"):
            if p.suffix.lower() in (".txt", ".md"):
                try:
                    text = p.read_text(encoding="utf-8")
                    self.docs.append({"path": str(p),
                                      "text": text[: self.cfg["max_chars_per_doc"]]})
                except Exception as e:
                    print(f"⚠️ 读取失败 {p}: {e}")
        print(f"📚 已加载 {len(self.docs)} 篇上下文文档")

    def retrieve(self, question):
        if not self.docs:
            return ""
        q_chars = set(c for c in question if c.isalnum())
        scored = []
        for d in self.docs:
            score = sum(1 for c in q_chars if c in d["text"])
            scored.append((score, d))
        scored.sort(reverse=True, key=lambda x: x[0])
        top = scored[: self.cfg["top_k"]]
        if not top or top[0][0] == 0:
            return ""
        parts = []
        for score, d in top:
            parts.append(f"【来自 {d['path']}】\n{d['text']}")
        return "\n\n---\n\n".join(parts)


# ============================================
# 引擎
# ============================================
class DGTFEngine:
    def __init__(self, config_path="dgtf_config.yaml"):
        self.config = self._load_config(config_path)
        api_cfg = self.config["api"]
        key = api_cfg.get("key") or os.getenv("DGTF_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not key:
            print("❌ 没找到API密钥。请设置环境变量 DGTF_API_KEY")
            sys.exit(1)
        self.client = openai.OpenAI(
            api_key=key, base_url=api_cfg["base_url"],
            timeout=api_cfg.get("timeout", 90)
        )
        self.model = api_cfg["model"]
        self.context_store = ContextStore(self.config.get("context", {}))
        self.log = []

    def _load_config(self, path):
        if HAS_YAML and Path(path).exists():
            with open(path, "r", encoding="utf-8") as f:
                user_cfg = yaml.safe_load(f) or {}
            merged = json.loads(json.dumps(DEFAULT_CONFIG))
            for section, val in user_cfg.items():
                if isinstance(val, dict) and section in merged:
                    merged[section].update(val)
                else:
                    merged[section] = val
            return merged
        return DEFAULT_CONFIG

    # ---------- API调用 ----------
    def _call(self, system, user, temperature, max_tokens, json_mode=False):
        kwargs = dict(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = self.client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content

    # ---------- 四态 ----------
    def _phase_0(self, question, prior_tensions="", prior_conclusion=""):
        cfg = self.config["phases"]["phase_0"]
        parts = [f"【原始问题】\n{question}"]
        if prior_tensions:
            parts.append(f"【上轮遗留矛盾】\n{prior_tensions}\n\n请优先围绕这些矛盾发散，挖掘新的可能。")
        if prior_conclusion:
            parts.append(f"【上轮结论供参考】\n{prior_conclusion}")
        return self._call(cfg["system"], "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"])

    def _phase_evidence(self, question, r0, context_text=""):
        cfg = self.config["phases"]["evidence"]
        parts = [f"【原始问题】\n{question}", f"【0态发散内容供参考】\n{r0}"]
        if context_text:
            parts.append(f"【外部事实库片段】\n{context_text}\n\n请优先使用这些片段里的事实。")
        return self._call(cfg["system"], "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"])

    def _phase_1(self, question, evidence, prior_conclusion=""):
        cfg = self.config["phases"]["phase_1"]
        parts = [f"【原始问题】\n{question}", f"【证据态提供的事实】\n{evidence}"]
        if prior_conclusion:
            parts.append(f"【上轮结论】\n{prior_conclusion}\n\n请剔除上轮的妥协，给出更硬的判断。")
        return self._call(cfg["system"], "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"])

    def _phase_ing(self, question, r0, evidence, r1, prior_tensions=""):
        cfg = self.config["phases"]["phase_ing"]
        parts = [
            f"【原始问题】\n{question}",
            f"【0态发散版】\n{r0}",
            f"【证据态】\n{evidence}",
            f"【1态收敛版】\n{r1}",
        ]
        if prior_tensions:
            parts.append(f"【上轮遗留矛盾】\n{prior_tensions}\n\n"
                         f"你必须在第5步明确回应这些矛盾是否已解决。")
        parts.append("请开始你的五步调解。")
        return self._call(cfg["system"], "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"])

    # ---------- 张力列表归一化 ----------
    @staticmethod
    def _normalize_tension_list(raw_list):
        """把模型返回的张力列表统一成 [{'id':..,'描述':..,...}, ...]
        兼容三种情况：字符串、字典、其他任意结构
        """
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                if "描述" not in item:
                    item["描述"] = (item.get("description")
                                    or item.get("desc")
                                    or item.get("tension")
                                    or str(item))
                normalized.append(item)
            else:
                normalized.append({
                    "id": i,
                    "描述": str(item),
                    "可能的统一方向": "",
                    "为什么永久": "",
                })
        return normalized

    # ---------- 张力检测 v2.2 ----------
    def _detect_tensions(self, ing_output):
        cfg = self.config.get("tension_detector", {})
        if not cfg.get("enabled"):
            return {"resolvable_count": 0, "permanent_count": 0,
                    "resolvable": [], "permanent": [], "verdict": "converged"}
        try:
            raw = self._call(cfg["system"], ing_output,
                             cfg["temperature"], cfg["max_tokens"], json_mode=True)
            data = json.loads(raw)

            # 兼容旧字段名
            if "unresolved_count" in data and "resolvable_count" not in data:
                data["resolvable_count"] = data["unresolved_count"]
            if "tensions" in data and "resolvable" not in data:
                data["resolvable"] = data["tensions"]

            # 归一化两个列表（关键修复）
            data["resolvable"] = self._normalize_tension_list(data.get("resolvable", []))
            data["permanent"] = self._normalize_tension_list(data.get("permanent", []))

            # 强制修正计数（不信模型的自觉）
            data["resolvable_count"] = len(data["resolvable"])
            data["permanent_count"] = len(data["permanent"])

            # 强制修正 verdict
            data["verdict"] = ("needs_recursion"
                               if data["resolvable_count"] >= 1
                               else "converged")

            return data
        except Exception as e:
            print(f"⚠️ 张力检测失败: {e}")
            return {"resolvable_count": 0, "permanent_count": 0,
                    "resolvable": [], "permanent": [], "verdict": "converged"}

    # ---------- 主流程 ----------
    def run(self, question):
        start = time.time()
        max_rounds = (self.config["recursion"]["max_rounds"]
                      if self.config["recursion"]["enabled"] else 1)
        context_text = ""
        if self.context_store.docs:
            context_text = self.context_store.retrieve(question)
            if context_text:
                print(f"📚 命中外部事实库片段，将注入证据态")

        print(f"\n{'='*64}\n🤔 提问: {question}\n{'='*64}")

        prior_tensions_text = ""
        prior_conclusion = ""
        final_ing = ""
        tension_history = []

        for rnd in range(1, max_rounds + 1):
            print(f"\n🌀 ========== 第 {rnd} 轮递归 ==========")

            print("🌊 [0态] 潜能发散...")
            r0 = self._phase_0(question, prior_tensions_text, prior_conclusion)
            if self.config["output"]["verbose"]:
                print(f"\n💡 [0态]\n{r0}\n")

            print("🔍 [证据态] 事实逼供...")
            evidence = self._phase_evidence(question, r0, context_text)
            if self.config["output"]["verbose"]:
                print(f"\n🔍 [证据态]\n{evidence}\n")

            print("📐 [1态] 结构收敛...")
            r1 = self._phase_1(question, evidence, prior_conclusion)
            if self.config["output"]["verbose"]:
                print(f"\n📐 [1态]\n{r1}\n")

            print("☯️ [ing态] 张力融合...")
            ring = self._phase_ing(question, r0, evidence, r1, prior_tensions_text)
            print(f"\n☯️ [ing态]\n{ring}\n")

            final_ing = ring
            prior_conclusion = ring

            # ---------- 张力检测与分类 ----------
            print("🔬 [张力检测器] 扫描并分类矛盾...")
            tension = self._detect_tensions(ring)
            tension_history.append({"round": rnd, **tension})

            resolvable = tension.get("resolvable_count", 0)
            permanent = tension.get("permanent_count", 0)
            verdict = tension.get("verdict", "converged")

            print(f"   → 可消解矛盾: {resolvable} | 永久性张力: {permanent} | 判定: {verdict}")

            if tension.get("resolvable"):
                for t in tension["resolvable"]:
                    if isinstance(t, dict):
                        desc = str(t.get("描述", ""))[:80]
                        tid = t.get("id", "?")
                    else:
                        desc = str(t)[:80]
                        tid = "?"
                    print(f"   ⚡ [可消解] #{tid}: {desc}")
            if tension.get("permanent"):
                for t in tension["permanent"]:
                    if isinstance(t, dict):
                        desc = str(t.get("描述", ""))[:80]
                        tid = t.get("id", "?")
                    else:
                        desc = str(t)[:80]
                        tid = "?"
                    print(f"   🧘 [永久张力] #{tid}: {desc}")

            self.log.append({
                "round": rnd,
                "phase_0_len": len(r0),
                "evidence_len": len(evidence),
                "phase_1_len": len(r1),
                "phase_ing_len": len(ring),
                "resolvable_count": resolvable,
                "permanent_count": permanent,
                "verdict": verdict,
            })

            # ---------- 递归决策：只看可消解矛盾 ----------
            if resolvable == 0:
                if permanent > 0:
                    print(f"🧘 无可消解矛盾，识别到 {permanent} 个永久性张力，已归档。递归终止。")
                else:
                    print(f"🧘 完全收敛，递归终止。")
                break

            if rnd >= max_rounds:
                print(f"⚠️ 已达最大递归轮数 {max_rounds}，强制停止。")
                break

            # 下一轮只带"可消解矛盾"
            prior_tensions_text = "\n".join(
                f"- {t.get('描述','')}（统一方向: {t.get('可能的统一方向','')}）"
                for t in tension.get("resolvable", []) if isinstance(t, dict)
            )
            print(f"↩️ 检测到 {resolvable} 个可消解矛盾，进入下一轮 (...)")

        elapsed = time.time() - start
        print(f"\n{'='*64}")
        print(f"✨ 修行完成 | 耗时 {elapsed:.1f}s | 递归 {len(self.log)} 轮")
        print(f"{'='*64}\n")

        self._save(question, final_ing, tension_history)
        return final_ing

    # ---------- 保存 ----------
    def _save(self, question, answer, tension_history):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# DGTF 对话记录\n\n**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n---\n\n{answer}\n\n---\n\n")

            f.write(f"## 修行日志\n```json\n"
                    f"{json.dumps(self.log, ensure_ascii=False, indent=2)}\n```\n\n")

            # 永久性张力归档（带防御）
            all_permanent = []
            for th in tension_history:
                for t in th.get("permanent", []):
                    if isinstance(t, dict):
                        all_permanent.append({"round": th.get("round"), **t})
                    else:
                        all_permanent.append({"round": th.get("round"),
                                              "描述": str(t), "为什么永久": ""})
            if all_permanent:
                f.write(f"## 🧘 永久性张力归档（无法消除，必须共存）\n\n")
                for t in all_permanent:
                    f.write(f"- **第{t.get('round')}轮**: {t.get('描述','')}\n")
                    f.write(f"  - 为什么永久: {t.get('为什么永久','')}\n")
                f.write("\n")

            # 可消解矛盾演化史
            if self.config["output"].get("save_tension_log"):
                f.write(f"## 张力演化史\n```json\n"
                        f"{json.dumps(tension_history, ensure_ascii=False, indent=2)}\n```\n")

        print(f"📁 已保存: {path}")


# ============================================
# CLI
# ============================================
def main():
    parser = argparse.ArgumentParser(description="DGTF 道生三阶引擎 v2.2")
    parser.add_argument("question", nargs="*", help="问题（不填进入交互模式）")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--rounds", type=int, help="覆盖最大递归轮数")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--use-context", action="store_true", help="启用外部事实库")
    args = parser.parse_args()

    engine = DGTFEngine(args.config)
    if args.rounds:
        engine.config["recursion"]["max_rounds"] = args.rounds
    if args.quiet:
        engine.config["output"]["verbose"] = False
    if args.use_context:
        engine.config["context"]["enabled"] = True
        engine.context_store = ContextStore(engine.config["context"])

    if args.question:
        engine.run(" ".join(args.question))
        return

    print("\n" + "="*64)
    print("  DGTF v2.2 · 交互模式（输入 q 退出）")
    print("="*64)
    default_q = "现在开始做什么能马上赚钱"
    print(f"\n直接回车使用默认问题：{default_q}")

    while True:
        try:
            q = input("\n你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            break
        if q.lower() in ("q", "quit", "exit", "退出"):
            print("👋 再见")
            break
        engine.run(q or default_q)


if __name__ == "__main__":
    main()