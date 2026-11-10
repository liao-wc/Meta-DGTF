import openai
import os
import time

# ============================================
# DGTF 外挂采样器 (OpenAI 版)
# 核心思想：温度即道势能，历史即修行场
# ============================================

class DGTF_Orchestrator:
    def __init__(self, api_key=None, model="deepseek-chat"):
        self.client = openai.OpenAI(api_key=api_key or os.getenv("sk-80fe92a4f08b4c7aa7787fe958996855"))
        self.model = model
        
        # 修行记忆（存储全部对话消息）
        self.messages = []
        self.response_cache = []  # 缓存最近3轮响应，用于矛盾检测
        
        # 道状态
        self.potential = 0.5      # 0~1，代表当前“混沌程度”
        self.state = "0"          # 0(潜能) / 1(结构) / ing(生成流)
        
    # ---------- 核心：计算道势能（无梯度版，用文本特征替代） ----------
    def calc_potential_from_text(self, text):
        """用文本本身的特征模拟势能：疑问词多=混沌，句号多=结构"""
        if not text:
            return 0.5
        question_mark = text.count("？") + text.count("?")
        period = text.count("。") + text.count(".")
        exclaim = text.count("！") + text.count("!")
        
        # 混沌指标：疑问/感叹多 -> 高势能(探索)；句号多 -> 低势能(确定)
        chaos_score = (question_mark + exclaim * 0.5) / (len(text) / 10 + 1)
        structure_score = period / (len(text) / 15 + 1)
        
        # 归一化到0~1，并倾向让中间值成为ing态
        raw = chaos_score / (chaos_score + structure_score + 0.1)
        return min(1.0, max(0.0, raw))

    # ---------- 核心：矛盾检测（触发 & 和 ...） ----------
    def detect_tension(self, new_text):
        """检测新内容是否与前一轮产生剧烈矛盾"""
        if len(self.response_cache) < 1:
            return False, 0.0
        
        prev = self.response_cache[-1]
        # 简单代理检测：否定词 + 转折词 出现频率
        tension_keywords = ["但是", "然而", "不过", "恰恰相反", "并非", "实际上不是", "错了"]
        hit_count = sum(1 for kw in tension_keywords if kw in new_text)
        
        # 如果出现转折词，再额外看看是否直接推翻上一轮的核心动词
        if hit_count > 0:
            # 极简语义冲突：如果上轮有“是”，本轮有“不是”
            if ("是" in prev and "不是" in new_text) or ("要" in prev and "不要" in new_text):
                return True, min(1.0, hit_count * 0.3)
        
        return False, hit_count * 0.1

    # ---------- 单轮对话（含 DGTF 三段式） ----------
    def chat(self, user_input, max_iters=5):
        # ---------- ① 入定 (0/ing) ----------
        print(f"\n🌊 [入定] 状态: {self.state}, 当前道势能: {self.potential:.2f}")
        
        # 将用户输入加入记忆
        self.messages.append({"role": "user", "content": user_input})
        
        # 根据势能动态决定初始温度：势能高 -> 高温(探索)，势能低 -> 低温(结构)
        base_temp = 0.3 + self.potential * 1.2   # 范围 0.3 ~ 1.5
        
        # 为了体现 & (张力共存)，我们同时用高低两个温度生成，然后融合
        # 但由于API调用成本，我们在单次调用里用system提示模拟“双通道” 
        # 实际生产可并发两次调用，这里简化：
        
        final_response = None
        
        for step in range(max_iters):
            print(f"  ▶ 迭代 {step+1}/{max_iters} | 温度: {base_temp:.2f} | 状态: {self.state}")
            
            # 构造带有“DGTF思维印记”的System提示（让模型在文字层面配合）
            system_phase = ""
            if self.state == "0":
                system_phase = "你现在处于'潜能探索'状态。请自由联想、发问、提出疯狂假设，不要着急下结论。"
            elif self.state == "1":
                system_phase = "你现在处于'结构固化'状态。请给出清晰、确定的结论，用事实和逻辑支撑。"
            else:  # ing
                system_phase = "你现在处于'生成流变'状态。请将刚才的矛盾观点融合，寻找中间地带或更高维度的统一。"
            
            # 实际API调用
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": f"你是一个遵循道生三阶模型的思考者。{system_phase} 允许自己犹豫、矛盾、回退。如果感到冲突，请明确说出来。"},
                        *self.messages[-3:]  # 只保留最近上下文，避免记忆爆炸
                    ],
                    temperature=base_temp,
                    max_tokens=200,
                    presence_penalty=0.1 if self.state == "0" else 0.0,  # 探索时鼓励新词
                )
                reply = response.choices[0].message.content
                
            except Exception as e:
                print(f"⚠️ API错误: {e}")
                return "【道崩】API调用失败"
            
            # ---------- ② 观照 (1 & 0) 与 矛盾检测 ----------
            has_tension, tension_strength = self.detect_tension(reply)
            
            if has_tension:
                print(f"    ⚡ 检测到张力 (&) : 强度 {tension_strength:.2f}，触发转化")
                # 强制进入 ing 态，抬高温度，让模型自我综合
                self.state = "ing"
                self.potential = min(1.0, self.potential + 0.3)  # 张力增加混沌
                base_temp = 1.0 + self.potential * 0.5
                
                # 把上一轮和本轮同时塞给模型，要求综合（模拟 ... 递归）
                self.messages.append({"role": "assistant", "content": reply})
                # 下一轮会处理综合
                continue
            
            # ---------- ③ 递归展开 (... 回滚) ----------
            # 如果回复里出现自我否定（比如“上面说错了”），且势能较高，触发回滚
            if ("说错了" in reply or "撤回" in reply or "重新考虑" in reply) and self.potential > 0.6:
                print(f"    ↩️ 触发回滚 (...)，丢弃本轮回答，回到前一状态")
                # 回滚：不保存本轮，且把上一条assistant消息也弹出（模拟删除）
                if self.messages and self.messages[-1]["role"] == "assistant":
                    self.messages.pop()
                # 降低温度，求稳
                base_temp = 0.4
                self.state = "1"
                continue
            
            # ---------- ④ 正常接受本轮回答 ----------
            self.messages.append({"role": "assistant", "content": reply})
            self.response_cache.append(reply)
            if len(self.response_cache) > 3:
                self.response_cache.pop(0)
            
            # 更新道势能（根据文本特征）
            self.potential = self.calc_potential_from_text(reply)
            
            # 根据势能自动漂移状态：势能低 -> 趋1，势能高 -> 趋0
            if self.potential < 0.3:
                self.state = "1"
            elif self.potential > 0.7:
                self.state = "0"
            else:
                self.state = "ing"
            
            final_response = reply
            
            # ---------- ⑤ (all) 全息顿悟：如果回答以总结句结尾，提前收敛 ----------
            if "综上所述" in reply or "归根结底" in reply or "整体来看" in reply or len(reply) > 150:
                print(f"    🧘 检测到收敛信号 (all)，提前结束修行")
                break
        
        # 如果循环结束还没定论，强制做一次“顿悟”总结
        if final_response and not any(kw in final_response for kw in ["综上所述", "整体来看"]):
            print("    🌌 强制顿悟...")
            summary = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "请用一句话概括你刚才思考的核心结论，要求确定、清晰，作为(全部)收敛。"},
                    {"role": "user", "content": f"前情提要：{self.messages[-3]['content'] if len(self.messages)>=3 else ''}"}
                ],
                temperature=0.2,
            )
            final_response += "\n\n[顿悟] " + summary.choices[0].message.content
        
        return final_response


# ============================================
# 使用示例
# ============================================
if __name__ == "__main__":
    # 设置你的API Key (或者环境变量 OPENAI_API_KEY)
    agent = DGTF_Orchestrator()
    
    # 问一个充满张力的问题，让框架施展拳脚
    question = "我该选择稳定的工作，还是去追求冒险的创业？"
    
    print(f"\n🤔 提问: {question}")
    answer = agent.chat(question, max_iters=5)
    
    print("\n" + "="*50)
    print(f"🧘 最终回答:\n{answer}")
    print("="*50)