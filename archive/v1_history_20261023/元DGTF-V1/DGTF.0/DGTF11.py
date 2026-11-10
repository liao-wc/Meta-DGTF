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
    "interaction": {
        "enabled": True, "ask_mode_on_start": True,
        "ask_continue_each_round": True, "ask_questions_when_stuck": True,
        "allow_symbolic_commands": True,
    },
    "exploration_modes": {
        "direct": {"label": "直达", "description": "1轮",
                   "soft_max_rounds": 1, "hard_max_rounds": 1,
                   "forbidden_topics": ["不得质疑问题本身是否成立"],
                   "meta_tension_as": "permanent"},
        "balanced": {"label": "平衡", "description": "3轮",
                     "soft_max_rounds": 3, "hard_max_rounds": 6,
                     "forbidden_topics": ["不得质疑问题本身是否成立"],
                     "meta_tension_as": "permanent"},
        "deep": {"label": "深潜", "description": "7轮",
                 "soft_max_rounds": 7, "hard_max_rounds": 15,
                 "forbidden_topics": [], "meta_tension_as": "resolvable"},
        "custom": {"label": "自定义", "description": "逐项配置",
                   "soft_max_rounds": 3, "hard_max_rounds": 10,
                   "forbidden_topics": [], "meta_tension_as": "permanent"},
    },
    "phases": {
        "phase_0": {"temperature": 1.3, "max_tokens": 800,
                    "system": "你处于【0态·潜能发散】。自由联想、疯狂假设、罗列对立可能性。禁止下结论。\n【边界】：{forbidden_topics}\n【用户补充信息】：{user_supplement}"},
        "evidence": {"temperature": 0.5, "max_tokens": 900,
                     "system": "你处于【证据态】。罗列已知事实、数据、案例，标注不确定性。禁止编造数字。"},
        "phase_1": {"temperature": 0.2, "max_tokens": 800,
                    "system": "你处于【1态·结构收敛】。基于证据给出最确定的单一结论。"},
        "phase_ing": {"temperature": 0.75, "max_tokens": 1600,
                      "system": "你处于【ing态·张力融合】。五步输出，第五步分四段。\n【用户补充信息】：{user_supplement}\n若存在，必须回应原矛盾的新状态。"},
    },
    "tension_detector": {
        "enabled": True, "temperature": 0.3, "max_tokens": 1200,
        "system": ("你是张力检测器。四分类：resolved/conditional/resolvable/permanent。"
                   "元矛盾处理：{meta_tension_handling}。"
                   "对每个resolvable，若依赖用户未提供的信息，提取pending_questions。"
                   '输出JSON：{"resolved":[],"conditional":[],"resolvable":[],"permanent":[],"pending_questions":[]}')
    },
    "recursion": {
        "enabled": True, "soft_max_rounds": 3, "hard_max_rounds": 6,
        "extend_if": {"has_resolvable": True, "new_actions_min": 3},
        "early_stop_if": {"no_new_actions": True, "no_resolvable": True, "high_similarity": True},
        "similarity_threshold": 0.5, "new_action_check": True,
    },
    "output": {"save_dir": "outputs", "verbose": True, "save_tension_log": True},
}


