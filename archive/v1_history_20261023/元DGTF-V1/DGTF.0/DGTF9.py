import os
import re
import sys
import json
import time
import argparse
from datetime import datetime
from pathlib import Path
from collections import Counter

import openai

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


DEFAULT_CONFIG = {
    "api": {"key": "sk-98a0241bc7bb4f2dab8d7309c665994f", "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat", "timeout": 90},
    "context": {"enabled": False, "dir": "context", "top_k": 3, "max_chars_per_doc": 3000},
    "web_search": {"enabled": False, "provider": "", "api_key": "", "max_results": 5},
    "phases": {
        "phase_0": {"temperature": 1.3, "max_tokens": 800,
                    "system": "你处于【0态·潜能发散】。请自由联想、提出疯狂假设、罗列多个对立可能性。禁止下结论。"},
        "evidence": {"temperature": 0.5, "max_tokens": 900,
                     "system": "你处于【证据态】。请罗列与问题相关的已知事实、数据、研究、案例，并明确标注哪些不确定。禁止编造具体数字。"},
        "phase_1": {"temperature": 0.2, "max_tokens": 800,
                    "system": "你处于【1态·结构收敛】。基于证据给出最确定的单一结论。"},
        "phase_ing": {"temperature": 0.75, "max_tokens": 1600,
                      "system": "你处于【ing态·张力融合】。按五步输出，第五步分四段。【已消解的】【条件性的】【未解决的】【永久性的】"},
    },
    "tension_detector": {
        "enabled": True, "temperature": 0.3, "max_tokens": 900,
        "system": ("你是张力检测器。识别矛盾并分为四类："
                   "resolved/conditional/resolvable/permanent。"
                   '输出JSON：{"resolved":[],"conditional":[],"resolvable":[],"permanent":[]}')
    },
    "recursion": {
        "enabled": True,
        "soft_max_rounds": 3,
        "hard_max_rounds": 10,
        "extend_if": {"has_resolvable": True, "new_actions_min": 3},
        "early_stop_if": {"no_new_actions": True, "no_resolvable": True, "high_similarity": True},
        "similarity_threshold": 0.5,
        "new_action_check": True,
    },
    "output": {"save_dir": "outputs", "verbose": True, "save_tension_log": True},
}


