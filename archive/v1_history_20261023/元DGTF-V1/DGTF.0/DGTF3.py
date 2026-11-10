import openai
import sys

# ============================================
# 👇 只改这一处：填你新生成的Key
# ============================================
API_KEY = "sk-98a0241bc7bb4f2dab8d7309c665994f"
BASE_URL = "https://api.deepseek.com/v1"
MODEL = "deepseek-chat"
# ============================================

client = openai.OpenAI(api_key=API_KEY, base_url=BASE_URL)


def dgtf_chat(question):
    """DGTF三阶思考：0态发散 → 1态收敛 → ing态顿悟"""
    
    print(f"\n{'='*60}")
    print(f"🤔 提问: {question}")
    print(f"{'='*60}")
    print("🌊 [入定] 开始思考...\n")

    # ---------- 第一轮：高温度探索（0态） ----------
    try:
        res1 = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "请自由联想，提出疯狂假设和多个可能性，不要下结论。语气可以跳跃。"},
                {"role": "user", "content": question}
            ],
            temperature=1.3,
        )
        reply1 = res1.choices[0].message.content
        print(f"💡 [潜能发散(0态)]:\n{reply1}\n")
    except Exception as e:
        print(f"❌ 第一轮失败: {e}")
        return None

    # ---------- 第二轮：低温度固化（1态） ----------
    try:
        res2 = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "请给出最确定、最理性的单一结论，用事实支撑，不要模棱两可。"},
                {"role": "user", "content": question}
            ],
            temperature=0.2,
        )
        reply2 = res2.choices[0].message.content
        print(f"📐 [结构确定(1态)]:\n{reply2}\n")
    except Exception as e:
        print(f"❌ 第二轮失败: {e}")
        return None

    # ---------- 第三轮：张力综合（ing态 & 顿悟） ----------
    try:
        res3 = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": (
                    f"前面有两轮思考：\n\n"
                    f"【发散版】{reply1}\n\n"
                    f"【收敛版】{reply2}\n\n"
                    f"请你担任调解员，把两者矛盾的地方融合，"
                    f"提炼出一个更高维度的最终结论。允许保留张力，不要强行抹平矛盾。"
                )},
                {"role": "user", "content": "请给出你的最终回答"}
            ],
            temperature=0.7,
        )
        reply3 = res3.choices[0].message.content
        print(f"☯️ [道生顿悟(all)]:\n{reply3}\n")
        return reply3
    except Exception as e:
        print(f"❌ 第三轮失败: {e}")
        return None


def main():
    # 如果命令行带了问题参数，直接跑一次
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
        dgtf_chat(question)
        return

    # 否则进入交互模式，可连续提问
    print("\n" + "="*60)
    print("  DGTF 道生三阶对话器 (输入 q 退出)")
    print("="*60)
    
    default_q = "我该选择稳定的工作，还是去追求冒险的创业？"
    print(f"\n💬 直接回车可试用默认问题：{default_q}")
    
    while True:
        try:
            user_input = input("\n你问> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见")
            break
        
        if user_input.lower() in ["q", "quit", "exit", "退出"]:
            print("👋 再见")
            break
        
        if not user_input:
            user_input = default_q
        
        dgtf_chat(user_input)


if __name__ == "__main__":
    main()