# ============================================
# 交互模块
# ============================================
class Interaction:
    @staticmethod
    def ask_mode(engine):
        modes = engine.config["exploration_modes"]
        print("\n" + "="*64)
        print("  选择探索模式")
        print("="*64)
        order = ["direct", "balanced", "deep", "custom"]
        for i, key in enumerate(order, 1):
            m = modes[key]
            marker = " ← 默认" if key == "balanced" else ""
            print(f"  [{i}] {m['label']}：{m['description']}{marker}")
        print("="*64)

        while True:
            try:
                choice = input("请选择 [1-4，回车=2]> ").strip() or "2"
            except (EOFError, KeyboardInterrupt):
                choice = "2"
            if choice in ("1", "2", "3", "4"):
                key = order[int(choice) - 1]
                break
            print("无效输入")

        mode_cfg = dict(modes[key])
        if key == "custom":
            mode_cfg = Interaction.ask_custom(engine, mode_cfg)

        print(f"\n✓ 已选：{mode_cfg['label']} | "
              f"软上限 {mode_cfg['soft_max_rounds']} 轮 | "
              f"硬上限 {mode_cfg['hard_max_rounds']} 轮")
        if mode_cfg["forbidden_topics"]:
            print(f"  禁区 {len(mode_cfg['forbidden_topics'])} 条")
        else:
            print(f"  禁区：无")
        return mode_cfg

    @staticmethod
    def ask_custom(engine, base_cfg):
        cfg = dict(base_cfg)
        print("\n--- 自定义配置 ---")
        try:
            v = input(f"软上限轮数 [默认 {cfg['soft_max_rounds']}]> ").strip()
            if v:
                cfg["soft_max_rounds"] = max(1, int(v))
        except (ValueError, EOFError):
            pass
        try:
            v = input(f"硬上限轮数 [默认 {cfg['hard_max_rounds']}]> ").strip()
            if v:
                cfg["hard_max_rounds"] = max(cfg["soft_max_rounds"], int(v))
        except (ValueError, EOFError):
            pass

        print("\n选择禁区（逗号分隔）：")
        print("  [1] 不得质疑问题本身是否成立")
        print("  [2] 不得讨论提问者的真实动机")
        print("  [3] 不得将问题诊断为某种症状")
        print("  [0] 无禁区")
        try:
            v = input("请选择 [默认 1,2]> ").strip() or "1,2"
        except (EOFError, KeyboardInterrupt):
            v = "1,2"
        topics = {
            "1": "不得质疑问题本身是否成立",
            "2": "不得讨论提问者的真实动机",
            "3": "不得将问题诊断为某种症状",
        }
        if v == "0":
            cfg["forbidden_topics"] = []
        else:
            cfg["forbidden_topics"] = [topics[k] for k in v.split(",")
                                       if k.strip() in topics]

        print("\n元矛盾处理：")
        print("  [1] 归永久性（不深挖）")
        print("  [2] 归未解决（可深挖）")
        try:
            v = input("请选择 [默认 1]> ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            v = "1"
        cfg["meta_tension_as"] = "resolvable" if v == "2" else "permanent"
        return cfg

    @staticmethod
    def ask_continue(rnd, resolvable, new_actions):
        print("\n" + "-"*64)
        print(f"  第 {rnd} 轮结束 | 未解决矛盾 {resolvable} | 新增动作 {new_actions}")
        print("-"*64)
        print("  [回车]  继续下一轮")
        print("  [all]   立即收敛")
        print("  [stop]  停止递归，输出当前")
        print("  [1]     下一轮跳过0态（强制收敛）")
        print("  [0]     下一轮跳过1态（强制发散）")
        print("-"*64)

        while True:
            try:
                cmd = input("指令> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return {"action": "stop"}
            if cmd == "":
                return {"action": "continue"}
            if cmd in ("all", "(all)"):
                return {"action": "converge"}
            if cmd in ("stop", "q", "quit"):
                return {"action": "stop"}
            if cmd == "1":
                return {"action": "force_1"}
            if cmd == "0":
                return {"action": "force_0"}
            print("无效指令")

    # ---------- 条件探针（防御强化版） ----------
    @staticmethod
    def ask_questions(questions):
        """向用户询问条件性问题。"""
        answers = {}
        if not questions:
            return answers

        print("\n" + "="*64)
        print("  📋 条件探针：检测到未解决矛盾依赖你的具体信息")
        print("="*64)
        print(f"  共 {len(questions)} 个问题，回答后这些信息会注入下一轮递归")
        print(f"  输入 [skip] 跳过（该矛盾将归入永久性）")
        print(f"  输入 [unknown] 表示不确定")
        print("="*64)

        for i, q in enumerate(questions, 1):
            # ---- 防御：q 可能是字符串 ----
            if isinstance(q, dict):
                qid = q.get("id", i)
                q_text = (q.get("question") or q.get("问题")
                          or q.get("描述") or str(q))
                q_why = q.get("why") or q.get("为什么") or ""
                options = q.get("options") or q.get("选项") or []
            else:
                qid = i
                q_text = str(q)
                q_why = ""
                options = []

            print(f"\n--- 问题 {i}/{len(questions)} ---")
            print(f"❓ {q_text}")
            if q_why:
                print(f"   （为什么问：{q_why}）")
            if options and isinstance(options, list):
                for j, opt in enumerate(options, 1):
                    print(f"   [{j}] {opt}")

            while True:
                try:
                    ans = input("你的回答> ").strip()
                except (EOFError, KeyboardInterrupt):
                    ans = "skip"
                if not ans:
                    continue
                if ans.lower() in ("skip", "跳过"):
                    answers[qid] = {"skip": True}
                    print("   → 已跳过，该矛盾将归入永久性")
                    break
                if ans.lower() in ("unknown", "不知道", "不确定"):
                    answers[qid] = {"unknown": True}
                    print("   → 已记录为不确定")
                    break
                if options and ans.isdigit() and 1 <= int(ans) <= len(options):
                    answers[qid] = {"answer": options[int(ans) - 1]}
                    print(f"   → 已选择：{options[int(ans) - 1]}")
                    break
                answers[qid] = {"answer": ans}
                print(f"   → 已记录：{ans}")
                break
        return answers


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
        self.mode_cfg = None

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

    def _build_phase_0_system(self, user_supplement=""):
        cfg = self.config["phases"]["phase_0"]
        forbidden = self.mode_cfg.get("forbidden_topics", []) if self.mode_cfg else []
        ftext = "\n".join(f"  - {t}" for t in forbidden) if forbidden else "  （无）"
        stext = user_supplement if user_supplement else "  （无）"
        return (cfg["system"]
                .replace("{forbidden_topics}", ftext)
                .replace("{user_supplement}", stext))

    def _build_phase_ing_system(self, user_supplement=""):
        cfg = self.config["phases"]["phase_ing"]
        stext = user_supplement if user_supplement else "  （无）"
        return cfg["system"].replace("{user_supplement}", stext)

    def _build_tension_system(self):
        cfg = self.config["tension_detector"]
        mode = self.mode_cfg.get("meta_tension_as", "permanent") if self.mode_cfg else "permanent"
        if mode == "permanent":
            handling = "元矛盾一律归入 permanent，不得归入 resolvable"
        else:
            handling = "元矛盾按普通矛盾处理，可归入 resolvable"
        return cfg["system"].replace("{meta_tension_handling}", handling)

    # ---------- 四态 ----------
    def _phase_0(self, question, prior_tensions="", prior_conclusion="",
                 user_supplement="", temp_override=None):
        cfg = self.config["phases"]["phase_0"]
        temp = temp_override if temp_override is not None else cfg["temperature"]
        parts = [f"【原始问题】\n{question}"]
        if user_supplement:
            parts.append(f"【用户补充信息（视为事实）】\n{user_supplement}")
        if prior_tensions:
            parts.append(f"【上轮遗留矛盾】\n{prior_tensions}\n\n请优先围绕这些矛盾发散。")
        if prior_conclusion:
            parts.append(f"【上轮结论供参考】\n{prior_conclusion}")
        return self._call(self._build_phase_0_system(user_supplement),
                          "\n\n".join(parts), temp, cfg["max_tokens"])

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

    def _phase_ing(self, question, r0, evidence, r1, prior_tensions="", user_supplement=""):
        cfg = self.config["phases"]["phase_ing"]
        parts = [
            f"【原始问题】\n{question}",
            f"【0态发散版】\n{r0}",
            f"【证据态】\n{evidence}",
            f"【1态收敛版】\n{r1}",
        ]
        if user_supplement:
            parts.append(f"【用户补充信息（视为事实）】\n{user_supplement}")
        if prior_tensions:
            parts.append(f"【上轮遗留矛盾】\n{prior_tensions}\n\n请在第五步明确回应。")
        parts.append("请开始你的五步调解。")
        return self._call(self._build_phase_ing_system(user_supplement),
                          "\n\n".join(parts), cfg["temperature"], cfg["max_tokens"])

    # ---------- 归一化：张力列表 ----------
    @staticmethod
    def _normalize_tension_list(raw_list):
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                # 兼容多种字段名
                if "描述" not in item:
                    item["描述"] = (item.get("description") or item.get("desc")
                                    or item.get("tension") or item.get("矛盾")
                                    or item.get("condition") or str(item))
                # 字段映射
                if "条件" not in item and "condition" in item:
                    item["条件"] = item["condition"]
                if "满足条件后的路径" not in item and "conclusion" in item:
                    item["满足条件后的路径"] = item["conclusion"]
                # 兼容"解决路径"字段
                if "为什么没有方向" not in item and "解决路径" in item:
                    item["为什么没有方向"] = item["解决路径"]
                normalized.append(item)
            else:
                normalized.append({
                    "id": i, "描述": str(item),
                    "如何消解的": "", "条件": "", "满足条件后的路径": "",
                    "为什么没有方向": "", "为什么永久": "",
                })
        return normalized

    # ---------- 归一化：待询问问题（新增） ----------
    @staticmethod
    def _normalize_questions(raw_list):
        """把 pending_questions 统一成 [{id, question, why, options, related_tension_id}, ...]"""
        if not isinstance(raw_list, list):
            return []
        normalized = []
        for i, item in enumerate(raw_list, start=1):
            if isinstance(item, dict):
                item.setdefault("id", i)
                # 兼容多种字段名
                if "question" not in item:
                    item["question"] = (item.get("问题") or item.get("描述")
                                        or item.get("矛盾") or str(item))
                if "why" not in item:
                    item["why"] = (item.get("为什么") or item.get("原因") or "")
                if "options" not in item:
                    item["options"] = (item.get("选项") or [])
                # options 也必须是 list
                if not isinstance(item["options"], list):
                    item["options"] = []
                item.setdefault("related_tension_id", None)
                normalized.append(item)
            else:
                # 纯字符串，包装成字典
                normalized.append({
                    "id": i,
                    "question": str(item),
                    "why": "",
                    "options": [],
                    "related_tension_id": None,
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
        return set(k for k, _ in Counter(keywords).most_common(top_n * 3))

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
            if len(c_kw & prev_kw) / len(c_kw) >= threshold:
                matches += 1
        return matches >= max(1, len(curr_list) // 2 + 1)

    @staticmethod
    def _extract_actions(text):
        if not text:
            return set()
        action_verbs = r"(卖|买|找|去|打|借|问|挂|注册|联系|申请|拨|发|写|填|查|跑|做|捡|送|退|换|开口|打听|摸|翻)"
        pattern = rf"{action_verbs}[\u4e00-\u9fa5a-zA-Z0-9]{{2,8}}"
        return set(re.findall(pattern, text))

    # ---------- 张力检测（v3.2 归一化强化） ----------
    def _detect_tensions(self, ing_output):
        empty = {"resolved": [], "conditional": [], "resolvable": [], "permanent": [],
                 "pending_questions": [],
                 "resolved_count": 0, "conditional_count": 0,
                 "resolvable_count": 0, "permanent_count": 0}
        cfg = self.config.get("tension_detector", {})
        if not cfg.get("enabled"):
            return empty
        try:
            raw = self._call(self._build_tension_system(), ing_output,
                             cfg["temperature"], cfg["max_tokens"], json_mode=True)
            data = json.loads(raw)
            if "tensions" in data and "resolvable" not in data:
                data["resolvable"] = data["tensions"]

            for k in ("resolved", "conditional", "resolvable", "permanent"):
                data[k] = self._normalize_tension_list(data.get(k, []))
                data[f"{k}_count"] = len(data[k])

            # ---- 关键修复：pending_questions 归一化 ----
            data["pending_questions"] = self._normalize_questions(
                data.get("pending_questions", []))

            return data
        except Exception as e:
            print(f"⚠️ 张力检测失败: {e}")
            return empty

    # ---------- 主流程 ----------
    def run(self, question):
        start = time.time()
        interaction_enabled = self.config["interaction"].get("enabled", True)
        ask_q = self.config["interaction"].get("ask_questions_when_stuck", True)

        if interaction_enabled and self.config["interaction"].get("ask_mode_on_start", True):
            self.mode_cfg = Interaction.ask_mode(self)
        else:
            self.mode_cfg = self.config["exploration_modes"]["balanced"]

        rec_cfg = self.config["recursion"]
        rec_cfg["soft_max_rounds"] = self.mode_cfg["soft_max_rounds"]
        rec_cfg["hard_max_rounds"] = self.mode_cfg["hard_max_rounds"]

        soft_max = rec_cfg.get("soft_max_rounds", 3)
        hard_max = rec_cfg.get("hard_max_rounds", 6)
        extend_cfg = rec_cfg.get("extend_if", {})
        new_action_check = rec_cfg.get("new_action_check", True)
        sim_threshold = rec_cfg.get("similarity_threshold", 0.5)
        base_temp_0 = self.config["phases"]["phase_0"]["temperature"]
        ask_continue = (interaction_enabled
                        and self.config["interaction"].get("ask_continue_each_round", True))

        context_text = ""
        if self.context_store.docs:
            context_text = self.context_store.retrieve(question)
            if context_text:
                print(f"📚 命中外部事实库片段")

        print(f"\n{'='*64}\n🤔 提问: {question}\n{'='*64}")
        print(f"   模式: {self.mode_cfg['label']} | 软上限 {soft_max} | 硬上限 {hard_max}")

        prior_tensions_text = ""
        prior_conclusion = ""
        prior_resolvable = []
        prior_actions = set()
        current_supplement = ""
        final_ing = ""
        tension_history = []
        supplement_history = []
        stop_reason = ""

        rnd = 1
        force_mode = None

        while True:
            if rnd > hard_max:
                stop_reason = f"已达硬上限 {hard_max} 轮"
                break

            temp_0 = max(0.7, base_temp_0 - 0.2 * (rnd - 1))
            print(f"\n🌀 ========== 第 {rnd} 轮递归 ==========")
            if rnd > 1:
                print(f"   （0态温度 {temp_0:.2f}）")
            if current_supplement:
                print(f"   （含用户补充信息 {len(current_supplement)} 字）")

            # 0态
            if force_mode == "skip_0":
                print("🌊 [0态] 用户指令：跳过")
                r0 = prior_conclusion or "（跳过0态）"
                force_mode = None
            else:
                print("🌊 [0态] 潜能发散...")
                r0 = self._phase_0(question, prior_tensions_text, prior_conclusion,
                                   current_supplement, temp_override=temp_0)
                if self.config["output"]["verbose"]:
                    print(f"\n💡 [0态]\n{r0}\n")

            # 证据态
            print("🔍 [证据态] 事实逼供...")
            evidence = self._phase_evidence(question, r0, context_text)
            if self.config["output"]["verbose"]:
                print(f"\n🔍 [证据态]\n{evidence}\n")

            # 1态
            if force_mode == "skip_1":
                print("📐 [1态] 用户指令：跳过")
                r1 = "（跳过1态）"
                force_mode = None
            else:
                print("📐 [1态] 结构收敛...")
                r1 = self._phase_1(question, evidence, prior_conclusion)
                if self.config["output"]["verbose"]:
                    print(f"\n📐 [1态]\n{r1}\n")

            # ing态
            print("☯️ [ing态] 张力融合...")
            ring = self._phase_ing(question, r0, evidence, r1,
                                   prior_tensions_text, current_supplement)
            print(f"\n☯️ [ing态]\n{ring}\n")

            final_ing = ring
            prior_conclusion = ring

            # 张力检测
            print("🔬 [张力检测器] 扫描并四分类...")
            tension = self._detect_tensions(ring)
            tension_history.append({"round": rnd, **tension})

            resolved = tension.get("resolved_count", 0)
            conditional = tension.get("conditional_count", 0)
            resolvable = tension.get("resolvable_count", 0)
            permanent = tension.get("permanent_count", 0)
            pending_q = tension.get("pending_questions", [])

            print(f"   → 已解决 {resolved} | 条件性 {conditional} | "
                  f"未解决 {resolvable} | 永久 {permanent} | "
                  f"待询问 {len(pending_q)}")

            for t in tension.get("resolved", []):
                print(f"   ✓ {str(t.get('描述',''))[:70]}")
            for t in tension.get("conditional", []):
                print(f"   ◐ {str(t.get('描述',''))[:70]}")
            for t in tension.get("resolvable", []):
                print(f"   ⚡ {str(t.get('描述',''))[:70]}")
            for t in tension.get("permanent", []):
                print(f"   🧘 {str(t.get('描述',''))[:70]}")

            # 新动作检测
            curr_actions = self._extract_actions(ring) if new_action_check else set()
            new_actions = curr_actions - prior_actions
            if new_action_check:
                print(f"   🔎 本轮 {len(curr_actions)} 动作，新增 {len(new_actions)}")

            self.log.append({
                "round": rnd, "temp_0": temp_0,
                "phase_0_len": len(r0), "evidence_len": len(evidence),
                "phase_1_len": len(r1), "phase_ing_len": len(ring),
                "resolved_count": resolved, "conditional_count": conditional,
                "resolvable_count": resolvable, "permanent_count": permanent,
                "pending_questions_count": len(pending_q),
                "new_actions_count": len(new_actions),
                "total_actions_count": len(curr_actions),
                "mode": self.mode_cfg["label"],
            })

            # 早停
            curr_resolvable = tension.get("resolvable", [])

            if resolvable == 0:
                stop_reason = f"第 {rnd} 轮：无纯未解决矛盾"
                print(f"🧘 {stop_reason}，终止。")
                break

            if new_action_check and prior_actions and len(new_actions) == 0:
                stop_reason = f"第 {rnd} 轮：无新动作"
                print(f"🛑 {stop_reason}，终止。")
                break

            if prior_resolvable and self._tensions_overlap_v2(
                    prior_resolvable, curr_resolvable, sim_threshold):
                stop_reason = f"第 {rnd} 轮：与上轮语义重复"
                print(f"🛑 {stop_reason}，终止。")
                break

            # ============================================
            # 条件探针
            # ============================================
            if ask_q and pending_q and interaction_enabled and rnd < hard_max:
                print(f"\n📋 [条件探针] 检测到 {len(pending_q)} 个待询问问题")
                answers = Interaction.ask_questions(pending_q)
                supplement_history.append({"round": rnd, "qa": answers})

                supplement_parts = []
                skipped_ids = set()
                for q in pending_q:
                    # 防御：q 可能是字符串
                    if isinstance(q, dict):
                        qid = q.get("id")
                        q_text = q.get("question", "")
                    else:
                        qid = None
                        q_text = str(q)

                    a = answers.get(qid, {}) if qid is not None else {}
                    if not a:
                        # qid 没匹配上，尝试用问题文本做 key
                        for k, v in answers.items():
                            if isinstance(q, dict) and k == q.get("id"):
                                a = v
                                break

                    if a.get("skip"):
                        if qid is not None:
                            skipped_ids.add(qid)
                        supplement_parts.append(
                            f"【问题】{q_text}\n"
                            f"【用户】跳过不回答（此矛盾视为永久性，不再深挖）"
                        )
                    elif a.get("unknown"):
                        supplement_parts.append(
                            f"【问题】{q_text}\n"
                            f"【用户】不确定/不知道"
                        )
                    elif a.get("answer"):
                        supplement_parts.append(
                            f"【问题】{q_text}\n"
                            f"【用户】{a.get('answer')}"
                        )

                if supplement_parts:
                    new_supplement = "\n\n".join(supplement_parts)
                    current_supplement = (current_supplement + "\n\n" + new_supplement
                                          if current_supplement else new_supplement)
                    print(f"\n✓ 已收集 {len(supplement_parts)} 条补充信息，将注入下一轮")

                # 被跳过的矛盾 → permanent
                if skipped_ids:
                    promoted = []
                    for t in curr_resolvable:
                        if isinstance(t, dict) and t.get("id") in skipped_ids:
                            promoted.append(t)
                    for t in promoted:
                        curr_resolvable.remove(t)
                        tension["permanent"].append({
                            "id": t.get("id"),
                            "描述": t.get("描述", ""),
                            "为什么永久": "用户跳过，视为不可消解",
                        })
                    tension["resolvable_count"] = len(curr_resolvable)
                    tension["permanent_count"] = len(tension["permanent"])
                    resolvable = len(curr_resolvable)
                    print(f"   → 已将 {len(promoted)} 个被跳过的矛盾转为永久性")

            # 用户交互
            if ask_continue:
                user_choice = Interaction.ask_continue(rnd, resolvable, len(new_actions))
                action = user_choice["action"]
                if action == "stop":
                    stop_reason = f"第 {rnd} 轮：用户主动停止"
                    print(f"🛑 {stop_reason}")
                    break
                if action == "converge":
                    stop_reason = f"第 {rnd} 轮：用户指令收敛"
                    print(f"🧘 {stop_reason}")
                    break
                if action == "force_1":
                    force_mode = "skip_0"
                if action == "force_0":
                    force_mode = "skip_1"

            # 软上限
            if rnd >= soft_max and not force_mode:
                has_resolvable = resolvable >= 1
                enough_new = len(new_actions) >= extend_cfg.get("new_actions_min", 3)
                can_extend = has_resolvable and enough_new and rnd < hard_max
                if can_extend:
                    print(f"🔄 软上限 {soft_max} 到，续期至第 {rnd + 1} 轮")
                else:
                    reasons = []
                    if not has_resolvable:
                        reasons.append("无未解决矛盾")
                    if not enough_new:
                        reasons.append(f"新动作仅 {len(new_actions)} 个")
                    stop_reason = f"第 {rnd} 轮：软上限，{', '.join(reasons)}"
                    print(f"🛑 {stop_reason}，终止。")
                    break

            prior_resolvable = curr_resolvable
            prior_actions = curr_actions
            prior_tensions_text = "\n".join(
                f"- {t.get('描述','')}（为什么没方向: {t.get('为什么没有方向','')}）"
                for t in curr_resolvable if isinstance(t, dict)
            )
            print(f"↩️ 进入下一轮 (...)")
            rnd += 1

        elapsed = time.time() - start
        print(f"\n{'='*64}")
        print(f"✨ 修行完成 | 耗时 {elapsed:.1f}s | 递归 {len(self.log)} 轮")
        print(f"🛑 停止原因: {stop_reason}")
        print(f"{'='*64}\n")

        self._save(question, final_ing, tension_history, stop_reason, supplement_history)
        return final_ing

    def _save(self, question, answer, tension_history, stop_reason, supplement_history):
        save_dir = Path(self.config["output"]["save_dir"])
        save_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_q = "".join(c for c in question[:20]
                         if c.isalnum() or c in "，。？ ") or "question"
        path = save_dir / f"{ts}_{safe_q}.md"

        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# DGTF 对话记录 (v3.2)\n\n")
            f.write(f"**时间**: {datetime.now().isoformat()}\n\n")
            f.write(f"**问题**: {question}\n\n")
            f.write(f"**探索模式**: {self.mode_cfg['label']}\n\n")
            f.write(f"**禁区**: {self.mode_cfg['forbidden_topics'] or '无'}\n\n")
            f.write(f"**元矛盾处理**: {self.mode_cfg['meta_tension_as']}\n\n")
            f.write(f"**递归轮数**: {len(tension_history)} 轮\n\n")
            f.write(f"**停止原因**: {stop_reason}\n\n---\n\n{answer}\n\n---\n\n")

            if supplement_history:
                f.write(f"## 📋 条件探针记录\n\n")
                for sh in supplement_history:
                    f.write(f"### 第 {sh['round']} 轮交互\n\n")
                    for qid, ans in sh["qa"].items():
                        if ans.get("skip"):
                            f.write(f"- 问题#{qid}: [跳过]\n")
                        elif ans.get("unknown"):
                            f.write(f"- 问题#{qid}: [不确定]\n")
                        else:
                            f.write(f"- 问题#{qid}: {ans.get('answer', '')}\n")
                    f.write("\n")

            f.write(f"## 修行日志\n```json\n"
                    f"{json.dumps(self.log, ensure_ascii=False, indent=2)}\n```\n\n")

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
            dump_category("conditional", "◐ 条件性解", "条件")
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
    parser = argparse.ArgumentParser(description="DGTF 道生三阶引擎 v3.2")
    parser.add_argument("question", nargs="*", help="问题")
    parser.add_argument("-c", "--config", default="dgtf_config.yaml")
    parser.add_argument("--auto", action="store_true",
                        help="跳过所有交互")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--use-context", action="store_true")
    args = parser.parse_args()

    engine = DGTFEngine(args.config)
    if args.auto:
        engine.config["interaction"]["enabled"] = False
    if args.quiet:
        engine.config["output"]["verbose"] = False
    if args.use_context:
        engine.config["context"]["enabled"] = True
        engine.context_store = ContextStore(engine.config["context"])

    if args.question:
        engine.run(" ".join(args.question))
        return

    print("\n" + "="*64)
    print("  DGTF v3.2 · 条件探针防御版（输入 q 退出）")
    print("="*64)

    while True:
        try:
            q = input("\n你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            break
        if q.lower() in ("q", "quit", "exit", "退出"):
            print("👋 再见")
            break
        if not q:
            q = "现在开始做什么能马上赚钱"
        engine.run(q)


if __name__ == "__main__":
    main()