# ============================================
# 外部事实库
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
        return "\n\n---\n\n".join(f"【来自 {d['path']}】\n{d['text']}" for _, d in top)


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
    def _phase_0(self, question, prior_tensions="", prior_conclusion="", temp_override=None):
        cfg = self.config["phases"]["phase_0"]
        temp = temp_override if temp_override is not None else cfg["temperature"]
        parts = [f"【原始问题】\n{question}"]
        if prior_tensions:
            parts.append(f"【上轮遗留矛盾】\n{prior_tensions}\n\n请优先围绕这些矛盾发散，挖掘新的可能。")
        if prior_conclusion:
            parts.append(f"【上轮结论供参考】\n{prior_conclusion}")
        return self._call(cfg["system"], "\n\n".join(parts), temp, cfg["max_tokens"])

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
                         f"请在第五步中明确回应这些遗留矛盾。")
        parts.append("请开始你的五步调解。")
        return self._call(cfg["system"], "\n\n".join(parts),
                          cfg["temperature"], cfg["max_tokens"])

    # ---------- 归一化 ----------
    @staticmethod
    def _normalize_tension_list(raw_list):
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
                    "如何消解的": "",
                    "条件": "",
                    "满足条件后的路径": "",
                    "为什么没有方向": "",
                    "为什么永久": "",
                })
        return normalized

    @staticmethod
    def _extract_keywords(text, top_n=8):
        if not text:
            return set()
        stopwords = set("的了是在和与或及之于以及为此则就也都还但而所以因为如果那么这那这些那些一种一个进行已经可以通过")
        text = re.sub(r"[^\u4e00-\u9fa5a-zA-Z0-9]", "", str(text))
        keywords = []
        for n in (2, 3, 4):
            for i in range(len(text) - n + 1):
                frag = text[i:i+n]
                if any(c in stopwords for c in frag):
                    continue
                keywords.append(frag)
        counter = Counter(keywords)
        return set(k for k, _ in counter.most_common(top_n * 3))

    def _tensions_overlap_v2(self, prev_list, curr_list, threshold=0.5):
        if not prev_list or not curr_list:
            return False
        prev_kw = set()
        for p in prev_list:
            prev_kw |= self._extract_keywords(p.get("描述", ""))
        matches = 0
        for c in curr_list:
            c_kw = self._extract_keywords(c.get("描述", ""))
            if not c_kw:
                continue
            overlap = len(c_kw & prev_kw) / len(c_kw)
            if overlap >= threshold:
                matches += 1
        return matches >= max(1, len(curr_list) // 2 + 1)

    @staticmethod
    def _extract_actions(text):
        if not text:
            return set()
        action_verbs = r"(卖|买|找|去|打|借|问|挂|注册|联系|申请|拨|发|写|填|查|跑|做|捡|送|退|换|开口|打听|摸|翻)"
        pattern = rf"{action_verbs}[\u4e00-\u9fa5a-zA-Z0-9]{{2,8}}"
        return set(re.findall(pattern, text))

    # ---------- 张力检测 ----------
    def _detect_tensions(self, ing_output):
        empty = {"resolved": [], "conditional": [], "resolvable": [], "permanent": [],
                 "resolved_count": 0, "conditional_count": 0,
                 "resolvable_count": 0, "permanent_count": 0}
        cfg = self.config.get("tension_detector", {})
        if not cfg.get("enabled"):
            return empty
        try:
            raw = self._call(cfg["system"], ing_output,
                             cfg["temperature"], cfg["max_tokens"], json_mode=True)
            data = json.loads(raw)

            if "tensions" in data and "resolvable" not in data:
                data["resolvable"] = data["tensions"]

            for k in ("resolved", "conditional", "resolvable", "permanent"):
                data[k] = self._normalize_tension_list(data.get(k, []))
                data[f"{k}_count"] = len(data[k])

            return data
        except Exception as e:
            print(f"⚠️ 张力检测失败: {e}")
            return empty

    # ---------- 主流程（v2.5 自适应轮数） ----------
    def run(self, question):
        start = time.time()
        rec_cfg = self.config["recursion"]
        if not rec_cfg.get("enabled"):
            soft_max = hard_max = 1
        else:
            soft_max = rec_cfg.get("soft_max_rounds", 3)
            hard_max = rec_cfg.get("hard_max_rounds", 10)
        extend_cfg = rec_cfg.get("extend_if", {})
        new_action_check = rec_cfg.get("new_action_check", True)
        sim_threshold = rec_cfg.get("similarity_threshold", 0.5)
        base_temp_0 = self.config["phases"]["phase_0"]["temperature"]

        context_text = ""
        if self.context_store.docs:
            context_text = self.context_store.retrieve(question)
            if context_text:
                print(f"📚 命中外部事实库片段，将注入证据态")

        print(f"\n{'='*64}\n🤔 提问: {question}\n{'='*64}")
        print(f"   软上限 {soft_max} 轮 | 硬上限 {hard_max} 轮 | 自适应续期")

        prior_tensions_text = ""
        prior_conclusion = ""
        prior_resolvable = []
        prior_actions = set()
        final_ing = ""
        tension_history = []
        stop_reason = ""

        rnd = 1
        while True:
            # ---- 硬上限检查 ----
            if rnd > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 轮"
                break

            # ---- 温度衰减 ----
            temp_0 = max(0.7, base_temp_0 - 0.2 * (rnd - 1))
            print(f"\n🌀 ========== 第 {rnd} 轮递归 ==========")
            if rnd > 1:
                print(f"   （0态温度衰减为 {temp_0:.2f}）")

            # ---- 四态执行 ----
            print("🌊 [0态] 潜能发散...")
            r0 = self._phase_0(question, prior_tensions_text, prior_conclusion,
                               temp_override=temp_0)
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

            # ---- 张力检测 ----
            print("🔬 [张力检测器] 扫描并四分类...")
            tension = self._detect_tensions(ring)
            tension_history.append({"round": rnd, **tension})

            resolved = tension.get("resolved_count", 0)
            conditional = tension.get("conditional_count", 0)
            resolvable = tension.get("resolvable_count", 0)
            permanent = tension.get("permanent_count", 0)

            print(f"   → 已解决: {resolved} | 条件性: {conditional} | "
                  f"未解决: {resolvable} | 永久: {permanent}")

            for t in tension.get("resolved", []):
                print(f"   ✓ [已解决] {str(t.get('描述',''))[:70]}")
            for t in tension.get("conditional", []):
                print(f"   ◐ [条件性] {str(t.get('描述',''))[:70]}")
            for t in tension.get("resolvable", []):
                print(f"   ⚡ [未解决] {str(t.get('描述',''))[:70]}")
            for t in tension.get("permanent", []):
                print(f"   🧘 [永久] {str(t.get('描述',''))[:70]}")

            # ---- 新动作检测 ----
            curr_actions = self._extract_actions(ring) if new_action_check else set()
            new_actions = curr_actions - prior_actions
            if new_action_check:
                print(f"   🔎 新动作检测：本轮 {len(curr_actions)} 个动作短语，"
                      f"其中新增 {len(new_actions)} 个")

            # ---- 记录日志 ----
            self.log.append({
                "round": rnd,
                "temp_0": temp_0,
                "phase_0_len": len(r0),
                "evidence_len": len(evidence),
                "phase_1_len": len(r1),
                "phase_ing_len": len(ring),
                "resolved_count": resolved,
                "conditional_count": conditional,
                "resolvable_count": resolvable,
                "permanent_count": permanent,
                "new_actions_count": len(new_actions),
                "total_actions_count": len(curr_actions),
            })

            # ---- 早停检查 ----
            curr_resolvable = tension.get("resolvable", [])

            if resolvable == 0:
                if permanent > 0 or conditional > 0:
                    stop_reason = f"第 {rnd} 轮：无纯未解决矛盾（条件性 {conditional}，永久 {permanent}）"
                else:
                    stop_reason = f"第 {rnd} 轮：完全收敛"
                print(f"🧘 {stop_reason}，递归终止。")
                break

            if new_action_check and prior_actions and len(new_actions) == 0:
                stop_reason = f"第 {rnd} 轮：本轮未产生新动作，边际收益为零"
                print(f"🛑 {stop_reason}，递归终止。")
                break

            if prior_resolvable and self._tensions_overlap_v2(
                    prior_resolvable, curr_resolvable, sim_threshold):
                stop_reason = f"第 {rnd} 轮：与上轮语义高度重复，原地打转"
                print(f"🛑 {stop_reason}，递归终止。")
                break

            # ---- 软上限检查 + 续期判定 ----
            if rnd >= soft_max:
                has_resolvable = resolvable >= 1
                enough_new = len(new_actions) >= extend_cfg.get("new_actions_min", 3)
                can_extend = has_resolvable and enough_new and rnd < hard_max

                if can_extend:
                    print(f"🔄 已到软上限 {soft_max} 轮，但仍有 {resolvable} 个未解决矛盾 "
                          f"且新增 {len(new_actions)} 个动作，续期到第 {rnd + 1} 轮。")
                else:
                    reasons = []
                    if not has_resolvable:
                        reasons.append("无未解决矛盾")
                    if not enough_new:
                        reasons.append(f"新动作仅 {len(new_actions)} 个（要求 ≥ "
                                       f"{extend_cfg.get('new_actions_min', 3)}）")
                    if rnd >= hard_max:
                        reasons.append("已达硬上限")
                    stop_reason = f"第 {rnd} 轮：软上限 {soft_max}，续期条件不满足（{', '.join(reasons)}）"
                    print(f"🛑 {stop_reason}，递归终止。")
                    break

            # ---- 进入下一轮准备 ----
            prior_resolvable = curr_resolvable
            prior_actions = curr_actions
            prior_tensions_text = "\n".join(
                f"- {t.get('描述','')}（为什么没方向: {t.get('为什么没有方向','')}）"
                for t in curr_resolvable if isinstance(t, dict)
            )
            print(f"↩️ 检测到 {resolvable} 个纯未解决矛盾，进入下一轮 (...)")
            rnd += 1

        elapsed = time.time() - start
        print(f"\n{'='*64}")
        print(f"✨ 修行完成 | 耗时 {elapsed:.1f}s | 递归 {len(self.log)} 轮")
        print(f"🛑 停止原因: {stop_reason}")
        print(f"{'='*64}\n")

        self._save(question, final_ing, tension_history, stop_reason)
        return final_ing

    # ---------- 保存 ----------
    def _save(self, question, answer, tension_history, stop_reason):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# DGTF 对话记录\n\n**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**递归轮数**: {len(tension_history)} 轮\n\n")
            f.write(f"**停止原因**: {stop_reason}\n\n---\n\n{answer}\n\n---\n\n")

            f.write(f"## 修行日志\n```json\n"
                    f"{json.dumps(self.log, ensure_ascii=False, indent=2)}\n```\n\n")

            # 四类归档
            def dump_category(key, title, extra_field):
                items = []
                for th in tension_history:
                    for t in th.get(key, []):
                        if isinstance(t, dict):
                            items.append({"round": th.get("round"), **t})
                if items:
                    f.write(f"## {title}\n\n")
                    for t in items:
                        f.write(f"- **第{t.get('round')}轮**: {t.get('描述','')}\n")
                        if t.get(extra_field):
                            f.write(f"  - {extra_field}: {t.get(extra_field)}\n")
                    f.write("\n")

            dump_category("resolved", "✓ 已消解矛盾", "如何消解的")
            dump_category("conditional", "◐ 条件性解（依赖条件分支）", "条件")
            dump_category("resolvable", "⚡ 未解决矛盾", "为什么没有方向")
            dump_category("permanent", "🧘 永久性张力", "为什么永久")

            if self.config["output"].get("save_tension_log"):
                f.write(f"## 张力演化史\n```json\n"
                        f"{json.dumps(tension_history, ensure_ascii=False, indent=2)}\n```\n")

        print(f"📁 已保存: {path}")


# ============================================
# CLI
# ============================================
def main():
    parser = argparse.ArgumentParser(description="DGTF 道生三阶引擎 v2.5")
    parser.add_argument("question", nargs="*", help="问题（不填进入交互模式）")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--hard-max", type=int, help="覆盖硬上限")
    parser.add_argument("--soft-max", type=int, help="覆盖软上限")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--use-context", action="store_true", help="启用外部事实库")
    args = parser.parse_args()

    engine = DGTFEngine(args.config)
    if args.hard_max:
        engine.config["recursion"]["hard_max_rounds"] = args.hard_max
    if args.soft_max:
        engine.config["recursion"]["soft_max_rounds"] = args.soft_max
    if args.quiet:
        engine.config["output"]["verbose"] = False
    if args.use_context:
        engine.config["context"]["enabled"] = True
        engine.context_store = ContextStore(engine.config["context"])

    if args.question:
        engine.run(" ".join(args.question))
        return

    print("\n" + "="*64)
    print("  DGTF v2.5 · 交互模式（输入 q 退出）")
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